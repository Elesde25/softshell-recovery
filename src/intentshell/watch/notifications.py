"""Notifications — quiet hours, snooze/mute, rate limiting, actions."""
from __future__ import annotations
import time, json
from pathlib import Path
from typing import Dict, List
from .config import load_watch_config, watch_data_dir
from .incidents import load_incidents, save_incidents

# persistent mute/snooze state
MUTE_FILE = "mute.json"
SNOOZE_FILE = "snooze.json"

def _load_json(name: str) -> Dict:
    p = watch_data_dir() / name
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}

def _save_json(name: str, data: Dict):
    p = watch_data_dir() / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")

def is_muted(app: str) -> bool:
    mutes = _load_json(MUTE_FILE)
    if app in mutes:
        # check expiry if present
        exp = mutes[app].get("until")
        if exp and time.time() > exp:
            del mutes[app]
            _save_json(MUTE_FILE, mutes)
            return False
        return True
    return False

def mute_app(app: str, duration_sec: int | None = None):
    mutes = _load_json(MUTE_FILE)
    entry = {"muted_at": time.time()}
    if duration_sec:
        entry["until"] = time.time() + duration_sec
    mutes[app] = entry
    _save_json(MUTE_FILE, mutes)

def unmute_app(app: str):
    mutes = _load_json(MUTE_FILE)
    mutes.pop(app, None)
    _save_json(MUTE_FILE, mutes)

def snooze_incident(incident_id: str, duration_sec: int = 3600):
    snoozes = _load_json(SNOOZE_FILE)
    snoozes[incident_id] = {"until": time.time() + duration_sec, "snoozed_at": time.time()}
    _save_json(SNOOZE_FILE, snoozes)
    # also update incident
    incs = load_incidents()
    for inc in incs:
        if inc["id"] == incident_id:
            inc["snoozed_until"] = time.time() + duration_sec
            inc["state"] = "dismissed" if duration_sec > 86400 else inc["state"]
    save_incidents(incs)

def is_snoozed(incident_id: str) -> bool:
    snoozes = _load_json(SNOOZE_FILE)
    if incident_id in snoozes:
        if time.time() > snoozes[incident_id].get("until", 0):
            del snoozes[incident_id]
            _save_json(SNOOZE_FILE, snoozes)
            return False
        return True
    return False

def should_notify(incident: Dict) -> bool:
    """Check quiet hours, mute, snooze, rate limit."""
    cfg = load_watch_config()
    if cfg.is_quiet_hours():
        return False
    if is_muted(incident.get("app","")):
        return False
    if is_snoozed(incident.get("id","")):
        return False
    # rate limit: if app has > limit open incidents, suppress
    incs = load_incidents()
    open_for_app = [i for i in incs if i["app"]==incident.get("app") and i["state"] not in ("resolved","dismissed")]
    if len(open_for_app) > cfg.rate_limit_per_app_per_hour * 2:
        return False
    return True

def notify(incident: Dict, actions: List[str] | None = None) -> Dict:
    """Prepare notification payload with actions."""
    actions = actions or ["Investigate","View logs","Dismiss"]
    payload = {
        "id": incident.get("id"),
        "app": incident.get("app"),
        "kind": incident.get("kind"),
        "severity": incident.get("severity"),
        "evidence": incident.get("evidence","")[:500],
        "actions": actions,
        "snooze_options": ["1h","4h","1d"],
        "mute_option": f"mute {incident.get('app')}",
    }
    # quiet hours: queue instead of immediate
    cfg = load_watch_config()
    if cfg.is_quiet_hours():
        payload["queued"] = True
        payload["reason"] = "quiet hours"
    else:
        payload["queued"] = False
    return payload
