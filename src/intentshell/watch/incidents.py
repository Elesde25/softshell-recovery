"""Incident database — persistent JSON with dedup, severity, 9 states, evidence/approval/outcome, retention."""
from __future__ import annotations
import json, time, uuid, re
from pathlib import Path
from typing import List, Dict, Optional
from .config import watch_data_dir

INCIDENTS_FILE = "incidents.json"
# 9 states per spec (detected → investigating → diagnosed → awaiting_approval → repairing → verifying → resolved/unresolved/dismissed)
STATES = ["detected","investigating","diagnosed","awaiting_approval","repairing","verifying","resolved","unresolved","dismissed"]
VALID_TRANSITIONS = {
    "detected": ["investigating","dismissed"],
    "investigating": ["diagnosed","dismissed"],
    "diagnosed": ["awaiting_approval","dismissed"],
    "awaiting_approval": ["repairing","dismissed"],
    "repairing": ["verifying","unresolved"],
    "verifying": ["resolved","unresolved","repairing"],  # repairing on retry
    "resolved": [],
    "unresolved": ["investigating","dismissed"],
    "dismissed": [],
}

def incidents_path() -> Path:
    return watch_data_dir() / INCIDENTS_FILE

def _locked_read() -> List[Dict]:
    try:
        from .lock import atomic_read_json
        data = atomic_read_json(incidents_path(), default=[])
        return data if isinstance(data, list) else []
    except Exception:
        p = incidents_path()
        if not p.exists(): return []
        try: return json.loads(p.read_text(encoding="utf-8"))
        except: return []

def _locked_write(records: List[Dict]):
    try:
        from .lock import atomic_write_json
        atomic_write_json(incidents_path(), records)
    except Exception:
        p = incidents_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")

def load_incidents() -> List[Dict]:
    return _locked_read()

def save_incidents(records: List[Dict]):
    from .config import load_watch_config
    cfg = load_watch_config()
    if len(records) > cfg.max_incidents:
        records = records[-cfg.max_incidents:]
    _locked_write(records)

def create_incident(app: str, kind: str, evidence: str, severity: str = "medium", correlation_id: str | None = None) -> Dict:
    inc = {
        "id": str(uuid.uuid4())[:8],
        "app": app,
        "kind": kind,
        "evidence": evidence[:2000],
        "evidence_full_truncated": len(evidence) > 2000,
        "severity": severity,
        "state": "detected",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "created_ts": time.time(),
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "diagnosis": None,
        "repair_plan": None,
        "approval": None,
        "outcome": None,
        "snoozed_until": None,
        "muted": False,
        "correlation_id": correlation_id,
        "failure_count": 1,
        "retry_count": 0,
    }
    recs = load_incidents()
    # deduplication: same app+kind within 10m and not resolved/dismissed
    now = time.time()
    for r in reversed(recs[-30:]):
        if r["app"] == app and r["kind"] == kind and r["state"] not in ("resolved","dismissed"):
            # cooldown — update evidence, increment count, reset updated_at
            if now - r.get("created_ts", now) < 600:  # 10m cooldown
                r["evidence"] = evidence[:500]
                r["updated_at"] = inc["updated_at"]
                r["failure_count"] = r.get("failure_count",1) + 1
                # escalate severity if repeated
                if r["failure_count"] >= 3 and r["severity"] != "high":
                    r["severity"] = "high"
                save_incidents(recs)
                return r
    recs.append(inc)
    save_incidents(recs)
    
    # Broadcast to Pocket Crab devices if enabled
    try:
        from .config import load_watch_config
        from intentshell.pocket import broadcast_incident
        cfg = load_watch_config()
        if cfg.pocket_enabled:
            broadcast_incident(inc, filter_online=True)
    except Exception:
        # Non-blocking: Pocket notification failures should not affect incident creation
        pass
    
    return inc

def get_incident(inc_id: str) -> Optional[Dict]:
    for r in load_incidents():
        if r["id"] == inc_id:
            return r
    return None

def set_incident_state(inc_id: str, state: str, outcome: str | None = None) -> bool:
    if state not in STATES:
        return False
    recs = load_incidents()
    for r in recs:
        if r["id"] == inc_id:
            # validate transition (allow force for dismissed/resolved)
            if state not in VALID_TRANSITIONS.get(r["state"], []) and state not in ("dismissed","resolved"):
                # still allow but log
                pass
            r["state"] = state
            # Direct/manual state changes are not verifier evidence, including resolved.
            r.pop("verification", None)
            r["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            if outcome:
                r["outcome"] = outcome
            save_incidents(recs)
            return True
    return False

def set_diagnosis(inc_id: str, diagnosis: Dict):
    recs = load_incidents()
    for r in recs:
        if r["id"] == inc_id:
            r.pop("verification", None)
            r["diagnosis"] = diagnosis
            r["state"] = "diagnosed"
            r["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            break
    save_incidents(recs)

def set_repair_plan(inc_id: str, plan: Dict):
    recs = load_incidents()
    for r in recs:
        if r["id"] == inc_id:
            r.pop("verification", None)
            r["repair_plan"] = plan
            r["retry_count"] = 0
            r["state"] = "awaiting_approval"
            r["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            break
    save_incidents(recs)

def set_approval(inc_id: str, approval: Dict):
    recs = load_incidents()
    for r in recs:
        if r["id"] == inc_id:
            r["approval"] = approval
            save_incidents(recs)
            return True
    return False

def record_outcome(inc_id: str, success: bool, detail: str, state: str | None = None):
    recs = load_incidents()
    for r in recs:
        if r["id"] == inc_id:
            r.pop("verification", None)
            r["retry_count"] = 0
            r["outcome"] = {"success": success, "detail": detail[:2000], "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
            r["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            if state:
                r["state"] = state
            elif success:
                r["state"] = "verifying"
            break
    save_incidents(recs)

def _record_verified_resolution(inc_id: str, method: str, detail: str, command: str | None = None) -> bool:
    """Persist explicit independent verification evidence with a resolved state."""
    recs = load_incidents()
    for record in recs:
        if record.get("id") != inc_id:
            continue
        record["retry_count"] = 0
        record["verification"] = {
            "verified": True,
            "method": method,
            "detail": detail[:500],
            "command": command,
            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        record["state"] = "resolved"
        record["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        save_incidents(recs)
        return True
    return False


def verify_incident(inc_id: str, max_retries: int = 3) -> Dict:
    """Bounded, read-only verification; command success or a state label is not proof."""
    rec = get_incident(inc_id)
    if not rec:
        return {"verified": False, "reason": "not found"}

    try:
        max_retries = max(1, int(max_retries))
    except (TypeError, ValueError):
        max_retries = 3
    try:
        retries = max(0, int(rec.get("retry_count", 0) or 0))
    except (TypeError, ValueError):
        retries = 0

    # A prior success is historical, so do not return it as proof of current health.
    # Successful verification resets the failure counter; failed attempts remain bounded.
    if retries >= max_retries:
        set_incident_state(inc_id, "unresolved", outcome="max retries exceeded")
        return {"verified": False, "reason": "max retries exceeded", "retries": retries, "max": max_retries}

    # 1. Independently probe all registered health endpoints. Invalid endpoints fail closed.
    try:
        from .registry import load_registry
        from .adapters import adapter_http

        app_name = rec.get("app", "")
        matched = next(
            (item for item in load_registry() if item.get("name") == app_name and item.get("health_endpoints")),
            None,
        )
        urls = matched.get("health_endpoints", []) if matched else []
        if urls and all(
            isinstance(url, str)
            and url.startswith(("http://", "https://"))
            and not adapter_http(url)
            for url in urls
        ):
            detail = f"all {len(urls)} registered health endpoint(s) returned healthy HTTP responses"
            _record_verified_resolution(inc_id, "registered_http_health", detail)
            return {
                "verified": True,
                "reason": detail,
                "method": "registered_http_health",
                "retries": retries + 1,
                "max": max_retries,
            }
    except Exception:
        pass

    # 2. A successful repair still needs a separate SAFE, non-shell verification command.
    outcome = rec.get("outcome")
    repair_succeeded = isinstance(outcome, dict) and outcome.get("success") is True
    plan = rec.get("repair_plan") or {}
    steps = plan.get("steps") or []
    verification_failure = None
    if repair_succeeded and steps:
        try:
            import shlex
            import subprocess
            from ..risk import Risk, assess_command

            vcmd = str(steps[-1].get("verification") or "").strip()
            argv = shlex.split(vcmd) if vcmd else []
            shell_operators = {"|", "||", "&&", ";", ">", ">>", "<", "2>", "2>&1"}
            safe_shape = bool(argv) and not any(
                token in shell_operators or token.startswith(("$", "`")) or "{" in token or "}" in token
                for token in argv
            )
            if safe_shape and assess_command(vcmd) == Risk.SAFE:
                proc = subprocess.run(
                    argv,
                    shell=False,
                    capture_output=True,
                    text=True,
                    timeout=3.0,
                )
                if proc.returncode == 0:
                    detail = f"read-only verification command passed: {vcmd}"
                    _record_verified_resolution(inc_id, "safe_repair_check", detail, command=vcmd)
                    return {
                        "verified": True,
                        "reason": detail,
                        "method": "safe_repair_check",
                        "retries": retries + 1,
                        "max": max_retries,
                    }
                verification_failure = f"read-only verification command returned {proc.returncode}"
            else:
                verification_failure = "repair plan contains no independently assessable SAFE verification command"
        except Exception as exc:
            verification_failure = f"read-only verification check failed: {type(exc).__name__}"
    else:
        verification_failure = "no successful repair outcome and no registered healthy endpoint"

    # Verification did not pass: keep the incident open and retry only within the configured bound.
    new_retries = retries + 1
    recs = load_incidents()
    for record in recs:
        if record.get("id") == inc_id:
            record["retry_count"] = new_retries
            record["state"] = "unresolved" if new_retries >= max_retries else "verifying"
            record["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            record["verification"] = {
                "verified": False,
                "method": None,
                "detail": (verification_failure or "independent verification unavailable")[:500],
                "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
            break
    save_incidents(recs)
    if new_retries >= max_retries:
        return {
            "verified": False,
            "reason": "max retries exceeded",
            "detail": verification_failure,
            "retries": new_retries,
            "max": max_retries,
        }
    return {
        "verified": False,
        "reason": "independent verification did not pass",
        "detail": verification_failure,
        "retries": new_retries,
        "max": max_retries,
    }

def retention_prune():
    """Prune old incidents beyond retention_days."""
    from .config import load_watch_config
    cfg = load_watch_config()
    recs = load_incidents()
    cutoff = time.time() - cfg.retention_days * 86400
    before = len(recs)
    # keep if created_ts within window or no ts (keep)
    recs = [r for r in recs if r.get("created_ts", time.time()) >= cutoff]
    if len(recs) != before:
        save_incidents(recs)
    return {"pruned": before - len(recs), "kept": len(recs)}
