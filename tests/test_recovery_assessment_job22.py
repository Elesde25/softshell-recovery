"""Read-only evidence assessment tests using persisted temporary journals."""
from __future__ import annotations
import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from intentshell.rescue.recovery import assess_recovery


def setup_journal(monkeypatch, tmp_path, entries, attempt="attempt-1", plan_id="plan-1"):
    from intentshell import config
    rescue = tmp_path / "data" / "intentshell" / "rescue"
    monkeypatch.setattr(config, "data_dir", lambda: tmp_path / "data" / "intentshell")
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    safe = str(project.resolve()).replace("/", "_").replace(" ", "_")[:60]
    file = rescue / f"journal-{safe}.json"
    plan = {"repo_path": str(project), "steps":[{"id":1, "operation":"true", "rollback":"none", "verification":"file exists"}]}
    rows = [{"title":"__plan__", "attempt_id":attempt, "plan_id":plan_id, "plan":plan, "status":"incomplete", "timestamp":"2026-01-01T00:00:00"}]
    rows.extend({"attempt_id":attempt, "plan_id":plan_id, **entry} for entry in entries)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(rows), encoding="utf-8")
    return project, file, rows


def test_confirmed_execution_after_interruption_recommends_reverify_read_only(monkeypatch, tmp_path):
    project, file, _ = setup_journal(monkeypatch, tmp_path, [
      {"event_type":"operation_started", "operation_id":"op1", "operation":"true", "timestamp":"2026-01-01T00:00:01"},
      {"event_type":"operation_completed", "operation_id":"op1", "operation":"true", "status":"success", "timestamp":"2026-01-01T00:00:02"},
      {"event_type":"attempt_interrupted", "status":"interrupted", "timestamp":"2026-01-01T00:00:03"},
    ])
    before, mtime = file.read_bytes(), file.stat().st_mtime_ns
    result = assess_recovery(project)
    item = result["attempts"][0]
    assert item["steps"][0]["assessment"] == "completed"
    assert any(rec["action"] == "reverify" for rec in item["recommendations"])
    assert file.read_bytes() == before and file.stat().st_mtime_ns == mtime
    assert assess_recovery(project)["attempts"][0]["assessment_id"] == item["assessment_id"]


def test_missing_and_partial_execution_evidence_is_uncertain_not_success(monkeypatch, tmp_path):
    project, _, _ = setup_journal(monkeypatch, tmp_path, [
      {"event_type":"attempt_started", "status":"running", "timestamp":"2026-01-01T00:00:00"},
    ])
    result = assess_recovery(project)["attempts"][0]
    assert result["steps"][0]["assessment"] == "missing_evidence"
    assert result["steps"][0]["execution_evidence"] is None
    assert result["recommendations"][0]["action"] == "inspect"


def test_failed_and_unavailable_verification_remain_unverified(monkeypatch, tmp_path):
    for verification_status in ("failed", "unavailable"):
        project, _, _ = setup_journal(monkeypatch, tmp_path, [
          {"event_type":"operation_started", "operation_id":"op", "operation":"true"},
          {"event_type":"operation_completed", "operation_id":"op", "operation":"true", "status":"success"},
          {"event_type":"verification_completed", "verification":{"status":verification_status, "observations":["fixture evidence"]}},
        ], attempt=f"a-{verification_status}", plan_id=f"p-{verification_status}")
        result = assess_recovery(project)["attempts"][0]
        assert result["verification"]["status"] == verification_status
        assert result["status"] != "verified_successful"


def test_contradictory_status_reported_and_owner_marker_required_for_rollback(monkeypatch, tmp_path):
    project, file, rows = setup_journal(monkeypatch, tmp_path, [
      {"event_type":"operation_started", "operation_id":"op", "operation":"mkdir .venv-rescue"},
      {"event_type":"operation_completed", "operation_id":"op", "operation":"mkdir .venv-rescue", "status":"success"},
      {"event_type":"operation_completed", "operation_id":"op", "operation":"mkdir .venv-rescue", "status":"failed"},
    ])
    rows[0]["plan"]["steps"][0]["operation"] = "mkdir .venv-rescue"
    rows[0]["plan"]["steps"][0]["rollback"] = "remove .venv-rescue"
    file.write_text(json.dumps(rows))
    (project / ".venv-rescue").mkdir()
    item = assess_recovery(project)["attempts"][0]
    assert item["steps"][0]["contradictions"]
    assert not any(rec["action"] == "rollback_review" for rec in item["recommendations"])
    assert any("ownership is not proven" in rec["reason"] for rec in item["recommendations"])


def test_rollback_review_requires_matching_ownership_marker_and_approval(monkeypatch, tmp_path):
    project, file, rows = setup_journal(monkeypatch, tmp_path, [
      {"event_type":"operation_started", "operation_id":"op", "operation":"mkdir .venv-rescue"},
      {"event_type":"operation_completed", "operation_id":"op", "operation":"mkdir .venv-rescue", "status":"success"},
    ])
    rows[0]["plan"]["steps"][0]["operation"] = "mkdir .venv-rescue"
    rows[0]["plan"]["steps"][0]["rollback"] = "remove .venv-rescue"
    file.write_text(json.dumps(rows))
    target = project / ".venv-rescue"; target.mkdir()
    marker = target / ".softshell-rescue-created.json"
    marker.write_text(json.dumps({"plan_id":"plan-1", "step_id":1, "artifact":str(target)}))
    result = assess_recovery(project)["attempts"][0]
    rec = next(item for item in result["recommendations"] if item["action"] == "rollback_review")
    assert rec["approval_required"] is True


def test_corrupt_journal_is_preserved_visibly(tmp_path, monkeypatch):
    from intentshell import config
    root = tmp_path / "data" / "intentshell"
    monkeypatch.setattr(config, "data_dir", lambda: root)
    project = tmp_path / "project"; project.mkdir()
    safe = str(project.resolve()).replace("/", "_")[:60]
    file = root / "rescue" / f"journal-{safe}.json"
    file.parent.mkdir(parents=True); file.write_text("broken")
    with pytest.raises(RuntimeError, match="preserved"):
        assess_recovery(project)
    assert file.read_text() == "broken"


def test_assessor_does_not_follow_external_artifact_symlink(monkeypatch, tmp_path):
    project, file, rows = setup_journal(monkeypatch, tmp_path, [
      {"event_type":"operation_started", "operation_id":"op", "operation":"create .venv-rescue"},
      {"event_type":"operation_interrupted", "operation_id":"op", "operation":"create .venv-rescue", "status":"interrupted"},
    ])
    rows[0]["plan"]["steps"][0]["operation"] = "create .venv-rescue"
    rows[0]["plan"]["steps"][0]["rollback"] = "remove .venv-rescue"
    file.write_text(json.dumps(rows))
    outside = tmp_path / "outside"; outside.mkdir()
    (project / ".venv-rescue").symlink_to(outside, target_is_directory=True)
    item = assess_recovery(project)["attempts"][0]
    assert any(resource.get("status") == "outside_project" for resource in item["resources"])
    assert not any(rec["action"] == "rollback_review" for rec in item["recommendations"])
