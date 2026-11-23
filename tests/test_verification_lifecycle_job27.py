"""Durable verification evidence and notification correctness; headless fixtures."""
from __future__ import annotations
import json, sys
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))


def test_verification_evidence_survives_restart_and_retries_append(tmp_path,monkeypatch):
    from intentshell import config
    from intentshell.rescue.journal import Journal
    from intentshell.rescue.history import query_history
    monkeypatch.setattr(config,"data_dir",lambda:tmp_path)
    journal=Journal(tmp_path/"repo")
    plan_id="plan-1"
    first=journal.start_verification(plan_id=plan_id)
    failed={"status":"verification_failed","outcome_contract":{"schema_version":1,"status":"verification_failed","plan_id":plan_id,
        "verification":{"status":"failed","method":"typed_config_v1","expected":"valid JSON","actual":"parse error",
            "observations":[{"path":"config.json","result":"invalid"}],"error":"parse error","checked_at":"2026-11-22T01:00:00Z"},"success":False}}
    journal.record_verification(failed,plan_id=plan_id,attempt_id=first)
    second=journal.start_verification(plan_id=plan_id)
    success={"status":"verified_successful","checks":{"configuration":{"type":"configuration","version":1,"status":"VERIFIED",
        "expected":"valid JSON","actual":{"parse":"valid"},"evidence":[{"path":"config.json","values_redacted":True}],
        "evidence_source":"safe parser","confidence_limitations":["syntax only"],"failure_detail":None}},
        "outcome_contract":{"schema_version":1,"status":"verified_successful","plan_id":plan_id,"success":True,
        "verification":{"status":"verified","method":"configuration_v1","observations":["json valid"],"checked_at":"2026-11-22T01:01:00Z"}}}
    journal.record_verification(success,plan_id=plan_id,attempt_id=second)
    restarted=Journal(tmp_path/"repo")
    assert len(restarted.entries)==4
    terminal=restarted.entries[-1]
    assert terminal["attempt_id"]==second and terminal["plan_id"]==plan_id
    assert terminal["verification_method"]=="configuration_v1"
    assert terminal["checks"]["configuration"]["evidence"][0]["values_redacted"] is True
    assert terminal["presentations"]["configuration"]["supporting_evidence"]
    assert restarted.entries[-3]["status"]=="verification_failed"


def test_interrupted_verification_is_persisted_without_replay(tmp_path,monkeypatch):
    from intentshell import config
    from intentshell.rescue.journal import Journal
    monkeypatch.setattr(config,"data_dir",lambda:tmp_path)
    journal=Journal(tmp_path/"repo"); attempt=journal.start_verification(plan_id="p")
    restarted=Journal(tmp_path/"repo")
    recovered=restarted.recover_interrupted()
    assert len(recovered)==1 and recovered[0]["event_type"]=="attempt_interrupted"
    assert recovered[0]["attempt_id"]==attempt
    assert Journal(tmp_path/"repo").recover_interrupted()==[]


def test_atomic_journal_failure_preserves_previous_bytes(tmp_path,monkeypatch):
    from intentshell import config
    from intentshell.rescue.journal import Journal
    monkeypatch.setattr(config,"data_dir",lambda:tmp_path)
    journal=Journal(tmp_path/"repo"); journal.append_event({"event_type":"seed"})
    previous=journal.path.read_bytes()
    monkeypatch.setattr("intentshell.rescue.journal.os.replace",lambda *_: (_ for _ in ()).throw(OSError("injected")))
    with pytest.raises(OSError): journal.append_event({"event_type":"must-not-persist"})
    assert journal.path.read_bytes()==previous


def test_shellwatch_failure_then_success_preserves_failed_evidence(tmp_path,monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME",str(tmp_path/"data"))
    from intentshell.watch.incidents import create_incident,record_outcome,verify_incident,get_incident
    from intentshell.watch.registry import register_app
    import intentshell.watch.adapters as adapters
    inc=create_incident("lifecycle-api","http_5xx","service unhealthy")
    record_outcome(inc["id"],True,{"success":True,"outcome_contract":{"status":"executed_but_unverified","success":False,"plan_id":"p"}},state="verifying")
    register_app(name="lifecycle-api",discovery_method="manual",health_endpoints=["http://127.0.0.1:8123/health"])
    monkeypatch.setattr(adapters,"adapter_http",lambda _url:["not healthy"])
    failed=verify_incident(inc["id"])
    assert not failed["verified"] and failed["status"]=="failed"
    monkeypatch.setattr(adapters,"adapter_http",lambda _url:[])
    success=verify_incident(inc["id"])
    current=get_incident(inc["id"])
    assert success["verified"] and current["state"]=="resolved"
    assert current["verification"]["verified"] is True
    assert current["verification_history"] and current["verification_history"][0]["status"]=="failed"


def test_viewmodel_notification_and_approval_stay_truthful():
    from intentshell.rescue.presentation import present_verification
    from intentshell.desktop.companion_visuals import EVENT_STATES
    failed=present_verification(outcome={"status":"executed_but_unverified","verification":{"status":"unavailable"}})
    assert not failed.verified_success
    assert EVENT_STATES.get("watch_unverified")=="repair_fail"
    pending=present_verification(outcome={"status":"awaiting_approval","approval":{"status":"pending"}})
    assert pending.approval_required and not pending.verified_success
