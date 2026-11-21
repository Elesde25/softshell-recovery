"""Systemd user-service integration + poll fallback, enable/disable, health, budgets."""
from __future__ import annotations
import subprocess, sys, os
from pathlib import Path
from typing import Dict, Optional

from ..runtime import resolve_runtime

SERVICE_NAME = "softshell-watch"
SERVICE_FILE_NAME = f"{SERVICE_NAME}.service"

SERVICE_TMPL = """[Unit]
Description=SoftShell ShellWatch — proactive monitoring
After=network.target
Wants=network.target

[Service]
Type=simple
ExecStart={python} -m intentshell.watch.daemon --poll {interval}
Restart=on-failure
RestartSec=5
Environment=XDG_CONFIG_HOME=%h/.config
Environment=XDG_DATA_HOME=%h/.local/share{pythonpath_line}
# Budgets: avoid spam
CPUQuota=5%
MemoryMax=80M
TimeoutStopSec=10

[Install]
WantedBy=default.target
"""

TIMER_TMPL = """[Unit]
Description=SoftShell ShellWatch health check

[Timer]
OnBootSec=1min
OnUnitActiveSec=1min
Unit={service}.service

[Install]
WantedBy=timers.target
"""

def generate_systemd_service(
    python: Optional[str] = None,
    interval: int = 30,
    src_dir: Optional[str] = None,
) -> str:
    res = resolve_runtime()
    if python:
        py = python
    elif res.ok and res.python:
        py = res.python
    else:
        raise RuntimeError(f"Cannot generate ShellWatch systemd unit: {res.reason}")
    effective_src = src_dir if src_dir is not None else res.src_dir
    py_line = f'\nEnvironment="PYTHONPATH={effective_src}"' if effective_src else ""
    return SERVICE_TMPL.format(python=py, interval=interval, pythonpath_line=py_line)

def systemd_unit_path() -> Path:
    return Path.home() / ".config" / "systemd" / "user" / SERVICE_FILE_NAME

def install_systemd_service(python: Optional[str] = None, interval: int = 30) -> Path:
    p = systemd_unit_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(generate_systemd_service(python, interval), encoding="utf-8")
    # daemon-reload
    try:
        subprocess.run(["systemctl","--user","daemon-reload"], capture_output=True, timeout=5)
    except Exception:
        pass
    return p

def uninstall_systemd_service() -> bool:
    try:
        subprocess.run(["systemctl","--user","disable","--now", SERVICE_NAME], capture_output=True, timeout=5)
    except Exception:
        pass
    p = systemd_unit_path()
    if p.exists():
        p.unlink()
        try:
            subprocess.run(["systemctl","--user","daemon-reload"], capture_output=True, timeout=5)
        except Exception:
            pass
        return True
    return False

def enable_watch() -> Dict:
    # Always refresh unit file so interpreter & PYTHONPATH stay canonical across upgrades
    install_systemd_service()
    try:
        out = subprocess.run(["systemctl","--user","enable","--now", SERVICE_NAME], capture_output=True, text=True, timeout=5)
        if out.returncode == 0:
            return {"method": "systemd", "status": "enabled"}
    except FileNotFoundError:
        return {"method": "poll", "status": "enabled (systemd not available, use poll fallback)"}
    except Exception as e:
        return {"method": "poll", "status": f"enabled (systemd error: {e}, poll fallback)"}
    return {"method": "systemd", "status": "enabled"}

def disable_watch() -> Dict:
    try:
        subprocess.run(["systemctl","--user","disable","--now", SERVICE_NAME], capture_output=True, timeout=5)
    except Exception:
        pass
    return {"method": "systemd", "status": "disabled"}

def health() -> Dict:
    res = {"service": SERVICE_NAME, "systemd": "unknown", "poll_fallback": "available"}
    try:
        out = subprocess.run(["systemctl","--user","is-active", SERVICE_NAME], capture_output=True, text=True, timeout=3)
        res["systemd"] = out.stdout.strip() or out.stderr.strip() or "inactive"
    except FileNotFoundError:
        res["systemd"] = "systemctl not found"
    except Exception as e:
        res["systemd"] = f"error: {e}"
    # data dir check
    from .config import watch_data_dir
    dd = watch_data_dir()
    res["data_dir"] = str(dd)
    res["data_exists"] = dd.exists()
    return res
