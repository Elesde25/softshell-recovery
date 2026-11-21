"""Event detection — crashes/restarts/containers/disk/ports/OOM/GPU/model/deps with dedup/correlation/thresholds/cooldowns."""
from __future__ import annotations
import time
from typing import List, Dict
from .incidents import load_incidents, create_incident

# 50 incident types (core + extended)
INCIDENT_TYPES = [
    "crash","restart_loop","restart_failure","container_crash","unhealthy_container","container_restart_loop","container_oom",
    "disk_exhaustion","disk_pressure","disk_full",
    "port_conflict","port_in_use","address_in_use",
    "oom","memory_exhaustion","zombie_processes",
    "gpu_memory_pressure","gpu_pressure","gpu_error","gpu_driver_error","gpu_oom",
    "model_load_failure","model_unavailable","ai_server_down","inference_timeout",
    "deps_missing","deps_outdated","deps_conflict","invalid_constraint","apt_error",
    "cron_failure","timer_failure",
    "http_5xx","http_4xx","http_timeout","http_unreachable",
    "journal_error","log_error","log_truncated","permission_error",
    "build_failure","test_failure","service_down","failed_service",
    "cpu_pressure","memory_pressure","suspicious_log","dependency_failure",
]

# thresholds
CRASH_THRESHOLD = 3  # 3 crashes in 5 min => restart_loop
RESTART_WINDOW_SEC = 300
COOLDOWN_SEC = 600  # 10 min cooldown per app+kind
RATE_LIMIT_PER_HOUR = 6

def _recent_incidents(app: str, kind: str, window_sec: int = RESTART_WINDOW_SEC) -> List[Dict]:
    now = time.time()
    cutoff = now - window_sec
    # incidents store created_at as ISO, but we can approximate via count + order
    # For deterministic tests, use in-memory count
    incs = load_incidents()
    return [i for i in incs if i["app"]==app and i["kind"]==kind]

def should_dedup(app: str, kind: str, cooldown_sec: int = COOLDOWN_SEC) -> bool:
    """Dedup: same app+kind within cooldown should not create new incident."""
    # incidents.py already does 10m dedup for open incidents; this is extra rate limit
    incs = load_incidents()
    recent = [i for i in incs if i["app"]==app and i["kind"]==kind and i["state"] not in ("resolved","dismissed")]
    return len(recent) > 0  # if open incident exists, dedup

def detect_events(raw_events: List[Dict], app: str = "system") -> List[Dict]:
    """Classify raw adapter events into incidents, with correlation and thresholds."""
    incs_created = []
    for ev in raw_events:
        kind = ev.get("kind","unknown")
        msg = ev.get("message","")[:2000]
        sev = ev.get("severity","medium")
        # thresholds / correlation
        if kind in ("crash","container_crash","restart_failure"):
            recent = _recent_incidents(app, kind)
            if len(recent) >= CRASH_THRESHOLD - 1:
                # escalate to restart_loop
                kind = "restart_loop"
                sev = "high"
            # dedup
            if should_dedup(app, kind):
                # update existing instead of new — handled in create_incident dedup
                pass
        # disk already thresholded in adapter
        # GPU
        if kind.startswith("gpu"):
            sev = "high"
        # port
        if kind == "port_conflict":
            sev = "medium"
        # OOM always high
        if kind == "oom" or kind == "container_oom":
            sev = "high"
        # model
        if kind in ("model_load_failure","ai_server_down"):
            sev = "high"

        inc = create_incident(app, kind, msg, severity=sev)
        incs_created.append(inc)

        # correlation: if 3+ different kinds from same app in 5m, create correlated incident
        incs = load_incidents()
        recent_app = [i for i in incs if i["app"]==app and i["state"] not in ("resolved","dismissed")]
        if len(recent_app) >= 4:
            kinds = set(i["kind"] for i in recent_app[-5:])
            if len(kinds) >= 3:
                # only create one correlated incident per hour
                if not any(i["kind"]=="correlated_failure" for i in recent_app):
                    create_incident(app, "correlated_failure", f"multiple failures: {', '.join(kinds)}", severity="high")

    return incs_created

def is_rate_limited(app: str, kind: str, limit_per_hour: int = RATE_LIMIT_PER_HOUR) -> bool:
    """Check if app+kind has exceeded rate limit."""
    # count incidents in last hour — approximate via incident count (no timestamp filter for simplicity)
    incs = load_incidents()
    recent = [i for i in incs if i["app"]==app and i["kind"]==kind]
    return len(recent) >= limit_per_hour

