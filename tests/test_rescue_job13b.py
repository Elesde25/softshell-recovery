from __future__ import annotations

import json
from pathlib import Path

import pytest

from intentshell.rescue import executor, verifier
from intentshell.rescue.journal import Journal
from intentshell.rescue.planner import PlanStep, RecoveryPlan


def _plan(root: Path, *dirs: str) -> RecoveryPlan:
    return RecoveryPlan(
        repo_path=str(root), repo_name="job13-fixture", problems=[], warnings=[],
        steps=[PlanStep(
            id=i, title=f"Create {name}", problem="fixture", evidence="temporary test",
            operation=f"mkdir -p {name}", privileges="user", risk="SAFE",
            expected_outcome=f"{name} exists", verification=f"check {name}",
            rollback=f"Remove {name}",
        ) for i, name in enumerate(dirs, 1)],
    )


def _use_test_journal(monkeypatch, tmp_path):
    base = tmp_path / "journal-store"
    monkeypatch.setattr("intentshell.config.data_dir", lambda: base)


def test_verify_requires_positive_health_evidence_for_success(tmp_path):
    app = tmp_path / "app.py"
    app.write_text("print('clean exit is not health evidence')\n")
    result = verifier.verify(tmp_path)
    assert result["application_launched"] is None
    assert result["application_verified"] is False
    assert result["checks"]["python_build"]["status"] == "NOT_APPLICABLE"
    assert result["status"] == "incomplete" and result["success"] is False
    assert "were not executed" in result["details"][0]


def test_generic_verification_never_launches_project_scripts(tmp_path, monkeypatch):
    (tmp_path / "app.py").write_text("print('must not execute')\n")
    calls = []
    import subprocess
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: calls.append((a,k)))
    result = verifier.verify(tmp_path)
    assert result["application_launched"] is None
    assert result["application_verified"] is False
    assert result["success"] is False
    assert calls == []


def test_rollback_partial_keeps_unproven_resource_and_reports_step(tmp_path, monkeypatch):
    _use_test_journal(monkeypatch, tmp_path)
    project = tmp_path / "project"
    project.mkdir()
    plan = _plan(project, ".venv-rescue", "node_modules")
    executed = executor.execute(plan, auto_approve=True)
    assert executed["success"]
    marker = project / "node_modules" / ".softshell-rescue-created.json"
    marker.unlink()

    result = executor.rollback(plan)
    assert result["success"] is False and result["partial"] is True
    assert (project / ".venv-rescue").exists() is False
    assert (project / "node_modules").exists()
    rejected = next(item for item in result["rolled_back"] if item["step"] == 2)
    assert rejected["status"] == "skipped" and "step" in rejected["error"]
    journal = Journal(project)
    assert [entry["status"] for entry in journal.entries if entry.get("title") == "Rollback: Create node_modules"] == ["skipped"]


def test_rollback_failure_is_attributed_and_retry_preserves_both_attempts(tmp_path, monkeypatch):
    _use_test_journal(monkeypatch, tmp_path)
    project = tmp_path / "project"
    project.mkdir()
    plan = _plan(project, ".venv-rescue")
    assert executor.execute(plan, auto_approve=True)["success"]
    real_rmtree = executor.shutil.rmtree

    def fail_once(path, *args, **kwargs):
        raise PermissionError("fixture refusal")

    monkeypatch.setattr(executor.shutil, "rmtree", fail_once)
    failed = executor.rollback(plan)
    assert failed["success"] is False and failed["partial"] is False
    outcome = failed["rolled_back"][0]
    assert outcome["status"] == "failed" and "mkdir -p .venv-rescue" in outcome["error"]
    monkeypatch.setattr(executor.shutil, "rmtree", real_rmtree)
    retried = executor.rollback(plan)
    assert retried["success"] is True
    assert not (project / ".venv-rescue").exists()
    history = [e["status"] for e in Journal(project).entries if e.get("title") == "Rollback: Create .venv-rescue"]
    assert history == ["failed", "rolled_back"]
    # A third attempt is safe and accurately records the already-absent result.
    again = executor.rollback(plan)
    assert again["success"] is True and again["rolled_back"][0]["status"] == "already_absent"
    history = [e["status"] for e in Journal(project).entries if e.get("title") == "Rollback: Create .venv-rescue"]
    assert history == ["failed", "rolled_back", "already_absent"]
