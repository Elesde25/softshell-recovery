"""Regression tests for 'The Caffeinated Crustacean' blooper entrance,
character-specific arrival gestures, 'Grounds for Concern' achievement,
runtime Easter-egg dispatch, and backup-verified workaround migration.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import pty
import random
import select
import struct
import subprocess
import sys
import time

import pytest

from intentshell.achievements import (
    ACHIEVEMENTS,
    achievements_path,
    is_unlocked,
    load_achievements,
    unlock_achievement,
)
from intentshell.config import Config, MASCOTS, load_config, save_config
from intentshell.desktop.qt_components import MascotBadge
from intentshell.entrance import (
    BLOOPER_ACHIEVEMENT_DESC,
    BLOOPER_ACHIEVEMENT_ID,
    BLOOPER_ACHIEVEMENT_TITLE,
    BLOOPER_DEFAULT_LINE,
    BLOOPER_EVENT_NAME,
    BLOOPER_JRE_LORE,
    BLOOPER_PROFESSIONAL_LINE,
    BLOOPER_SEBASHIAN_SPRITES,
    BLOOPER_SUPPORTIVE_LINE,
    BLOOPER_THEATRICAL_WARNINGS,
    DEFAULT_BLOOPER_PROBABILITY,
    MASCOT_ARRIVAL_GESTURES,
    SPRITES,
    STAGE_END_X,
    TORSO_Y_TOP,
    _format_blooper_header,
    _select_entrance_greeting,
    build_blooper_frames,
    build_locomotion_frames,
    compose_scene_grid,
    should_trigger_blooper,
)
from intentshell.personality.engine import PersonalityEngine
from intentshell.runtime import detect_user_workarounds, migrate_user_workarounds
import fcntl
import termios

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scuttle_in_style import MiniVT100  # noqa: E402


def _set_winsize(fd: int, rows: int, cols: int) -> None:
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_authentic_v066_blooper_sprites_and_jitter_preserved():
    """Verify exact historical v0.6.6 (5f8c3c0) 5-leg sprites & 1px vertical jitter."""
    assert BLOOPER_SEBASHIAN_SPRITES["walk_a"][9:] == [
        ".xx..HHHHHHHHH.MMM.",
        "xx..xx..xx..xx.....",
        "x..xx..xx..xx......",
        "...x...x...x.......",
    ]
    assert BLOOPER_SEBASHIAN_SPRITES["walk_b"][9:] == [
        "..x..HHHHHHHHH.MMM.",
        "...xx..xx..xx..xx..",
        "....xx..xx..xx..xx.",
        ".....x...x...x...x.",
    ]
    for pose, rows in BLOOPER_SEBASHIAN_SPRITES.items():
        assert len(rows) == 13, f"blooper {pose} height != 13"
        for row in rows:
            assert len(row) == 19, f"blooper {pose} width != 19"

    frames = build_blooper_frames(duration=1.5, fps=18)
    walk_frames = [f for f in frames if f.stage == "walk"]
    assert len(walk_frames) >= 8
    y_tops = {f.torso_y_top for f in walk_frames}
    assert y_tops == {TORSO_Y_TOP - 1, TORSO_Y_TOP}, "Blooper walk must preserve 1px vertical jitter"
    assert all(f.blooper_legacy_sprite for f in walk_frames)

    # Settles cleanly into planted -> sip -> greet at STAGE_END_X
    stages = [f.stage for f in frames]
    assert stages.index("planted") > stages.index("walk")
    assert stages.index("sip") > stages.index("planted")
    assert stages.index("greet") > stages.index("sip")
    for f in frames:
        if f.stage in ("planted", "sip", "greet"):
            assert f.crab_x == STAGE_END_X
            assert f.torso_y_top == TORSO_Y_TOP
            assert not f.blooper_legacy_sprite

    # Composing legacy sprite onto cove produces valid 66x24 grid
    g_a = compose_scene_grid(
        mascot="sebashian",
        crab_x=walk_frames[0].crab_x,
        pose="walk_a",
        torso_y_top=walk_frames[0].torso_y_top,
        blooper_legacy_sprite=True,
    )
    g_b = compose_scene_grid(
        mascot="sebashian",
        crab_x=walk_frames[1].crab_x,
        pose="walk_b",
        torso_y_top=walk_frames[1].torso_y_top,
        blooper_legacy_sprite=True,
    )
    assert len(g_a) == 24 and len(g_a[0]) == 66
    assert g_a != g_b


def test_blooper_probability_and_eligibility_controls(monkeypatch):
    """Default 0.1% (1/1000) probability, Sebashian-only, respects reduced motion & intensity."""
    assert DEFAULT_BLOOPER_PROBABILITY == pytest.approx(0.001)
    cfg = Config()
    assert cfg.entrance.blooper_probability == pytest.approx(0.001)
    assert cfg.entrance.blooper_enabled is True

    # Non-Sebashian mascots never trigger blooper, even with force_blooper=True
    for other in ("crabigail", "shellvis", "clawrence", "shelly"):
        assert not should_trigger_blooper(other, True, cfg, force_blooper=True)
        assert not should_trigger_blooper(other, True, cfg, rng=random.Random(0))

    # Disabled animation or reduced motion blocks blooper even with force_blooper=True
    assert not should_trigger_blooper("sebashian", False, cfg, force_blooper=True)
    cfg.companion.reduced_motion = True
    assert not should_trigger_blooper("sebashian", True, cfg, force_blooper=True)
    cfg.companion.reduced_motion = False

    monkeypatch.setenv("SOFTSHELL_REDUCED_MOTION", "1")
    assert not should_trigger_blooper("sebashian", True, cfg, force_blooper=True)
    monkeypatch.delenv("SOFTSHELL_REDUCED_MOTION", raising=False)

    # Preview never randomly triggers blooper unless --blooper (force_blooper=True)
    class _ZeroRng:
        def random(self) -> float:
            return 0.0

    assert not should_trigger_blooper("sebashian", True, cfg, rng=_ZeroRng(), is_preview=True)  # type: ignore[arg-type]
    assert should_trigger_blooper("sebashian", True, cfg, rng=_ZeroRng(), is_preview=False)  # type: ignore[arg-type]
    assert should_trigger_blooper("sebashian", True, cfg, force_blooper=True, is_preview=True)

    # Sweet & Supportive / Professional / disabled personality never randomly trigger blooper
    for non_sarcastic in ("sweet_supportive", "professional"):
        cfg.personality.intensity = non_sarcastic
        assert not should_trigger_blooper("sebashian", True, cfg, rng=_ZeroRng(), is_preview=False)  # type: ignore[arg-type]
    cfg.personality.intensity = "crabby"
    cfg.personality.enabled = False
    assert not should_trigger_blooper("sebashian", True, cfg, rng=_ZeroRng(), is_preview=False)  # type: ignore[arg-type]

    # Normal locomotion remains untouched 4-leg kinematics
    normal_frames = build_locomotion_frames(duration=1.5, fps=18)
    assert all(not f.blooper_legacy_sprite and f.torso_y_top == TORSO_Y_TOP for f in normal_frames)


def test_blooper_greeting_respects_intensity_and_theatrical_labels():
    """Theatrical warnings are explicitly marked fictional; arrival line adapts to intensity."""
    hdr = _format_blooper_header("none", max_cols=100, revealed_warnings=3)
    joined = "\n".join(hdr)
    assert "🎭 FICTIONAL BLOOPER" in joined
    assert BLOOPER_EVENT_NAME in joined
    assert BLOOPER_JRE_LORE in joined
    for w in BLOOPER_THEATRICAL_WARNINGS:
        assert f"🎭 {w}" in joined

    cfg = Config()
    cfg.personality.intensity = "crabby"
    assert _select_entrance_greeting("sebashian", cfg, is_blooper=True) == BLOOPER_DEFAULT_LINE
    cfg.personality.intensity = "professional"
    assert _select_entrance_greeting("sebashian", cfg, is_blooper=True) == BLOOPER_PROFESSIONAL_LINE
    cfg.personality.intensity = "sweet_supportive"
    assert _select_entrance_greeting("sebashian", cfg, is_blooper=True) == BLOOPER_SUPPORTIVE_LINE
    cfg.personality.enabled = False
    assert _select_entrance_greeting("sebashian", cfg, is_blooper=True) == ""


def test_coffee_sipping_exclusive_to_sebashian_and_distinct_mascot_gestures():
    """Coffee mug/espresso/steam pixels belong exclusively to Sebashian; all 5 mascots have distinct arrival gestures."""
    assert set(MASCOT_ARRIVAL_GESTURES.keys()) == set(MASCOTS)
    assert MASCOT_ARRIVAL_GESTURES["sebashian"] == "coffee_sip"

    coffee_tokens = {"e", "M", "m"}
    for mascot in MASCOTS:
        poses = SPRITES[mascot]
        assert poses["sip"] != poses["idle"], f"{mascot} arrival gesture must differ from idle"
        assert poses["sip"][:10] != poses["walk_a"][:10], f"{mascot} arrival gesture must differ from walk_a"
        used_tokens = {ch for rows in poses.values() for row in rows for ch in row}
        if mascot == "sebashian":
            assert coffee_tokens.issubset(used_tokens)
        else:
            assert used_tokens.isdisjoint(coffee_tokens), f"{mascot} must not have coffee tokens"


def test_grounds_for_concern_achievement_and_preview_isolation(tmp_path, monkeypatch):
    """Grounds for Concern unlocks on real blooper runs and never mutates disk in preview mode."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))

    defn = ACHIEVEMENTS[BLOOPER_ACHIEVEMENT_ID]
    assert defn["title"] == BLOOPER_ACHIEVEMENT_TITLE == "Grounds for Concern"
    assert defn["description"] == BLOOPER_ACHIEVEMENT_DESC == "Witness Sebashian experience a Java runtime error."
    assert BLOOPER_JRE_LORE in defn["lore"]

    # Preview mode (persist=False) never writes achievements.json
    newly, _ = unlock_achievement(BLOOPER_ACHIEVEMENT_ID, persist=False, source="preview")
    assert not newly
    assert not achievements_path().exists()
    assert not is_unlocked(BLOOPER_ACHIEVEMENT_ID)

    # Real runtime trigger unlocks once and persists cleanly
    newly, _ = unlock_achievement(BLOOPER_ACHIEVEMENT_ID, persist=True, source="entrance_blooper")
    assert newly
    assert achievements_path().exists()
    assert is_unlocked(BLOOPER_ACHIEVEMENT_ID)

    # Second unlock is idempotent
    newly2, _ = unlock_achievement(BLOOPER_ACHIEVEMENT_ID, persist=True, source="entrance_blooper")
    assert not newly2
    assert BLOOPER_ACHIEVEMENT_ID in load_achievements()


def test_pty_blooper_preview_in_place_zero_drift_and_clean_isolation(tmp_path):
    """Run `softshell entrance preview --blooper` in an 80x24 PTY and verify theatrical header, quote & 0 drift."""
    master_fd, slave_fd = pty.openpty()
    _set_winsize(slave_fd, rows=24, cols=80)

    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    env["TERM"] = "xterm-256color"
    env["COLORTERM"] = "truecolor"
    env["XDG_DATA_HOME"] = str(tmp_path / "data")
    env["XDG_CONFIG_HOME"] = str(tmp_path / "cfg")
    env.pop("NO_COLOR", None)
    env.pop("CI", None)

    proc = subprocess.Popen(
        [sys.executable, "-m", "intentshell", "entrance", "preview", "--blooper", "--duration", "0.65"],
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        env=env,
        close_fds=True,
    )
    os.close(slave_fd)

    chunks = []
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        r, _, _ = select.select([master_fd], [], [], 0.1)
        if r:
            try:
                data = os.read(master_fd, 8192)
                if not data:
                    break
                chunks.append(data)
            except OSError:
                break
        elif proc.poll() is not None:
            break

    proc.wait(timeout=3)
    os.close(master_fd)
    assert proc.returncode == 0

    raw = b"".join(chunks).decode("utf-8", errors="replace")
    vt = MiniVT100(cols=80, rows=24)
    vt.cy = 23
    vt.feed(raw)
    assert vt.cursor_visible is True
    assert vt.scroll_count == 19, f"Expected 19 reserved rows with 0 drift, got {vt.scroll_count}"

    rendered = "\n".join("".join(r).rstrip() for r in vt.screen)
    assert "FICTIONAL BLOOPER" in rendered
    assert "JRE = Java: Excessive. Running: Erratic. Environment: Hostile." in rendered
    assert "[WARNING] Caffeine saturation: 317%" in rendered
    assert "[WARNING] Locomotion driver unstable" in rendered
    assert "[INFO] Switching to emergency scuttle protocol" in rendered
    assert "switch to decaf when you switch to competent" in rendered
    # Preview must not persist achievements
    assert not (tmp_path / "data" / "intentshell" / "achievements.json").exists()


def test_easter_egg_categories_and_non_executing_human_dependency(tmp_path, monkeypatch):
    """Verify approved Java/JDK lines, helpdesk/cybersecurity dispatch, and rendering-only human_dependency."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))

    cfg = Config()
    cfg.personality.mascot = "sebashian"
    cfg.personality.intensity = "extra_salty"
    eng = PersonalityEngine(cfg, seed=7)

    # Approved caffeine / JDK / heritage lines exist in Sebashian's pool
    caff_pool = {it["text"] for it in eng._builtins["sebashian"]["categories"]["caffeinated_crustacean"]}
    assert "I'll switch to decaf when you switch to competent." in caff_pool
    assert "I'm not addicted to caffeine. It's a required dependency." in caff_pool
    assert "My blood type is JDK positive." in caff_pool
    assert "That's not technical debt. That's heritage software." in caff_pool

    # Direct category queries return category-specific lines (not rewritten to 'general')
    hd_texts = {it["text"] for it in eng._builtins["sebashian"]["categories"]["helpdesk"]}
    cy_texts = {it["text"] for it in eng._builtins["sebashian"]["categories"]["cybersecurity"]}
    assert eng.quip("helpdesk") in hd_texts
    assert eng.quip("cybersecurity") in cy_texts

    # Contextual routing for DNS & chmod 777
    assert eng.contextual_quip("permissions", command_line="chmod 777 ~/.ssh/id_rsa") in cy_texts
    assert eng.contextual_quip("path", command_line="resolvectl status eth0") in hd_texts

    # CLI `analyze` never places fictional `human_dependency` text into `corrected`
    save_config(cfg)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    env["XDG_DATA_HOME"] = str(tmp_path / "data")
    env["XDG_CONFIG_HOME"] = str(tmp_path / "cfg")
    for _ in range(6):
        res = subprocess.run(
            [sys.executable, "-m", "intentshell", "analyze", "--mode", "pre", "--", "gti status"],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
        payload = json.loads(res.stdout.strip())
        assert payload["corrected"] == "git status"
        assert "Simulated:" not in payload["corrected"]
        assert "common-sense" not in payload["corrected"]


def test_backup_verified_workaround_migration_and_shelly_badge(tmp_path):
    """Verify safe ~/.bashrc workaround migration keeps a backup and preserves managed block + user content."""
    bashrc = tmp_path / ".bashrc"
    bashrc.write_text(
        "# User personal alias\n"
        "alias ll='ls -la'\n"
        "__intentshell_python() { echo /usr/bin/python3; }\n"
        "# >>> intentshell >>>\n"
        "[ -f /usr/share/softshell/shell/intentshell.bash ] && source /usr/share/softshell/shell/intentshell.bash\n"
        "# <<< intentshell <<<\n",
        encoding="utf-8",
    )
    local_bin = tmp_path / ".local" / "bin"
    local_bin.mkdir(parents=True)
    wrapper = local_bin / "softshell"
    wrapper.write_text("#!/bin/sh\nPYTHONPATH=/usr/share/softshell/src exec /usr/bin/python3 -m intentshell \"$@\"\n")

    findings = detect_user_workarounds(home=tmp_path)
    assert len(findings) == 2

    dry = migrate_user_workarounds(home=tmp_path, dry_run=True)
    assert all(d["status"] == "dry_run" for d in dry)
    assert wrapper.exists()

    applied = migrate_user_workarounds(home=tmp_path, dry_run=False)
    assert any(a["status"] == "migrated" for a in applied)
    assert not wrapper.exists()
    assert list(local_bin.glob("softshell.softshell-migrated-*.bak"))
    backups = list(tmp_path.glob(".bashrc.softshell-backup-*"))
    assert len(backups) == 1

    updated = bashrc.read_text(encoding="utf-8")
    assert "alias ll='ls -la'" in updated
    assert "# [retired by softshell migrate" in updated
    assert "# >>> intentshell >>>" in updated
    assert detect_user_workarounds(home=tmp_path) == []

    # Verify Qt MascotBadge renders Shelly's full display name with zero placeholder initials/emoji under offscreen Qt
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication, QLabel
    _app = QApplication.instance() or QApplication([])
    badge = MascotBadge("shelly")
    labels = [w.text() for w in badge.findChildren(QLabel)]
    assert "Shelly" in labels
    assert "Sh" not in labels
    assert "🦀" not in "".join(labels)
