"""Watch daemon — systemd user-service + poll fallback, persistent state, health, budgets."""
from __future__ import annotations
import time, json, subprocess, os, hashlib
from pathlib import Path
from .config import watch_data_dir, watch_config_path, load_watch_config
from .registry import load_registry
from .incidents import create_incident, load_incidents, save_incidents

STATE_FILE = "daemon_state.json"

def daemon_state_path() -> Path:
    return watch_data_dir() / STATE_FILE

def _create_notified_incident(*args, **kwargs):
    """Create/update an incident then route a separate notification attempt."""
    incident = create_incident(*args, **kwargs)
    try:
        from .notifications import route_incident
        route_incident(incident)
    except Exception:
        # Notification persistence/delivery failure must never erase or alter the repair incident.
        pass
    return incident


def daemon_tick():
    """One monitoring cycle — bounded, event-driven where feasible, with budgets."""
    cfg = load_watch_config()
    if not cfg.enabled:
        return {"enabled": False, "before": len(load_incidents()), "after": len(load_incidents())}
    incidents_before = len(load_incidents())
    start = time.time()
    events_seen = 0
    adapter_errors: list[str] = []

    def _note_adapter_error(adapter: str, exc: Exception) -> None:
        # Keep diagnostics concise and bounded; the monitor must remain alive.
        adapter_errors.append(f"{adapter}: {type(exc).__name__}: {str(exc)[:200]}")

    try:
        from .notifications import retry_pending
        retry_pending(limit=20)
    except Exception as exc:
        _note_adapter_error("notification_retry", exc)

    # Budgets: enforce interval clamping is done by caller, but check max events
    # Disk (with threshold from config)
    try:
        from .adapters import adapter_disk
        for ev in adapter_disk(threshold_pct=cfg.disk_threshold_pct):
            _create_notified_incident("system", ev["kind"], ev["message"], severity=ev.get("severity","high"))
            events_seen += 1
    except Exception as exc:
        _note_adapter_error("disk", exc)

    # Docker if enabled or if docker present
    try:
        from .adapters import adapter_docker
        if cfg.enable_docker:
            for ev in adapter_docker():
                _create_notified_incident("docker", ev["kind"], ev["message"], severity=ev.get("severity","medium"))
                events_seen += 1
    except Exception as exc:
        _note_adapter_error("docker", exc)

    # Journal if enabled
    try:
        from .adapters import adapter_journal
        if cfg.enable_journal:
            state_path = daemon_state_path()
            try:
                state = json.loads(state_path.read_text()) if state_path.exists() else {}
            except Exception:
                state = {}
            cursor = state.get("_journal_cursor")
            evs = adapter_journal(cursor=cursor)
            for ev in evs[:cfg.max_events_per_tick]:
                _create_notified_incident("system", ev["kind"], ev["message"], severity="medium")
                if ev.get("cursor"):
                    state["_journal_cursor"] = ev["cursor"]
                events_seen += 1
            # save updated cursor
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(json.dumps(state))
    except Exception as exc:
        _note_adapter_error("journal", exc)

    # APT if enabled
    try:
        from .adapters import adapter_apt
        if cfg.enable_apt:
            for ev in adapter_apt():
                _create_notified_incident("system", ev["kind"], ev["message"], severity=ev.get("severity","medium"))
                events_seen += 1
    except Exception as exc:
        _note_adapter_error("apt", exc)

    # cron
    try:
        from .adapters import adapter_cron
        for ev in adapter_cron():
            _create_notified_incident("system", ev["kind"], ev["message"], severity=ev.get("severity","medium"))
            events_seen += 1
    except Exception as exc:
        _note_adapter_error("cron", exc)

    # process
    try:
        from .adapters import adapter_process
        for ev in adapter_process():
            _create_notified_incident("system", ev["kind"], ev["message"], severity=ev.get("severity","medium"))
            events_seen += 1
    except Exception as exc:
        _note_adapter_error("process", exc)

    # GPU if enabled
    try:
        from .adapters import adapter_gpu
        if cfg.enable_gpu:
            for ev in adapter_gpu():
                _create_notified_incident("system", ev["kind"], ev["message"], severity=ev.get("severity","high"))
                events_seen += 1
    except Exception as exc:
        _note_adapter_error("gpu", exc)

    # Logfile adapters for each registered app — with rotation/cursor per file
    regs = load_registry()
    state_path = daemon_state_path()
    try:
        state = json.loads(state_path.read_text()) if state_path.exists() else {}
    except Exception:
        state = {}
    for rec in regs:
        if not rec.get("monitoring",{}).get("enabled", True):
            continue
        for src in rec.get("log_sources", []):
            p = Path(src)
            off = state.get(src, 0)
            try:
                from .adapters import adapter_logfile
                evs, new_off = adapter_logfile(p, offset=off, max_bytes=cfg.max_log_bytes)
                state[src] = new_off
                for ev in evs[:20]:  # per-file bound
                    if events_seen >= cfg.max_events_per_tick:
                        break
                    kind = ev["kind"]
                    sev = "low" if kind == "permission_error" else "high" if "unhealthy" in kind or "oom" in kind else "medium"
                    # check quiet hours via config + rate limiting will be in notifications layer
                    _create_notified_incident(rec["name"], kind, ev["message"], severity=sev)
                    events_seen += 1
            except Exception as exc:
                _note_adapter_error("logfile", exc)
                continue
            # per-adapter time budget
            if time.time() - start > cfg.max_adapter_time_ms / 1000.0 * 5:
                break

        # Check per-app HTTP health endpoints once per registered app (even when log_sources is empty)
        for url in rec.get("health_endpoints", []):
            if events_seen >= cfg.max_events_per_tick:
                break
            try:
                from .adapters import adapter_http
                for ev2 in adapter_http(url):
                    _create_notified_incident(rec["name"], ev2["kind"], ev2["message"], severity=ev2.get("severity", "medium"))
                    events_seen += 1
            except Exception as exc:
                _note_adapter_error("http_health", exc)

    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        # also store health
        state["_last_tick"] = time.time()
        state["_events_seen"] = events_seen
        state["_adapter_errors"] = adapter_errors[:20]
        state_path.write_text(json.dumps(state))
    except Exception as exc:
        _note_adapter_error("state", exc)

    # apply detection correlation after tick
    try:
        from .detection import detect_events
        # already created incidents above already do dedup, but correlation for multi-kind handled in detection
        pass
    except Exception:
        pass

    incidents_after = len(load_incidents())
    # budget check
    elapsed = time.time() - start
    return {"before": incidents_before, "after": incidents_after, "events": events_seen,
            "adapter_errors": adapter_errors[:20], "elapsed_ms": int(elapsed * 1000), "enabled": True}

def _record_loop_error(error: Exception | None) -> None:
    """Persist a bounded daemon-loop error for health diagnostics, atomically."""
    path = daemon_state_path()
    try:
        state = json.loads(path.read_text()) if path.exists() else {}
        if not isinstance(state, dict):
            state = {}
    except Exception:
        state = {}
    if error is None:
        had_error = "_last_error" in state or "_last_error_time" in state
        if not had_error:
            return
        state.pop("_last_error", None)
        state.pop("_last_error_time", None)
    else:
        state["_last_error"] = f"{type(error).__name__}: {str(error)[:300]}"
        state["_last_error_time"] = time.time()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(state))
        tmp.replace(path)
    except OSError:
        # Health reporting must never kill the recovery loop.
        pass


def run_daemon(poll_interval: int = 30, max_ticks: int | None = None):
    """Poll loop fallback — respects budgets, suitable when systemd unavailable."""
    from .config import load_watch_config
    cfg = load_watch_config()
    interval = max(cfg.poll_interval_min_sec, min(poll_interval, cfg.poll_interval_max_sec))
    ticks = 0
    while True:
        try:
            daemon_tick()
            _record_loop_error(None)
        except Exception as exc:
            _record_loop_error(exc)
        ticks += 1
        if max_ticks and ticks >= max_ticks:
            break
        time.sleep(interval)

def generate_systemd_service(python: str | None = None, interval: int = 30) -> str:
    from .systemd import generate_systemd_service as _gen
    return _gen(python=python, interval=interval)

def health_status() -> dict:
    """Daemon health: last tick, state file, enabled."""
    cfg = load_watch_config()
    p = daemon_state_path()
    info = {"enabled": cfg.enabled, "interval": cfg.effective_interval(), "data_dir": str(watch_data_dir())}
    if p.exists():
        try:
            st = json.loads(p.read_text())
            info["last_tick"] = st.get("_last_tick")
            info["age_sec"] = int(time.time() - st["_last_tick"]) if st.get("_last_tick") else None
            info["healthy"] = (info["age_sec"] is not None and info["age_sec"] < cfg.effective_interval()*3)
            info["events_seen"] = st.get("_events_seen", 0)
            info["last_error"] = st.get("_last_error")
            info["last_error_time"] = st.get("_last_error_time")
            info["adapter_errors"] = st.get("_adapter_errors", [])
        except Exception:
            info["healthy"] = False
    else:
        info["healthy"] = False
    # systemd health
    try:
        from .systemd import health as sys_health
        info["systemd"] = sys_health()
    except Exception:
        pass
    # budgets
    try:
        from .budgets import check_budgets
        info["budgets"] = check_budgets()
    except Exception:
        pass
    return info

def main(argv=None):
    import argparse, json
    ap = argparse.ArgumentParser(description="SoftShell ShellWatch daemon")
    ap.add_argument("--poll", type=int, default=30, help="poll interval seconds")
    ap.add_argument("--once", action="store_true", help="run single tick")
    ap.add_argument("--max-ticks", type=int, default=None)
    ap.add_argument("--health", action="store_true", help="show health")
    args = ap.parse_args(argv)
    if args.health:
        print(json.dumps(health_status(), indent=2))
    elif args.once:
        res = daemon_tick()
        print(json.dumps(res, indent=2))
    else:
        run_daemon(poll_interval=args.poll, max_ticks=args.max_ticks)
