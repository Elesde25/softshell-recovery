"""Headless end-to-end tests for notification routing, persistence, and safe actions."""
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from intentshell.desktop.notification_router import NotificationRouter,NotificationStateError


def incident(**kw):
    value={"id":"incident-1","app":"api","kind":"http_5xx","severity":"medium","state":"detected","evidence":"HTTP 503"}
    value.update(kw); return value


def test_native_success_duplicate_suppression_and_escalation(tmp_path):
    calls=[]
    router=NotificationRouter(tmp_path/"notifications.json",native_sender=lambda title,msg,inc:calls.append((title,msg)) or {"sent":True},clock=lambda:12.0)
    result=router.route(incident())
    assert result["delivered"] and result["method"]=="native" and result["priority"]=="normal"
    assert "Incident detected" in result["message"]
    assert router.route(incident())["status"]=="duplicate_suppressed" and len(calls)==1
    escalated=router.route(incident(severity="high"))
    assert escalated["delivered"] and escalated["priority"]=="critical" and len(calls)==2
    assert len(router.history())==2


def test_failure_falls_back_tray_then_in_app_and_all_fail_is_not_delivery(tmp_path):
    calls=[]
    router=NotificationRouter(tmp_path/"n.json",native_sender=lambda *_:{"sent":False,"error":"dbus down"},
        tray_sender=lambda *args:calls.append("tray") or False,in_app_sender=lambda *args:calls.append("in_app") or {"delivered":True})
    r=router.route(incident())
    assert r["delivered"] and r["method"]=="in_app" and calls==["tray","in_app"]
    router2=NotificationRouter(tmp_path/"fail.json",native_sender=lambda *_:False,tray_sender=lambda *_:False,in_app_sender=lambda *_:False)
    failed=router2.route(incident())
    assert not failed["delivered"] and failed["status"]=="delivery_failed" and router2.history()[0]["delivery_error"]


def test_quiet_hours_persists_and_retries_after_restart(tmp_path):
    calls=[]; path=tmp_path/"state.json"
    queued=NotificationRouter(path).route(incident(),quiet_hours=True)
    assert not queued["delivered"] and queued["status"]=="queued_quiet_hours"
    restarted=NotificationRouter(path,native_sender=lambda *_:calls.append(1) or {"sent":True})
    assert restarted.route(incident(),retry=True)["delivered"] and len(calls)==1
    assert restarted.history()[0]["status"]=="queued_quiet_hours" and restarted.history()[1]["status"]=="delivered"


def test_disabled_companion_skips_tray_but_keeps_in_app(tmp_path):
    called=[]
    router=NotificationRouter(tmp_path/"s.json",native_sender=lambda *_:False,tray_sender=lambda *_:called.append("tray") or True,
        in_app_sender=lambda *_:called.append("inapp") or True)
    result=router.route(incident(),companion_enabled=False)
    assert result["delivered"] and result["method"]=="in_app" and called==["inapp"]


def test_actions_are_safe_navigation_and_dismissal_only(tmp_path):
    calls=[]; router=NotificationRouter(tmp_path/"s.json",in_app_sender=lambda *_:True,
        action_handlers={"inspect":lambda iid:calls.append(("inspect",iid)) or "opened",
            "approve":lambda iid:calls.append(("approve",iid)) or "approval screen",
            "view_history":lambda iid:calls.append(("history",iid)) or "history"})
    n=router.route(incident())
    for action in ("inspect","approve","view_history"):
        result=router.handle_action(n["notification_id"],action)
        assert result["ok"] and result["repair_executed"] is False
    assert calls==[("inspect","incident-1"),("approve","incident-1"),("history","incident-1")]
    assert router.handle_action(n["notification_id"],"dismiss")["repair_executed"] is False
    assert router.history()[0]["dismissed"] and router.history()[0]["acknowledged"]
    assert router.acknowledge(n["notification_id"])


def test_messages_distinguish_unverified_and_verified_evidence(tmp_path):
    router=NotificationRouter(tmp_path/"s.json",in_app_sender=lambda *_:True)
    unverified=incident(state="verifying",outcome_contract={"status":"executed_but_unverified","verification":{"status":"unavailable"}})
    assert "verification is pending" in router.route(unverified)["message"]
    verified=incident(id="incident-2",state="resolved",outcome_contract={"status":"verified_successful","success":True,
        "verification":{"status":"verified","method":"registered health","observations":[{"http_status":200}]}})
    assert "Verified successful" in router.route(verified)["message"]
    no_evidence=incident(id="incident-3",state="resolved",outcome_contract={"status":"verified_successful","success":True,
        "verification":{"status":"verified","method":"legacy","observations":[]}})
    message=router.route(no_evidence)["message"]
    assert "unverified" in message.lower() or "unavailable" in message.lower()


def test_corrupt_state_is_preserved(tmp_path):
    path=tmp_path/"state.json"; path.write_text("{corrupt")
    try: NotificationRouter(path)
    except NotificationStateError: pass
    else: raise AssertionError("corrupt state must fail visibly")
    assert path.read_text()=="{corrupt"


def test_duplicate_fingerprint_includes_attempt_and_evidence(tmp_path):
    router=NotificationRouter(tmp_path/"state.json",in_app_sender=lambda *_:True)
    first=router.route(incident(outcome_contract={"attempt_id":"attempt-1","status":"executed_but_unverified"}))
    assert first["attempt_id"]=="attempt-1"
    assert router.route(incident(outcome_contract={"attempt_id":"attempt-1","status":"executed_but_unverified"}))["status"]=="duplicate_suppressed"
    changed=router.route(incident(evidence="HTTP 504",outcome_contract={"attempt_id":"attempt-2","status":"verification_failed"}))
    assert changed["delivered"] and changed["attempt_id"]=="attempt-2"


def test_delivery_retries_are_bounded_and_persisted(tmp_path):
    path=tmp_path/"retry.json"; clock=lambda:1000.0
    router=NotificationRouter(path,native_sender=lambda *_:False,clock=clock)
    assert not router.route(incident())["delivered"]
    state=router.state["seen"]["incident-1"]
    assert state["retry_count"]==1 and state["next_retry_at"]==1030.0
    router=NotificationRouter(path,native_sender=lambda *_:False,clock=clock)
    for _ in range(2): router.route(incident(),retry=True)
    assert router.state["seen"]["incident-1"]["retry_count"]==3
    assert router.route(incident(),retry=True)["status"]=="retry_exhausted"
    assert len(router.history())==3


def test_incident_creation_and_updates_route_once_into_persistent_history(tmp_path,monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME",str(tmp_path/"data")); monkeypatch.setenv("XDG_STATE_HOME",str(tmp_path/"state"))
    from intentshell.watch.incidents import create_incident
    from intentshell.desktop import notification_router
    monkeypatch.setattr(notification_router.shutil,"which",lambda _name:None)
    inc=create_incident("router-api","http_5xx","503")
    rows=NotificationRouter().history(inc["id"])
    assert len(rows)==1 and rows[0]["status"]=="delivery_failed"
    updated=create_incident("router-api","http_5xx","504")
    assert updated["id"]==inc["id"]
    assert len(NotificationRouter().history(inc["id"]))==2


def test_native_backend_uses_bounded_argv_without_shell_and_checks_exit(tmp_path,monkeypatch):
    import subprocess
    from types import SimpleNamespace
    from intentshell.desktop import notification_router
    calls=[]
    monkeypatch.setattr(notification_router.shutil,"which",lambda _name:"/usr/bin/notify-send")
    monkeypatch.setattr(notification_router.subprocess,"run",lambda *a,**k:calls.append((a,k)) or SimpleNamespace(returncode=1))
    router=NotificationRouter(tmp_path/"native.json")
    result=router.route(incident())
    assert result["delivered"] is False and result["status"]=="delivery_failed"
    argv,kwargs=calls[0]
    assert isinstance(argv[0],list) and kwargs["shell"] is False and kwargs["timeout"]<=2


def test_disabled_backends_report_failure_and_concurrent_routes_deduplicate(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock
    calls=[]; guard=Lock(); path=tmp_path/"concurrent.json"
    def sender(*_):
        with guard: calls.append(1)
        return {"sent":True}
    first=NotificationRouter(path,native_sender=sender,backend_enabled={"native":False,"tray":False,"in_app":False})
    disabled=first.route(incident())
    assert not disabled["delivered"] and "disabled" in disabled["error"]
    path=tmp_path/"concurrent-success.json"
    routers=[NotificationRouter(path,native_sender=sender) for _ in range(8)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(lambda router:router.route(incident()),routers))
    assert sum(result.get("delivered",False) for result in results)==1
    assert len(calls)==1
    assert len(NotificationRouter(path).history())==1


def test_delivery_failure_does_not_mutate_repair_outcome(tmp_path):
    outcome={"status":"executed_but_unverified","success":False,"verification":{"status":"unavailable"}}
    source=incident(outcome_contract=outcome)
    result=NotificationRouter(tmp_path/"isolated.json",native_sender=lambda *_:False,backend_enabled={"tray":False,"in_app":False}).route(source)
    assert result["status"]=="delivery_failed" and source["outcome_contract"]==outcome


def test_shared_notification_center_projection_sorts_and_filters():
    from intentshell.desktop.notification_router import project_notification_history
    rows=[{"incident_id":"low","severity":"low","status":"delivered","created_at":3,"message":"disk"},
          {"incident_id":"high-old","severity":"high","status":"delivery_failed","created_at":1,"message":"http"},
          {"incident_id":"high-new","severity":"high","status":"delivered","created_at":2,"message":"http recovered","acknowledged":True}]
    assert [row["incident_id"] for row in project_notification_history(rows)]==["high-new","high-old","low"]
    assert [row["incident_id"] for row in project_notification_history(rows,query="recovered")]==["high-new"]
    assert [row["incident_id"] for row in project_notification_history(rows,status="Active")]==["high-old","low"]
    assert [row["incident_id"] for row in project_notification_history(rows,status="Failed")]==["high-old"]
