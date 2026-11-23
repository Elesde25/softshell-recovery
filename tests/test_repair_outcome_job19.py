"""Unified outcome compatibility and application-path integration tests."""
from __future__ import annotations
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from intentshell.rescue.outcome import (
    AWAITING_APPROVAL, EXECUTED_UNVERIFIED, FAILED, PARTIAL, PLANNED,
    ROLLED_BACK, PARTIAL_ROLLBACK, VERIFICATION_FAILED, VERIFIED,
    execution_outcome, from_legacy, rollback_outcome, verification_outcome,
)


def test_execution_contract_distinguishes_pending_dry_run_failure_and_partial():
    assert execution_outcome(plan_id="p", steps=[{"status":"success"}], dry_run=True)["status"] == PLANNED
    assert execution_outcome(plan_id="p", steps=[{"status":"requires_approval"}])["status"] == AWAITING_APPROVAL
    assert execution_outcome(plan_id="p", steps=[{"status":"success"}])["status"] == EXECUTED_UNVERIFIED
    assert execution_outcome(plan_id="p", steps=[{"status":"success"},{"status":"failed"}])["status"] == PARTIAL
    assert execution_outcome(plan_id="p", steps=[{"status":"failed"}])["status"] == FAILED


def test_verification_requires_positive_evidence_and_rollback_is_aggregate():
    base = execution_outcome(plan_id="p", steps=[{"status":"success"}])
    passed = verification_outcome(base, verified=True, method="fixture", observations=["file exists"])
    assert passed["status"] == VERIFIED and passed["success"] is True
    failed = verification_outcome(base, verified=False, method="fixture", observations=["missing"], error="not found")
    assert failed["status"] == VERIFICATION_FAILED and failed["success"] is False
    assert rollback_outcome(plan_id="p", entries=[{"status":"rolled_back"}])["status"] == ROLLED_BACK
    assert rollback_outcome(plan_id="p", entries=[{"status":"rolled_back"},{"status":"failed"}])["status"] == PARTIAL_ROLLBACK


def test_legacy_records_map_without_mutating_them():
    old = {"success": True, "plan_id": "old", "timestamp": "yesterday"}
    before = json.dumps(old, sort_keys=True)
    adapted = from_legacy(old)
    assert adapted["status"] == EXECUTED_UNVERIFIED
    assert json.dumps(old, sort_keys=True) == before
    verified = from_legacy({"outcome":{"success":True}, "verification":{"verified":True}})
    assert verified["status"] == VERIFIED


def test_incident_attempt_history_preserves_failure_on_later_success(monkeypatch):
    from intentshell.watch import incidents
    rows = [{"id": "abc", "outcome": {"success": False, "detail": "prior timeout"}}]
    monkeypatch.setattr(incidents, "load_incidents", lambda: rows)
    monkeypatch.setattr(incidents, "save_incidents", lambda saved: None)
    contract = execution_outcome(plan_id="p", steps=[{"status":"success"}])
    incidents.record_outcome("abc", True, {"outcome_contract": contract}, state="verifying")
    assert rows[0]["outcome_history"][0]["detail"] == "prior timeout"
    assert rows[0]["outcome_contract"]["status"] == EXECUTED_UNVERIFIED
    assert rows[0]["state"] == "verifying"


def test_actual_executor_emits_shared_contract_for_executed_and_awaiting(tmp_path, monkeypatch):
    monkeypatch.setenv("SOFTSHELL_DATA_DIR", str(tmp_path / "data"))
    from intentshell.rescue.executor import execute
    from intentshell.rescue.planner import PlanStep, RecoveryPlan
    def plan(risk="LOW"):
        step = PlanStep(1, "fixture", "fixture", "true", "true", "user", risk,
                        "completed", "file exists", "none")
        return RecoveryPlan(str(tmp_path / "project"), "fixture", ["issue"], [step], [])
    (tmp_path / "project").mkdir()
    ok = execute(plan(), auto_approve=True)
    assert ok["outcome_contract"]["status"] == EXECUTED_UNVERIFIED
    pending_plan = plan("MEDIUM")
    pending_plan.steps[0].operation = "true"  # harmless test operation; risk remains approval-gated
    pending = execute(pending_plan, auto_approve=False)
    assert pending["outcome_contract"]["status"] == AWAITING_APPROVAL
    assert pending["success"] is False
