from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path

import pytest

from intentshell.desktop.companion_visuals import (
    EVENT_STATES, STATE_CUES, artwork_provenance, dispatch_event,
    load_approved_tk_artwork, pose_offset,
)


STATES = (
    "idle", "noticing", "investigating", "waiting_approval", "repairing",
    "repair_success", "repair_fail", "irritated", "sleeping", "celebrating",
    "handoff", "overheating",
)


def test_all_twelve_states_have_unique_generated_visual_cues():
    assert set(STATE_CUES) == set(STATES)
    assert len({cue.shape for cue in STATE_CUES.values()}) == 12
    assert len({cue.label for cue in STATE_CUES.values()}) == 12
    assert all(cue.color.startswith("#") and cue.accessibility for cue in STATE_CUES.values())


def test_event_routes_drive_real_state_dispatch_and_reject_unknowns():
    class FakeCompanion:
        state = "idle"
        def set_state(self, state): self.state = state
    companion = FakeCompanion()
    assert set(EVENT_STATES.values()) <= set(STATES)
    for event, state in EVENT_STATES.items():
        assert dispatch_event(companion, event, "fixture")
        assert companion.state == state
    assert not dispatch_event(companion, "unrecognized-event")
    assert not dispatch_event(None, "watch_verified")


def test_transition_pose_is_bounded_and_reduced_motion_is_static():
    for state in STATES:
        for frame in range(4):
            dx, dy = pose_offset(state, frame)
            assert abs(dx) <= 3 and abs(dy) <= 6
            assert pose_offset(state, frame, reduced_motion=True) == (0, 0)
    assert pose_offset("celebrating", 0) != pose_offset("celebrating", 3)


def test_corrupt_state_art_falls_back_to_approved_base_without_claiming_bespoke():
    class Asset:
        def __init__(self, path, slot): self.path, self.resolved_slot = Path(path), slot
    state_art = Asset("state.png", "state:repairing")
    base_art = Asset("full.png", "full")
    calls = []
    def resolver(_mascot, *, state=None, **_kwargs):
        return state_art if state else base_art
    def decode(path):
        calls.append(path)
        if path == "state.png": raise ValueError("corrupt PNG")
        return object()
    photo, keepalive, provenance = load_approved_tk_artwork("sebashian", "repairing", resolver, decode)
    assert photo is keepalive
    assert calls == ["state.png", "full.png"]
    assert provenance == "approved_base_art_with_generated_overlay"
    assert artwork_provenance("state:repairing", "repairing") == "bespoke_state_art"
    assert artwork_provenance("full", "repairing") != "bespoke_state_art"
    from intentshell.desktop.artwork import artwork_status
    status = artwork_status()
    assert status["expression_states_present"] == 0
    assert status["expression_states_expected"] == 60


@pytest.fixture
def companion_module_with_tk_stub(monkeypatch):
    module_name = "intentshell.desktop.companion"
    package = importlib.import_module("intentshell.desktop")
    original_module = sys.modules.get(module_name)
    original_attribute = getattr(package, "companion", None)
    fake_tk = types.ModuleType("tkinter")
    fake_tk.Canvas = type("Canvas", (), {})
    fake_tk.ttk = types.SimpleNamespace()
    monkeypatch.setitem(sys.modules, "tkinter", fake_tk)
    sys.modules.pop(module_name, None)
    module = importlib.import_module(module_name)
    yield module
    if original_module is None:
        sys.modules.pop(module_name, None)
        if hasattr(package, "companion"):
            delattr(package, "companion")
    else:
        sys.modules[module_name] = original_module
        package.companion = original_attribute


def test_transition_timers_are_finite_and_hide_cancels_pending_callbacks(monkeypatch, companion_module_with_tk_stub):
    module = companion_module_with_tk_stub

    class FakeWindow:
        def __init__(self): self.pending = {}; self.cancelled = []; self.destroyed = False; self.next = 0
        def after(self, delay, callback):
            self.next += 1; self.pending[self.next] = callback; return self.next
        def after_cancel(self, key):
            self.cancelled.append(key); self.pending.pop(key, None)
        def destroy(self): self.destroyed = True

    instance = module.CompanionWindow.__new__(module.CompanionWindow)
    instance.win = FakeWindow(); instance.reduced_motion = False; instance.state = "celebrating"
    instance._transition_after_id = None; instance._transition_generation = 0
    rendered = []
    instance._render_state = lambda pose=(0, 0): rendered.append(pose)
    instance._start_transition()
    fake_window = instance.win
    assert rendered == [(0, -6)]
    assert len(fake_window.pending) == 1
    instance.hide()
    assert fake_window.destroyed and instance._transition_after_id is None
    assert fake_window.cancelled


def test_companion_state_updates_and_enabled_mascot_controls(monkeypatch, companion_module_with_tk_stub):
    module = companion_module_with_tk_stub
    from types import SimpleNamespace
    instance = module.CompanionWindow.__new__(module.CompanionWindow)
    instance.enabled = True
    instance.engine = SimpleNamespace(enabled=True, mascot="sebashian", state="idle")
    instance.mascot = "sebashian"
    instance.win = object()
    instance._overheat_after_id = 55
    rendered = []
    instance._render_state = lambda *args, **kwargs: rendered.append("render")
    instance._update_state_label = lambda: None
    instance._start_transition = lambda: rendered.append("transition")
    instance.set_state("repair_success")
    assert instance.state == "repair_success" and instance.engine.state == "repair_success"
    assert instance._overheat_after_id is None
    assert rendered == ["transition"]
    assert instance.set_mascot("shelly") is True
    assert instance.engine.mascot == "shelly" and rendered[-1] == "render"
    assert instance.set_mascot("not-a-mascot") is False
    instance.show = lambda: rendered.append("show")
    instance.hide = lambda: rendered.append("hide")
    instance.set_enabled(False)
    assert instance.enabled is False and instance.engine.enabled is False and rendered[-1] == "hide"
    instance.set_enabled(True)
    assert instance.enabled is True and instance.engine.enabled is True and rendered[-1] == "show"


def test_reduced_motion_transition_does_not_schedule_animation(monkeypatch, companion_module_with_tk_stub):
    module = companion_module_with_tk_stub
    class FakeWindow:
        def after(self, *_): pytest.fail("reduced motion must not schedule animation")
    instance = module.CompanionWindow.__new__(module.CompanionWindow)
    instance.win = FakeWindow(); instance.reduced_motion = True; instance.state = "repair_success"
    instance._transition_after_id = None; instance._transition_generation = 0
    rendered = []
    instance._render_state = lambda pose=(0, 0): rendered.append(pose)
    instance._start_transition()
    assert rendered == [(0, 0)]  # default static pose
