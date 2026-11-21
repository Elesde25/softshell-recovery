"""Diagnosis — deterministic-first, AI if needed, with redaction."""
from __future__ import annotations
import re, json
from typing import Dict, List

# deterministic rules: kind -> likely cause + diagnostics
DETERMINISTIC_DIAGNOSIS = {
    "crash": {"cause": "application exited unexpectedly", "diagnostics": ["journalctl -u {app}", "docker logs {app}", "check logfile for traceback"]},
    "restart_loop": {"cause": "repeated crashes suggest dependency or config error", "diagnostics": ["verify dependencies", "check config file", "inspect recent logs"]},
    "disk_exhaustion": {"cause": "disk usage above threshold", "diagnostics": ["df -h", "du -sh /* 2>/dev/null", "docker system df"]},
    "disk_pressure": {"cause": "disk filling up", "diagnostics": ["df -h"]},
    "port_conflict": {"cause": "port already bound by another process", "diagnostics": ["ss -tulpn", "lsof -i :{port}", "check compose ports"]},
    "oom": {"cause": "out of memory — process killed", "diagnostics": ["dmesg | grep -i oom", "free -h", "docker stats --no-stream"]},
    "container_oom": {"cause": "container exceeded memory limit", "diagnostics": ["docker inspect {app}", "dmesg"]},
    "unhealthy_container": {"cause": "healthcheck failing", "diagnostics": ["docker inspect --format='{{.State.Health.Log}}' {app}", "docker logs {app}"]},
    "gpu_memory_pressure": {"cause": "GPU memory allocation failure", "diagnostics": ["nvidia-smi", "check competing GPU processes", "reduce batch size"]},
    "gpu_driver_error": {"cause": "GPU driver issue", "diagnostics": ["nvidia-smi", "dmesg | grep -i gpu"]},
    "apt_error": {"cause": "package manager error", "diagnostics": ["apt list --upgradable", "dpkg --configure -a"]},
    "cron_failure": {"cause": "scheduled task failed", "diagnostics": ["systemctl status cron", "grep CRON /var/log/syslog"]},
    "http_5xx": {"cause": "HTTP 5xx upstream/application error", "diagnostics": ["curl -i -sS {url}", "journalctl -u {app} -n 50", "check app error logs"]},
    "http_4xx": {"cause": "HTTP 4xx health endpoint rejection or auth/route mismatch", "diagnostics": ["curl -i -sS {url}", "verify healthcheck path & auth config"]},
    "http_timeout": {"cause": "HTTP health endpoint timed out", "diagnostics": ["ss -tlnp", "curl -v --max-time 3 {url}", "check worker saturation"]},
    "http_error": {"cause": "HTTP health endpoint connection refused or unreachable", "diagnostics": ["ss -tlnp", "systemctl status {app}", "curl -v --max-time 3 {url}"]},
    "http_unreachable": {"cause": "service not reachable", "diagnostics": ["ss -tlnp", "systemctl status {app}"]},
    "container_crash": {"cause": "container exited with non-zero status", "diagnostics": ["docker logs --tail 100 {app}", "docker inspect {app}"]},
    "systemd_failure": {"cause": "systemd unit entered failed state", "diagnostics": ["systemctl status {app}", "journalctl -u {app} -n 50"]},
    "permission_error": {"cause": "insufficient permissions to read logs", "diagnostics": ["ls -l {source}", "groups", "sudo check"]},
    "ai_server_down": {"cause": "AI inference server unreachable", "diagnostics": ["curl http://localhost:11434/api/tags", "ollama list", "softshell doctor --ai"]},
}

def _extract_context_vars(evidence: str) -> Dict[str, str]:
    url_m = re.search(r"https?://[^\s'\"<>]+", evidence or "")
    port_m = re.search(r"(?:port\s+|:)(\d{2,5})\b", evidence or "", re.IGNORECASE)
    url = url_m.group(0).rstrip(".,)") if url_m else "*"
    port = port_m.group(1) if port_m else "*"
    return {"url": url, "port": port}

def diagnose_deterministic(kind: str, evidence: str, app: str = "unknown") -> Dict:
    """Return deterministic diagnosis if available."""
    rule = DETERMINISTIC_DIAGNOSIS.get(kind)
    ctx = _extract_context_vars(evidence)
    if rule:
        return {
            "kind": kind,
            "likely_cause": rule["cause"],
            "confidence": 0.75,
            "diagnostics": [d.format(app=app, port=ctx["port"], url=ctx["url"], source=evidence[:100]) for d in rule["diagnostics"]],
            "evidence": evidence[:1000],
            "source": "deterministic",
        }
    # generic fallback
    return {
        "kind": kind,
        "likely_cause": f"unknown — requires investigation ({kind})",
        "confidence": 0.3,
        "diagnostics": ["journalctl -n 50", "docker logs --tail 50", "check disk/process"],
        "evidence": evidence[:1000],
        "source": "deterministic-generic",
    }

def diagnose_with_ai(kind: str, evidence: str, app: str = "unknown", timeout: float = 5.0) -> Dict:
    """AI-assisted diagnosis — redacts secrets, calls live local/configured AI if reachable, reassesses risk, and falls back deterministically."""
    base = diagnose_deterministic(kind, evidence, app)
    try:
        from ..ai.providers import redact
        from ..ai.probe import discover_providers, structured_diagnostic_request
        from ..config import load_config

        cfg = load_config()
        redacted = redact(evidence[:2000])
        disc = discover_providers(timeout=min(1.5, timeout), cfg_ai=cfg.ai)
        alive = [p for p in disc if p.get("alive")]
        if not alive:
            return base

        first = alive[0]
        models = first.get("models") or []
        chosen_model = cfg.ai.model if (cfg.ai.model and (not models or cfg.ai.model in models)) else (models[0] if models else "local-model")
        prompt = (
            f"Incident kind: {kind}\nApplication: {app}\nRedacted evidence:\n{redacted}\n\n"
            'Respond ONLY with JSON: {"diagnosis": "...", "corrected_command": null, "confidence": 0.8, "risk": "low", "needs_diagnostics": ["..."]}'
        )
        api_key = None
        try:
            api_key = cfg.ai.api_key()
        except Exception:
            api_key = None

        res = structured_diagnostic_request(
            first["url"],
            prompt,
            model=chosen_model,
            timeout=timeout,
            provider_name=first["name"],
            api_key=api_key,
        )
        parsed = res.get("parsed") if res.get("ok") else None
        if isinstance(parsed, dict) and parsed.get("diagnosis"):
            ai_diag = str(parsed["diagnosis"]).strip()
            extra_diags = [str(d) for d in (parsed.get("needs_diagnostics") or []) if isinstance(d, str)][:3]
            merged_diags = list(dict.fromkeys(base["diagnostics"] + extra_diags))
            out = {
                **base,
                "likely_cause": ai_diag if base["confidence"] < 0.6 else base["likely_cause"],
                "confidence": max(base["confidence"], min(0.95, float(parsed.get("confidence", 0.75) or 0.75))),
                "diagnostics": merged_diags,
                "ai_note": ai_diag,
                "ai_endpoint": res.get("endpoint"),
                "ai_model": chosen_model,
                "source": "live-ai" if base["confidence"] < 0.6 else "deterministic+live-ai",
            }
            if parsed.get("corrected_command"):
                out["ai_suggested_command"] = parsed["corrected_command"]
                out["ai_assessed_risk"] = parsed.get("assessed_risk", "MEDIUM")
            if res.get("blocked_destructive"):
                out["ai_blocked_destructive"] = True
            return out
        return base
    except Exception:
        return base

def diagnose(incident: Dict, use_ai: bool = False) -> Dict:
    kind = incident.get("kind","unknown")
    ev = incident.get("evidence","")
    app = incident.get("app","unknown")
    if use_ai:
        return diagnose_with_ai(kind, ev, app)
    return diagnose_deterministic(kind, ev, app)
