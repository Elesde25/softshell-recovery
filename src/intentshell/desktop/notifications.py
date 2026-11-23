"""Compatibility desktop notification API backed by the shared headless router."""
from __future__ import annotations
from typing import Dict
from .notification_router import NotificationRouter


def send_notification(title: str, body: str, urgency: str = "normal") -> dict:
    """Attempt native delivery only; return sent=True only on confirmed zero exit."""
    from .notification_router import shutil, subprocess
    import os
    executable=shutil.which("notify-send")
    if not executable: return {"sent":False,"delivered":False,"method":"native","error":"notify-send unavailable"}
    try:
        proc=subprocess.run([executable,"--app-name=SoftShell","-u",urgency,title,body],
            capture_output=True,text=True,timeout=2.0,shell=False,check=False)
        sent=proc.returncode==0
        return {"sent":sent,"delivered":sent,"method":"native","error":None if sent else f"notify-send exit {proc.returncode}"}
    except Exception as exc:
        return {"sent":False,"delivered":False,"method":"native","error":type(exc).__name__}


def notify_incident(incident: Dict, *, tray_sender=None, in_app_sender=None, companion_enabled=True) -> dict:
    """Deliver and persist a stable incident notification; never mutate repair outcome."""
    from ..watch.notifications import route_incident
    return route_incident(incident,tray_sender=tray_sender,in_app_sender=in_app_sender,
                          companion_enabled=companion_enabled)
