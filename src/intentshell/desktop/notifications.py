"""Desktop notifications bridge — notify-send where available, in-app fallback."""
from __future__ import annotations
import shutil, subprocess, time
from typing import Dict

def send_notification(title: str, body: str, urgency: str = "normal"):
    """Try notify-send, else return fallback flag."""
    if shutil.which("notify-send"):
        try:
            subprocess.run(["notify-send", title, body, "-u", urgency], timeout=2)
            return {"sent": True, "method": "notify-send"}
        except Exception as e:
            return {"sent": False, "method": "notify-send", "error": str(e)}
    # dbus fallback check
    return {"sent": False, "method": "in-app", "reason": "notify-send not available — use in-app banner"}

def notify_incident(incident: Dict):
    title = f"SoftShell: {incident.get('kind')} in {incident.get('app')}"
    body = incident.get("evidence","")[:200]
    return send_notification(title, body, urgency="critical" if incident.get("severity")=="high" else "normal")
