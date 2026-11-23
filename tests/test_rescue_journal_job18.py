"""Durability and fail-closed behavior of the Rescue audit journal."""
from __future__ import annotations
import json
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def test_journal_survives_restart_and_updates_atomically(tmp_path, monkeypatch):
    from intentshell.rescue import journal as module
    monkeypatch.setattr(module, "_journal_path", lambda _project=None: tmp_path / "journal.json")
    first = module.Journal("project")
    first.entries = [{"status": "success", "resource": "fixture"}]
    first.save()
    second = module.Journal("project")
    assert second.entries == first.entries
    original = (tmp_path / "journal.json").read_bytes()
    real_replace = module.os.replace
    monkeypatch.setattr(module.os, "replace", lambda *_args: (_ for _ in ()).throw(OSError("simulated interruption")))
    second.entries.append({"status": "failed"})
    with pytest.raises(OSError, match="simulated interruption"):
        second.save()
    assert (tmp_path / "journal.json").read_bytes() == original
    assert not list(tmp_path.glob("*.tmp"))
    monkeypatch.setattr(module.os, "replace", real_replace)
    assert module.Journal("project").entries == first.entries


def test_recovery_marks_inflight_operations_once_without_reexecution(tmp_path, monkeypatch):
    from intentshell.rescue import journal as module
    path = tmp_path / "journal.json"
    monkeypatch.setattr(module, "_journal_path", lambda _project=None: path)
    journal = module.Journal("project")
    journal.append_event({"event_type":"attempt_started", "attempt_id":"a1", "plan_id":"p1"})
    journal.append_event({"event_type":"operation_started", "attempt_id":"a1", "operation_id":"o1",
                          "plan_id":"p1", "operation":"printf safe"})
    restarted = module.Journal("project")
    recovered = restarted.recover_interrupted()
    assert {row["event_type"] for row in recovered} == {"operation_interrupted", "attempt_interrupted"}
    assert all(row["status"] == "interrupted" for row in recovered)
    assert module.Journal("project").recover_interrupted() == []
    assert not any(row.get("event_type") == "operation_completed" for row in module.Journal("project").entries)


def test_corrupt_journal_is_preserved_and_never_treated_as_empty(tmp_path, monkeypatch):
    from intentshell.rescue import journal as module
    path = tmp_path / "journal.json"
    path.write_text("{not valid", encoding="utf-8")
    monkeypatch.setattr(module, "_journal_path", lambda _project=None: path)
    with pytest.raises(RuntimeError, match="preserved"):
        module.Journal("project")
    assert path.read_text(encoding="utf-8") == "{not valid"
