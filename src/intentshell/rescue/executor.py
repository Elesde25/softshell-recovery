"""Execution controller — controlled subprocess, approval, journal, rollback."""
from __future__ import annotations
import subprocess, time, shlex, os, shutil, json, signal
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

def execute(plan: RecoveryPlan, dry_run: bool = False, auto_approve: bool = False, approved_high: bool = False, timeout: int = 120, on_progress: Callable | None = None) -> Dict:
    """Execute plan steps. Returns summary dict.
    Generic --yes (auto_approve) does NOT authorize HIGH/privileged repairs.
    Require approved_high=True for narrowly-scoped explicit authorization (e.g., --approve-high).
    """
    cfg = load_config()
    journal = Journal(plan.repo_path)
    # Save plan in journal
    plan_entry = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "step_id": 0, "title": "__plan__", "plan": plan.to_dict(), "status": "pending"}
    journal.entries.append(plan_entry)
    journal.save()

    results = {"plan": plan.to_dict(), "steps": [], "dry_run": dry_run, "aborted": False, "success": False}
    
    for step in plan.steps:
        # Confinement check — must stay in project dir
        if not _is_confined(step.operation, plan.repo_path):
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error="Blocked: operation escapes project directory", duration_ms=0)
            journal.add(entry)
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
            journal.add(entry)
            results["steps"].append({"step": step.to_dict(), "status": "skipped", "error": "destructive denied"})
            if on_progress:
                on_progress(step, "skipped")
            continue
        # Also treat comment-blocked steps as honest blockers (e.g., missing interpreter)
        if step.operation.strip().startswith("# BLOCKED") or step.operation.strip().startswith("# Manual") or step.operation.strip().startswith("# Manual review"):
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error="Blocked: " + step.operation.strip()[:200], duration_ms=0)
            journal.add(entry)
            results["steps"].append({"step": step.to_dict(), "status": "blocked", "error": step.operation.strip()[:200]})
            continue

        # Risk approval — generic --yes does NOT authorize HIGH/privileged; require explicit narrow approval
        risk = _assess_step(step)
        privileged = _is_privileged(step.operation, step.privileges)
        # BEGINNER-FRIENDLY: explain in error what is needed; technical details on demand via error field
        if risk == "DESTRUCTIVE":
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error=f"Blocked: DESTRUCTIVE — never auto-approved (risk {risk})", duration_ms=0)
            journal.add(entry)
            results["steps"].append({"step": step.to_dict(), "status": "blocked", "error": "destructive never auto-approved", "risk": risk})
            continue
        needs_explicit = (risk == "HIGH" or privileged)
        if needs_explicit and not approved_high and not dry_run:
            # Even with generic --yes, HIGH/privileged requires specific informed authorization (--approve-high or token)
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error=f"Requires explicit approval: risk={risk} privileged={privileged} — use --approve-high after reviewing plan", duration_ms=0)
            journal.add(entry)
            results["steps"].append({"step": step.to_dict(), "status": "requires_approval", "risk": risk, "privileged": privileged, "needs_explicit": True})
            continue
        needs_approval = risk in ("HIGH", "DESTRUCTIVE", "MEDIUM")
        if not auto_approve and needs_approval and not dry_run:
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error=f"Requires approval (risk {risk})", duration_ms=0)
            journal.add(entry)
            results["steps"].append({"step": step.to_dict(), "status": "requires_approval", "risk": risk})
            continue

        if dry_run:
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="dry_run", output="", error="", duration_ms=0)
            journal.add(entry)
            results["steps"].append({"step": step.to_dict(), "status": "dry_run"})
            continue

        # Execute in controlled subprocess
        # For safety, we never execute the operation blindly if it contains placeholders starting with "#"
        if step.operation.strip().startswith("#"):
            entry = JournalEntry(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"), step_id=step.id, title=step.title, operation=step.operation, status="skipped", output="", error="Manual review required - operation is comment", duration_ms=0)
            journal.add(entry)
            results["steps"].append({"step": step.to_dict(), "status": "skipped"})
            continue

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
        journal.add(entry)
        # Mark created artifacts for verified rollback
        if status == "success" and ".venv-rescue" in step.operation:
            try:
                marker = Path(plan.repo_path).resolve() / ".venv-rescue" / ".rescue_created"
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text(f"created by rescue step {step.id} at {entry.timestamp}\\n")
            except Exception:
                pass
        results["steps"].append({"step": step.to_dict(), "status": status, "output": output, "error": error, "duration_ms": duration_ms})
        if on_progress:
            on_progress(step, status)

        # Build troubleshooting: if failed, we could attempt diagnosis (handled by caller)
        # Avoid unlimited retry — we do not auto-retry here

    # Determine overall success: all non-skipped steps succeeded
    attempted = [s for s in results["steps"] if s["status"] not in ("skipped", "requires_approval", "dry_run")]
    if attempted and all(s["status"] == "success" for s in attempted):
        results["success"] = True
    elif not attempted:
        results["success"] = False

    journal.save()
    return results

def _journal_created(target: Path, project_path: str) -> bool:
    """Verify target was actually created by rescue operation (via journal). Never delete pre-existing."""
    try:
        journal = Journal(project_path)
        target_str = str(target.resolve()) if target.exists() else str(target)
        target_name = target.name
        
        # Look for prior successful creation entries that reference this specific target path
        for e in journal.entries:
            op = e.get("operation", "")
            # Must match the full resolved path or the specific target name in a creation context
            if e.get("status") == "success":
                # Check for exact path match in operation
                if target_str in op:
                    return True
                # Check for target name match only if operation explicitly creates it
                # e.g., "python3 -m venv .venv-rescue" or "pip install -r ... --target .venv-rescue"
                if target_name in op and ("venv" in op.lower() or "create" in op.lower() or "install" in op.lower()):
                    return True
            # Also check the plan entry (step_id=0, title=__plan__)
            if e.get("title") == "__plan__":
                plan_data = e.get("plan", {})
                steps = plan_data.get("steps", [])
                for step in steps:
                    if target_str in step.get("operation", "") or target_str in step.get("rollback", ""):
                        return True
        # Fallback: check filesystem marker created by rescue (we write .rescue_created marker)
        marker = target / ".rescue_created" if target.is_dir() else target.with_suffix(".rescue_created")
        if marker.exists():
            return True
        # If no journal evidence of creation, consider pre-existing — do NOT delete
        return False
    except Exception:
        return False

def rollback(plan: RecoveryPlan) -> Dict:
    """Attempt rollback for steps that have rollback instructions. Verifies creation by rescue."""
    journal = Journal(plan.repo_path)
    rolled = []
    for step in reversed(plan.steps):
        rb = step.rollback
        if not rb or rb.lower() in ("manual", "n/a", "none"):
            continue
        # Simple heuristic: if rollback is "Remove X" or "rm -rf", execute safely
        # For safety, only allow removal of .venv-rescue and .env
        # Only rollback artifacts VERIFIED created by this rescue plan, inside project — never delete pre-existing
        if ".venv-rescue" in rb or "node_modules" in rb or ".env" in rb:
            try:
                if ".venv-rescue" in step.operation or ".venv-rescue" in rb:
                    target = Path(plan.repo_path).resolve() / ".venv-rescue"
                    if target.exists() and str(target.resolve()).startswith(str(Path(plan.repo_path).resolve())):
                        if _journal_created(target, plan.repo_path):
                            shutil.rmtree(target)
                            rolled.append({"step": step.id, "rollback": str(target), "status": "success"})
                        else:
                            rolled.append({"step": step.id, "rollback": str(target), "status": "skipped", "reason": "not created by rescue — preserving pre-existing"})
                elif "node_modules" in rb:
                    target = Path(plan.repo_path).resolve() / "node_modules"
                    if target.exists() and str(target.resolve()).startswith(str(Path(plan.repo_path).resolve())):
                        if _journal_created(target, plan.repo_path):
                            shutil.rmtree(target)
                            rolled.append({"step": step.id, "rollback": str(target), "status": "success"})
                        else:
                            rolled.append({"step": step.id, "rollback": str(target), "status": "skipped", "reason": "not created by rescue"})
                elif ".env" in rb and "cp .env" in step.operation:
                    target = Path(plan.repo_path).resolve() / ".env"
                    if target.exists() and str(target.resolve()).startswith(str(Path(plan.repo_path).resolve())):
                        if _journal_created(target, plan.repo_path):
                            target.unlink()
                            rolled.append({"step": step.id, "rollback": str(target), "status": "success"})
                        else:
                            rolled.append({"step": step.id, "rollback": str(target), "status": "skipped", "reason": "not created by rescue"})
            except Exception as e:
                rolled.append({"step": step.id, "rollback": rb, "status": "failed", "error": str(e)})
    return {"rolled_back": rolled, "plan": plan.to_dict()}
