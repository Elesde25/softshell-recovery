"""Scuttle in Style — real interactive PTY, ANSI cursor-in-place, & pixel-art tests."""
from __future__ import annotations

import fcntl
import os
import pty
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
from pathlib import Path

import pytest

PROJECT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT / "src"))

from intentshell.config import Config, load_config, save_config
from intentshell.entrance import (
    MASCOT_ENTRANCES,
    PALETTE,
    SCENE_H,
    SCENE_W,
    SPRITES,
    build_animation_schedule,
    compose_scene_grid,
    render_pixel_grid,
    render_static_scene,
)

ANSI_CSI_RE = re.compile(r"\x1b\[(\??[0-9;]*)([A-Za-z])")


class MiniVT100:
    """Minimal VT100/ANSI screen emulator to verify zero-scroll-drift in-place rendering."""

    def __init__(self, cols: int = 80, rows: int = 24):
        self.cols = cols
        self.rows = rows
        self.cx = 0
        self.cy = 0
        self.scroll_count = 0
        self.cursor_visible = True
        self.screen = [[" "] * cols for _ in range(rows)]

    def feed(self, text: str) -> None:
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            if ch == "\x1b" and i + 1 < n and text[i + 1] == "[":
                m = ANSI_CSI_RE.match(text, i)
                if m:
                    params, cmd = m.group(1), m.group(2)
                    if cmd == "A":
                        up = int(params or "1")
                        self.cy = max(0, self.cy - up)
                    elif cmd == "K":
                        for x in range(self.cx, self.cols):
                            self.screen[self.cy][x] = " "
                    elif cmd == "l" and params == "?25":
                        self.cursor_visible = False
                    elif cmd == "h" and params == "?25":
                        self.cursor_visible = True
                    i = m.end()
                    continue
            if ch == "\r":
                self.cx = 0
            elif ch == "\n":
                self.cy += 1
                if self.cy >= self.rows:
                    self.scroll_count += 1
                    self.screen.pop(0)
                    self.screen.append([" "] * self.cols)
                    self.cy = self.rows - 1
            elif ch >= " ":
                if self.cx >= self.cols:
                    # Auto-wrap!
                    self.cx = 0
                    self.cy += 1
                    if self.cy >= self.rows:
                        self.scroll_count += 1
                        self.screen.pop(0)
                        self.screen.append([" "] * self.cols)
                        self.cy = self.rows - 1
                self.screen[self.cy][self.cx] = ch
                self.cx += 1
            i += 1


def _run_in_pty(cmd: list[str], env: dict, cols: int = 80, rows: int = 24, send_after: tuple[float, bytes] | None = None):
    master_fd, slave_fd = pty.openpty()
    winsize = struct.pack("HHHH", rows, cols, 0, 0)
    fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, winsize)
    t0 = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        env=env,
        close_fds=True,
        start_new_session=True,
    )
    os.close(slave_fd)
    chunks: list[tuple[float, bytes]] = []
    sent = False
    while True:
        if send_after is not None and not sent and (time.monotonic() - t0) >= send_after[0]:
            os.write(master_fd, send_after[1])
            sent = True
        r, _, _ = select.select([master_fd], [], [], 0.08)
        if r:
            try:
                data = os.read(master_fd, 65536)
                if not data:
                    break
                chunks.append((time.monotonic() - t0, data))
            except OSError:
                break
        elif proc.poll() is not None:
            break
    proc.wait(timeout=5)
    elapsed = time.monotonic() - t0
    os.close(master_fd)
    return proc.returncode, elapsed, chunks


def test_no_club_symbols_or_generic_crab_only():
    """Palm trees must use real ANSI half-block pixel art, never club symbols (♣)."""
    for mascot in ("sebashian", "crabigail", "shellvis", "clawrence", "shelly"):
        scene = render_static_scene(mascot)
        assert "♣" not in scene
        assert "◭" not in scene
        assert ("▀" in scene) and ("█" in scene or "▄" in scene)


def test_five_distinct_mascot_pixel_sprites_and_alternating_legs():
    """All 5 mascots have distinct walk_a, walk_b, and idle pixel sprites."""
    mascots = ["sebashian", "crabigail", "shellvis", "clawrence", "shelly"]
    idle_grids = {}
    for m in mascots:
        assert m in SPRITES
        assert m in MASCOT_ENTRANCES
        sp = SPRITES[m]
        for pose in ("walk_a", "walk_b", "idle"):
            assert pose in sp
            assert len(sp[pose]) == 13
            assert all(len(r) == 19 for r in sp[pose])
        # Alternating sideways leg rows (rows 10..12) MUST differ between walk_a and walk_b
        assert sp["walk_a"][10:13] != sp["walk_b"][10:13], f"{m} legs do not alternate!"
        idle_grids[m] = compose_scene_grid(m, crab_x=23, pose="idle", wave_phase=0)

    # Every pair of mascots must produce a genuinely distinct pixel grid
    for i, m1 in enumerate(mascots):
        for m2 in mascots[i + 1 :]:
            assert idle_grids[m1] != idle_grids[m2], f"{m1} and {m2} sprites are identical!"


def test_sebashian_signature_coffee_mug_steam_hoodie_and_exhausted_eyes():
    """Sebashian sprite includes coffee mug (W/M/e), rising steam (m), hoodie (H/h), and droopy eyelids (E)."""
    for pose in ("walk_a", "walk_b", "idle"):
        joined = "".join(SPRITES["sebashian"][pose])
        assert "m" in joined, "Missing coffee steam wisps"
        assert "e" in joined and "M" in joined and "W" in joined, "Missing coffee mug + espresso"
        assert "H" in joined and "h" in joined, "Missing black hoodie + drawstrings"
        assert "E" in joined, "Missing exhausted droopy eyelids"
    # Steam wisps animate across walk_a -> walk_b
    assert SPRITES["sebashian"]["walk_a"][0:2] != SPRITES["sebashian"]["walk_b"][0:2]


def test_palm_trees_rocks_and_shoreline_pixels_present():
    """Background cove includes multi-shade palm fronds, trunk+coconuts, rocks, ocean, seafoam, and sand."""
    bg = compose_scene_grid("sebashian", show_mascot=False)
    assert len(bg) == SCENE_H and len(bg[0]) == SCENE_W
    flat = {px for row in bg for px in row if px is not None}
    for key in ("G", "g", "d", "T", "t", "c", "R", "r", "k", "n", "O", "o", "f", "F", "w", "s"):
        assert PALETTE[key] in flat, f"Missing scene element palette color {key}"


def test_sideways_animation_schedule_and_adjustable_duration():
    sched_15 = build_animation_schedule(duration=1.5, fps=18)
    assert 24 <= len(sched_15) <= 30
    xs = [x for x, _, _, _ in sched_15]
    poses = [p for _, p, _, _ in sched_15]
    assert xs[0] < xs[-1]  # walks sideways onto stage
    assert "walk_a" in poses and "walk_b" in poses and poses[-1] == "idle"

    sched_short = build_animation_schedule(duration=0.5, fps=18)
    assert len(sched_short) < len(sched_15)


def test_real_pty_progressive_frames_and_zero_scroll_drift():
    """Verify in a real PTY that frames stream progressively in place without scrolling or line-wrapping."""
    env = {
        **os.environ,
        "PYTHONPATH": str(PROJECT / "src"),
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
    }
    env.pop("CI", None)
    env.pop("SOFTSHELL_NO_ENTRANCE", None)

    rc, elapsed, chunks = _run_in_pty(
        [sys.executable, "-m", "intentshell.entrance", "--preview", "--mascot", "sebashian", "--duration", "1.5"],
        env=env,
        cols=80,
        rows=24,
    )
    assert rc == 0
    # Must take ~1.5s and stream many time-separated chunks (not buffered into 1 dump at exit!)
    assert 1.25 <= elapsed <= 2.3, f"Expected ~1.5s preview duration, got {elapsed:.3f}s"
    distinct_buckets = {round(t, 1) for t, _ in chunks}
    assert len(distinct_buckets) >= 8, f"Output arrived simultaneously instead of progressively: {[round(t,3) for t,_ in chunks]}"

    raw = b"".join(d for _, d in chunks).decode("utf-8", errors="replace")
    assert raw.count("\x1b[14A") >= 15, "Frames did not reposition cursor in place"

    # Emulate on a strict 80x24 VT100 starting at bottom row (row 23) — worst-case scroll boundary!
    vt = MiniVT100(cols=80, rows=24)
    vt.cy = 23
    vt.feed(raw)
    # Starting at bottom row 23, reserving 14 rows scrolls up ONCE (14 lines), and 27 subsequent
    # frames must cause ZERO additional scroll lines!
    assert vt.scroll_count == 14, f"In-place drift detected! Expected 14 initial reserve scrolls, got {vt.scroll_count}"
    assert vt.cursor_visible is True, "Cursor was left hidden (?25l without ?25h)!"
    assert vt.cx == 0, f"Cursor not left at column 0 for PS1: cx={vt.cx}"


def test_real_pty_narrow_terminal_no_wrap_drift():
    """Even in a narrow 48-col terminal split, horizontal cropping prevents wrap drift."""
    env = {
        **os.environ,
        "PYTHONPATH": str(PROJECT / "src"),
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
    }
    env.pop("CI", None)
    rc, _, chunks = _run_in_pty(
        [sys.executable, "-m", "intentshell.entrance", "--preview", "--mascot", "shellvis", "--duration", "0.6"],
        env=env,
        cols=48,
        rows=20,
    )
    assert rc == 0
    raw = b"".join(d for _, d in chunks).decode("utf-8", errors="replace")
    vt = MiniVT100(cols=48, rows=20)
    vt.cy = 19
    vt.feed(raw)
    assert vt.scroll_count == 14
    assert vt.cursor_visible is True


def test_real_pty_immediate_keypress_skip():
    """Pressing any key mid-animation skips immediately and restores cursor."""
    env = {
        **os.environ,
        "PYTHONPATH": str(PROJECT / "src"),
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
    }
    env.pop("CI", None)
    rc, elapsed, chunks = _run_in_pty(
        [sys.executable, "-m", "intentshell.entrance", "--preview", "--mascot", "crabigail", "--duration", "3.0"],
        env=env,
        cols=80,
        rows=24,
        send_after=(0.18, b" "),
    )
    assert rc == 0
    assert elapsed < 0.85, f"Skip took too long ({elapsed:.3f}s vs 3.0s)"
    raw = b"".join(d for _, d in chunks).decode("utf-8", errors="replace")
    assert raw.endswith("\x1b[?25h")
    assert "Crabigail" in raw


def test_real_interactive_bash_prompt_clean_after_entrance():
    """In a real interactive `bash -i` PTY, entrance finishes cleanly BEFORE PS1 renders."""
    with tempfile.TemporaryDirectory() as tmp:
        cfg_dir = Path(tmp) / "intentshell"
        cfg_dir.mkdir(parents=True)
        (cfg_dir / "config.toml").write_text(
            '[personality]\nmascot = "sebashian"\n\n[entrance]\nenabled = true\nanimated = true\nduration = 0.5\n',
            encoding="utf-8",
        )
        rcfile = Path(tmp) / "bashrc"
        rcfile.write_text(
            f'PS1="CLEAN_PS1> "\nsource {PROJECT}/shell/intentshell.bash\n',
            encoding="utf-8",
        )
        env = {
            **os.environ,
            "PYTHONPATH": str(PROJECT / "src"),
            "XDG_CONFIG_HOME": tmp,
            "XDG_DATA_HOME": tmp,
            "TERM": "xterm-256color",
            "COLORTERM": "truecolor",
        }
        env.pop("CI", None)
        env.pop("SOFTSHELL_NO_ENTRANCE", None)

        master_fd, slave_fd = pty.openpty()
        fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        proc = subprocess.Popen(
            ["bash", "--noprofile", "--rcfile", str(rcfile), "-i"],
            stdin=slave_fd,
            stdout=slave_fd,
            stderr=slave_fd,
            env=env,
            close_fds=True,
            start_new_session=True,
        )
        os.close(slave_fd)
        buf = bytearray()
        sent_cmd = False
        t0 = time.monotonic()
        while time.monotonic() - t0 < 4.0:
            r, _, _ = select.select([master_fd], [], [], 0.08)
            if r:
                try:
                    d = os.read(master_fd, 65536)
                    if not d:
                        break
                    buf.extend(d)
                    if not sent_cmd and b"CLEAN_PS1> " in buf:
                        os.write(master_fd, b"echo SHELL_HEALTHY_42\nexit\n")
                        sent_cmd = True
                except OSError:
                    break
            elif proc.poll() is not None:
                break
        proc.wait(timeout=5)
        os.close(master_fd)

        out = buf.decode("utf-8", errors="replace")
        assert "Sebashian" in out
        assert out.find("CLEAN_PS1>") > out.find("Sebashian")
        assert "SHELL_HEALTHY_42" in out


def test_noninteractive_suppression_and_static_fallback():
    """Non-interactive pipes emit zero output; --no-anim and NO_COLOR work cleanly."""
    env = {**os.environ, "PYTHONPATH": str(PROJECT / "src")}
    # 1. Pipe / non-TTY without --force -> completely silent
    p1 = subprocess.run(
        [sys.executable, "-m", "intentshell.entrance"],
        capture_output=True,
        text=True,
        timeout=5,
        env=env,
    )
    assert p1.returncode == 0
    assert p1.stdout == ""

    # 2. Static fallback + NO_COLOR
    env_nc = {**env, "NO_COLOR": "1"}
    p2 = subprocess.run(
        [sys.executable, "-m", "intentshell.entrance", "--mascot", "shelly", "--no-anim", "--force"],
        capture_output=True,
        text=True,
        timeout=5,
        env=env_nc,
    )
    assert p2.returncode == 0
    assert "\x1b[38;" not in p2.stdout
    assert "Shelly" in p2.stdout


def test_entrance_duration_config_roundtrip_preserves_comments():
    with tempfile.TemporaryDirectory() as tmp:
        env_orig = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = tmp
        try:
            cdir = Path(tmp) / "intentshell"
            cdir.mkdir(parents=True)
            cfile = cdir / "config.toml"
            cfile.write_text("# user header comment\n[entrance]\nenabled = false # inline note\n", encoding="utf-8")
            cfg = load_config()
            cfg.entrance.enabled = True
            cfg.entrance.duration = 1.8
            save_config(cfg)
            saved = cfile.read_text(encoding="utf-8")
            assert "# user header comment" in saved
            assert "# inline note" in saved
            reloaded = load_config()
            assert reloaded.entrance.enabled is True
            assert abs(reloaded.entrance.duration - 1.8) < 1e-6
        finally:
            if env_orig is None:
                os.environ.pop("XDG_CONFIG_HOME", None)
            else:
                os.environ["XDG_CONFIG_HOME"] = env_orig


# ---------------------------------------------------------------------------
# v0.6.8 — Alternating Planted-Foot Locomotion & Arrival Timing Tests
# ---------------------------------------------------------------------------

def test_four_distinct_8_connected_walking_legs_two_per_side():
    """Every frame renders 4 distinct 8-connected legs (2 left, 2 right) with no 5th-leg spur."""
    from collections import deque
    from intentshell.entrance import (
        GROUND_Y,
        TORSO_Y_TOP,
        _build_background,
        build_locomotion_frames,
        compose_scene_grid,
    )

    frames = build_locomotion_frames(duration=1.5, fps=18)
    for mascot_id in ("sebashian", "crabigail", "shellvis", "clawrence", "shelly"):
        for fr in frames:
            assert len(fr.legs) == 4
            assert [l.side for l in fr.legs] == ["left", "left", "right", "right"]
            # Strict left-to-right ordering with clear center gap between inner legs
            assert fr.legs[0].foot_world_x < fr.legs[1].foot_world_x
            assert fr.legs[2].foot_world_x < fr.legs[3].foot_world_x
            assert fr.legs[2].hip_world_x - fr.legs[1].hip_world_x >= 4

            bg = _build_background(fr.wave_phase)
            grid = compose_scene_grid(
                mascot_id,
                crab_x=fr.crab_x,
                pose=fr.pose,
                wave_phase=fr.wave_phase,
                leg_states=fr.legs,
            )

            # Extract foreground leg pixels in rows 20..22
            leg_pixels = {
                (x, y)
                for y in range(TORSO_Y_TOP + 10, GROUND_Y + 1)
                for x in range(66)
                if grid[y][x] != bg[y][x]
            }
            assert len(leg_pixels) >= 8, f"{mascot_id} missing leg pixels at frame {fr}"

            # Verify 8-connected components in rows 20..22: exactly 4 distinct legs!
            visited = set()
            components = []
            for px in sorted(leg_pixels):
                if px in visited:
                    continue
                comp = set()
                q = deque([px])
                visited.add(px)
                while q:
                    cx, cy = q.popleft()
                    comp.add((cx, cy))
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            if dx == 0 and dy == 0:
                                continue
                            nb = (cx + dx, cy + dy)
                            if nb in leg_pixels and nb not in visited:
                                visited.add(nb)
                                q.append(nb)
                components.append(comp)

            assert len(components) == 4, (
                f"{mascot_id} @ body_x={fr.body_x:.2f} ({fr.stage}) expected 4 distinct legs, "
                f"got {len(components)}: {components}"
            )

            # Every leg component must attach at y=20 (8-connected to lower torso row y=19)
            mid_x = fr.crab_x + 9
            left_comps = [c for c in components if max(x for x, _ in c) < mid_x]
            right_comps = [c for c in components if min(x for x, _ in c) >= mid_x]
            assert len(left_comps) == 2, f"Expected 2 left legs, got {len(left_comps)}"
            assert len(right_comps) == 2, f"Expected 2 right legs, got {len(right_comps)}"
            for comp in components:
                assert any(y == 20 for _, y in comp), f"Detached floating leg pixel group: {comp}"


def test_alternating_diagonal_pairs_plant_push_lift_reach():
    """Diagonal Pair A (L0, L2) and Pair B (L1, L3) alternate through plant -> push -> lift -> reach."""
    from intentshell.entrance import build_locomotion_frames

    # Sample densely enough (36 fps) to observe every sub-phase cleanly
    frames = build_locomotion_frames(duration=1.6, fps=36)
    walk_frames = [f for f in frames if f.stage == "walk"]
    assert len(walk_frames) >= 24

    for fr in walk_frames:
        l0, l1, l2, l3 = fr.legs
        assert l0.pair == "A" and l2.pair == "A"
        assert l1.pair == "B" and l3.pair == "B"
        # Pair members share exact gait state
        assert l0.grounded == l2.grounded and l0.phase == l2.phase
        assert l1.grounded == l3.grounded and l1.phase == l3.phase
        # Strict diagonal alternation: one pair on sand, the other pair in air!
        assert l0.grounded != l1.grounded

    # Every leg visits plant -> push -> lift -> reach in cyclic order
    valid_next = {
        "plant": {"plant", "push"},
        "push": {"push", "lift"},
        "lift": {"lift", "reach"},
        "reach": {"reach", "plant"},
    }
    for leg_idx in range(4):
        seq = [fr.legs[leg_idx].phase for fr in walk_frames]
        assert {"plant", "push", "lift", "reach"}.issubset(set(seq)), (
            f"Leg {leg_idx} missed gait phases: saw {set(seq)}"
        )
        for prev_p, next_p in zip(seq, seq[1:]):
            assert next_p in valid_next[prev_p], (
                f"Leg {leg_idx} invalid phase transition {prev_p} -> {next_p}"
            )


def test_planted_feet_remain_stationary_on_sand_while_body_advances():
    """Zero sand slip: each grounded foot holds a constant world X on sand while body_x advances."""
    from collections import defaultdict
    from intentshell.entrance import (
        GROUND_Y,
        _build_background,
        build_locomotion_frames,
        compose_scene_grid,
    )

    frames = build_locomotion_frames(duration=1.6, fps=36)
    walk_frames = [f for f in frames if f.stage == "walk"]

    stance_records = defaultdict(list)
    for fr in walk_frames:
        bg = _build_background(fr.wave_phase)
        grid = compose_scene_grid(
            "sebashian",
            crab_x=fr.crab_x,
            pose=fr.pose,
            wave_phase=fr.wave_phase,
            leg_states=fr.legs,
        )
        for leg in fr.legs:
            if leg.grounded:
                assert leg.foot_world_y == GROUND_Y
                # Verify rendered pixel at (foot_world_x, GROUND_Y) is painted on the sand
                assert grid[GROUND_Y][leg.foot_world_x] != bg[GROUND_Y][leg.foot_world_x]
                stance_records[(leg.leg_index, leg.step_index)].append((fr.body_x, leg.foot_world_x))

    multi_frame_stances = [v for v in stance_records.values() if len(v) >= 3]
    assert len(multi_frame_stances) >= 8
    for obs in multi_frame_stances:
        body_xs = [bx for bx, _ in obs]
        foot_xs = {fx for _, fx in obs}
        assert len(foot_xs) == 1, f"Planted foot slipped across sand columns: {obs}"
        assert max(body_xs) > min(body_xs), "Body did not advance during stance"


def test_swing_legs_visibly_lift_off_ground():
    """Returning swing legs lift above GROUND_Y, leaving the sand row untouched underneath."""
    from intentshell.entrance import (
        GROUND_Y,
        _build_background,
        build_locomotion_frames,
        compose_scene_grid,
    )

    frames = build_locomotion_frames(duration=1.5, fps=24)
    walk_frames = [f for f in frames if f.stage == "walk"]
    saw_y20_peak = False

    for fr in walk_frames:
        bg = _build_background(fr.wave_phase)
        grid = compose_scene_grid(
            "sebashian",
            crab_x=fr.crab_x,
            pose=fr.pose,
            wave_phase=fr.wave_phase,
            leg_states=fr.legs,
        )
        grounded_xs = {l.foot_world_x for l in fr.legs if l.grounded}
        for leg in fr.legs:
            if not leg.grounded:
                assert leg.phase in ("lift", "reach")
                assert leg.foot_world_y < GROUND_Y
                if leg.foot_world_y <= 20:
                    saw_y20_peak = True
                if leg.foot_world_x not in grounded_xs:
                    # Sand pixel at GROUND_Y directly under lifted foot must be pure sand!
                    assert grid[GROUND_Y][leg.foot_world_x] == bg[GROUND_Y][leg.foot_world_x]

    assert saw_y20_peak, "Swing legs should reach peak vertical lift clearance (y=20)"


def test_torso_mug_face_claws_and_scenery_preserved():
    """Torso, mug, face, and claws stay rock-stable (zero vertical bounce) and scenery is untouched."""
    from intentshell.entrance import (
        PALETTE,
        TORSO_Y_TOP,
        _build_background,
        build_locomotion_frames,
        compose_scene_grid,
    )

    frames = build_locomotion_frames(duration=1.5, fps=18)
    ref_frame = frames[0]
    ref_grid = compose_scene_grid(
        "sebashian",
        crab_x=ref_frame.crab_x,
        pose="idle",
        wave_phase=ref_frame.wave_phase,
        leg_states=ref_frame.legs,
    )
    ref_bg = _build_background(ref_frame.wave_phase)
    steam_col = PALETTE["m"]

    # Capture Sebashian's upper-body relative pixel map (claws, eyes, scowl, hoodie, coffee mug)
    ref_upper = {}
    for dy in range(10):
        y = TORSO_Y_TOP + dy
        for dx in range(19):
            x = ref_frame.crab_x + dx
            col = ref_grid[y][x]
            if col != ref_bg[y][x] and col != steam_col:
                ref_upper[(dx, dy)] = col

    # Verify coffee mug white porcelain & espresso pixels are present at waist (dx 15..18)
    assert any(dx >= 15 and col == PALETTE["W"] for (dx, _), col in ref_upper.items())
    assert any(dx >= 15 and col == PALETTE["e"] for (dx, _), col in ref_upper.items())

    for fr in frames:
        bg = _build_background(fr.wave_phase)
        grid = compose_scene_grid(
            "sebashian",
            crab_x=fr.crab_x,
            pose=fr.pose,
            wave_phase=fr.wave_phase,
            leg_states=fr.legs,
        )
        # Approved coastal scenery outside the central sandy stage is 100% untouched
        for y in range(10):
            assert grid[y] == bg[y]
        for y in range(24):
            for x in list(range(0, 6)) + list(range(46, 66)):
                assert grid[y][x] == bg[y][x]

        # During walk, planted, and greet stages, upper torso + mug + face + claws never bounce or warp
        if fr.stage in ("walk", "planted", "greet"):
            cur_upper = {
                (dx, dy): grid[TORSO_Y_TOP + dy][fr.crab_x + dx]
                for dy in range(10)
                for dx in range(19)
                if grid[TORSO_Y_TOP + dy][fr.crab_x + dx] != bg[TORSO_Y_TOP + dy][fr.crab_x + dx]
                and grid[TORSO_Y_TOP + dy][fr.crab_x + dx] != steam_col
            }
            assert cur_upper == ref_upper


def test_stride_synchronized_with_travel_speed_and_decoupled_from_duration():
    """Stride length matches horizontal travel per cycle, and gait Hz is invariant across durations."""
    from intentshell.entrance import (
        GAIT_HZ,
        STRIDE_PX,
        WALK_SPEED_PX_S,
        build_locomotion_frames,
    )

    assert abs(WALK_SPEED_PX_S - STRIDE_PX * GAIT_HZ) < 1e-9

    measured_speeds = []
    measured_gait_hz = []
    for dur in (0.95, 1.5, 2.4, 4.0):
        frames = build_locomotion_frames(duration=dur, fps=24)
        walk_frames = [f for f in frames if f.stage == "walk"]
        assert len(walk_frames) >= 6

        dx = walk_frames[-1].body_x - walk_frames[0].body_x
        dt = walk_frames[-1].time_s - walk_frames[0].time_s
        speed = dx / dt
        measured_speeds.append(speed)

        # Verify consecutive stance footholds step by exact STRIDE_PX
        footholds_by_step = {}
        for fr in walk_frames:
            l0 = fr.legs[0]
            if l0.grounded:
                footholds_by_step[l0.step_index] = l0.foot_world_x
        steps = sorted(footholds_by_step)
        for k1, k2 in zip(steps, steps[1:]):
            assert footholds_by_step[k2] - footholds_by_step[k1] == int(round((k2 - k1) * STRIDE_PX))

        # Effective gait frequency = speed / STRIDE_PX
        measured_gait_hz.append(speed / STRIDE_PX)

    for sp in measured_speeds:
        assert abs(sp - WALK_SPEED_PX_S) < 1e-6
    for hz in measured_gait_hz:
        assert abs(hz - GAIT_HZ) < 1e-6


def test_arrival_sequence_all_feet_planted_then_sip_then_greeting():
    """Arrival finishes cleanly: walk -> all 4 feet planted -> brief coffee sip -> greeting."""
    from intentshell.entrance import (
        STAGE_END_X,
        TORSO_Y_TOP,
        _format_greeting_footer,
        build_locomotion_frames,
        compose_scene_grid,
    )

    frames = build_locomotion_frames(duration=1.5, fps=18)
    stage_order = []
    for fr in frames:
        if not stage_order or stage_order[-1] != fr.stage:
            stage_order.append(fr.stage)

    assert stage_order == ["walk", "planted", "sip", "greet"], f"Unexpected stage order: {stage_order}"

    planted_frames = [f for f in frames if f.stage == "planted"]
    sip_frames = [f for f in frames if f.stage == "sip"]
    greet_frames = [f for f in frames if f.stage == "greet"]
    assert len(planted_frames) >= 1
    assert len(sip_frames) >= 2
    assert len(greet_frames) >= 1

    # 1. Planted: stopped at STAGE_END_X, all 4 feet planted on sand, mug lowered, NO greeting yet
    settled_xs = tuple(l.foot_world_x for l in planted_frames[0].legs)
    for fr in planted_frames:
        assert fr.crab_x == STAGE_END_X
        assert fr.pose == "idle"
        assert fr.show_greeting is False
        assert all(l.grounded and l.phase == "planted" for l in fr.legs)
        assert tuple(l.foot_world_x for l in fr.legs) == settled_xs

    # 2. Brief coffee sip: feet stay planted, Sebashian raises mug to mouth, NO greeting yet
    for fr in sip_frames:
        assert fr.crab_x == STAGE_END_X
        assert fr.pose == "sip"
        assert fr.show_greeting is False
        assert all(l.grounded and l.phase == "planted" for l in fr.legs)
        assert tuple(l.foot_world_x for l in fr.legs) == settled_xs

    # Verify mug visibly rises higher during "sip" than during "planted"/"greet"
    g_planted = compose_scene_grid(
        "sebashian", crab_x=STAGE_END_X, pose="idle", wave_phase=0, leg_states=planted_frames[0].legs
    )
    g_sip = compose_scene_grid(
        "sebashian", crab_x=STAGE_END_X, pose="sip", wave_phase=0, leg_states=sip_frames[0].legs
    )
    mug_White = (255, 253, 237)
    top_mug_y_planted = min(
        y for y in range(TORSO_Y_TOP, TORSO_Y_TOP + 10)
        for x in range(STAGE_END_X + 15, STAGE_END_X + 19)
        if g_planted[y][x] == mug_White
    )
    top_mug_y_sip = min(
        y for y in range(TORSO_Y_TOP, TORSO_Y_TOP + 10)
        for x in range(STAGE_END_X + 15, STAGE_END_X + 19)
        if g_sip[y][x] == mug_White
    )
    assert top_mug_y_sip < top_mug_y_planted, "Coffee mug must visibly lift upward during sip stage"

    # Verify greeting text is withheld in footer output during sip and revealed during greet
    quote = "Morning. Coffee's cold. Your PATH isn't."
    footer_sip = "\n".join(
        _format_greeting_footer(
            "sebashian",
            quote,
            color_mode="none",
            show_greeting=sip_frames[0].show_greeting,
        )
    )
    assert quote not in footer_sip

    # 3. Greeting stage: mug lowered, all 4 feet planted, greeting finally spoken!
    for fr in greet_frames:
        assert fr.crab_x == STAGE_END_X
        assert fr.pose == "idle"
        assert fr.show_greeting is True
        assert all(l.grounded and l.phase == "planted" for l in fr.legs)
        assert tuple(l.foot_world_x for l in fr.legs) == settled_xs

    footer_greet = "\n".join(
        _format_greeting_footer(
            "sebashian",
            quote,
            color_mode="none",
            show_greeting=greet_frames[0].show_greeting,
        )
    )
    assert quote in footer_greet

