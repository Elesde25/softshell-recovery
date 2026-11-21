from intentshell.terminal import use_colors, notice
import sys, os

def test_use_colors_respects_no_color(monkeypatch):
    monkeypatch.setenv("NO_COLOR", "1")
    assert use_colors() is False
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setenv("INTENTSHELL_NO_COLOR", "1")
    assert use_colors() is False

def test_notice_no_crash(capsys):
    notice("hello test")
    # Should print to stderr
    captured = capsys.readouterr()
    assert "hello test" in captured.err
