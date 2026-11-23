"""Read-only evidence-based assessment of interrupted Repository Rescue attempts."""
from __future__ import annotations
from pathlib import Path
from typing import Any
import hashlib


def assess_recovery(project_path: str | Path, attempt_id: str | None = None) -> dict[str, Any]:
    """Assess persisted work and recommend explicit next steps; never execute or mutate."""
    from .history import query_history
    from ..config import data_dir
    from .outcome import AWAITING_APPROVAL, VERIFIED
    project = Path(project_path).expanduser().resolve()
    safe = str(project_path).replace("/", "_").replace(" ", "_")[:60]
    journal_path = data_dir() / "rescue" / f"journal-{safe}.json"
    history = query_history(project_path)
    attempts = history["attempts"]
    if attempt_id is not None:
        attempts = [row for row in attempts if row.get("attempt_id") == attempt_id]
    if not attempts:
        return {"schema_version": 1, "read_only": True, "error": "No persisted attempt matches the requested project/attempt.", "attempts": []}
    raw_entries = __import__("json").loads(journal_path.read_text(encoding="utf-8")) if journal_path.exists() else []
    assessments = []
    for row in attempts:
        aid = row["attempt_id"]
        plan_entries = [e for e in raw_entries if e.get("attempt_id") == aid and e.get("title") == "__plan__"]
        plan = (plan_entries[-1].get("plan") if plan_entries else None) or {}
        original_steps = plan.get("steps", []) if isinstance(plan, dict) else []
        op_entries = [e for e in raw_entries if e.get("attempt_id") == aid and e.get("event_type") in ("operation_started", "operation_completed", "operation_interrupted")]
        by_id = {e.get("operation_id"): e for e in op_entries if e.get("event_type") == "operation_started"}
        for e in op_entries:
            if e.get("event_type") in ("operation_completed", "operation_interrupted") and e.get("operation_id") in by_id:
                by_id[e["operation_id"]].update(e)
        verification_events = [e for e in raw_entries if e.get("event_type") == "verification_completed"
                               and e.get("plan_id") == row.get("plan_id")]
        verification = verification_events[-1].get("verification") if verification_events else row.get("verification")
        from .probes import inspect_resource
        steps = []
        for index, spec in enumerate(original_steps, 1):
            op = spec.get("operation", "")
            matched = [e for e in by_id.values() if e.get("operation") == op]
            entry = matched[-1] if matched else None
            state = entry.get("status") if entry else "missing_evidence"
            if state == "success": assessment = "completed"
            elif state == "failed": assessment = "failed"
            elif state == "interrupted": assessment = "interrupted"
            elif state in ("requires_approval", "blocked", "skipped", "dry_run"): assessment = state
            else: assessment = "missing_evidence" if entry is None else "uncertain"
            contradictions = []
            related = [e for e in op_entries if e.get("operation") == op]
            statuses = {e.get("status") for e in related if e.get("status")}
            if "success" in statuses and "failed" in statuses:
                contradictions.append("Persisted attempts for this operation contain both success and failure.")
            resource_checks = inspect_resource(project, op, spec.get("expected_outcome", ""),
                plan_id=row.get("plan_id"), step_id=spec.get("id", index))
            if verification and verification.get("status") in ("failed", "verification_failed") and any(r.get("status") == "confirmed" for r in resource_checks):
                contradictions.append("Resource probe appears positive but persisted independent verification failed; treat evidence as contradictory.")
            steps.append({"step_id": spec.get("id", index), "operation_id": entry.get("operation_id") if entry else None,
                "operation": op, "assessment": assessment, "execution_evidence": entry or None,
                "contradictions": contradictions, "resource_checks": resource_checks})
        # Inspect only well-known project-local artifacts; never execute plan-provided shell text.
        artifacts = {".venv-rescue": project / ".venv-rescue", "node_modules": project / "node_modules", ".env": project / ".env"}
        resources = []
        for name, path in artifacts.items():
            relevant = any(name in str(step.get("operation", "")) or name in str(step.get("rollback", "")) for step in original_steps)
            if not relevant: continue
            is_link = path.is_symlink()
            try:
                resolved_path = path.resolve(strict=False)
            except OSError:
                resolved_path = path
            if is_link and (resolved_path != project and project not in resolved_path.parents):
                resources.append({"resource": str(path), "exists": True, "ownership_proven": False,
                                  "marker": None, "status": "outside_project",
                                  "check": "symlink boundary check; target not inspected", "destructive_check": False})
                continue
            exists = path.exists() or is_link
            marker = path / ".softshell-rescue-created.json" if path.is_dir() and not is_link else path.with_name(path.name + ".softshell-rescue-created.json")
            ownership = False
            if marker.is_file():
                try:
                    import json
                    data = json.loads(marker.read_text(encoding="utf-8"))
                    ownership = (data.get("plan_id") == row.get("plan_id") and
                                 data.get("artifact") == str(path) and
                                 any(int(spec.get("id", 0) or 0) == int(data.get("step_id", -1))
                                     and name in str(spec.get("operation", "") + " " + str(spec.get("rollback", "")))
                                     for spec in original_steps))
                except Exception:
                    ownership = False
            resources.append({"resource": str(path), "exists": exists, "ownership_proven": ownership,
                              "marker": str(marker) if marker.exists() else None,
                              "check": "filesystem existence and creation-marker match", "destructive_check": False})
        recommendations = []
        statuses = [step["assessment"] for step in steps]
        verification_status = (verification or {}).get("status")
        nested_verification_status = ((verification or {}).get("verification") or {}).get("status")
        if row.get("status") == VERIFIED or verification_status in ("verified", VERIFIED) or nested_verification_status == "verified":
            recommendations.append({"action": "no_action", "reason": "Persisted independent verification is positive; recheck before relying on current health."})
        elif any(s == "completed" for s in statuses):
            recommendations.append({"action": "reverify", "reason": "Execution completion is recorded but current health requires independent verification.", "approval_required": False})
        if any(s in ("interrupted", "uncertain", "missing_evidence") for s in statuses):
            recommendations.append({"action": "inspect", "reason": "Execution evidence is incomplete or uncertain; inspect actual resources before any new action.", "approval_required": False})
        eligible = [r for r in resources if r["exists"] and r["ownership_proven"]]
        if eligible and any(str(spec.get("rollback", "")).strip().lower() not in ("", "none", "manual", "n/a") for spec in original_steps):
            recommendations.append({"action": "rollback_review", "reason": "A project-local creation marker matches this plan; show the rollback plan for explicit approval.",
                                    "approval_required": True, "resources": [r["resource"] for r in eligible]})
        elif any(str(spec.get("rollback", "")).strip().lower() not in ("", "none", "manual", "n/a") for spec in original_steps):
            recommendations.append({"action": "no_action", "reason": "Rollback ownership is not proven; preserve all resources."})
        # Never recommend replay unless a narrowly recognized operation is explicitly idempotent.
        safe_idempotent = {"true", ":"}
        for step in steps:
            command = step["operation"].strip()
            if step["assessment"] in ("interrupted", "uncertain", "missing_evidence") and command in safe_idempotent:
                recommendations.append({"action": "resume_candidate", "step_id": step["step_id"], "approval_required": True,
                    "reason": "Command is in the narrow read-only/idempotent allowlist; a fresh plan and normal approvals are still required."})
        if not recommendations:
            recommendations.append({"action": "no_action", "reason": "Evidence is insufficient to safely recommend further action."})
        assessments.append({"attempt_id": aid, "plan_id": row.get("plan_id"), "status": row.get("status"),
            "steps": steps, "resources": resources, "verification": verification,
            "recommendations": recommendations, "read_only": True,
            "assessment_id": hashlib.sha256(f"{aid}:{len(raw_entries)}".encode()).hexdigest()[:16]})
    return {"schema_version": 1, "read_only": True, "project": str(project), "attempts": assessments}
