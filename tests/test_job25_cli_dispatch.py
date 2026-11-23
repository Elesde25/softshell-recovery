"""Job 25 guardrails for CLI history/recovery routing and verification semantics."""
from __future__ import annotations
import json
from types import SimpleNamespace
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def test_history_json_common_schema_filters_and_legacy(tmp_path, monkeypatch, capsys):
    from intentshell import config
    from intentshell.rescue.cli import cmd_rescue_history
    base=tmp_path/"rescue"; base.mkdir()
    (base/"journal-legacy.json").write_text(json.dumps([
        {"title":"__plan__","plan_id":"p1","attempt_id":"a1","status":"incomplete","timestamp":"2026-01-02T00:00:00","outcome_contract":{"status":"executed_but_unverified"}},
        {"title":"build","plan_id":"p1","attempt_id":"a1","operation":"compile","step_id":"s1","status":"success","timestamp":"2026-01-02T00:01:00"}
    ]))
    monkeypatch.setattr(config,"data_dir",lambda:tmp_path)
    cmd_rescue_history(SimpleNamespace(target=None,operation="compile",outcome=None,since=None,until=None,limit=20,json=True))
    value=json.loads(capsys.readouterr().out)
    assert value["schema_version"] == 1 and value["read_only"] is True
    assert value["total"] == 1 and len(value["attempts"]) == 1
    assert value["attempts"][0]["legacy"] is False


def test_history_reports_corruption_without_silent_success(tmp_path, monkeypatch, capsys):
    from intentshell import config
    from intentshell.rescue.cli import cmd_rescue_history
    base=tmp_path/"rescue"; base.mkdir(); (base/"journal-bad.json").write_text("{")
    monkeypatch.setattr(config,"data_dir",lambda:tmp_path)
    import pytest
    with pytest.raises(SystemExit) as exc:
        cmd_rescue_history(SimpleNamespace(target=None,json=True))
    assert exc.value.code == 2
    assert "Unable to read repair history" in capsys.readouterr().err


def test_rescue_recovery_dispatch_is_read_only_and_returns_json(tmp_path, monkeypatch, capsys):
    from intentshell.cli import cmd_rescue
    from intentshell.rescue.recovery import assess_recovery
    monkeypatch.setattr("intentshell.rescue.recovery.assess_recovery",lambda path, attempt_id=None:{"read_only":True,"attempt_id":attempt_id,"path":path})
    cmd_rescue(SimpleNamespace(rescue_action="recover",target=str(tmp_path),attempt_id="attempt-x",json=True))
    result=json.loads(capsys.readouterr().out)
    assert result == {"read_only":True,"attempt_id":"attempt-x","path":str(tmp_path)}


def test_generic_verifier_never_executes_user_script(tmp_path):
    from intentshell.rescue.verifier import verify
    marker=tmp_path/"executed"
    (tmp_path/"app.py").write_text(f"open({str(marker)!r}, 'w').write('ran')\n")
    result=verify(tmp_path)
    assert result["success"] is False and result["application_verified"] is False
    assert not marker.exists()
