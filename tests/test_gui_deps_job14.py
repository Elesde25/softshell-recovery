from __future__ import annotations

import builtins
import types

import pytest

from intentshell.desktop import gui_deps
from intentshell.desktop import app


def _probe(monkeypatch, *, qt="missing", tk="missing"):
    original = builtins.__import__
    pyside = types.SimpleNamespace(__version__="9.9-test")
    widgets = types.SimpleNamespace(QApplication=object)

    def importing(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "PySide6":
            if qt == "missing": raise ModuleNotFoundError("No module named 'PySide6'")
            return pyside
        if name == "PySide6.QtWidgets":
            if qt == "missing": raise ModuleNotFoundError("No module named 'PySide6'")
            if qt == "native": raise ImportError("libGL.so.1: cannot open shared object file")
            return widgets
        if name == "tkinter":
            if tk == "missing": raise ModuleNotFoundError("No module named 'tkinter'")
            return types.SimpleNamespace()
        return original(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", importing)
    return gui_deps.probe_gui_toolkits()


@pytest.mark.parametrize("qt,tk,best,qt_state,tk_state", [
    ("ok", "ok", "pyside6", "available", "available"),
    ("missing", "ok", "tk", "missing_module", "available"),
    ("native", "ok", "tk", "missing_library", "available"),
    ("ok", "missing", "pyside6", "available", "missing_module"),
    ("missing", "missing", "none", "missing_module", "missing_module"),
    ("native", "missing", "none", "missing_library", "missing_module"),
])
def test_independent_toolkit_probe_states(monkeypatch, qt, tk, best, qt_state, tk_state):
    status = _probe(monkeypatch, qt=qt, tk=tk)
    assert status.best == best
    assert status.pyside6_state == qt_state
    assert status.tk_state == tk_state
    assert not (status.best == "none" and (status.pyside6 or status.tk))


def test_native_qt_failure_help_preserves_tk_option(monkeypatch):
    status = _probe(monkeypatch, qt="native", tk="ok")
    message = gui_deps.gui_dependency_help(status)
    assert "libGL.so.1" in message
    assert "Tkinter is available" in message
    assert "softshell desktop --toolkit tk" in message


def test_headless_reports_each_toolkit_and_returns_success_if_either_works(monkeypatch, capsys):
    status = _probe(monkeypatch, qt="native", tk="ok")
    monkeypatch.setattr(app, "probe_gui_toolkits", lambda: status)
    assert app._headless_check([]) == 0
    output = capsys.readouterr()
    assert "Qt toolkit unavailable (missing_library)" in output.out
    assert "Tk toolkit available" in output.out
    assert "no usable GUI toolkit" not in output.out.lower()


def test_headless_reports_actionable_failure_when_both_toolkits_missing(monkeypatch, capsys):
    status = _probe(monkeypatch, qt="missing", tk="missing")
    monkeypatch.setattr(app, "probe_gui_toolkits", lambda: status)
    assert app._headless_check([]) == 1
    output = capsys.readouterr()
    assert "no usable gui toolkit" in output.out.lower()
    assert "sudo apt install python3-tk" in output.err
    assert "python3-pyside6.qtwidgets" in output.err


def test_explicit_toolkit_selection_is_not_silently_changed(monkeypatch, capsys):
    qt_missing = _probe(monkeypatch, qt="native", tk="ok")
    monkeypatch.setattr(app, "probe_gui_toolkits", lambda: qt_missing)
    monkeypatch.setattr(app, "_launch_qt", lambda *_: pytest.fail("must not launch/switch to Qt"))
    assert app.main(["--toolkit", "qt"]) == 1
    assert "PySide6 was requested" in capsys.readouterr().err

    monkeypatch.setattr(app, "_launch_tk", lambda *_args, **_kwargs: 17)
    assert app.main(["--toolkit", "tk"]) == 17


def test_headless_explicit_toolkit_is_validated_without_fallback(monkeypatch, capsys):
    status = _probe(monkeypatch, qt="native", tk="ok")
    monkeypatch.setattr(app, "probe_gui_toolkits", lambda: status)
    assert app.main(["--no-gui", "--toolkit", "qt"]) == 1
    assert "Requested toolkit unavailable" in capsys.readouterr().err
    assert app.main(["--no-gui", "--toolkit", "tk"]) == 0
    assert "Requested toolkit available: tk" in capsys.readouterr().out


def test_cli_propagates_desktop_launcher_failure_exit_code(monkeypatch):
    from argparse import Namespace
    from intentshell import cli

    monkeypatch.setenv("SOFTSHELL_NO_REEXEC", "1")
    monkeypatch.setenv("DISPLAY", ":test-display")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setattr(app, "main", lambda _argv: 7)
    args = Namespace(no_gui=False, verify_artwork=False, import_artwork=None,
                     toolkit="auto", companion=False)
    with pytest.raises(SystemExit) as raised:
        cli.cmd_desktop(args)
    assert raised.value.code == 7


def test_auto_fallback_is_announced_not_silent(monkeypatch, capsys):
    status = _probe(monkeypatch, qt="missing", tk="ok")
    monkeypatch.setattr(app, "probe_gui_toolkits", lambda: status)
    monkeypatch.setattr(app, "_launch_tk", lambda *_args, **_kwargs: 0)
    assert app.main([]) == 0
    output = capsys.readouterr()
    assert "Falling back to the Tk interface" in output.err
    assert "Tkinter IS available" in output.err
