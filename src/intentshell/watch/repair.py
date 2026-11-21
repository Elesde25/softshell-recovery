"""Repair planning — risk/privileges/side-effects/verification/rollback with bound approval and stale rejection."""
from __future__ import annotations
import hashlib, re, shlex, time
from typing import Dict, List, Optional
from pathlib import Path
from dataclasses import dataclass

# reuse existing risk engine (`assess_command` returns Risk enum with .name in SAFE..DESTRUCTIVE)
try:
    from ..risk import assess_command as _assess_command
except Exception:
    _assess_command = None

def _assessed_risk_name(cmd: str) -> str:
    if _assess_command is None:
        return "LOW"
    try:
        return _assess_command(cmd).name
    except Exception:
        return "LOW"

# Repair plan dataclass
@dataclass
class RepairPlan:
    incident_id: str
    steps: List[Dict]
    risk: str  # max risk
    requires_approval: bool
    plan_hash: str
    created_at: float

def _hash_plan(incident_id: str, steps: List[Dict]) -> str:
    h = hashlib.sha256()
    h.update(incident_id.encode())
    for s in steps:
        h.update((s.get("operation","") + s.get("risk","")).encode())
    return h.hexdigest()[:16]

# step templates by incident kind
REPAIR_TEMPLATES = {
    "disk_exhaustion": [
        {"operation": "docker system prune -f", "privileges":"user","risk":"MEDIUM","verification":"df -h","rollback":"none (pruned data not recoverable)","side_effects":"removes unused containers/images"},
        {"operation": "journalctl --vacuum-size=100M", "privileges":"sudo","risk":"LOW","verification":"journalctl --disk-usage","rollback":"none","side_effects":"trims journal"},
    ],
    "disk_pressure": [
        {"operation": "du -sh /tmp/* 2>/dev/null | sort -h", "privileges":"user","risk":"SAFE","verification":"df -h","rollback":"none","side_effects":"read-only inspection"},
    ],
    "port_conflict": [
        {"operation": "ss -tulpn | grep :{port}", "privileges":"user","risk":"SAFE","verification":"ss -tlnp","rollback":"none","side_effects":"read-only"},
        {"operation": "softshell rescue plan --port {port}", "privileges":"user","risk":"LOW","verification":"curl http://localhost:{port}/health","rollback":"revert config","side_effects":"reconfigures app port"},
    ],
    "unhealthy_container": [
        {"operation": "docker restart {app}", "privileges":"user","risk":"MEDIUM","verification":"docker inspect --format='{{.State.Health.Status}}' {app}","rollback":"docker restart {app}","side_effects":"brief downtime"},
    ],
    "container_crash": [
        {"operation": "docker logs {app} --tail 100", "privileges":"user","risk":"SAFE","verification":"docker ps | grep {app}","rollback":"none","side_effects":"read-only"},
        {"operation": "docker restart {app}", "privileges":"user","risk":"MEDIUM","verification":"docker ps","rollback":"docker stop {app}","side_effects":"restart"},
    ],
    "oom": [
        {"operation": "free -h && ps aux --sort=-%mem | head", "privileges":"user","risk":"SAFE","verification":"free -h","rollback":"none","side_effects":"inspection only"},
    ],
    "gpu_memory_pressure": [
        {"operation": "nvidia-smi", "privileges":"user","risk":"SAFE","verification":"nvidia-smi","rollback":"none","side_effects":"inspection"},
        {"operation": "softshell rescue plan --gpu", "privileges":"user","risk":"LOW","verification":"nvidia-smi","rollback":"revert","side_effects":"may adjust batch size/config"},
    ],
    "apt_error": [
        {"operation": "sudo apt update", "privileges":"sudo","risk":"MEDIUM","verification":"apt list --upgradable","rollback":"none","side_effects":"refreshes package lists"},
    ],
    "ai_server_down": [
        {"operation": "ollama serve", "privileges":"user","risk":"LOW","verification":"curl http://localhost:11434/api/tags","rollback":"pkill ollama","side_effects":"starts AI server"},
    ],
    "http_5xx": [
        {"operation": "curl -sS -o /dev/null -w '%{{http_code}}' --max-time 3 {url}", "privileges":"user","risk":"SAFE","verification":"curl -fsS --max-time 3 {url}","rollback":"none","side_effects":"read-only HTTP probe"},
    ],
    "http_4xx": [
        {"operation": "curl -sS -o /dev/null -w '%{{http_code}}' --max-time 3 {url}", "privileges":"user","risk":"SAFE","verification":"curl -fsS --max-time 3 {url}","rollback":"none","side_effects":"read-only HTTP probe"},
    ],
    "http_timeout": [
        {"operation": "ss -tlnp", "privileges":"user","risk":"SAFE","verification":"curl -fsS --max-time 3 {url}","rollback":"none","side_effects":"read-only socket check"},
    ],
    "http_error": [
        {"operation": "ss -tlnp", "privileges":"user","risk":"SAFE","verification":"curl -fsS --max-time 3 {url}","rollback":"none","side_effects":"read-only socket check"},
    ],
}

def _extract_incident_target(incident: Dict) -> tuple[str, str]:
    """Extract bounded targets from evidence; shell-quote them at use."""
    from urllib.parse import urlsplit, urlunsplit

    ev_list = incident.get("evidence") or []
    blob = " ".join(
        e.get("text", "") if isinstance(e, dict) else str(e)
        for e in (ev_list if isinstance(ev_list, list) else [ev_list])
    )
    url_match = re.search(r"https?://[^\s'\"<>]+", blob, re.IGNORECASE)
    url = "http://localhost:8000"
    if url_match:
        candidate = url_match.group(0).rstrip(".,)")
        try:
            parsed = urlsplit(candidate)
            if (
                parsed.scheme.lower() in ("http", "https")
                and parsed.hostname
                and not parsed.username
                and not parsed.password
                and not any(ord(ch) < 32 for ch in candidate)
            ):
                url = urlunsplit((parsed.scheme.lower(), parsed.netloc, parsed.path or "/", parsed.query, ""))
        except Exception:
            pass
    port_match = re.search(r"(?:port\s+|:)(\d{2,5})\b", blob, re.IGNORECASE)
    port_num = int(port_match.group(1)) if port_match else 8000
    port = str(port_num) if 1 <= port_num <= 65535 else "8000"
    return url, port

def plan_repair(incident: Dict) -> RepairPlan:
    kind = str(incident.get("kind", "unknown"))
    app = shlex.quote(str(incident.get("app", "app")))
    iid = str(incident.get("id", ""))
    url, port = _extract_incident_target(incident)
    url = shlex.quote(url)
    templates = REPAIR_TEMPLATES.get(kind, [
        {"operation": f"softshell rescue scan {app}", "privileges":"user","risk":"SAFE","verification":"softshell rescue status","rollback":"none","side_effects":"inspection"},
    ])
    steps = []
    max_risk = "SAFE"
    risk_order = {"SAFE":0,"LOW":1,"MEDIUM":2,"HIGH":3,"DESTRUCTIVE":4}
    for t in templates:
        op = t["operation"].format(app=app, port=port, url=url)
        ver = t["verification"].format(app=app, port=port, url=url)
        rb = t["rollback"].format(app=app, port=port, url=url)
        # re-assess risk via canonical risk engine — keep higher of template vs assessed
        r = _assessed_risk_name(op)
        if risk_order.get(r,0) > risk_order.get(t["risk"],0):
            risk = r
        else:
            risk = t["risk"]
        steps.append({
            "operation": op,
            "privileges": t["privileges"],
            "risk": risk,
            "expected_outcome": f"resolve {kind}",
            "verification": ver,
            "rollback": rb,
            "side_effects": t["side_effects"],
        })
        if risk_order.get(risk,0) > risk_order.get(max_risk,0):
            max_risk = risk
    # HIGH/DESTRUCTIVE or sudo steps require explicit elevated approval; LOW/MEDIUM require standard approval in execute_repair
    requires_approval = max_risk in ("HIGH","DESTRUCTIVE") or any(s["privileges"]=="sudo" for s in steps)
    plan_hash = _hash_plan(iid, steps)
    return RepairPlan(incident_id=iid, steps=steps, risk=max_risk, requires_approval=requires_approval, plan_hash=plan_hash, created_at=time.time())

def is_stale_approval(incident: Dict, approval: Dict, max_age_sec: int = 600) -> bool:
    """Stale if incident updated after approval, or approval expired, or hash mismatch."""
    if not approval:
        return True
    if approval.get("used"):
        return True
    expires = approval.get("expires_at", 0)
    if time.time() > expires:
        return True
    if approval.get("incident_id") != incident.get("id"):
        return True
    approved_state = approval.get("incident_state")
    if approved_state and approved_state != incident.get("state"):
        return True
    if approval.get("plan_hash") and incident.get("repair_plan") and approval["plan_hash"] != incident["repair_plan"].get("hash"):
        return True
    return False

def try_consume_approval(incident_id: str, plan_hash: str) -> dict:
    """Atomic single-use consumption. Returns {consumed, reason}."""
    try:
        from .lock import consume_approval_atomically
        from .incidents import incidents_path
        return consume_approval_atomically(incidents_path(), incident_id, plan_hash)
    except Exception as e:
        # fallback without lock
        from .incidents import load_incidents, save_incidents
        recs = load_incidents()
        for r in recs:
            if r["id"] == incident_id:
                ap = r.get("approval")
                if not ap: return {"consumed": False, "reason": "no approval"}
                if ap.get("used"): return {"consumed": False, "reason": "already used"}
                if ap.get("plan_hash") != plan_hash: return {"consumed": False, "reason": "hash mismatch"}
                ap["used"] = True
                ap["consumed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                save_incidents(recs)
                return {"consumed": True, "reason": "ok"}
        return {"consumed": False, "reason": "incident not found"}

def execute_repair(plan: RepairPlan, auto_approve: bool = False, approved_high: bool = False, dry_run: bool = False) -> Dict:
    """Execute repair plan with approval gating (mirrors rescue executor semantics)."""
    from ..rescue.executor import execute as rescue_execute
    from ..rescue.planner import PlanStep, RecoveryPlan
    # convert to RecoveryPlan for reuse
    steps = []
    for i, s in enumerate(plan.steps, 1):
        steps.append(PlanStep(
            id=i, title=f"repair {plan.incident_id} step {i}",
            problem=plan.incident_id, evidence=plan.incident_id,
            operation=s["operation"], privileges=s["privileges"],
            risk=s["risk"], expected_outcome=s["expected_outcome"],
            verification=s["verification"], rollback=s["rollback"]
        ))
    from .config import watch_data_dir
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "_", plan.incident_id)[:40] or "incident"
    execution_root = watch_data_dir() / "repair-work" / safe_id
    execution_root.mkdir(parents=True, exist_ok=True)
    rp = RecoveryPlan(
        repo_path=str(execution_root.resolve()),
        repo_name=f"ShellWatch {safe_id}",
        problems=[plan.incident_id],
        steps=steps,
        warnings=[],
    )
    # rescue executor already handles HIGH requires approved_high, DESTRUCTIVE blocked
    return rescue_execute(rp, dry_run=dry_run, auto_approve=auto_approve, approved_high=approved_high)
