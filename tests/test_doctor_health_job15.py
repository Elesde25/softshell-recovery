from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from intentshell import cli
from intentshell.desktop.gui_deps import ToolkitStatus


class _Context:
    def package_manager(self): return "apt"
    def os_release(self): return {"PRETTY_NAME": "Test Linux"}
    def interpreters(self): return {"python3": "/usr/bin/python3"}


class _Learning:
    def stats(self): return {"total": 0, "learned_rules": 0}
    def close(self): pass


def _setup_doctor(monkeypatch, tmp_path, toolkit, *, runtime_ok=True, hook=False):
    monkeypatch.setattr(cli, "Context", _Context)
    monkeypatch.setattr(cli, "load_config", lambda: SimpleNamespace(ai=SimpleNamespace(enabled=False)))
    monkeypatch.setattr(cli, "config_path", lambda: tmp_path / "config.toml")
    monkeypatch.setattr(cli, "data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(cli, "_color", lambda text, code: text)
    monkeypatch.setattr(cli, "_bold", lambda text: text)
    monkeypatch.setattr(cli, "_green", lambda text: text)
    monkeypatch.setattr(cli, "_yellow", lambda text: text)
    monkeypatch.setattr(cli, "_red", lambda text: text)
    monkeypatch.setattr(cli, "_dim", lambda text: text)
    monkeypatch.setattr(cli, "_cyan", lambda text: text)
    monkeypatch.setattr("intentshell.desktop.gui_deps.probe_gui_toolkits", lambda: toolkit)
    import intentshell.runtime as runtime
    monkeypatch.setattr(runtime, "resolve_runtime", lambda: SimpleNamespace(
        ok=runtime_ok, python="/usr/bin/python3" if runtime_ok else None,
        python_version="3.x", install_kind="system", src_dir=None, reason="fixture runtime failure",
        workarounds=[]))
    import intentshell.learning as learning
    monkeypatch.setattr(learning, "LearningStore", _Learning)
    if hook:
        (tmp_path / ".bashrc").write_text("# intentshell hook\n")


def _args(json_mode=False):
    return SimpleNamespace(json=json_mode, ai_probe=False, ai=False, verify_hooks=False,
                           migrate_workarounds=False, restore_workarounds=False,
                           dry_run=False, quiet=False)


@pytest.mark.parametrize("status,expected", [
    (ToolkitStatus(pyside6=True, pyside6_version="6.x", tk=True), "PASS"),
    (ToolkitStatus(pyside6=True, pyside6_version="6.x", tk=False, tk_error="missing tkinter"), "WARNING"),
    (ToolkitStatus(pyside6=False, pyside6_error="No module named 'PySide6'", tk=True), "WARNING"),
    (ToolkitStatus(pyside6=False, pyside6_error="No module named 'PySide6'", tk=False, tk_error="No module named 'tkinter'"), "WARNING"),
    (ToolkitStatus(pyside6=False, pyside6_error="libGL.so.1 missing", pyside6_missing_lib="libGL.so.1", tk=True), "WARNING"),
])
def test_doctor_toolkit_availability_is_optional_health_warning(monkeypatch, tmp_path, capsys, status, expected):
    _setup_doctor(monkeypatch, tmp_path, status, hook=True)
    cli.cmd_doctor(_args())
    output = capsys.readouterr().out
    assert f"Overall health: {expected}" in output
    assert "GUI toolkit:" in output


def test_missing_shell_hook_is_warning_not_configuration_mutation(monkeypatch, tmp_path, capsys):
    status = ToolkitStatus(pyside6=True, pyside6_version="6.x", tk=True)
    _setup_doctor(monkeypatch, tmp_path, status, hook=False)
    cli.cmd_doctor(_args())
    out = capsys.readouterr().out
    assert "No shell hook found" in out
    assert "Overall health: WARNING" in out
    assert not (tmp_path / ".bashrc").exists()
    assert not (tmp_path / ".zshrc").exists()


def test_required_runtime_failure_is_error_and_nonzero(monkeypatch, tmp_path, capsys):
    _setup_doctor(monkeypatch, tmp_path, ToolkitStatus(pyside6=False, tk=False), runtime_ok=False, hook=True)
    with pytest.raises(SystemExit) as raised:
        cli.cmd_doctor(_args())
    assert raised.value.code == 1
    assert "Overall health: ERROR" in capsys.readouterr().out


def test_unverifiable_toolkit_check_is_blocked_and_returns_distinct_code(monkeypatch, tmp_path, capsys):
    status = ToolkitStatus(pyside6=True, pyside6_version="6.x", tk=True)
    _setup_doctor(monkeypatch, tmp_path, status, hook=True)
    monkeypatch.setattr("intentshell.desktop.gui_deps.probe_gui_toolkits",
                        lambda: (_ for _ in ()).throw(RuntimeError("probe fixture failure")))
    with pytest.raises(SystemExit) as raised:
        cli.cmd_doctor(_args(json_mode=True))
    assert raised.value.code == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "BLOCKED" and result["exit_code"] == 2
    assert any(item["severity"] == "BLOCKED" for item in result["checks"])


def test_fatal_runtime_json_reports_error_and_nonzero(monkeypatch, tmp_path, capsys):
    status = ToolkitStatus(pyside6=True, pyside6_version="6.x", tk=True)
    _setup_doctor(monkeypatch, tmp_path, status, runtime_ok=False, hook=True)
    with pytest.raises(SystemExit) as raised:
        cli.cmd_doctor(_args(json_mode=True))
    assert raised.value.code == 1
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "ERROR" and result["exit_code"] == 1
    assert any(item["severity"] == "ERROR" for item in result["checks"])


def test_doctor_json_and_terminal_share_overall_health(monkeypatch, tmp_path, capsys):
    status = ToolkitStatus(pyside6=False, pyside6_error="No module named 'PySide6'", tk=True)
    _setup_doctor(monkeypatch, tmp_path, status, hook=False)
    cli.cmd_doctor(_args())
    terminal = capsys.readouterr().out
    _setup_doctor(monkeypatch, tmp_path, status, hook=False)
    cli.cmd_doctor(_args(json_mode=True))
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "WARNING"
    assert result["success"] is True and result["exit_code"] == 0
    assert "Overall health: WARNING" in terminal
    assert any(check["severity"] == "WARNING" for check in result["checks"])
