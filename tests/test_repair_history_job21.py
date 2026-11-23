"""Read-only normalized history query contract and deterministic filters."""
from __future__ import annotations
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from intentshell.rescue.history import query_history


def write_journal(path, entries):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries), encoding="utf-8")


def test_multiple_attempts_retry_interruption_order_filter_and_read_only(tmp_path):
    path = tmp_path / "journal-proj.json"
    entries = [
      {"event_type":"attempt_started", "attempt_id":"a1", "plan_id":"p", "timestamp":"2026-01-01T00:00:00"},
      {"event_type":"operation_started", "attempt_id":"a1", "operation_id":"o1", "operation":"build", "timestamp":"2026-01-01T00:00:01"},
      {"event_type":"operation_completed", "attempt_id":"a1", "operation_id":"o1", "status":"failed", "error":"compile error", "timestamp":"2026-01-01T00:00:02"},
      {"event_type":"attempt_completed", "attempt_id":"a1", "status":"failed", "timestamp":"2026-01-01T00:00:03"},
      {"event_type":"attempt_started", "attempt_id":"a2", "plan_id":"p", "timestamp":"2026-01-02T00:00:00"},
      {"event_type":"operation_started", "attempt_id":"a2", "operation_id":"o2", "operation":"build", "timestamp":"2026-01-02T00:00:01"},
      {"event_type":"operation_completed", "attempt_id":"a2", "operation_id":"o2", "status":"success", "timestamp":"2026-01-02T00:00:02"},
      {"event_type":"verification_completed", "attempt_id":"a2", "verification":{"status":"verified", "method":"fixture", "observations":["artifact exists"]}, "timestamp":"2026-01-02T00:00:03"},
    ]
    write_journal(path, entries)
    before = path.read_bytes(); mtime = path.stat().st_mtime_ns
    result = query_history(base_dir=tmp_path, operation="build")
    assert [row["attempt_id"] for row in result["attempts"]] == ["a1", "a2"]
    assert result["attempts"][0]["status"] == "failed"
    assert result["attempts"][1]["status"] == "verified_successful"
    assert result["attempts"][1]["verification"]["observations"] == ["artifact exists"]
    filtered = query_history(base_dir=tmp_path, outcome="verified", since="2026-01-02T00:00:00")
    assert [row["attempt_id"] for row in filtered["attempts"]] == ["a2"]
    assert path.read_bytes() == before and path.stat().st_mtime_ns == mtime


def test_interrupted_operation_is_projected_without_mutation_and_legacy_readable(tmp_path):
    path = tmp_path / "journal-proj.json"
    write_journal(path, [
      {"event_type":"attempt_started", "attempt_id":"crash", "timestamp":"2026-02-01T00:00:00"},
      {"event_type":"operation_started", "attempt_id":"crash", "operation_id":"x", "operation":"safe fixture", "timestamp":"2026-02-01T00:00:01"},
      {"title":"old step", "operation":"legacy op", "step_id":1, "status":"success", "timestamp":"2025-12-01T00:00:00"},
    ])
    before = path.read_bytes()
    result = query_history(base_dir=tmp_path)
    by_id = {item["attempt_id"]: item for item in result["attempts"]}
    assert by_id["crash"]["status"] == "interrupted"
    assert by_id["crash"]["operations"][0]["status"] == "interrupted"
    assert by_id[next(k for k in by_id if k.startswith("legacy:"))]["status"] == "executed_but_unverified"
    assert path.read_bytes() == before


def test_malformed_history_fails_visibly_without_repair_or_truncation(tmp_path):
    path = tmp_path / "journal-bad.json"
    path.write_text("{invalid", encoding="utf-8")
    with pytest.raises(RuntimeError, match="preserved"):
        query_history(base_dir=tmp_path)
    assert path.read_text(encoding="utf-8") == "{invalid"


def test_cli_json_uses_same_query_result(tmp_path, monkeypatch, capsys):
    from intentshell.rescue import cli
    write_journal(tmp_path / "journal-p.json", [{"title":"__plan__", "plan_id":"p", "attempt_id":"a",
        "status":"incomplete", "timestamp":"2026-03-01T00:00:00", "outcome_contract":{"status":"awaiting_approval"}}])
    monkeypatch.setattr("intentshell.config.data_dir", lambda: tmp_path.parent)
    # explicit global rescue root (data_dir()/rescue)
    (tmp_path.parent / "rescue").mkdir(exist_ok=True)
    (tmp_path / "journal-p.json").replace(tmp_path.parent / "rescue" / "journal-p.json")
    args = SimpleNamespace(target=None, operation=None, outcome=None, since=None, until=None, limit=100, json=True)
    cli.cmd_rescue_history(args)
    output = json.loads(capsys.readouterr().out)
    assert output["read_only"] is True
    assert output["attempts"][0]["status"] == "awaiting_approval"
