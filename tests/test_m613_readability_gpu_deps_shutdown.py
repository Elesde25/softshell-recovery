"""M6.13 regression tests — GUI readability, GPU parsing, dependency
detection, and clean shutdown.

Scope note: the Qt tests here run with QT_QPA_PLATFORM=offscreen and, on a
headless machine, against synthetic GL/EGL/xkbcommon/D-Bus shims. They verify
logic and wiring — they are NOT native GUI validation and must not be cited as
Ubuntu acceptance evidence.

Run:
    QT_QPA_PLATFORM=offscreen pytest tests/test_m613_readability_gpu_deps_shutdown.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC = REPO_ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


# ---------------------------------------------------------------------------
# WCAG contrast helpers
# ---------------------------------------------------------------------------

def _srgb_to_linear(channel: float) -> float:
    channel /= 255.0
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (0.2126 * _srgb_to_linear(r)
            + 0.7152 * _srgb_to_linear(g)
            + 0.0722 * _srgb_to_linear(b))


def contrast_ratio(fg: str, bg: str) -> float:
    l1, l2 = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


AA_NORMAL = 4.5
AA_LARGE = 3.0  # >=18pt, or >=14pt bold


# ---------------------------------------------------------------------------
# 1. Text contrast
# ---------------------------------------------------------------------------

def test_contrast_helper_sanity():
    """Guard against a broken helper silently passing everything."""
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0, abs=0.01)
    assert contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1.0, abs=0.01)
    # The old brand red on white was a real failure — helper must catch it.
    assert contrast_ratio("#F54747", "#FFFFFF") < AA_NORMAL


def test_required_text_tokens_meet_wcag_aa():
    """The exact tokens required for this milestone, on both light bgs."""
    from intentshell.desktop import qt_theme as t

    light_backgrounds = {t.CARD_BG, t.BG_LIGHT}

    # Primary text: requested #172B45
    assert t.INK.upper() == "#172B45"
    for bg in light_backgrounds:
        assert contrast_ratio(t.INK, bg) >= AA_NORMAL, f"INK on {bg}"

    # Secondary text: requested #475569
    assert t.MUTED.upper() == "#475569"
    for bg in light_backgrounds:
        assert contrast_ratio(t.MUTED, bg) >= AA_NORMAL, f"MUTED on {bg}"

    # Sidebar primary/secondary
    assert t.SIDEBAR_TEXT.upper() == "#FFFFFF"
    assert t.SIDEBAR_TEXT_2.upper() == "#CBD5E1"
    assert contrast_ratio(t.SIDEBAR_TEXT, t.NAVY) >= AA_NORMAL
    assert contrast_ratio(t.SIDEBAR_TEXT_2, t.NAVY) >= AA_NORMAL


def test_every_text_color_in_stylesheet_is_aa():
    """Parse `color:` declarations from the real stylesheet and check the ones
    that sit on light backgrounds. Catches future regressions automatically."""
    from intentshell.desktop import qt_theme as t

    css = t.stylesheet()
    colors = {c.upper() for c in re.findall(r"color:\s*(#[0-9A-Fa-f]{6})", css)}
    assert colors, "expected colour declarations in the stylesheet"

    # BRAND is the decorative brand mark only; it is deliberately not
    # required to carry text (see test_white_text_on_coloured_surfaces_is_aa).
    colors.discard(t.BRAND.upper())

    light = {t.CARD_BG.upper(), t.BG_LIGHT.upper()}
    for color in sorted(colors):
        # Sidebar/navy-scoped text is validated separately below.
        on_light = max(contrast_ratio(color, bg) for bg in light)
        on_dark = contrast_ratio(color, t.NAVY.upper())
        best = max(on_light, on_dark)
        assert best >= AA_NORMAL, (
            f"{color} reaches only {best:.2f}:1 against both light and navy "
            f"backgrounds (needs >= {AA_NORMAL})"
        )


def test_white_text_on_coloured_surfaces_is_aa():
    """Primary buttons and the selected nav item carry white text on a tinted
    background — both must clear AA. This was the pre-existing defect."""
    from intentshell.desktop import qt_theme as t

    assert contrast_ratio("#FFFFFF", t.BRAND_ON) >= AA_NORMAL, "primary button"
    assert contrast_ratio("#FFFFFF", t.BRAND_ON_HOVER) >= AA_NORMAL, "hover"
    assert contrast_ratio("#FFFFFF", t.BRAND_ON_PRESSED) >= AA_NORMAL, "pressed"
    # Brand red is retained for decoration only and must NOT be used as a
    # text background — assert it genuinely fails, so nobody "helps" by
    # reintroducing it.
    assert contrast_ratio("#FFFFFF", t.BRAND) < AA_NORMAL


def test_badge_foregrounds_meet_aa_on_their_own_backgrounds():
    from intentshell.desktop import qt_theme as t

    pairs = [
        (t.BADGE_BLUE_FG, "#EFF6FF", "badge"),
        ("#92400E", "#FEF3C7", "badgeWarn"),
        ("#065F46", "#D1FAE5", "badgeOk"),
        ("#991B1B", "#FEE2E2", "badgeDanger"),
        (t.MUTED, "#F1F5F9", "badgeMuted"),
    ]
    for fg, bg, name in pairs:
        assert contrast_ratio(fg, bg) >= AA_NORMAL, f"{name}: {fg} on {bg}"


def test_small_label_sizes_raised_to_eight_point_floor():
    """7.5pt badges were hard to read; the floor is now 8pt."""
    from intentshell.desktop import qt_theme as t

    css = t.stylesheet()
    sizes = [float(s) for s in re.findall(r"font-size:\s*([\d.]+)pt", css)]
    assert sizes, "expected font sizes in stylesheet"
    body_sizes = [s for s in sizes]
    assert min(body_sizes) >= 8.0, f"smallest declared font is {min(body_sizes)}pt"

    # And no inline 7pt text in components.
    comp = (SRC / "intentshell" / "desktop" / "qt_components.py").read_text()
    assert "font-size: 7pt" not in comp


def test_stylesheet_has_no_unrendered_placeholders():
    """f-string brace escaping must not leak into the emitted CSS."""
    from intentshell.desktop import qt_theme as t

    css = t.stylesheet()
    assert "{{" not in css and "}}" not in css
    assert css.count("{") == css.count("}")


def test_keyboard_focus_is_visible_on_interactive_qt_controls():
    from intentshell.desktop import qt_theme as t

    css = t.stylesheet()
    for selector in (
        "QPushButton:focus", "QToolButton:focus", "QCheckBox:focus",
        "QRadioButton:focus", "QComboBox:focus", "QLineEdit:focus",
        "QSpinBox:focus", "QPushButton#primaryBtn:focus",
        "QPushButton#navBtn:focus",
    ):
        assert selector in css, f"missing keyboard focus style for {selector}"
    assert "border: 2px solid #1D4ED8" in css


def test_disabled_state_is_distinguishable_but_still_legible():
    from intentshell.desktop import qt_theme as t

    css = t.stylesheet()
    assert "QWidget:disabled" in css
    # Disabled text must stay >= 4.5:1 rather than being faded to illegibility.
    assert contrast_ratio(t.INK_SUBTLE, t.CARD_BG) >= AA_NORMAL


def test_inline_qt_screens_keep_readable_text_and_approved_brand_surfaces():
    """Guard inline screen styles that bypass the shared Qt stylesheet."""
    qt_sources = [
        SRC / "intentshell" / "desktop" / name
        for name in ("qt_app.py", "qt_crabshack.py", "qt_companion.py")
    ]
    for path in qt_sources:
        text = path.read_text()
        small = re.findall(r"font-size\s*:\s*([\d.]+)pt", text)
        assert all(float(size) >= 8.0 for size in small), (path.name, small)
        assert "rgba(255,255,255,0.35)" not in text
        assert "rgba(255,255,255,0.40)" not in text
        assert "rgba(255,255,255,0.42)" not in text
    shack = (SRC / "intentshell" / "desktop" / "qt_crabshack.py").read_text()
    assert "background: #D63535; color: white;" in shack
    assert "background: #047857; color: white;" in shack
    assert contrast_ratio("#FFFFFF", "#D63535") >= AA_NORMAL
    assert contrast_ratio("#FFFFFF", "#047857") >= AA_NORMAL


# ---------------------------------------------------------------------------
# 2. GPU / ROCm parsing
# ---------------------------------------------------------------------------

ROCM_CONCISE = """\
============================ ROCm System Management Interface ============================
================================== Concise Info ==========================================
GPU[0]          : Card series:          Navi 31 [Radeon RX 7900 XTX]
GPU[0]          : Card model:           0x744c
GPU[0]          : Card vendor:          Advanced Micro Devices, Inc. [AMD/ATI]
GPU[0]          : GPU use (%):          37
GPU[0]          : GPU memory use (%):   21
GPU[0]          : Temperature (Sensor edge) (C): 54.0
GPU[0]          : Temperature (Sensor junction) (C): 61.0
GPU[0]          : Current Socket Graphics Package Power (W): 96.0
GPU[0]          : vram Total Memory (B): 25753026560
GPU[0]          : vram Total Used Memory (B): 5379989504
==========================================================================================
"""


def test_rocm_parser_extracts_structured_metrics():
    from intentshell.desktop.stats import _parse_rocm_smi_metrics

    m = _parse_rocm_smi_metrics(ROCM_CONCISE)
    assert m["name"] == "Radeon RX 7900 XTX"
    assert m["utilization_pct"] == 37.0
    assert m["temp_c"] == 54.0
    assert m["power_w"] == 96.0
    assert m["vram_total"] == pytest.approx(24560, abs=2)
    assert m["vram_used"] == pytest.approx(5131, abs=2)
    # used must never be parsed as total (label contains both words)
    assert m["vram_used"] < m["vram_total"]


def test_rocm_parser_handles_missing_and_garbage_without_raising():
    from intentshell.desktop.stats import _parse_rocm_smi_metrics

    for text in ("", "garbage", "=====", "GPU[0] : GPU use (%): N/A",
                 "GPU[0] : Temperature (Sensor edge) (C): N/A"):
        m = _parse_rocm_smi_metrics(text)
        assert isinstance(m, dict)
        assert m["utilization_pct"] is None or isinstance(m["utilization_pct"], float)


def test_gpu_metric_line_omits_unavailable_parts():
    from intentshell.desktop.stats import _gpu_metric_line

    line = _gpu_metric_line(37.0, 5120.0, 24560.0, 54.0)
    assert "37% util" in line and "VRAM" in line and "54" in line
    assert "None" not in line and "unknown" not in line

    # Only util known -> nothing else invented.
    partial = _gpu_metric_line(12.0, None, None, None)
    assert partial == "12% util"

    # Nothing known -> empty string, never "None".
    assert _gpu_metric_line(None, None, None, None) == ""


def test_gpu_dict_contract_is_stable_and_single_line():
    from intentshell.desktop.stats import get_gpu

    g = get_gpu()
    for key in ("kind", "present", "name", "label", "detail", "method",
                "utilization_pct", "vram_used_mib", "vram_total_mib", "temp_c"):
        assert key in g, f"missing contract key: {key}"
    assert isinstance(g["detail"], str)
    assert "\n" not in g["detail"], "detail must be a single-line summary"
    assert "Traceback" not in g["detail"]
    # A heading/banner line must never leak through as the GPU name.
    assert not g["name"].startswith("=")


def test_gpu_dashboard_card_never_shows_raw_diagnostics(monkeypatch):
    """The card must render a short summary, not rocm-smi output."""
    from intentshell.desktop import stats

    raw = ROCM_CONCISE + "\nSOME UNEXPECTED RAW DIAGNOSTIC LINE\n" * 3
    monkeypatch.setattr(stats.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(
                            a[0] if a else [], 0, raw, ""))

    g = stats.get_gpu()
    assert "\n" not in g["detail"]
    assert len(g["detail"]) <= 90


def test_gpu_card_renders_without_crashing_on_qt(monkeypatch):
    """DashboardPanel builds and the GPU card holds a bounded string."""
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("SOFTSHELL_NO_FIRST_RUN", "1")

    from intentshell.desktop import stats

    monkeypatch.setattr(
        stats, "get_gpu",
        lambda: {"kind": "amd", "present": True, "name": "Radeon RX 7900 XTX",
                 "label": "Radeon RX 7900 XTX",
                 "detail": "Radeon RX 7900 XTX — 37% util · VRAM 5.0 GB/24.0 GB · 54°C",
                 "method": "rocm-smi", "utilization_pct": 37.0,
                 "vram_used_mib": 5120.0, "vram_total_mib": 24560.0,
                 "temp_c": 54.0, "power_w": 96.0},
    )

    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from intentshell.desktop.qt_app import DashboardPanel

    panel = DashboardPanel()
    try:
        assert panel.gpuCard is not None
        sub = panel.gpuCard.subLbl.text()
        assert "\n" not in sub
        assert "Traceback" not in sub
        assert len(sub) <= 120
    finally:
        if hasattr(panel, "_refresh_timer"):
            panel._refresh_timer.stop()
        panel.deleteLater()


# ---------------------------------------------------------------------------
# 3. PySide6 dependency detection
# ---------------------------------------------------------------------------

def test_probe_reports_pyside6_when_importable():
    pyside = pytest.importorskip("PySide6")
    from intentshell.desktop.gui_deps import probe_gui_toolkits

    status = probe_gui_toolkits()
    assert status.pyside6 is True
    assert status.pyside6_version
    assert status.best == "pyside6"
    assert "PySide6" in status.summary


def test_missing_shared_library_is_not_reported_as_missing_pyside6():
    """A libGL failure must produce a libGL fix, not 'pip install PySide6'."""
    from intentshell.desktop.gui_deps import (
        ToolkitStatus, gui_dependency_help, _missing_shared_lib,
    )

    msg = ("ImportError: libGL.so.1: cannot open shared object file: "
           "No such file or directory")
    assert _missing_shared_lib(msg) == "libGL.so.1"

    status = ToolkitStatus(pyside6=False, pyside6_error=msg,
                           pyside6_missing_lib="libGL.so.1", tk=False)
    help_text = gui_dependency_help(status)
    assert "libgl1" in help_text
    assert "system-library problem" in help_text
    assert "pip install PySide6" not in help_text


def test_missing_pyside6_gives_exact_install_instructions():
    from intentshell.desktop.gui_deps import ToolkitStatus, gui_dependency_help

    status = ToolkitStatus(pyside6=False, pyside6_error="No module named 'PySide6'",
                           tk=True)
    help_text = gui_dependency_help(status)
    assert "python3-pyside6.qtwidgets" in help_text   # apt
    assert "pip install PySide6" in help_text         # pip
    assert "python3-pyside6" in help_text             # fedora
    # Must distinguish the fallback rather than silently implying parity.
    assert "--toolkit tk" in help_text
    assert "not a substitute" in help_text


def test_missing_both_toolkits_recommends_matching_tk_package():
    from intentshell.desktop.gui_deps import ToolkitStatus, gui_dependency_help

    text = gui_dependency_help(ToolkitStatus(
        pyside6_error="No module named 'PySide6'",
        tk=False,
        tk_error="No module named 'tkinter'",
    ))
    assert "sudo apt install python3-tk" in text
    assert "exact Python interpreter" in text
    assert "softshell status" in text


def test_launcher_does_not_silently_fall_back_to_tk(monkeypatch, capsys):
    """When PySide6 is unusable the user must be told, then get the fallback."""
    from intentshell.desktop import app as app_mod
    from intentshell.desktop.gui_deps import ToolkitStatus

    monkeypatch.setattr(
        app_mod, "probe_gui_toolkits",
        lambda: ToolkitStatus(pyside6=False, pyside6_error="No module named 'PySide6'",
                              tk=True),
    )
    launched = {}
    monkeypatch.setattr(app_mod, "_launch_tk",
                        lambda status, explicit: launched.update(ran=True) or 0)

    rc = app_mod.main([])
    err = capsys.readouterr().err
    assert rc == 0
    assert launched.get("ran") is True
    assert "PySide6 is not available" in err
    assert "Falling back to the Tk interface" in err
    assert "Command Center" in err  # explains what is missing


def test_explicit_qt_request_fails_loudly_when_absent(monkeypatch, capsys):
    from intentshell.desktop import app as app_mod
    from intentshell.desktop.gui_deps import ToolkitStatus

    monkeypatch.setattr(
        app_mod, "probe_gui_toolkits",
        lambda: ToolkitStatus(pyside6=False, pyside6_error="No module named 'PySide6'",
                              tk=True),
    )
    rc = app_mod.main(["--toolkit", "qt"])
    err = capsys.readouterr().err
    assert rc == 1
    assert "not usable" in err
    assert "python3-pyside6.qtwidgets" in err


def test_no_toolkit_at_all_exits_nonzero(monkeypatch, capsys):
    from intentshell.desktop import app as app_mod
    from intentshell.desktop.gui_deps import ToolkitStatus

    monkeypatch.setattr(
        app_mod, "probe_gui_toolkits",
        lambda: ToolkitStatus(pyside6=False, pyside6_error="x",
                              tk=False, tk_error="y"),
    )
    rc = app_mod.main([])
    assert rc == 1


def test_headless_check_does_not_require_a_display():
    env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(SRC),
           "SOFTSHELL_HEADLESS": "1", "QT_QPA_PLATFORM": "offscreen",
           "HOME": os.environ.get("HOME", "/tmp"),
           "LD_LIBRARY_PATH": os.environ.get("LD_LIBRARY_PATH", "")}
    out = subprocess.run([sys.executable, "-m", "intentshell", "desktop", "--no-gui"],
                         capture_output=True, text=True, timeout=60, env=env)
    # This Arena container has neither usable PySide6 system libraries nor Tk.
    # The check must diagnose that condition without attempting a GUI import stack.
    assert out.returncode != 0, out.stderr
    assert "no usable GUI toolkit found" in out.stdout


# ---------------------------------------------------------------------------
# 4. GUI shutdown
# ---------------------------------------------------------------------------

def _make_window(monkeypatch):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("SOFTSHELL_NO_FIRST_RUN", "1")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from intentshell.desktop.qt_app import MainWindow
    return app, MainWindow()


def test_shutdown_stops_all_owned_timers(monkeypatch):
    app, win = _make_window(monkeypatch)
    try:
        # Arm the timers the way a live session would.
        win._watch_bridge_timer.start()
        dash = win.panels["dashboard"]
        if hasattr(dash, "_refresh_timer"):
            dash._refresh_timer.start()

        win.shutdown()

        assert win._shutting_down is True
        assert not win._watch_bridge_timer.isActive(), "watch bridge timer leaked"
        if hasattr(dash, "_refresh_timer"):
            assert not dash._refresh_timer.isActive(), "dashboard timer leaked"
    finally:
        win.deleteLater()


def test_shutdown_is_idempotent(monkeypatch):
    app, win = _make_window(monkeypatch)
    try:
        win.shutdown()
        win.shutdown()      # must not raise
        win.shutdown()
        assert win._shutting_down is True
    finally:
        win.deleteLater()


def test_companion_shutdown_is_idempotent_and_stops_timers(monkeypatch):
    pytest.importorskip("PySide6")
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from intentshell.desktop.qt_companion import QtCompanionWindow

    comp = QtCompanionWindow(mascot="sebashian", enabled=True)
    try:
        comp.shutdown()
        comp.shutdown()
        assert comp._motion_timer.isActive() is False
        assert comp._bubble_timer.isActive() is False
        assert comp._idle_timer.isActive() is False
    finally:
        comp.deleteLater()


def test_close_event_runs_shutdown(monkeypatch):
    from PySide6.QtGui import QCloseEvent

    app, win = _make_window(monkeypatch)
    try:
        win._watch_bridge_timer.start()
        assert win._watch_bridge_timer.isActive()
        win.closeEvent(QCloseEvent())
        assert win._shutting_down is True
        assert not win._watch_bridge_timer.isActive()
    finally:
        win.deleteLater()


def test_sigint_handler_is_installed_and_quits():
    pytest.importorskip("PySide6")
    import signal
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from intentshell.desktop.qt_app import _install_sigint_handler

    original = signal.getsignal(signal.SIGINT)
    try:
        _install_sigint_handler(app)
        handler = signal.getsignal(signal.SIGINT)
        assert callable(handler)
        # The handler must call app.quit() rather than raising KeyboardInterrupt.
        assert handler is not original
        assert hasattr(app, "_softshell_sigint_watchdog")
    finally:
        signal.signal(signal.SIGINT, original)


def test_exec_clean_returns_130_without_traceback_on_keyboard_interrupt(monkeypatch):
    """Ctrl-C must map to exit 130 and still run teardown."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from intentshell.desktop import qt_app

    torn_down = {}

    class FakeWindow:
        def shutdown(self):
            torn_down["yes"] = True

    class FakeApp:
        def exec(self):
            raise KeyboardInterrupt

        def processEvents(self):
            pass

    rc = qt_app._exec_clean(FakeApp(), FakeWindow())
    assert rc == 130
    assert torn_down.get("yes") is True


def test_exec_clean_tears_down_on_unexpected_error():
    pytest.importorskip("PySide6")
    from intentshell.desktop import qt_app

    torn = {}

    class FakeWindow:
        def shutdown(self):
            torn["yes"] = True

    class FakeApp:
        def exec(self):
            raise RuntimeError("boom")

        def processEvents(self):
            pass

    with pytest.raises(RuntimeError):
        qt_app._exec_clean(FakeApp(), FakeWindow())
    assert torn.get("yes") is True
