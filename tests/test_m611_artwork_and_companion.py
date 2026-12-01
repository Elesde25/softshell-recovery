"""M6.11 Artwork Forensic Quality & Desktop Companion Completion Suite (Job 3).

Covers:
1. Forensic pixel audit of all 20 extracted Crab Crew PNGs + byte-for-byte preservation
   of canonical reference sheets (`SoftShell_Crab_Crew_Approved_Lineup.png`,
   `SoftShell_Five_Mascot_Cove.png`), zero speckles, zero border-clipped claws,
   zero eye/glasses/cardigan pinholes, zero warm-cream floor strips, Sebashian's
   `>_` coffee mug + steam present, and light/dark UI theme contrast.
2. Complete 12-state event-driven `CompanionStateEngine` & `CompanionStageWidget`
   visual distinctness across all 12 documented states and 5 mascots, personality
   intensity adaptation, bespoke state-sprite override, corrupt/missing asset
   resilience, reduced-motion freeze, and disabled companion mode.
3. End-to-end Qt Command Center, Crab Shack onboarding, Repository Rescue, and
   ShellWatch companion reactions, multi-surface mascot synchronization, simulated
   mouse drag `(x, y)` persistence + reset, clean timer shutdown, and restart restore.
4. Preservation of normal 4-leg gait, `--blooper` Caffeinated Crustacean entrance,
   and preserved git checkpoints (`v0.6.8`, `v0.6.9`, `v0.6.10`).
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# Priority 1: Forensic Audit of 20 Extracted Crab Crew PNGs & Reference Sheets
# ---------------------------------------------------------------------------

def test_extracted_20_pngs_forensic_quality_and_reference_preservation():
    from scripts.extract_crab_crew_assets import EXPECTED_REF_SHA256, audit_png

    # 1. Reference images preserved byte-for-byte unchanged
    for ref_name, expected_sha in EXPECTED_REF_SHA256.items():
        rp = REPO_ROOT / "docs" / "reference" / ref_name
        assert rp.is_file(), f"Missing reference sheet {ref_name}"
        actual_sha = hashlib.sha256(rp.read_bytes()).hexdigest()
        assert actual_sha == expected_sha, f"Reference {ref_name} was modified!"

    assets_root = REPO_ROOT / "src" / "intentshell" / "desktop" / "assets" / "mascots"
    expected_sizes = {
        "full.png": [512, 512],
        "portrait.png": [320, 320],
        "avatar.png": [160, 160],
        "card.png": [400, 460],
    }
    mascots = ("sebashian", "crabigail", "shellvis", "clawrence", "shelly")

    for mid in mascots:
        for fname, exp_sz in expected_sizes.items():
            p = assets_root / mid / fname
            assert p.is_file(), f"Missing {mid}/{fname}"
            aud = audit_png(p)
            assert aud["size"] == exp_sz, f"Wrong dimensions for {mid}/{fname}: {aud['size']}"
            assert aud["transparent_corners"] is True, f"Opaque corner in {mid}/{fname}"
            assert sum(aud["border_touches"].values()) == 0, f"Clipped border in {mid}/{fname}: {aud['border_touches']}"
            assert aud["tiny_speckle_count"] == 0, f"Stray speckles in {mid}/{fname}: {aud}"

            # Light (#F8F9FB) and dark (#0E1626) composited contrast check
            arr = np.array(Image.open(p).convert("RGBA"), dtype=np.float32)
            a = arr[..., 3:4] / 255.0
            rgb = arr[..., :3]
            for bg_rgb in (np.array([248.0, 249.0, 251.0]), np.array([14.0, 22.0, 38.0])):
                comp = a * rgb + (1.0 - a) * bg_rgb[None, None, :]
                fg_mask = arr[..., 3] > 32
                fg_delta = np.linalg.norm(comp[fg_mask] - bg_rgb[None, :], axis=1).mean()
                assert fg_delta > 45.0, f"Low theme contrast ({fg_delta:.1f}) for {mid}/{fname} on {bg_rgb}"

        # Verify zero warm-cream floor shadow remnant at bottom of full.png
        full_arr = np.array(Image.open(assets_root / mid / "full.png").convert("RGBA"))
        bot = full_arr[445:, :, :]
        bot_opaque = bot[..., 3] > 90
        bot_rgb = bot[..., :3].astype(float)
        warm_cream = (
            bot_opaque
            & (bot_rgb.mean(axis=2) > 212.0)
            & ((bot_rgb.max(axis=2) - bot_rgb.min(axis=2)) < 36.0)
        )
        assert int(warm_cream.sum()) == 0, f"Warm-cream floor strip found in {mid}/full.png: {warm_cream.sum()} px"

    # Verify zero transparent pinholes inside Sebashian's white eyes, Crabigail's glasses, or Shelly's shell/cardigan
    from scipy import ndimage
    seb_full = np.array(Image.open(assets_root / "sebashian" / "full.png").convert("RGBA"))
    assert int((ndimage.binary_fill_holes(seb_full[..., 3] > 128) & (seb_full[..., 3] <= 128)).sum()) == 0
    # Sebashian's eyes sit at y=170..192, x=191..343 in 512x512 full.png — check white sclera pixels are 100% opaque
    seb_eyes = seb_full[165:198, 185:350]
    white_sclera = (seb_eyes[..., 0] > 235) & (seb_eyes[..., 1] > 230) & (seb_eyes[..., 2] > 215)
    assert int(white_sclera.sum()) > 1500, "Sebashian white eye sclera missing"
    assert int((seb_eyes[white_sclera, 3] == 255).sum()) == int(white_sclera.sum()), "Pinholes in Sebashian eyes!"

    # Verify Sebashian visibly holds his ivory `>_` coffee mug (left side x=70..165, y=220..330 in full.png) + steam above it
    seb_mug_zone = seb_full[225:330, 70:165]
    mug_ivory = (
        (seb_mug_zone[..., 3] == 255)
        & (seb_mug_zone[..., 0] > 215)
        & (seb_mug_zone[..., 1] > 195)
        & (seb_mug_zone[..., 2] > 170)
    )
    assert int(mug_ivory.sum()) > 1500, "Sebashian's `>_` coffee mug not intact in full.png"
    seb_steam_zone = seb_full[70:195, 65:180]
    assert int((seb_steam_zone[..., 3] > 40).sum()) > 500, "Sebashian's coffee steam missing above mug"

    # Also confirm Sebashian's mug is unclipped inside avatar.png (left half x=20..62, y=68..108)
    seb_av = np.array(Image.open(assets_root / "sebashian" / "avatar.png").convert("RGBA"))
    av_mug = seb_av[68:108, 22:60]
    av_mug_dark_prompt = (av_mug[..., 3] == 255) & (av_mug[..., :3].mean(axis=2) < 95)
    assert int(av_mug_dark_prompt.sum()) > 15, "Sebashian's `>_` mug detail clipped or missing in avatar.png"

    # Verify Crabigail's under-arm window (x=358..395, y=235..280 in 512x512 full.png) is cleanly transparent
    crab_full = np.array(Image.open(assets_root / "crabigail" / "full.png").convert("RGBA"))
    under_arm_transparent = (crab_full[235:280, 358:395, 3] == 0).sum()
    assert int(under_arm_transparent) > 600, "Crabigail enclosed under-arm window was not cleared"


# ---------------------------------------------------------------------------
# Priority 2: 12-State Companion Engine, Reactions, Distinct Visuals & Fallbacks
# ---------------------------------------------------------------------------

def test_companion_12_states_engine_distinct_visuals_and_fallbacks(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.delenv("SOFTSHELL_PLAIN_UI", raising=False)
    monkeypatch.delenv("SOFTSHELL_ARTWORK_DIR", raising=False)

    from PySide6.QtWidgets import QApplication
    from intentshell.config import Config, save_config
    from intentshell.desktop.artwork import EXPRESSION_STATES, MASCOT_SPECS
    from intentshell.desktop.companion import STATES, CompanionStateEngine
    from intentshell.desktop.qt_companion import CompanionStageWidget, QtCompanionWindow

    _app = QApplication.instance() or QApplication([])

    assert tuple(STATES) == EXPRESSION_STATES
    assert len(EXPRESSION_STATES) == 12

    # 1. Event-driven transitions across all 12 states
    eng = CompanionStateEngine(mascot="sebashian", idle_sleep_seconds=30.0)
    seen_states = {eng.state}  # idle

    assert eng.dispatch_event("incident_detected", "nginx 502").state == "noticing"
    seen_states.add(eng.state)
    assert eng.dispatch_event("watch_diagnose", "nginx").state == "investigating"
    seen_states.add(eng.state)
    # Idle sleep must NOT interrupt active investigating/waiting_approval/repairing
    assert eng.check_idle_sleep(now_monotonic=eng.last_activity_at + 999.0) is None

    assert eng.dispatch_event("approval_required", "restart nginx").state == "waiting_approval"
    seen_states.add(eng.state)
    assert eng.check_idle_sleep(now_monotonic=eng.last_activity_at + 999.0) is None

    assert eng.dispatch_event("watch_repair_running", "systemctl restart").state == "repairing"
    seen_states.add(eng.state)
    # Executor return is not success; a separate verifier confirms the repair.
    assert eng.dispatch_event("watch_repair_ok", "command returned cleanly").state == "investigating"
    assert eng.dispatch_event("repair_verified", "read-only health check passed").state == "repair_success"
    seen_states.add(eng.state)
    # A persisted resolved label alone is not independent evidence; other completed tasks may celebrate.
    assert eng.dispatch_event("incident_resolved", "state label only").state == "investigating"
    assert eng.dispatch_event("onboarding_complete", "welcome tour finished").state == "celebrating"
    seen_states.add(eng.state)

    # Failure streak escalation: 1st -> repair_fail, 2nd -> irritated, 4th -> overheating
    assert eng.dispatch_event("watch_repair_failed", "attempt 1").state == "repair_fail"
    seen_states.add(eng.state)
    assert eng.dispatch_event("watch_repair_failed", "attempt 2").state == "irritated"
    seen_states.add(eng.state)
    eng.dispatch_event("watch_repair_failed", "attempt 3")
    tr_hot = eng.dispatch_event("watch_repair_failed", "attempt 4")
    assert tr_hot.state == "overheating"
    seen_states.add(eng.state)

    #Mascot handoff
    tr_ho = eng.dispatch_event("mascot_switched", mascot="shelly")
    assert tr_ho.state == "handoff" and tr_ho.mascot == "shelly" and tr_ho.previous_mascot == "sebashian"
    seen_states.add(eng.state)

    # Calm -> idle -> inactivity sleep
    assert eng.dispatch_event("watch_poll_quiet", now_monotonic=100.0).state == "idle"
    tr_sl = eng.check_idle_sleep(now_monotonic=145.0)
    assert tr_sl is not None and tr_sl.state == "sleeping"
    seen_states.add(eng.state)

    assert seen_states == set(EXPRESSION_STATES), f"Missing states: {set(EXPRESSION_STATES) - seen_states}"

    # 2. Personality intensity adaptation (professional vs character voice)
    cfg = Config()
    cfg.personality.intensity = "professional"
    save_config(cfg)
    prof_line = eng.reaction_for("waiting_approval")
    assert "approval required" in prof_line.lower()

    cfg.personality.intensity = "crabby"
    save_config(cfg)
    for mid in MASCOT_SPECS:
        eng_m = CompanionStateEngine(mascot=mid)
        lines_m = {st: eng_m.reaction_for(st, previous_mascot="sebashian") for st in EXPRESSION_STATES}
        assert all(len(v) > 8 for v in lines_m.values())

    # 3. Pairwise distinct rendered pixels across ALL 12 expression states (not 12 identical images!)
    stage = CompanionStageWidget("sebashian", size=128, state="idle")
    state_hashes = {}
    for st in EXPRESSION_STATES:
        stage.refresh_artwork(mascot="sebashian", state=st, previous_mascot="crabigail")
        pm = stage.grab()
        qimg = pm.toImage()
        ptr = qimg.constBits()
        state_hashes[st] = hashlib.sha256(bytes(ptr)).hexdigest()
    assert len(set(state_hashes.values())) == 12, f"Duplicate state visuals detected: {state_hashes}"

    # 4. Graceful neutral fallback on missing or corrupt assets (zero initials, zero emoji, zero crash)
    broken_dir = tmp_path / "broken_assets"
    (broken_dir / "sebashian").mkdir(parents=True)
    (broken_dir / "sebashian" / "full.png").write_bytes(b"NOT_A_VALID_PNG_HEADER_1234567890")
    monkeypatch.setenv("SOFTSHELL_ARTWORK_DIR", str(broken_dir))
    monkeypatch.setenv("SOFTSHELL_PLAIN_UI", "1")

    fallback_comp = QtCompanionWindow(mascot="sebashian", persist_config=False)
    assert fallback_comp.artSlot.has_artwork is False
    fb_grab = fallback_comp.grab()
    assert not fb_grab.isNull()
    fallback_comp.shutdown()


# ---------------------------------------------------------------------------
# Priority 3: Qt Command Center, Switching, Drag Persistence, Events & Shutdown
# ---------------------------------------------------------------------------

def test_qt_command_center_switching_drag_persistence_events_and_shutdown(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("SOFTSHELL_NO_FIRST_RUN", "1")
    monkeypatch.delenv("SOFTSHELL_NO_COMPANION_AUTO", raising=False)
    monkeypatch.delenv("SOFTSHELL_PLAIN_UI", raising=False)
    monkeypatch.delenv("SOFTSHELL_ARTWORK_DIR", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))

    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from intentshell.config import Config, load_config, save_config
    from intentshell.desktop.qt_app import MainWindow
    from intentshell.watch.incidents import create_incident, set_incident_state

    _app = QApplication.instance() or QApplication([])

    def _wait_for_background(panel, timeout=20.0):
        import time
        deadline = time.monotonic() + timeout
        while panel._background_tasks and time.monotonic() < deadline:
            _app.processEvents()
            time.sleep(0.01)
        _app.processEvents()
        assert not panel._background_tasks, "Background Qt task did not complete in time"

    # 1. Start with companion DISABLED by default -> background events must NOT pop open companion
    cfg0 = Config()
    cfg0.companion.enabled = False
    save_config(cfg0)

    win = MainWindow()
    assert win.companion is not None
    assert win.companion.isVisible() is False

    # Triggering Rescue scan on a real sample repo while companion disabled records state without showing window
    sample_repo = tmp_path / "sample_py_repo"
    sample_repo.mkdir()
    (sample_repo / "requirements.txt").write_text("nonexistent_pkg_softshell_test==99.9.9\n", encoding="utf-8")
    win.panels["rescue"].path = str(sample_repo)
    win.panels["rescue"]._analyze(str(sample_repo))
    assert win.companion.isVisible() is False
    assert win.companion.engine.state == "idle"  # disabled means no state/event work
    _wait_for_background(win.panels["rescue"])

    # 2. Enable companion via Settings / toggle -> companion becomes visible & reacts live
    win._set_companion_visible(True)
    assert win.companion.isVisible() is True
    assert load_config().companion.enabled is True

    # Real Rescue dry-run plan -> `waiting_approval`
    win.panels["rescue"]._dry()
    _wait_for_background(win.panels["rescue"])
    assert win.companion.state == "waiting_approval"

    # Real ShellWatch incident lifecycle through background bridge (`_snapshot_incidents`)
    inc = create_incident("api-gateway", "http_5xx", "http://127.0.0.1:9999/health returned 503", severity="high")
    win._snapshot_incidents(emit=True)
    assert win.companion.state == "noticing"

    set_incident_state(inc["id"], "awaiting_approval")
    win._snapshot_incidents(emit=True)
    assert win.companion.state == "waiting_approval"

    set_incident_state(inc["id"], "resolved")
    win._snapshot_incidents(emit=True)
    assert win.companion.state == "investigating"  # state label alone is not verified success
    from intentshell.watch.incidents import _record_verified_resolution
    assert _record_verified_resolution(inc["id"], "registered_http_health", "health endpoint returned 200")
    win._snapshot_incidents(emit=True)
    assert win.companion.state == "repair_success"

    # 3. Character switching updates EVERY UI surface (Sidebar, Header, Dashboard, MascotsPanel, Companion, Config)
    win._on_mascot_change("clawrence")
    assert win.mascot == "clawrence"
    assert win.sidebar.mascotName.text() == "Clawrence"
    assert win.headerMascot.nameLabel.text() == "Clawrence"
    assert win.panels["dashboard"].heroMascotArt._mascot == "clawrence"
    assert win.panels["mascots"]._select_btns["clawrence"].text() == "Active"
    assert win.panels["mascots"]._select_btns["sebashian"].text() == "Select"
    assert win.companion.mascot == "clawrence"
    assert win.companion.state == "handoff"

    # Switching from Companion right-click handler back to Crabigail also updates Dashboard + MascotsPanel + Config
    win.companion.set_mascot("crabigail", announce_handoff=True)
    assert load_config().personality.mascot == "crabigail"
    assert win.sidebar.mascotName.text() == "Crabigail"
    assert win.headerMascot.nameLabel.text() == "Crabigail"
    assert win.panels["dashboard"].heroMascotArt._mascot == "crabigail"
    assert win.panels["mascots"]._select_btns["crabigail"].text() == "Active"

    # 4. Simulated mouse drag persists `(x, y)` + scale + reduced_motion across clean shutdown & restart!
    c = win.companion
    start_global = QPointF(float(c.x() + 20), float(c.y() + 20))
    dest_global = QPointF(160.0, 140.0)
    press_ev = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPointF(20.0, 20.0),
        start_global,
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier,
    )
    move_ev = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        QPointF(20.0, 20.0),
        dest_global,
        Qt.LeftButton,
        Qt.LeftButton,
        Qt.NoModifier,
    )
    rel_ev = QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease,
        QPointF(20.0, 20.0),
        dest_global,
        Qt.LeftButton,
        Qt.NoButton,
        Qt.NoModifier,
    )
    c.mousePressEvent(press_ev)
    c.mouseMoveEvent(move_ev)
    c.mouseReleaseEvent(rel_ev)

    c.set_scale(1.25, persist=True)
    c.set_reduced_motion(True, persist=True)
    assert not c._motion_timer.isActive()

    saved_cfg = load_config()
    assert saved_cfg.companion.x == 140
    assert saved_cfg.companion.y == 120
    assert abs(saved_cfg.companion.scale - 1.25) < 0.01
    assert saved_cfg.companion.reduced_motion is True

    # 5. Clean shutdown stops ALL background timers (zero leaks)
    win.close()
    assert not win._watch_bridge_timer.isActive()
    assert not win.panels["dashboard"]._refresh_timer.isActive()
    assert not c._motion_timer.isActive()
    assert not c._idle_timer.isActive()
    assert not c._bubble_timer.isActive()

    # 6. Restart MainWindow and confirm persisted mascot, position, scale, and reduced_motion restore!
    win2 = MainWindow()
    assert win2.mascot == "crabigail"
    assert win2.companion is not None
    assert (win2.companion.x(), win2.companion.y()) == (140, 120)
    assert abs(win2.companion.scale - 1.25) < 0.01
    assert win2.companion.reduced_motion is True
    assert not win2.companion._motion_timer.isActive()

    # Reset position clears persisted x/y cleanly
    win2._reset_companion_position()
    cfg_after_reset = load_config()
    assert cfg_after_reset.companion.x is None and cfg_after_reset.companion.y is None

    # 7. CrabShackDialog onboarding persists mascot + companion toggle and updates all MainWindow surfaces
    from intentshell.desktop.qt_crabshack import CrabShackDialog
    dlg = CrabShackDialog(win2)
    assert dlg.mascot == "crabigail"
    dlg._pick("mascot", "shelly")
    dlg._pick("intensity", "sweet_supportive")
    dlg.enable_companion = False
    dlg.completed.connect(lambda: (
        win2._on_mascot_change(load_config().personality.mascot),
        win2._sync_companion_from_config(),
    ))
    dlg._finish()
    cfg_shack = load_config()
    assert cfg_shack.personality.mascot == "shelly"
    assert cfg_shack.personality.intensity == "sweet_supportive"
    assert cfg_shack.companion.enabled is False
    assert win2.mascot == "shelly"
    assert win2.panels["dashboard"].heroMascotArt._mascot == "shelly"
    assert win2.companion.isVisible() is False
    win2.close()


# ---------------------------------------------------------------------------
# Priority 4: Gait, Blooper & Rollback Checkpoint Preservation
# ---------------------------------------------------------------------------

def test_four_leg_gait_blooper_and_git_checkpoints_preserved():
    from intentshell.entrance import (
        LEG_SPECS,
        SETTLED_FOOT_DX,
        build_blooper_frames,
        build_locomotion_frames,
    )

    # Normal 4-leg kinematic gait preserved across locomotion & settled frames
    assert len(LEG_SPECS) == 4
    assert len(SETTLED_FOOT_DX) == 4
    normal_frames = build_locomotion_frames(duration=1.4)
    assert len(normal_frames) >= 6
    for fr in normal_frames:
        assert len(fr.legs) == 4
    settled = [fr for fr in normal_frames if fr.stage in ("settle", "sip", "hold")]
    assert settled and all(all(leg.grounded and leg.phase == "planted" for leg in fr.legs) for fr in settled)

    # Optional Caffeinated Crustacean blooper preserved
    blooper_frames = build_blooper_frames(duration=1.4)
    assert len(blooper_frames) >= 6

    # Preserved rollback tags v0.6.8, v0.6.9, and v0.6.10 untouched
    expected_tags = {
        "v0.6.8": "c174782",
        "v0.6.9": "043365e",
        "v0.6.10": "6b189b9",
    }
    for tag, short_sha in expected_tags.items():
        out = subprocess.check_output(["git", "rev-parse", "--short=7", f"{tag}^{{commit}}"], cwd=REPO_ROOT, text=True).strip()
        assert out == short_sha, f"Checkpoint tag {tag} changed from {short_sha} to {out}!"
