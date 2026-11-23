"""Stable incident-to-Rescue correlation preserving legacy attempts."""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from intentshell.rescue.history import query_history
from intentshell.rescue.outcome import execution_outcome
from intentshell.watch import incidents


def test_execution_retries_link_by_plan_attempt_and_preserve_failures(monkeypatch):
    rows = [{"id":"inc-1", "state":"verifying", "outcome":{"success":False,"detail":"first fail"},
             "repair_plan":{"hash":"watch-hash","steps":[]}}]
    monkeypatch.setattr(incidents, "load_incidents", lambda: rows)
    monkeypatch.setattr(incidents, "save_incidents", lambda records: None)
    for attempt, status in (("attempt-a", "failed"), ("attempt-b", "executed_but_unverified")):
        contract = execution_outcome(plan_id="rescue-plan", steps=[{"status":"success"}])
        contract.update(attempt_id=attempt, status=status)
        incidents.record_outcome("inc-1", status != "failed", {"outcome_contract": contract})
    assert rows[0]["outcome_history"][0]["detail"] == "first fail"
    assert [(link["plan_id"], link["attempt_id"]) for link in rows[0]["repair_links"]] == [
        ("rescue-plan", "attempt-a"), ("rescue-plan", "attempt-b")]


def test_history_joins_incident_by_stable_plan_id(tmp_path):
    rescue_dir = tmp_path / "rescue"; rescue_dir.mkdir()
    (rescue_dir / "journal-a.json").write_text(json.dumps([{"attempt_id":"attempt-a", "plan_id":"plan-1",
        "title":"__plan__", "status":"incomplete", "timestamp":"2026-01-01T00:00:00"}]))
    incident = {"id":"incident-a", "state":"verifying", "repair_links":[{"incident_id":"incident-a",
        "plan_id":"plan-1", "attempt_id":"attempt-a", "event":"execution"}],
        "outcome_contract":{"plan_id":"plan-1", "attempt_id":"attempt-a", "status":"executed_but_unverified"}}
    result = query_history(base_dir=rescue_dir, incidents=[incident])
    assert len(result["attempts"]) == 1
    assert result["attempts"][0]["linked_incidents"][0]["incident_id"] == "incident-a"


def test_legacy_incident_without_correlation_remains_visible(tmp_path):
    incidents_data = [{"id":"legacy", "state":"unresolved", "updated_at":"2026-01-01T00:00:00",
                       "outcome":{"success":False,"detail":"legacy failure"}}]
    result = query_history(base_dir=tmp_path, incidents=incidents_data)
    assert any(row["attempt_id"] == "incident:legacy" and row["legacy"] for row in result["attempts"])


def test_shellwatch_exit_zero_generic_verification_does_not_mark_resolved(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    from intentshell.watch.incidents import create_incident, record_outcome, get_incident, verify_incident
    from intentshell.watch.config import watch_data_dir
    inc=create_incident("fixture-app", "disk_exhaustion", "disk full")
    record_outcome(inc["id"], True, {"success":True,"outcome_contract":{"plan_id":"p","attempt_id":"a","status":"executed_but_unverified"}}, state="verifying")
    # No registered typed health endpoint: a successful generic plan command is not run or trusted.
    result=verify_incident(inc["id"])
    assert result["verified"] is False
    assert result["status"] == "unavailable"
    assert get_incident(inc["id"])["state"] == "verifying"
    assert get_incident(inc["id"])["verification"]["status"] == "unavailable"
