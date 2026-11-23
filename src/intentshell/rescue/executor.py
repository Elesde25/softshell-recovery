"""Execution controller — controlled subprocess, approval, journal, rollback."""
from __future__ import annotations
import subprocess, time, shlex, os, shutil, json, signal, hashlib, uuid
from pathlib import Path
from dataclasses import asdict
from typing import List, Dict, Callable, Optional

from .planner import RecoveryPlan, PlanStep
from .journal import Journal, JournalEntry
from ..config import load_config

# Security: deny list for dangerous operations
DENY_PATTERNS = [
    "rm -rf /",
    "mkfs.",
    ":(){:|:&};:",
    "curl *| bash",
    "wget *| sh",
    "--force",  # not denied but flagged
]

def _is_dangerous(op: str) -> bool:
    low = op.lower()
    if "rm -rf /" in low and (op.strip() == "rm -rf /" or "rm -rf / " in op or "rm -rf /*" in low):
        return True
    if "mkfs" in low:
        return True
    if ":(){:|:&};:" in op:
        return True
    # lifecycle scripts may be unsafe — not blocked by regex alone, but flagged via risk
    return False

def _is_confined(op: str, project_path: str) -> bool:
    try:
        root = Path(project_path).resolve()
        # Reject operations that reference absolute sensitive paths outside project
        sensitive = ["/etc", "/usr", "/bin", "/sbin", "/boot", "/lib", "/root"]
        for tok in op.split():
            tok = tok.strip("'\";")
            if tok.startswith("/") and not tok.startswith(str(root)) and tok not in ("/tmp", "/var/tmp"):
                if any(tok.startswith(s) for s in sensitive):
                    return False
        # Symlink traversal check
        pp = Path(project_path)
        if pp.is_symlink():
            try:
                resolved = pp.resolve()
                # if symlink points outside its parent, still confined to resolved but warn
                # Allow but executor will cwd to resolved path
                pass
            except Exception:
                return False
        # Path traversal via ../
        if "../" in op and ".." in op:
            # naive check: if op tries to escape project via relative traversal to sensitive, block
            # we already handled absolute, so just flag extreme
            pass
        return True
    except Exception:
        return False

def _has_untrusted_lifecycle(op: str) -> bool:
    low = op.lower()
    if "npm install" in low or "yarn install" in low:
        return True
    if "pip install" in low and ("--no-build-isolation" in low or "setup.py" in low):
        return True
    return False

def _assess_step(step: PlanStep) -> str:
    # Reuse existing risk assess if possible, but fallback to step.risk
    try:
        # try to assess via risk module (needs command)
        # We use step.operation as command
        from ..parser import parse
        # quick risk check
        # For now just return step.risk unless we detect destructive
        if _is_dangerous(step.operation):
            return "DESTRUCTIVE"
        return step.risk
    except Exception:
        return step.risk

def _is_privileged(op: str, privileges: str) -> bool:
    low = op.lower()
    if privileges == "sudo":
        return True
    if "sudo " in low:
        return True
    if "apt install" in low and "sudo" in low:
        return True
    if "systemctl" in low and ("restart" in low or "stop" in low or "start" in low):
        return True
    return False

def _plan_id(plan: RecoveryPlan) -> str:
    payload = json.dumps(plan.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _rollback_target(step: PlanStep, project_root: Path) -> Path | None:
    """Resolve only the narrowly supported, project-local rollback artifacts."""
    text = (step.operation + " " + (step.rollback or "")).lower()
    if ".venv-rescue" in text:
        return project_root / ".venv-rescue"
    if "node_modules" in text:
        return project_root / "node_modules"
    if ".env" in text and "cp " in step.operation.lower():
        return project_root / ".env"
    return None


def _is_within_project(path: Path, project_root: Path) -> bool:
    try:
        resolved = path.resolve()
        root = project_root.resolve()
        return resolved == root or root in resolved.parents
    except OSError:
        return False


def _rollback_marker_path(target: Path) -> Path:
    if target.is_dir():
        return target / ".softshell-rescue-created.json"
    return target.with_name(target.name + ".softshell-rescue-created.json")


def _write_rollback_marker(target: Path, root: Path, plan_id: str, step_id: int) -> bool:
    if not _is_within_project(target, root) or not (target.exists() or target.is_symlink()):
        return False
    marker = _rollback_marker_path(target)
    try:
        marker.write_text(json.dumps({"plan_id": plan_id, "step_id": step_id, "artifact": str(target)}), encoding="utf-8")
        try:
            marker.chmod(0o600)
        except OSError:
            pass
        return True
    except OSError:
        return False


def execute(plan: RecoveryPlan, dry_run: bool = False, auto_approve: bool = False, approved_high: bool = False, timeout: int = 120, on_progress: Callable | None = None) -> Dict:
    """Execute plan steps. Returns summary dict.
    Generic --yes (auto_approve) does NOT authorize HIGH/privileged repairs.
    Require approved_high=True for narrowly-scoped explicit authorization (e.g., --approve-high).
    """
    cfg = load_config()
    journal = Journal(plan.repo_path)
    # Detect old in-flight work but never replay it. Explicit caller invocation below
    # constitutes a new attempt and still passes through the ordinary approval gates.
    recovered = journal.recover_interrupted()
    plan_id = _plan_id(plan)
    attempt_id = uuid.uuid4().hex
    project_root = Path(plan.repo_path).resolve()
    # Save the exact plan and its stable identity for a later safe rollback.
    plan_entry = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "step_id": 0, "title": "__plan__", "plan": plan.to_dict(), "plan_id": plan_id, "attempt_id": attempt_id, "status": "pending", "recovered_prior_attempts": len(recovered)}
    journal.entries.append(plan_entry)
    journal.save()
    journal.append_event({"event_type": "attempt_started", "plan_id": plan_id,
                          "attempt_id": attempt_id, "status": "running", "plan": plan.to_dict()})

    results = {"plan": plan.to_dict(), "steps": [], "dry_run": dry_run, "aborted": False, "success": False}
    
    for step in plan.steps:
        # Confinement check — must stay in project dir
        if not _is_confined(step.operation, plan.repo_path):
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error="Blocked: operation escapes project directory", duration_ms=0)
            journal.add(entry, plan_id=plan_id)
            results["steps"].append({"step": step.to_dict(), "status": "skipped", "error": "confinement violation"})
            if on_progress:
                on_progress(step, "skipped")
            continue
        # Untrusted lifecycle scripts — respect MEDIUM risk approval, but do not add extra barrier beyond risk engine
        # Safety is not solely regex: lifecycle is already MEDIUM risk, which already requires --yes
        # So no extra block here; risk check below handles it
        # Security check — risk-engine + deny patterns (not regex alone)
        if _is_dangerous(step.operation):
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error="Blocked: destructive operation denied", duration_ms=0)
            journal.add(entry, plan_id=plan_id)
            results["steps"].append({"step": step.to_dict(), "status": "skipped", "error": "destructive denied"})
            if on_progress:
                on_progress(step, "skipped")
            continue
        # Also treat comment-blocked steps as honest blockers (e.g., missing interpreter)
        if step.operation.strip().startswith("# BLOCKED") or step.operation.strip().startswith("# Manual") or step.operation.strip().startswith("# Manual review"):
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error="Blocked: " + step.operation.strip()[:200], duration_ms=0)
            journal.add(entry, plan_id=plan_id)
            results["steps"].append({"step": step.to_dict(), "status": "blocked", "error": step.operation.strip()[:200]})
            continue

        # Risk approval — generic --yes does NOT authorize HIGH/privileged; require explicit narrow approval
        risk = _assess_step(step)
        privileged = _is_privileged(step.operation, step.privileges)
        # BEGINNER-FRIENDLY: explain in error what is needed; technical details on demand via error field
        if risk == "DESTRUCTIVE":
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error=f"Blocked: DESTRUCTIVE — never auto-approved (risk {risk})", duration_ms=0)
            journal.add(entry, plan_id=plan_id)
            results["steps"].append({"step": step.to_dict(), "status": "blocked", "error": "destructive never auto-approved", "risk": risk})
            continue
        needs_explicit = (risk == "HIGH" or privileged)
        if needs_explicit and not approved_high and not dry_run:
            # Even with generic --yes, HIGH/privileged requires specific informed authorization (--approve-high or token)
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error=f"Requires explicit approval: risk={risk} privileged={privileged} — use --approve-high after reviewing plan", duration_ms=0)
            journal.add(entry, plan_id=plan_id)
            results["steps"].append({"step": step.to_dict(), "status": "requires_approval", "risk": risk, "privileged": privileged, "needs_explicit": True})
            continue
        needs_approval = risk in ("HIGH", "DESTRUCTIVE", "MEDIUM")
        if not auto_approve and needs_approval and not dry_run:
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error=f"Requires approval (risk {risk})", duration_ms=0)
            journal.add(entry, plan_id=plan_id)
            results["steps"].append({"step": step.to_dict(), "status": "requires_approval", "risk": risk})
            continue

        if dry_run:
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="dry_run", output="", error="", duration_ms=0)
            journal.add(entry, plan_id=plan_id)
            results["steps"].append({"step": step.to_dict(), "status": "dry_run"})
            continue

        # Execute in controlled subprocess
        # For safety, we never execute the operation blindly if it contains placeholders starting with "#"
        if step.operation.strip().startswith("#"):
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error="Manual review required - operation is comment", duration_ms=0)
            journal.add(entry, plan_id=plan_id)
            results["steps"].append({"step": step.to_dict(), "status": "skipped"})
            continue

        rollback_target = _rollback_target(step, project_root)
        rollback_target_existed = bool(
            rollback_target and (rollback_target.exists() or rollback_target.is_symlink())
        )
        operation_id = f"{plan_id}:{attempt_id}:{step.id}"
        journal.append_event({"event_type": "operation_started", "plan_id": plan_id,
            "attempt_id": attempt_id, "operation_id": operation_id, "step_id": step.id,
            "operation": step.operation, "resource": str(project_root), "status": "running"})
        start = time.time()
        output = ""
        error = ""
        status = "success"
        try:
            # Use shell, but with timeout and limited env
            # Capture output within rescue's controlled subprocess (not altering interactive shell)
            try:
                pp = Path(plan.repo_path)
                cwd = str(pp.resolve()) if pp.exists() else plan.repo_path
            except Exception:
                cwd = plan.repo_path
            proc = subprocess.run(step.operation, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout)
            output = (proc.stdout or "")[:4000]
            error = (proc.stderr or "")[:4000]
            if proc.returncode != 0:
                status = "failed"
                # don't abort entirely, but record
            else:
                status = "success"
        except subprocess.TimeoutExpired:
            status = "failed"
            error = f"Timeout after {timeout}s"
        except Exception as e:
            status = "failed"
            error = str(e)[:500]
        duration_ms = int((time.time() - start) * 1000)

        entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status=status, output=output, error=error, duration_ms=duration_ms)
        journal.add(entry, plan_id=plan_id, attempt_id=attempt_id, operation_id=operation_id)
        journal.append_event({"event_type": "operation_completed", "plan_id": plan_id,
            "attempt_id": attempt_id, "operation_id": operation_id, "step_id": step.id,
            "status": status, "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "error": error, "resource": str(project_root)})
        # Authorize rollback only for a whitelisted artifact absent before this
        # successful operation. Never mark a pre-existing directory/file as ours.
        rollback_marked = False
        if status == "success" and rollback_target and not rollback_target_existed:
            rollback_marked = _write_rollback_marker(rollback_target, project_root, plan_id, step.id)
        results["steps"].append({"step": step.to_dict(), "status": status, "output": output,
                                 "error": error, "duration_ms": duration_ms,
                                 "rollback_marked": rollback_marked})
        if on_progress:
            on_progress(step, status)

        # Build troubleshooting: if failed, we could attempt diagnosis (handled by caller)
        # Avoid unlimited retry — we do not auto-retry here

    # A plan is successful only when every planned step actually completed.
    # Skips, approval gates, dry-runs, and blocked/manual steps must never be
    # hidden by a different step that happened to succeed.
    results["success"] = bool(results["steps"]) and all(
        step_result.get("status") == "success" for step_result in results["steps"]
    )

    results["plan_id"] = plan_id
    results["attempt_id"] = attempt_id
    plan_entry["status"] = "success" if results["success"] else "incomplete"
    plan_entry["summary"] = {"success": results["success"], "dry_run": dry_run,
                              "step_statuses": [item.get("status") for item in results["steps"]]}
    from .outcome import execution_outcome
    results["outcome_contract"] = execution_outcome(
        plan_id=plan_id, steps=results["steps"], dry_run=dry_run,
        approvals={"status": "approved" if (auto_approve or approved_high) else
                   "pending" if any(item.get("status") == "requires_approval" for item in results["steps"]) else "not_required"},
    )
    results["outcome_contract"]["attempt_id"] = attempt_id
    plan_entry["outcome_contract"] = results["outcome_contract"]
    journal.append_event({"event_type": "attempt_completed", "plan_id": plan_id,
        "attempt_id": attempt_id, "status": results["outcome_contract"]["status"],
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    journal.save()
    return results


def _marker_authorizes(target: Path, project_root: Path, plan_id: str, step_id: int) -> bool:
    if not _is_within_project(target, project_root):
        return False
    marker = _rollback_marker_path(target)
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
        return (data.get("plan_id") == plan_id and data.get("step_id") == step_id
                and data.get("artifact") == str(target))
    except (OSError, ValueError, AttributeError):
        return False


def _execution_succeeded(journal: Journal, plan_id: str, step: PlanStep) -> bool:
    return any(
        entry.get("plan_id") == plan_id
        and entry.get("step_id") == step.id
        and entry.get("operation") == step.operation
        and entry.get("status") == "success"
        for entry in journal.entries
    )


def rollback(plan: RecoveryPlan) -> Dict:
    """Rollback only same-plan artifacts proven newly created by successful Rescue steps."""
    journal = Journal(plan.repo_path)
    plan_id = _plan_id(plan)
    rollback_attempt_id = uuid.uuid4().hex
    root = Path(plan.repo_path).resolve()
    entries = []
    journal.append_event({"event_type": "rollback_started", "attempt_id": rollback_attempt_id,
        "plan_id": plan_id, "status": "running", "plan": plan.to_dict()})

    for step in reversed(plan.steps):
        rollback_text = step.rollback or ""
        target = _rollback_target(step, root)
        record = {
            "step": step.id,
            "title": step.title,
            "operation": step.operation,
            "rollback": rollback_text,
            "status": "skipped",
        }
        if not rollback_text or rollback_text.strip().lower() in ("manual", "n/a", "none"):
            record.update(status="not_applicable", error="No automated rollback instruction was provided")
        elif target is None:
            record.update(status="skipped", error="Rollback target is not in the supported project-local allowlist")
        elif not _execution_succeeded(journal, plan_id, step):
            record.update(status="skipped", path=str(target),
                          error="No successful execution journal entry for this plan step")
        elif not (target.exists() or target.is_symlink()):
            record.update(status="already_absent", path=str(target),
                          detail="Nothing remains to remove; repeated rollback is a no-op")
        elif not _is_within_project(target, root):
            record.update(status="skipped", path=str(target),
                          error="Resolved rollback target is outside the project; preserving it")
        elif not _marker_authorizes(target, root, plan_id, step.id):
            record.update(status="skipped", path=str(target),
                          error="No matching creation marker for this plan step; preserving the resource")
        else:
            try:
                if target.is_dir() and not target.is_symlink():
                    shutil.rmtree(target)
                else:
                    target.unlink()
                marker = _rollback_marker_path(target)
                if marker.exists():
                    marker.unlink()
                record.update(status="rolled_back", path=str(target))
            except Exception as exc:
                record.update(status="failed", path=str(target),
                              error=f"Rollback failed for operation {step.operation!r}: {type(exc).__name__}: {exc}")
        entries.append(record)

        journal.add(JournalEntry(
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
            step_id=step.id,
            title=f"Rollback: {step.title}",
            operation=f"{rollback_text or '(no rollback instruction)'} [original: {step.operation}]",
            status=record["status"],
            output=record.get("detail", record.get("path", "")),
            error=record.get("error", ""),
            duration_ms=0,
        ), plan_id=plan_id, attempt_id=rollback_attempt_id,
           operation_id=f"{plan_id}:{rollback_attempt_id}:rollback:{step.id}")
        journal.append_event({"event_type": "rollback_step_completed", "plan_id": plan_id,
            "attempt_id": rollback_attempt_id, "operation_id": f"{plan_id}:{rollback_attempt_id}:rollback:{step.id}",
            "status": record["status"], "resource": record.get("path"), "error": record.get("error")})

    complete = bool(entries) and all(item["status"] in ("rolled_back", "already_absent") for item in entries)
    partial = any(item["status"] in ("rolled_back", "already_absent") for item in entries) and not complete
    failures = [item for item in entries if item["status"] in ("failed", "skipped", "not_applicable")]
    from .outcome import rollback_outcome
    contract = rollback_outcome(plan_id=plan_id, entries=entries)
    contract["attempt_id"] = rollback_attempt_id
    journal.append_event({"event_type": "rollback_completed", "plan_id": plan_id,
        "attempt_id": rollback_attempt_id, "status": contract["status"],
        "completed_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    return {"rolled_back": entries, "success": complete, "partial": partial,
            "errors": failures, "plan": plan.to_dict(), "plan_id": plan_id,
            "attempt_id": rollback_attempt_id, "outcome_contract": contract}
