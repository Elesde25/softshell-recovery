"""Read-only normalized repair history for CLI and desktop consumers."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _time(value: Any):
    if not value: return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except (ValueError, TypeError): return None


def _load(path: Path) -> list[dict]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RuntimeError(f"Repair history is unreadable and was preserved: {path}: {exc}") from exc
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise RuntimeError(f"Repair history is malformed and was preserved: {path}")
    return value


def query_history(project_path: str | Path | None = None, *, base_dir: str | Path | None = None,
                  incidents: list[dict] | None = None, operation: str | None = None,
                  outcome: str | None = None, since: str | None = None,
                  until: str | None = None, limit: int = 100) -> dict:
    """Project attempt projection; pure read, bounded result, no migration or recovery writes."""
    if project_path is not None:
        from ..config import data_dir
        safe = str(project_path).replace("/", "_").replace(" ", "_")[:60]
        paths = [data_dir() / "rescue" / f"journal-{safe}.json"]
    elif base_dir is not None:
        root = Path(base_dir)
        paths = sorted(root.glob("journal-*.json")) + ([root / "journal.json"] if (root / "journal.json").exists() else [])
    else:
        from ..config import data_dir
        root = data_dir() / "rescue"
        paths = sorted(root.glob("journal-*.json")) + ([root / "journal.json"] if (root / "journal.json").exists() else [])
    entries = []
    for path in paths:
        if path.exists():
            entries.extend({**entry, "_journal": str(path)} for entry in _load(path))
    attempts: dict[str, dict] = {}
    pending_ops = {}
    for index, entry in enumerate(entries):
        aid = entry.get("attempt_id") or entry.get("plan_id") or f"legacy:{entry.get('_journal')}:{entry.get('timestamp', index)}"
        row = attempts.setdefault(aid, {"attempt_id": aid, "plan_id": entry.get("plan_id"),
            "started_at": entry.get("timestamp"), "completed_at": None, "operations": [],
            "verification": None, "rollback": [], "events": [], "status": "planned",
            "evidence": [], "errors": [], "source": entry.get("_journal"), "legacy": not bool(entry.get("attempt_id"))})
        ts = entry.get("timestamp") or entry.get("completed_at")
        if ts and (not row["started_at"] or ts < row["started_at"]): row["started_at"] = ts
        if entry.get("completed_at"): row["completed_at"] = entry["completed_at"]
        event = entry.get("event_type")
        if event: row["events"].append(entry)
        if event == "verification_started":
            row["verification_started_at"] = ts
            row["verification_attempt_id"] = entry.get("attempt_id")
        if event == "verification_completed":
            row.pop("verification_started_at", None)
        if event == "rollback_started":
            row["rollback_started_at"] = ts
        if event == "rollback_completed":
            row.pop("rollback_started_at", None)
        if event in ("attempt_interrupted", "operation_interrupted"):
            row["status"] = "interrupted"
        elif event == "attempt_completed":
            row["completed_at"] = entry.get("completed_at", ts)
            row["status"] = entry.get("status", row["status"])
        if event == "operation_started":
            opid = entry.get("operation_id")
            operation_row = {"operation_id": opid, "operation": entry.get("operation"), "status": "interrupted",
                             "started_at": ts, "resource": entry.get("resource"), "error": None}
            row["operations"].append(operation_row); pending_ops[opid] = operation_row
        elif event in ("operation_completed", "operation_interrupted"):
            op = pending_ops.get(entry.get("operation_id"))
            if op:
                op.update(status=entry.get("status"), completed_at=entry.get("completed_at", ts), error=entry.get("error", entry.get("detail")))
        elif event == "verification_completed":
            # Preserve each retry as an append-only event; latest projection is convenient,
            # while verification_history keeps every failure and successful retry evidence.
            record = {"status":entry.get("status"), "verification":entry.get("verification"),
                "checks":entry.get("checks", {}), "presentations":entry.get("presentations", {}),
                "presentation":entry.get("presentation"), "checked_at":entry.get("checked_at"),
                "attempt_id":entry.get("attempt_id"), "plan_id":entry.get("plan_id"),
                "operation_id":entry.get("operation_id"), "verification_method":entry.get("verification_method"),
                "evidence":entry.get("evidence", []), "limitations":entry.get("limitations", [])}
            row.setdefault("verification_history", []).append(record)
            row["verification"] = entry.get("verification") or {"status": entry.get("status"), "observations": entry.get("observations", [])}
            if entry.get("presentation"): row["presentation"] = entry["presentation"]
            row["evidence"].extend(entry.get("evidence", entry.get("observations", [])))
        elif event in ("rollback_started", "rollback_step_completed", "rollback_completed"):
            row["rollback"].append(entry)
        elif entry.get("title") == "__plan__":
            row["plan"] = entry.get("plan")
            contract = entry.get("outcome_contract")
            if contract: row["status"] = contract.get("status", row["status"])
            elif entry.get("status") == "incomplete": row["status"] = "interrupted" if not row["completed_at"] else "partially_completed"
        elif entry.get("operation") and entry.get("step_id"):
            # legacy or terminal result row
            found = next((op for op in row["operations"] if op.get("operation_id") == entry.get("operation_id")), None)
            if found is None:
                row["operations"].append({"operation_id": entry.get("operation_id"), "operation": entry.get("operation"),
                    "status": entry.get("status", "unknown"), "started_at": ts, "error": entry.get("error"), "resource": None})
            if entry.get("error"): row["errors"].append(entry["error"])
            if entry.get("output"): row["evidence"].append(entry["output"])
        if entry.get("error") and entry.get("error") not in row["errors"]: row["errors"].append(entry["error"])
    # A start without a terminal event is projected as interrupted, without writing a marker.
    for row in attempts.values():
        statuses = [op.get("status") for op in row["operations"]]
        if row["verification"] and row["verification"].get("status") == "verified": row["status"] = "verified_successful"
        elif row["verification"] and row["verification"].get("status") == "failed": row["status"] = "verification_failed"
        elif any(status == "interrupted" for status in statuses): row["status"] = "interrupted"
        elif any(status == "failed" for status in statuses): row["status"] = "partially_completed" if any(s == "success" for s in statuses) else "failed"
        elif statuses and all(s == "success" for s in statuses): row["status"] = "executed_but_unverified"
        row["operations"].sort(key=lambda op: op.get("started_at") or "")
    rows = list(attempts.values())
    for incident in incidents or []:
        contract = incident.get("outcome_contract") or {}
        linked = [row for row in rows if contract.get("plan_id") and row.get("plan_id") == contract.get("plan_id")]
        if linked:
            for row in linked:
                row.setdefault("linked_incidents", []).append({"incident_id": incident.get("id"),
                    "state": incident.get("state"), "diagnosis": incident.get("diagnosis"),
                    "repair_plan": incident.get("repair_plan"), "approval": incident.get("approval"),
                    "repair_links": incident.get("repair_links", []),
                    "outcome_history": incident.get("outcome_history", [])})
                if contract.get("verification"):
                    row["shellwatch_verification"] = contract.get("verification")
            continue
        rows.append({"attempt_id": contract.get("attempt_id", f"incident:{incident.get('id')}"),
            "plan_id": contract.get("plan_id"), "started_at": (incident.get("outcome") or {}).get("at", incident.get("updated_at")),
            "completed_at": None, "operations": contract.get("steps", []), "verification": contract.get("verification"),
            "rollback": contract.get("rollback", {}).get("attempts", []), "events": incident.get("outcome_history", []),
            "status": contract.get("status", "legacy"), "evidence": [], "errors": [],
            "source": "shellwatch", "legacy": not bool(contract)})
    since_dt, until_dt = _time(since), _time(until)
    if operation:
        rows = [row for row in rows if any(operation.lower() in str(op.get("operation", "")).lower() for op in row["operations"])]
    if outcome:
        rows = [row for row in rows if outcome.lower() in str(row.get("status", "")).lower()]
    if since_dt:
        rows = [row for row in rows if _time(row.get("started_at")) is not None and _time(row.get("started_at")) >= since_dt]
    if until_dt:
        rows = [row for row in rows if _time(row.get("started_at")) is not None and _time(row.get("started_at")) <= until_dt]
    from .presentation import present_verification
    for row in rows:
        verification = row.get("verification") or {}
        row["presentation"] = present_verification(
            outcome={"status": row.get("status"), "plan_id": row.get("plan_id"),
                     "attempt_id": row.get("attempt_id"), "verification": verification},
            attempt_id=row.get("attempt_id"), plan_id=row.get("plan_id"),
        ).to_dict()
    rows.sort(key=lambda row: row.get("started_at") or "")
    total = len(rows)
    try: limit = max(1, min(int(limit), 1000))
    except (ValueError, TypeError): limit = 100
    rows = rows[-limit:]
    return {"schema_version": 1, "read_only": True, "total": total, "attempts": rows,
            "truncated": total > limit}
