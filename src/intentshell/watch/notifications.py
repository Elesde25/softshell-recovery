"""ShellWatch notification preferences and compatibility API."""
from __future__ import annotations
import time, json
from pathlib import Path
from typing import Dict, List
from .config import load_watch_config, watch_data_dir
from .incidents import load_incidents, save_incidents

MUTE_FILE = "mute.json"
SNOOZE_FILE = "snooze.json"

def _load_json(name: str) -> Dict:
    p=watch_data_dir()/name
    if not p.exists(): return {}
    try:
        value=json.loads(p.read_text(encoding="utf-8"))
        return value if isinstance(value,dict) else {}
    except Exception: return {}

def _save_json(name: str,data: Dict):
    p=watch_data_dir()/name; p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(data,indent=2),encoding="utf-8")

def is_muted(app: str) -> bool:
    mutes=_load_json(MUTE_FILE)
    if app in mutes:
        exp=mutes[app].get("until") if isinstance(mutes[app],dict) else None
        if exp and time.time()>exp:
            del mutes[app]; _save_json(MUTE_FILE,mutes); return False
        return True
    return False

def mute_app(app: str,duration_sec: int|None=None):
    mutes=_load_json(MUTE_FILE); entry={"muted_at":time.time()}
    if duration_sec: entry["until"]=time.time()+duration_sec
    mutes[app]=entry; _save_json(MUTE_FILE,mutes)

def unmute_app(app: str):
    mutes=_load_json(MUTE_FILE); mutes.pop(app,None); _save_json(MUTE_FILE,mutes)

def snooze_incident(incident_id: str,duration_sec: int=3600):
    snoozes=_load_json(SNOOZE_FILE); snoozes[incident_id]={"until":time.time()+duration_sec,"snoozed_at":time.time()}; _save_json(SNOOZE_FILE,snoozes)
    incs=load_incidents()
    for inc in incs:
        if inc["id"]==incident_id:
            inc["snoozed_until"]=time.time()+duration_sec
            if duration_sec>86400: inc["state"]="dismissed"
    save_incidents(incs)

def is_snoozed(incident_id: str)->bool:
    snoozes=_load_json(SNOOZE_FILE)
    if incident_id in snoozes:
        if time.time()>snoozes[incident_id].get("until",0):
            del snoozes[incident_id]; _save_json(SNOOZE_FILE,snoozes); return False
        return True
    return False

def should_notify(incident: Dict)->bool:
    cfg=load_watch_config()
    if cfg.is_quiet_hours() or is_muted(incident.get("app","")) or is_snoozed(incident.get("id","")): return False
    incs=load_incidents()
    opened=[i for i in incs if i.get("app")==incident.get("app") and i.get("state") not in ("resolved","dismissed")]
    return len(opened)<=cfg.rate_limit_per_app_per_hour*2

def notify(incident: Dict,actions: List[str]|None=None)->Dict:
    """Backward-compatible payload adapter; generation does not claim delivery."""
    actions=actions or ["Inspect","Approve","Dismiss","View History"]
    cfg=load_watch_config(); quiet=cfg.is_quiet_hours()
    return {"id":incident.get("id"),"app":incident.get("app"),"kind":incident.get("kind"),
        "severity":incident.get("severity"),"evidence":str(incident.get("evidence",""))[:500],
        "actions":actions,"snooze_options":["1h","4h","1d"],"mute_option":f"mute {incident.get('app')}",
        "queued":quiet,"delivered":False,"status":"queued_quiet_hours" if quiet else "not_dispatched"}

def route_incident(incident: Dict, *, tray_sender=None,in_app_sender=None,companion_enabled=True,retry=False)->dict:
    """Route through native, tray, then in-app delivery while preserving mute/quiet policy."""
    from ..desktop.notification_router import NotificationRouter
    from .config import load_watch_config
    cfg=load_watch_config(); quiet=cfg.is_quiet_hours()
    if is_muted(incident.get("app","")) or is_snoozed(incident.get("id","")):
        return {"delivered":False,"status":"suppressed_by_preferences","reason":"muted or snoozed","incident_id":incident.get("id")}
    if not quiet:
        opened=[i for i in load_incidents() if i.get("app")==incident.get("app") and i.get("state") not in ("resolved","dismissed")]
        if len(opened)>cfg.rate_limit_per_app_per_hour*2:
            return {"delivered":False,"status":"suppressed_by_rate_limit","reason":"per-app incident rate limit","incident_id":incident.get("id")}
    router=NotificationRouter(tray_sender=tray_sender,in_app_sender=in_app_sender)
    return router.route(incident,quiet_hours=quiet,companion_enabled=companion_enabled,retry=retry)

def retry_pending(*,tray_sender=None,in_app_sender=None,limit:int=20)->list[dict]:
    """Retry queued quiet-hour or backend-failed incidents when policy now allows."""
    from ..desktop.notification_router import NotificationRouter
    router=NotificationRouter(tray_sender=tray_sender,in_app_sender=in_app_sender)
    cfg=load_watch_config()
    if cfg.is_quiet_hours(): return []
    incidents={item.get("id"):item for item in load_incidents()}
    now=time.time(); results=[]
    for incident_id, seen in list(router.state.get("seen",{}).items()):
        if seen.get("status")=="queued_quiet_hours": eligible=True
        elif seen.get("status")=="delivery_failed":
            eligible=(int(seen.get("retry_count",0))<3 and float(seen.get("next_retry_at") or 0)<=now)
        else: eligible=False
        incident=incidents.get(incident_id)
        if eligible and incident and should_notify(incident):
            results.append(router.route(incident,retry=True))
            if len(results)>=max(1,min(int(limit),100)): break
    return results
