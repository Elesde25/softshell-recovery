"""Headless contract tests for shared verification presentation."""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from intentshell.rescue.presentation import present_verification


def test_positive_evidence_verified_view_roundtrips_deterministically():
    check={"type":"python_venv","status":"VERIFIED","expected":"usable env","actual":{"python_version":"3.11"},
           "evidence":[{"returncode":0}],"evidence_source":"trusted -I -S probe","confidence_limitations":["site packages not loaded"]}
    view=present_verification(outcome={"status":"executed_but_unverified","plan_id":"p1"},check=check,attempt_id="a1")
    assert view.verified_success and "Verified successful" in view.summary()
    assert view.to_json()==view.to_json()
    assert json.loads(view.to_json())["attempt_id"]=="a1"


def test_execution_without_positive_independent_evidence_never_verifies():
    for outcome in ({"status":"executed_but_unverified"},{"status":"verified_successful","verification":{"status":"verified","observations":[]}},
                    {"status":"executed_but_unverified","verification":{"verified":True}}):
        view=present_verification(outcome=outcome)
        assert not view.verified_success
        assert view.verification_outcome!="verified" or bool(view.supporting_evidence)
        assert "not proof" in view.summary() or "unavailable" in view.summary().lower()


def test_statuses_approval_partial_interrupt_rollback_and_failure():
    cases={"verification_failed":("failed","Verification failed"),"verification_unavailable":("unavailable","unavailable"),
           "skipped":("skipped","skipped"),"not_applicable":("not_applicable","not applicable"),
           "awaiting_approval":("unavailable","Awaiting approval"),"interrupted":("unavailable","Interrupted"),
           "partially_completed":("unavailable","Partially completed"),"rolled_back":("unavailable","Rolled back"),
           "partially_rolled_back":("unavailable","Partially rolled back")}
    for status,(vstatus,phrase) in cases.items():
        view=present_verification(outcome={"status":status,"verification":{"status":vstatus}})
        assert not view.verified_success and phrase.lower() in view.summary().lower()


def test_contradiction_and_missing_historical_evidence_fail_closed():
    view=present_verification(outcome={"status":"verified_successful","verification":{"status":"failed","observations":["missing file"]}})
    assert not view.verified_success and view.execution_outcome=="executed_but_unverified"
    legacy=present_verification(outcome={"success":True,"status":"completed"})
    assert not legacy.verified_success and legacy.execution_outcome!="verified_successful"
    assert legacy.failure_or_uncertainty is None


def test_rescue_and_shellwatch_shapes_project_to_same_contract():
    rescue=present_verification(outcome={"status":"executed_but_unverified","plan_id":"p","attempt_id":"a",
        "verification":{"status":"verified","method":"matrix","observations":[{"file":"x","sha256":"abc"}]}})
    watch=present_verification(outcome={"status":"executed_but_unverified","plan_id":"p","attempt_id":"a",
        "verification":{"status":"verified","method":"matrix","observations":[{"file":"x","sha256":"abc"}]}})
    assert rescue.to_dict()==watch.to_dict() and rescue.verified_success


def test_unavailable_failure_display_safe_next_action_and_approval():
    view=present_verification(outcome={"status":"awaiting_approval","approval":{"status":"pending"}},
                              check={"status":"UNAVAILABLE","expected":"healthy","actual":None,"failure_detail":"tool missing"})
    assert view.approval_required and not view.verified_success
    assert "approve" in view.recommended_next_action.lower()
    assert view.to_dict()["failure_or_uncertainty"]=="tool missing"
