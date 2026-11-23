"""Shared typed repair-outcome contract with adapters for legacy records."""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

PLANNED = "planned"
AWAITING_APPROVAL = "awaiting_approval"
BLOCKED = "blocked"
RUNNING = "running"
EXECUTED_UNVERIFIED = "executed_but_unverified"
VERIFIED = "verified_successful"
VERIFICATION_FAILED = "verification_failed"
PARTIAL = "partially_completed"
FAILED = "failed"
ROLLED_BACK = "rolled_back"
PARTIAL_ROLLBACK = "partially_rolled_back"
ROLLBACK_FAILED = "rollback_failed"


def timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def execution_outcome(*, plan_id: str, steps: list[dict], dry_run: bool = False,
                      approvals: dict | None = None, resources: list[str] | None = None) -> dict[str, Any]:
    statuses = [str(item.get("status", "failed")) for item in steps]
    if dry_run:
        status = PLANNED
    elif any(value == "requires_approval" for value in statuses):
        status = AWAITING_APPROVAL
    elif any(value in ("blocked", "skipped") for value in statuses) and not any(value == "success" for value in statuses):
        status = BLOCKED
    elif any(value == "failed" for value in statuses):
        status = PARTIAL if any(value == "success" for value in statuses) else FAILED
    elif statuses and all(value == "success" for value in statuses):
        status = EXECUTED_UNVERIFIED
    elif any(value == "success" for value in statuses):
        status = PARTIAL
    else:
        status = BLOCKED
    return {
        "schema_version": 1,
        "status": status,
        "plan_id": plan_id,
        "execution_at": timestamp() if any(v in ("success", "failed") for v in statuses) else None,
        "verification": {"status": "unavailable", "method": None, "observations": [], "checked_at": None},
        "resources": list(resources or []),
        "approval": approvals or {"status": "approved" if status == EXECUTED_UNVERIFIED else "pending"},
        "steps": [{"status": value, "error": item.get("error"), "operation": (item.get("step") or {}).get("operation")}
                  for item, value in zip(steps, statuses)],
        "rollback": {"status": "not_attempted", "attempts": []},
        "success": False,
    }


def verification_outcome(base: dict | None, *, verified: bool, method: str | None,
                         observations: list[str] | None = None, error: str | None = None) -> dict:
    result = dict(base or {})
    result["schema_version"] = 1
    result["status"] = VERIFIED if verified else VERIFICATION_FAILED
    result["verification"] = {"status": "verified" if verified else "failed", "method": method,
                              "observations": list(observations or []), "error": error,
                              "checked_at": timestamp()}
    result["success"] = bool(verified and result.get("status") == VERIFIED)
    return result


def rollback_outcome(*, plan_id: str, entries: list[dict]) -> dict:
    states = [str(item.get("status", "failed")) for item in entries]
    ok = bool(states) and all(item in ("rolled_back", "already_absent") for item in states)
    some = any(item in ("rolled_back", "already_absent") for item in states)
    status = ROLLED_BACK if ok else PARTIAL_ROLLBACK if some else ROLLBACK_FAILED
    return {"schema_version": 1, "status": status, "plan_id": plan_id,
            "execution_at": None, "verification": {"status": "not_applicable", "method": None,
            "observations": [], "checked_at": None}, "resources": [str(item.get("path")) for item in entries if item.get("path")],
            "approval": {"status": "not_applicable"}, "steps": [],
            "rollback": {"status": status, "attempts": entries}, "success": ok}


def from_legacy(record: dict) -> dict:
    """Read modern or historical journal/incident records without rewriting them."""
    modern = record.get("outcome_contract")
    if isinstance(modern, dict) and modern.get("status"):
        return modern
    status = record.get("status") or (record.get("outcome") or {}).get("status")
    legacy_success = record.get("success") is True or (record.get("outcome") or {}).get("success") is True
    verification = record.get("verification") if isinstance(record.get("verification"), dict) else {}
    mapped = VERIFIED if legacy_success and verification.get("verified") else (
        EXECUTED_UNVERIFIED if legacy_success else AWAITING_APPROVAL if status == "awaiting_approval" else
        BLOCKED if status in ("blocked", "skipped", "requires_approval") else FAILED if status == "failed" else PLANNED)
    return {"schema_version": 1, "status": mapped, "plan_id": record.get("plan_id"),
            "execution_at": record.get("timestamp") or (record.get("outcome") or {}).get("at"),
            "verification": record.get("verification") or {"status": "unavailable", "method": None,
            "observations": [], "checked_at": None}, "resources": [], "approval": {"status": "unknown"},
            "steps": [], "rollback": {"status": "not_attempted", "attempts": []}, "success": mapped == VERIFIED}
