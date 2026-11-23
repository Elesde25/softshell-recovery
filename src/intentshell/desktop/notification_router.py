"""Headless desktop notification policy, deduplication, persistence, and safe actions."""
from __future__ import annotations
from dataclasses import asdict, dataclass
from contextlib import contextmanager
import hashlib, json, os, shutil, subprocess, tempfile, time, uuid
from pathlib import Path
from typing import Any, Callable, Mapping

SCHEMA_VERSION = 1
PRIORITY = {"critical":"critical", "high":"critical", "warning":"normal", "medium":"normal", "low":"low", "info":"low"}
BACKEND_ORDER = ("native", "tray", "in_app")
SAFE_ACTIONS = frozenset(("inspect", "approve", "dismiss", "view_history"))

@dataclass(frozen=True)
class NotificationRecord:
    notification_id: str
    fingerprint: str
    incident_id: str
    attempt_id: str | None
    severity: str
    status: str
    title: str
    message: str
    created_at: float
    delivery_method: str | None = None
    delivery_error: str | None = None
    acknowledged: bool = False
    dismissed: bool = False
    retry_count: int = 0
    next_retry_at: float | None = None

    def to_dict(self) -> dict[str, Any]: return asdict(self)

class NotificationStateError(RuntimeError):
    """Notification history is corrupt and was not overwritten."""


def _state_path(path: str | Path | None) -> Path:
    if path is not None: return Path(path)
    xdg = os.environ.get("XDG_STATE_HOME")
    root = Path(xdg) if xdg else Path.home()/".local"/"state"
    return root/"softshell"/"notifications.json"


def project_notification_history(records: list[Mapping[str,Any]], *, query: str = "", status: str = "All") -> list[dict]:
    """Shared read-only filter/order contract used by both GUI notification centers."""
    term=query.strip().lower(); result=[]
    for source in records:
        row=dict(source); ack=bool(row.get("acknowledged")); dismissed=bool(row.get("dismissed"))
        state="dismissed" if dismissed else "acknowledged" if ack else str(row.get("status","unknown"))
        searchable=f"{row.get('incident_id','')} {row.get('message','')} {row.get('severity','')}".lower()
        if term and term not in searchable: continue
        if status=="Active" and (ack or dismissed): continue
        if status=="Acknowledged" and not ack: continue
        if status=="Dismissed" and not dismissed: continue
        if status=="Delivered" and row.get("status")!="delivered": continue
        if status=="Queued" and row.get("status")!="queued_quiet_hours": continue
        if status=="Failed" and row.get("status")!="delivery_failed": continue
        result.append(row)
    severity_order={"critical":0,"high":0,"medium":1,"warning":1,"low":2,"info":3}
    return sorted(result,key=lambda row:(severity_order.get(str(row.get("severity","info")).lower(),3),-float(row.get("created_at",0))))


def _truthy(result: Any) -> bool:
    if isinstance(result, Mapping): return result.get("sent") is True or result.get("delivered") is True
    return result is True

@contextmanager
def _exclusive(path: Path):
    """Serialize notification read/modify/write transactions across processes."""
    lock_path=path.with_suffix(path.suffix+".lock")
    lock_path.parent.mkdir(parents=True,exist_ok=True)
    with lock_path.open("a+") as stream:
        try: import fcntl
        except ImportError:
            yield
            return
        fcntl.flock(stream.fileno(),fcntl.LOCK_EX)
        try: yield
        finally: fcntl.flock(stream.fileno(),fcntl.LOCK_UN)


class NotificationRouter:
    """Routes one incident notification; delivery failures never alter repair outcome.

    `inspect`, `approve`, and `view_history` callbacks are UI navigation hooks only.
    This class never invokes a repair, retry, rollback, or shell command for an action.
    """
    def __init__(self, state_path: str | Path | None = None, *, native_sender: Callable | None = None,
                 tray_sender: Callable | None = None, in_app_sender: Callable | None = None,
                 action_handlers: Mapping[str, Callable] | None = None,
                 backend_enabled: Mapping[str, bool] | None = None, clock: Callable[[], float] = time.time):
        self.path = _state_path(state_path)
        self.senders = {"native":native_sender, "tray":tray_sender, "in_app":in_app_sender}
        self.action_handlers = dict(action_handlers or {})
        self.backend_enabled = {key:True for key in BACKEND_ORDER}
        self.backend_enabled.update({key:bool(value) for key,value in (backend_enabled or {}).items() if key in self.backend_enabled})
        self.clock = clock
        self.state = self._load()

    def _load(self) -> dict:
        if not self.path.exists(): return {"schema_version":SCHEMA_VERSION,"records":[],"seen":{}}
        try:
            if self.path.stat().st_size > 2*1024*1024: raise ValueError("notification state exceeds 2 MiB")
            value=json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(value,dict) or not isinstance(value.get("records"),list) or not isinstance(value.get("seen"),dict):
                raise ValueError("invalid notification state schema")
            return value
        except Exception as exc:
            raise NotificationStateError(f"Notification history is unreadable and preserved at {self.path}: {exc}") from exc

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True,exist_ok=True)
        fd,name=tempfile.mkstemp(prefix=f".{self.path.name}.",suffix=".tmp",dir=str(self.path.parent))
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:
                json.dump(self.state,f,ensure_ascii=False,sort_keys=True,indent=2); f.flush(); os.fsync(f.fileno())
            os.replace(name,self.path)
            try:
                dfd=os.open(self.path.parent,os.O_RDONLY)
                try: os.fsync(dfd)
                finally: os.close(dfd)
            except OSError: pass
        except Exception:
            try: os.unlink(name)
            except OSError: pass
            raise

    @staticmethod
    def _fingerprint(incident: Mapping[str,Any]) -> str:
        evidence=incident.get("evidence","")
        if not isinstance(evidence,str): evidence=json.dumps(evidence,sort_keys=True,default=str)
        data={"incident_id":incident.get("id"),"severity":str(incident.get("severity","info")).lower(),
              "state":incident.get("state"),"kind":incident.get("kind"),"evidence":evidence[:2000],
              "attempt_id":(incident.get("outcome_contract") or {}).get("attempt_id")}
        return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()

    def _native(self,title: str,message: str,severity: str) -> dict:
        exe=shutil.which("notify-send")
        if not exe: return {"sent":False,"error":"notify-send unavailable"}
        urgency=PRIORITY.get(severity,"normal")
        try:
            proc=subprocess.run([exe,"--app-name=SoftShell","-u",urgency,title,message],capture_output=True,
                text=True,timeout=2.0,shell=False,check=False)
            return {"sent":proc.returncode==0,"error":None if proc.returncode==0 else f"notify-send exit {proc.returncode}"}
        except Exception as exc: return {"sent":False,"error":type(exc).__name__}

    def route(self, incident: Mapping[str,Any], *, quiet_hours: bool = False,
              companion_enabled: bool = True, retry: bool = False) -> dict:
        with _exclusive(self.path):
            self.state=self._load()
            return self._route_locked(incident,quiet_hours=quiet_hours,companion_enabled=companion_enabled,retry=retry)

    def _route_locked(self, incident: Mapping[str,Any], *, quiet_hours: bool = False,
                      companion_enabled: bool = True, retry: bool = False) -> dict:
        incident_id=str(incident.get("id") or "")
        if not incident_id: raise ValueError("incident id is required for stable notification routing")
        fingerprint=self._fingerprint(incident)
        seen=self.state["seen"].get(incident_id)
        if seen and seen.get("fingerprint")==fingerprint and not retry:
            return {"delivered":False,"status":"duplicate_suppressed","reason":"unchanged incident already notified",
                    "notification_id":seen.get("notification_id"),"attempt_id":seen.get("attempt_id")}
        if retry and seen and int(seen.get("retry_count",0)) >= 3:
            return {"delivered":False,"status":"retry_exhausted","reason":"bounded delivery retries exhausted",
                    "notification_id":seen.get("notification_id"),"attempt_id":seen.get("attempt_id")}
        severity=str(incident.get("severity","info")).lower()
        attempt=(incident.get("outcome_contract") or {}).get("attempt_id")
        outcome=(incident.get("outcome_contract") or {}).get("status") or "unknown"
        from ..rescue.presentation import present_verification
        view=present_verification(outcome=incident.get("outcome_contract") or {"status":outcome},
                                  attempt_id=attempt,plan_id=(incident.get("outcome_contract") or {}).get("plan_id"))
        title=f"SoftShell · {incident.get('app') or 'Incident'} · {severity}"
        state=str(incident.get("state") or "detected").lower()
        state_message={"detected":"Incident detected — inspect the evidence.",
            "investigating":"Incident under investigation.","diagnosed":"Repair proposed — review before approval.",
            "awaiting_approval":"Approval required — no repair will start from this notification.",
            "repairing":"Approved repair execution is in progress.",
            "verifying":"Execution completed; independent verification is pending.",
            "unresolved":"Incident remains unresolved; inspect the latest evidence.",
            "resolved":view.summary(),"dismissed":"Incident notification dismissed by user."}.get(state,view.summary())
        message=f"{incident.get('kind') or 'Incident'}: {state_message}"
        if state in ("resolved","verifying","unresolved") and view.failure_or_uncertainty:
            message+=f" {view.failure_or_uncertainty}"
        now=self.clock(); nid=uuid.uuid4().hex
        if quiet_hours:
            status="queued_quiet_hours"; method=None; error="quiet hours"
        else:
            status="delivery_failed"; method=None; errors=[]
            order=("native","tray","in_app") if companion_enabled else ("native","in_app")
            for backend in order:
                if not self.backend_enabled.get(backend,False):
                    errors.append(f"{backend}: disabled")
                    continue
                sender=self.senders.get(backend)
                try:
                    result=sender(title,message,incident) if sender else self._native(title,message,severity) if backend=="native" else {"sent":False,"error":"backend unavailable"}
                    if _truthy(result): status="delivered"; method=backend; error=None; break
                    errors.append(f"{backend}: {(result or {}).get('error','delivery not confirmed') if isinstance(result,Mapping) else 'delivery not confirmed'}")
                except Exception as exc: errors.append(f"{backend}: {type(exc).__name__}")
            else: error="; ".join(errors)[:500] or "all delivery backends unavailable"
        retry_count = ((int(seen.get("retry_count",0)) + 1) if retry else 1) if status == "delivery_failed" else int(seen.get("retry_count",0)) if seen else 0
        next_retry = now + min(3600, 30 * (2 ** max(0,retry_count-1))) if status == "delivery_failed" and retry_count < 3 else None
        rec=NotificationRecord(nid,fingerprint,incident_id,str(attempt) if attempt else None,severity,status,title,message,now,method,error,
                               retry_count=retry_count,next_retry_at=next_retry)
        self.state["records"].append(rec.to_dict())
        self.state["records"]=self.state["records"][-1000:]
        self.state["seen"][incident_id]={"fingerprint":fingerprint,"notification_id":nid,"attempt_id":attempt,"status":status,
            "retry_count":retry_count,"next_retry_at":next_retry,"updated_at":now}
        self._save()
        return {"delivered":status=="delivered","status":status,"method":method,"error":error,
                "notification_id":nid,"incident_id":incident_id,"attempt_id":attempt,"priority":PRIORITY.get(severity,"normal"),
                "title":title,"message":message,"actions":["inspect","approve","dismiss","view_history"]}

    def handle_action(self, notification_id: str, action: str) -> dict:
        if action not in SAFE_ACTIONS: return {"ok":False,"error":"unsupported action"}
        with _exclusive(self.path):
            self.state=self._load()
            rec=next((r for r in reversed(self.state["records"]) if r.get("notification_id")==notification_id),None)
            if rec is None: return {"ok":False,"error":"notification not found"}
            incident_id=rec["incident_id"]
            if action=="dismiss":
                rec["acknowledged"]=True; rec["dismissed"]=True; self._save()
                return {"ok":True,"action":action,"incident_id":incident_id,"repair_executed":False}
        handler=self.action_handlers.get(action)
        if handler is None: return {"ok":False,"error":f"{action} navigation unavailable","incident_id":incident_id,"repair_executed":False}
        result=handler(incident_id)
        return {"ok":True,"action":action,"incident_id":incident_id,"result":result,"repair_executed":False}

    def acknowledge(self, notification_id: str) -> bool:
        with _exclusive(self.path):
            self.state=self._load()
            rec=next((r for r in reversed(self.state["records"]) if r.get("notification_id")==notification_id),None)
            if rec is None: return False
            rec["acknowledged"]=True; self._save(); return True

    def history(self, incident_id: str | None = None) -> list[dict]:
        with _exclusive(self.path):
            self.state=self._load()
            records=self.state["records"]
            return [dict(item) for item in records if incident_id is None or item.get("incident_id")==incident_id]
