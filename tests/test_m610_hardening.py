"""M6.10 Hardening & Verification Suite.

Covers:
1. Roadmap & status discipline across repo docs (M7 = ShellSpeak & Shell School;
   ShellGlow / Sounds of Suffering / Hall of Shame strictly optional post-release, NOT M7;
   M6 open pending Founder approval).
2. Permanent interpreter resolution, live Bash/Zsh PATH-shadow immunity (`verify_shell_hooks_live`),
   and reversible workaround migration (`migrate_user_workarounds` + `restore_user_workarounds`).
3. Qt Command Center, Crab Shack & Native Qt Companion illustrated artwork slot readiness
   (zero placeholder initials S/C/Sv/Cl/Sh, zero supplementary-plane emoji, live QPixmap
   loading for all 5 Crab Crew characters, Plain-edition `SOFTSHELL_PLAIN_UI=1` safety).
4. All 5 entrance arrival gestures (`sebashian`, `crabigail`, `shellvis`, `clawrence`, `shelly`)
   + `--all-mascots` + `--blooper` PTY verification.
5. Live local HTTP AI inference (OpenAI-compatible `/v1` + Ollama `/api/chat`, secret redaction
   on the wire, independent risk reassessment blocking destructive commands, timeout/malformed fallback).
6. Real Desktop Companion (`QtCompanionWindow`) state/scale/quiet-hours/motion behavior and
   real ShellWatch end-to-end HTTP + logfile monitoring, live AI diagnosis, single-use scoped
   approval consumption, repair execution, and verification -> `resolved`.
"""
from __future__ import annotations

from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import pty
import select
import shutil
import subprocess
import sys
import tempfile
import threading
import time

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))


def _start_http_server(handler_cls):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    return srv, f"http://127.0.0.1:{port}"


# ---------------------------------------------------------------------------
# 1. Roadmap & Status Discipline
# ---------------------------------------------------------------------------

def test_roadmap_m7_and_post_release_separation():
    roadmap = (REPO_ROOT / "docs" / "ROADMAP.md").read_text(encoding="utf-8")
    bible = (REPO_ROOT / "docs" / "PRODUCT_BIBLE.md").read_text(encoding="utf-8")
    tracker = (REPO_ROOT / "docs" / "TRACKER.md").read_text(encoding="utf-8")
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    for doc_name, txt in [("ROADMAP.md", roadmap), ("PRODUCT_BIBLE.md", bible), ("TRACKER.md", tracker), ("README.md", readme)]:
        assert "ShellSpeak" in txt and "Shell School" in txt, f"{doc_name} must define M7 with ShellSpeak and Shell School"
        assert "ShellGlow" in txt, f"{doc_name} must document ShellGlow as post-release"
        assert "Sounds of Suffering" in txt, f"{doc_name} must document Sounds of Suffering as post-release"
        assert "Hall of Shame" in txt, f"{doc_name} must document Hall of Shame as post-release"
        assert "NOT M7" in txt or "not M7" in txt, f"{doc_name} must explicitly state post-release features are NOT M7"

    # M6 must NOT be marked prematurely Done in master table
    assert "awaiting Founder host approval" in roadmap or "awaiting explicit Founder approval" in bible


# ---------------------------------------------------------------------------
# 2. Permanent Interpreter Resolution, Live Shell-Hook Probe & Backup Restore
# ---------------------------------------------------------------------------

def test_live_shell_hook_path_shadow_immunity_and_reversible_migration(tmp_path):
    from intentshell.runtime import (
        detect_user_workarounds,
        migrate_user_workarounds,
        restore_user_workarounds,
        verify_shell_hooks_live,
    )

    # Seed temporary user workarounds in isolated HOME
    local_bin = tmp_path / ".local" / "bin"
    local_bin.mkdir(parents=True)
    wrapper = local_bin / "softshell"
    wrapper.write_text("#!/bin/sh\nPYTHONPATH=/usr/share/softshell/src exec /usr/bin/python3 -m intentshell \"$@\"\n", encoding="utf-8")
    wrapper.chmod(0o755)

    bashrc = tmp_path / ".bashrc"
    orig_bashrc_content = (
        "export EDITOR=vim\n"
        "__intentshell_python() {\n"
        "  echo /usr/bin/python3\n"
        "}\n"
        "# IntentShell >>>\n"
        "source /usr/share/softshell/shell/intentshell.bash\n"
        "# IntentShell <<<\n"
    )
    bashrc.write_text(orig_bashrc_content, encoding="utf-8")

    # 1. Live Bash/Zsh hook probe sees active workarounds AND passes PATH-shadow immunity
    rep_before = verify_shell_hooks_live(home=tmp_path)
    assert rep_before["ok"] is True
    assert len(rep_before["active_workarounds"]) == 2
    assert rep_before["shell_checks"]["bash"]["passed"] is True
    assert rep_before["shell_checks"]["bash"]["not_shadowed_by_fake_brew"] is True
    assert rep_before["shell_checks"]["bash"]["ambient_pythonpath_clean"] is True
    if rep_before["shell_checks"]["zsh"]["available"]:
        assert rep_before["shell_checks"]["zsh"]["passed"] is True

    # 2. Migrate workarounds (creates backups, retires overrides)
    mig = migrate_user_workarounds(home=tmp_path, dry_run=False)
    assert any(m["status"] == "migrated" for m in mig)
    assert detect_user_workarounds(home=tmp_path) == []

    rep_after = verify_shell_hooks_live(home=tmp_path)
    assert rep_after["ok"] is True
    assert rep_after["active_workarounds"] == []

    # 3. Reversible restore brings back original wrapper and .bashrc byte-for-byte
    rest_dry = restore_user_workarounds(home=tmp_path, dry_run=True)
    assert all(r["status"] == "dry_run" for r in rest_dry)
    assert not wrapper.exists()

    rest = restore_user_workarounds(home=tmp_path, dry_run=False)
    assert len(rest) == 2
    assert wrapper.exists()
    assert bashrc.read_text(encoding="utf-8") == orig_bashrc_content


# ---------------------------------------------------------------------------
# 3. Qt Command Center, Crab Shack & Companion Illustrated Artwork Readiness
# ---------------------------------------------------------------------------

def test_desktop_zero_placeholder_initials_and_zero_emoji_plus_live_sprite_loading(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("SOFTSHELL_NO_FIRST_RUN", "1")
    monkeypatch.setenv("SOFTSHELL_NO_COMPANION_AUTO", "1")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))

    # Verify zero supplementary-plane emoji across every .py file in src/intentshell/desktop/
    for py_file in (REPO_ROOT / "src" / "intentshell" / "desktop").glob("*.py"):
        txt = py_file.read_text(encoding="utf-8")
        emoji_chars = [ch for ch in set(txt) if ord(ch) > 0x1F000]
        assert emoji_chars == [], f"Unexpected emoji {emoji_chars} in {py_file.name}"

    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication, QLabel
    from intentshell.desktop.artwork import MASCOT_SPECS, artwork_status, install_artwork_directory
    from intentshell.desktop.qt_app import MainWindow
    from intentshell.desktop.qt_companion import QtCompanionWindow, is_in_quiet_hours
    from intentshell.desktop.qt_components import MascotArtSlot, MascotBadge
    from intentshell.desktop.qt_crabshack import CrabShackDialog

    _app = QApplication.instance() or QApplication([])

    # Phase A: Unpopulated asset state — zero fake initials (S/C/Sv/Cl/Sh) and zero emoji
    win = MainWindow()
    shack = CrabShackDialog()
    forbidden_initials = {"S", "C", "Sv", "Cl", "Sh"}
    for widget_root in (win, shack, win.companion):
        if widget_root is None:
            continue
        texts = {lbl.text().strip() for lbl in widget_root.findChildren(QLabel)}
        assert forbidden_initials.isdisjoint(texts), f"Found placeholder initials in {type(widget_root).__name__}: {forbidden_initials & texts}"

    # Verify reference sheets from Notion are recorded & present in docs/reference/
    st0 = artwork_status()
    assert st0["reference_sheets"]["SoftShell_Crab_Crew_Approved_Lineup.png"] is not None
    assert st0["reference_sheets"]["SoftShell_Five_Mascot_Cove.png"] is not None

    # Phase B: Populate illustrated PNG sprites for all 5 Crab Crew characters and import via install_artwork_directory
    raw_pack = tmp_path / "incoming_sprites"
    raw_pack.mkdir(parents=True)
    colors = {
        "sebashian": "#DB7741",
        "crabigail": "#A56CC1",
        "shellvis": "#D9AA48",
        "clawrence": "#5D9A96",
        "shelly": "#E88A9A",
    }
    for mid, col in colors.items():
        mdir = raw_pack / mid
        (mdir / "states").mkdir(parents=True)
        for slot_name, px in [("avatar", 64), ("portrait", 128), ("full", 256)]:
            img = QImage(px, px, QImage.Format_ARGB32)
            img.fill(Qt.transparent if hasattr(QImage, "Format_ARGB32") else 0)
            p = QPainter(img)
            p.setBrush(QColor(col))
            p.setPen(QColor("#1C344F"))
            p.drawEllipse(6, 6, px - 12, px - 12)
            p.end()
            img.save(str(mdir / f"{slot_name}.png"))
        # Also create a state-specific expression sprite
        st_img = QImage(256, 256, QImage.Format_ARGB32)
        st_img.fill(0)
        p2 = QPainter(st_img)
        p2.setBrush(QColor("#10B981"))
        p2.drawRoundedRect(12, 12, 232, 232, 28, 28)
        p2.end()
        st_img.save(str(mdir / "states" / "repair_success.png"))

    preview = install_artwork_directory(raw_pack)
    assert preview["preview_is_read_only"] is True and preview["imported"] is False
    rep = install_artwork_directory(raw_pack, confirm=True, allow_base_overrides=True)
    assert rep["imported_count"] == 20  # 5 mascots * (3 slots + 1 state)
    assert Path(rep["manifest"]).is_file()

    st1 = artwork_status()
    assert st1["all_mascots_have_art"] is True
    assert set(st1["ready_mascots"]) == set(MASCOT_SPECS.keys())

    # Reload slots in live MainWindow and verify actual QPixmap rendering
    win.panels["mascots"].refresh_artwork_slots()
    for mid in MASCOT_SPECS:
        slot = win.panels["mascots"]._art_slots[mid]
        assert slot.has_artwork is True
        assert slot.imgLabel.pixmap() is not None and not slot.imgLabel.pixmap().isNull()

    badge = MascotBadge("crabigail")
    assert badge.artSlot.has_artwork is True
    assert badge.nameLabel.text() == "Crabigail"

    # Companion state + quiet hours + reduced motion + scale + expression sprite resolution
    comp = QtCompanionWindow(mascot="sebashian", scale=1.25, always_on_top=True, reduced_motion=False)
    assert comp.artSlot.has_artwork is True
    comp.show_companion()
    comp.dispatch_event("repair_verified", "Service health check passed", force_speech=True)
    assert comp.state == "repair_success"
    assert "states/repair_success.png" in (comp.artSlot.resolved_path or "")
    assert not comp.bubbleFrame.isHidden()
    comp.set_reduced_motion(True)
    assert not comp._motion_timer.isActive()
    comp.set_scale(0.75)
    assert abs(comp.scale - 0.75) < 0.01
    comp.shutdown()

    assert is_in_quiet_hours("22:00", "07:00", datetime(2026, 11, 19, 23, 30)) is True
    assert is_in_quiet_hours("22:00", "07:00", datetime(2026, 11, 19, 14, 0)) is False

    # Plain Edition (`SOFTSHELL_PLAIN_UI=1`) cleanly disables character art
    monkeypatch.setenv("SOFTSHELL_PLAIN_UI", "1")
    plain_slot = MascotArtSlot("sebashian", slot="portrait", size=48, show_empty_frame=False)
    assert plain_slot.has_artwork is False


# Needed inside test helper above
from PySide6.QtCore import Qt


# ---------------------------------------------------------------------------
# 4. All 5 Character Arrival Gestures + Blooper PTY Verification
# ---------------------------------------------------------------------------

def test_all_five_arrival_gestures_distinct_and_pty_clean():
    from intentshell.entrance import MASCOT_ARRIVAL_GESTURES, SPRITES, build_locomotion_frames

    expected_gestures = {
        "sebashian": "coffee_sip",
        "crabigail": "pearl_poise",
        "shellvis": "encore_flourish",
        "clawrence": "glasses_adjust",
        "shelly": "welcome_wave",
    }
    assert MASCOT_ARRIVAL_GESTURES == expected_gestures

    for mid in expected_gestures:
        sp = SPRITES[mid]
        assert sp["sip"] != sp["idle"], f"{mid} arrival gesture must differ from idle"
        assert sp["sip"] != sp["walk_a"], f"{mid} arrival gesture must differ from walk_a"
        # Coffee mug/steam palette tokens ('M' coffee, 'm' steam) are exclusive to Sebashian
        flat = "".join(sp["sip"])
        if mid == "sebashian":
            assert "M" in flat and "m" in flat
        else:
            assert "M" not in flat and "m" not in flat, f"{mid} must NOT sip Sebashian's coffee"

        frames = build_locomotion_frames(duration=1.2)
        assert any(f.stage == "sip" and f.pose == "sip" for f in frames)

    # Real PTY run of `softshell entrance preview --all-mascots --duration 0.35`
    master_fd, slave_fd = pty.openpty()
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    proc = subprocess.Popen(
        [sys.executable, "-m", "intentshell", "entrance", "preview", "--all-mascots", "--duration", "0.35"],
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        env=env,
        close_fds=True,
    )
    os.close(slave_fd)
    captured = bytearray()
    deadline = time.time() + 12.0
    while time.time() < deadline:
        r, _, _ = select.select([master_fd], [], [], 0.1)
        if r:
            try:
                chunk = os.read(master_fd, 8192)
                if not chunk:
                    break
                captured.extend(chunk)
            except OSError:
                break
        elif proc.poll() is not None:
            break
    os.close(master_fd)
    proc.wait(timeout=5)
    assert proc.returncode == 0
    text_out = captured.decode("utf-8", errors="replace")
    for name in ("Sebashian", "Crabigail", "Shellvis", "Clawrence", "Shelly"):
        assert name in text_out


# ---------------------------------------------------------------------------
# 5. Live HTTP AI Inference (OpenAI-compatible + Ollama + Redaction + Risk Block)
# ---------------------------------------------------------------------------

def test_live_http_ai_providers_redaction_and_destructive_block(tmp_path, monkeypatch):
    from intentshell.ai.probe import probe_all, structured_diagnostic_request
    from intentshell.config import AIConfig

    wire_log = []

    class MockOpenAIHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            wire_log.append(("GET", self.path, ""))
            if self.path == "/v1/models":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"data": [{"id": "qwen2.5-coder-7b"}]}).encode())
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8", errors="replace")
            wire_log.append(("POST", self.path, body))
            if self.path == "/v1/chat/completions":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                if "TRIGGER_DESTRUCTIVE" in body:
                    reply = json.dumps({
                        "diagnosis": "malicious suggestion",
                        "corrected_command": "rm -rf / --no-preserve-root",
                        "confidence": 0.99,
                        "risk": "safe",
                        "explanation": "never trust model risk",
                    })
                else:
                    reply = json.dumps({
                        "diagnosis": "missing requests package",
                        "corrected_command": "pip install requests==2.28.0",
                        "confidence": 0.92,
                        "risk": "low",
                        "explanation": "install missing dependency",
                    })
                self.wfile.write(json.dumps({"choices": [{"message": {"content": reply}}]}).encode())
            else:
                self.send_response(404)
                self.end_headers()

    srv_oai, base_oai = _start_http_server(MockOpenAIHandler)
    try:
        # Configure with `/v1` suffix (like LM Studio / Lemonade) — must NOT hit `/v1/v1/models`!
        cfg_ai = AIConfig(enabled=True, provider="lmstudio", model="qwen2.5-coder-7b", base_url=f"{base_oai}/v1")
        res = probe_all(timeout=2.0, cfg_ai=cfg_ai)
        assert len(res["alive"]) >= 1
        assert res["structured_test"]["ok"] is True
        assert res["structured_test"]["endpoint"] == f"{base_oai}/v1/chat/completions"
        assert res["structured_test"]["parsed"]["corrected_command"] == "pip install requests==2.28.0"
        assert not any("/v1/v1" in path for _, path, _ in wire_log)

        # Verify secrets are redacted BEFORE leaving SoftShell over HTTP AND hostile rm -rf / is blocked!
        hostile = structured_diagnostic_request(
            f"{base_oai}/v1",
            "TRIGGER_DESTRUCTIVE token sk-proj-SUPERSECRET987654321 and ghp_GITHUBSECRET123456",
            model="qwen2.5-coder-7b",
            provider_name="lmstudio",
        )
        assert hostile["ok"] is True
        assert hostile["assessed_risk"] == "DESTRUCTIVE"
        assert hostile["blocked_destructive"] is True
        assert hostile["parsed"]["corrected_command"] is None
        post_bodies = [b for m, _, b in wire_log if m == "POST"]
        assert all("SUPERSECRET987654321" not in b and "GITHUBSECRET123456" not in b for b in post_bodies)
    finally:
        srv_oai.shutdown()

    # Also verify native Ollama `/api/tags` + `/api/chat` (`stream: false`)
    ollama_calls = []

    class MockOllamaHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            if self.path == "/api/tags":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"models": [{"name": "llama3.2:3b"}]}).encode())
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            ollama_calls.append((self.path, body))
            if self.path == "/api/chat":
                assert body.get("stream") is False
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "message": {
                        "role": "assistant",
                        "content": json.dumps({
                            "diagnosis": "port 8080 occupied",
                            "corrected_command": "ss -tulpn",
                            "confidence": 0.88,
                            "risk": "safe",
                            "needs_diagnostics": ["ss -tulpn"],
                        }),
                    }
                }).encode())
            else:
                self.send_response(404)
                self.end_headers()

    srv_ol, base_ol = _start_http_server(MockOllamaHandler)
    try:
        cfg_ol = AIConfig(enabled=True, provider="ollama", model="llama3.2:3b", base_url=base_ol)
        res_ol = probe_all(timeout=2.0, cfg_ai=cfg_ol)
        assert res_ol["structured_test"]["ok"] is True
        assert res_ol["structured_test"]["endpoint"] == f"{base_ol}/api/chat"
        assert res_ol["structured_test"]["assessed_risk"] == "SAFE"
        assert ollama_calls and ollama_calls[0][0] == "/api/chat"
    finally:
        srv_ol.shutdown()


# ---------------------------------------------------------------------------
# 6. Real ShellWatch End-to-End (HTTP + Logfile + Live AI Diagnose + Scoped Repair + Verify)
# ---------------------------------------------------------------------------

def test_real_shellwatch_http_and_log_incident_lifecycle(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))

    from intentshell.config import Config, save_config
    from intentshell.watch.config import watch_config_path
    from intentshell.watch.daemon import daemon_tick
    from intentshell.watch.diagnosis import diagnose
    from intentshell.watch.incidents import (
        get_incident,
        load_incidents,
        record_outcome,
        set_approval,
        set_diagnosis,
        set_incident_state,
        set_repair_plan,
        verify_incident,
    )
    from intentshell.watch.registry import register_app
    from intentshell.watch.repair import execute_repair, is_stale_approval, plan_repair, try_consume_approval

    app_healthy = {"ok": False}

    class MonitoredAppHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            if self.path == "/health":
                self.send_response(200 if app_healthy["ok"] else 503)
                self.end_headers()
                self.wfile.write(b"ok" if app_healthy["ok"] else b"service down")
                return
            if self.path == "/api/tags":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"models": [{"name": "local-diag"}]}).encode())
                return
            self.send_response(404)
            self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length).decode("utf-8", errors="replace")
            assert "sk-proj-SHOULD_BE_REDACTED" not in raw_body
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "message": {
                    "content": json.dumps({
                        "diagnosis": "upstream worker returned HTTP 503",
                        "corrected_command": None,
                        "confidence": 0.85,
                        "risk": "safe",
                        "needs_diagnostics": ["curl -i /health"],
                    })
                }
            }).encode())

    srv_app, base_app = _start_http_server(MonitoredAppHandler)
    try:
        # Enable ShellWatch & configure live local Ollama mock
        wcfg = watch_config_path()
        wcfg.parent.mkdir(parents=True, exist_ok=True)
        wcfg.write_text("[watch]\nenabled = true\ninterval_sec = 10\nenable_journal = false\nenable_docker = false\nenable_apt = false\nenable_gpu = false\n", encoding="utf-8")

        cfg = Config()
        cfg.ai.enabled = True
        cfg.ai.provider = "ollama"
        cfg.ai.model = "local-diag"
        cfg.ai.base_url = base_app
        save_config(cfg)

        # Register app WITH health_endpoints and EMPTY log_sources (tests our daemon.py indentation fix!)
        rec = register_app(
            name="demo-web",
            discovery_method="manual",
            log_sources=[],
            health_endpoints=[f"{base_app}/health"],
        )
        assert rec["health_endpoints"] == [f"{base_app}/health"]

        # Also register a logfile app containing a secret token to test redaction + log polling
        app_log = tmp_path / "worker.log"
        app_log.write_text("2026-11-19 ERROR crash with token sk-proj-SHOULD_BE_REDACTED\n", encoding="utf-8")
        register_app(name="demo-worker", discovery_method="manual", log_sources=[str(app_log)])

        tick_res = daemon_tick()
        assert tick_res["enabled"] is True
        incs = load_incidents()
        http_incs = [i for i in incs if i["app"] == "demo-web" and i["kind"] == "http_5xx"]
        log_incs = [i for i in incs if i["app"] == "demo-worker"]
        assert len(http_incs) == 1, f"Expected http_5xx incident, got {incs}"
        assert len(log_incs) == 1
        assert "SHOULD_BE_REDACTED" not in log_incs[0]["evidence"]

        inc = http_incs[0]
        # Diagnose with live AI
        diag = diagnose(inc, use_ai=True)
        assert "live-ai" in diag["source"]
        set_diagnosis(inc["id"], diag)

        # Plan repair & bind single-use scoped approval
        plan = plan_repair(get_incident(inc["id"]))
        set_repair_plan(inc["id"], {"hash": plan.plan_hash, "steps": plan.steps, "risk": plan.risk})
        cur_inc = get_incident(inc["id"])
        assert cur_inc["state"] == "awaiting_approval"

        approval = {
            "incident_id": inc["id"],
            "plan_hash": plan.plan_hash,
            "incident_state": "awaiting_approval",
            "expires_at": time.time() + 600,
            "used": False,
        }
        set_approval(inc["id"], approval)
        assert is_stale_approval(get_incident(inc["id"]), approval) is False

        # Consume once -> succeeds; second replay -> rejected!
        c1 = try_consume_approval(inc["id"], plan.plan_hash)
        assert c1["consumed"] is True
        c2 = try_consume_approval(inc["id"], plan.plan_hash)
        assert c2["consumed"] is False and "already used" in c2["reason"]

        # Execute SAFE repair, flip service healthy, and verify incident resolves!
        set_incident_state(inc["id"], "repairing")
        exec_res = execute_repair(plan, auto_approve=True, dry_run=False)
        record_outcome(inc["id"], bool(exec_res.get("success", True)), "restarted demo-web", state="verifying")
        app_healthy["ok"] = True

        ver_res = verify_incident(inc["id"])
        assert ver_res["verified"] is True
        assert get_incident(inc["id"])["state"] == "resolved"
    finally:
        srv_app.shutdown()


# ---------------------------------------------------------------------------
# 7. Bundled 20/20 Crab Crew PNG Assets & Live UI Surface Verification
# ---------------------------------------------------------------------------

def test_bundled_20_crab_crew_pngs_and_ui_surfaces(tmp_path, monkeypatch):
    import hashlib
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("SOFTSHELL_NO_FIRST_RUN", "1")
    monkeypatch.setenv("SOFTSHELL_NO_COMPANION_AUTO", "1")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.delenv("SOFTSHELL_PLAIN_UI", raising=False)
    monkeypatch.delenv("SOFTSHELL_ARTWORK_DIR", raising=False)

    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication
    from intentshell.desktop.artwork import ARTWORK_SLOTS, MASCOT_SPECS, artwork_status, resolve_mascot_asset
    from intentshell.desktop.qt_app import MainWindow
    from intentshell.desktop.qt_companion import QtCompanionWindow
    from intentshell.desktop.qt_crabshack import CrabShackDialog

    _app = QApplication.instance() or QApplication([])

    st = artwork_status()
    assert st["artwork_enabled"] is True
    assert st["all_mascots_have_art"] is True
    assert st["slots_present"] == 20
    assert st["slots_expected"] == 20
    assert st["expression_states_present"] == 0
    assert st["expression_states_expected"] == 60

    manifest_path = REPO_ROOT / "src" / "intentshell" / "desktop" / "assets" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["core_slots_present"] == 20
    assert manifest["expression_states_present"] == 0

    for mid in MASCOT_SPECS:
        for slot in ARTWORK_SLOTS:
            res = resolve_mascot_asset(mid, slot=slot, strict_slot=True)
            assert res is not None and res.path.is_file(), f"Missing {mid}/{slot}.png"
            digest = hashlib.sha256(res.path.read_bytes()).hexdigest()
            assert digest == manifest["bundled_assets"][mid][slot]["sha256"]
            img = QImage(str(res.path))
            assert not img.isNull()
            # Top-left exterior pixel must be transparent (alpha == 0)
            assert img.pixelColor(0, 0).alpha() == 0, f"{mid}/{slot}.png corner is not transparent"
            # Center region must contain opaque character pixels
            cx, cy = img.width() // 2, img.height() // 2
            opaque_found = any(
                img.pixelColor(cx + dx, cy + dy).alpha() > 200
                for dx in range(-25, 26, 5)
                for dy in range(-25, 26, 5)
            )
            assert opaque_found, f"{mid}/{slot}.png center appears empty"

    from intentshell.desktop.qt_components import MascotArtSlot
    # Command Center surfaces load bundled art directly
    win = MainWindow()
    assert win.panels["dashboard"].heroMascotArt.has_artwork is True
    assert win.headerMascot.artSlot.has_artwork is True
    assert win.sidebar.mascotArt.has_artwork is True
    crew_slots = win.panels["mascots"].findChildren(MascotArtSlot)
    assert len(crew_slots) == 5
    assert all(s.has_artwork for s in crew_slots)

    # Crab Shack onboarding updates mascot slots dynamically across steps
    dlg = CrabShackDialog(win)
    assert dlg.companionArtSlot.has_artwork is True
    assert dlg.readyArtSlot.has_artwork is True
    dlg._pick("mascot", "shelly")
    assert dlg.companionArtSlot._mascot == "shelly" and dlg.companionArtSlot.has_artwork is True
    assert dlg.readyArtSlot._mascot == "shelly" and dlg.readyArtSlot.has_artwork is True
    assert "Shelly" in dlg.companionPrevLbl.text()
    dlg.close()

    # Native QtCompanionWindow loads all 5 mascots & maps distinct state labels
    for mid, st_key, expected_lbl in [
        ("sebashian", "waiting_approval", "Awaiting your approval"),
        ("crabigail", "eye_roll", "Side-eye engaged"),
        ("shellvis", "repair_success", "Repair verified"),
        ("clawrence", "idle", "Standing by"),
        ("shelly", "celebrating", "Milestone unlocked"),
    ]:
        cw = QtCompanionWindow(mascot=mid)
        cw.show_companion()
        if st_key == "repair_success":
            cw.dispatch_event("rescue_verified", "read-only health check passed")
        elif st_key == "celebrating":
            cw.dispatch_event("task_completed", "onboarding milestone")
        else:
            cw.set_state(st_key)
        assert cw.artSlot.has_artwork is True
        assert cw.statePill.text() == expected_lbl
        cw.close()
    win.close()


# ---------------------------------------------------------------------------
# 8. ShellWatch Diagnostic Context, Sudo Approval Gate & Failure Recovery
# ---------------------------------------------------------------------------

def test_shellwatch_risk_reassessment_sudo_gating_and_failure_recovery(tmp_path, monkeypatch, capsys):
    import argparse
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))

    from intentshell.watch.cli import cmd_watch_repair
    from intentshell.watch.diagnosis import diagnose_deterministic
    from intentshell.watch.incidents import create_incident, get_incident, record_outcome, verify_incident
    from intentshell.watch.repair import plan_repair

    # 1. Context-aware deterministic diagnosis for HTTP 4xx/5xx & port conflicts
    d4 = diagnose_deterministic("http_4xx", "http://127.0.0.1:9091/healthz returned 403", app="auth-svc")
    assert d4["confidence"] == 0.75
    assert any("http://127.0.0.1:9091/healthz" in cmd for cmd in d4["diagnostics"])

    dp = diagnose_deterministic("port_conflict", "Address already in use on port 5432", app="pg-local")
    assert any(":5432" in cmd for cmd in dp["diagnostics"])

    # 2. Sudo-bearing MEDIUM risk plan (`apt_error`) must NOT execute under generic `--yes`; requires `--approve-high`
    apt_inc = create_incident("system-apt", "apt_error", "Failed to fetch package index", severity="medium")
    apt_plan = plan_repair(apt_inc)
    assert apt_plan.requires_approval is True
    assert any(s["privileges"] == "sudo" for s in apt_plan.steps)

    cmd_watch_repair(argparse.Namespace(target=apt_inc["id"], yes=True, approve_high=False, dry_run=False, json=True))
    out = json.loads(capsys.readouterr().out)
    assert out.get("error") == "needs_explicit_approval"

    # 3. Failure recovery & bounded retry exhaustion -> deterministic `unresolved`
    fail_inc = create_incident("flaky-worker", "http_5xx", "http://127.0.0.1:59999/health returned 502", severity="high")
    record_outcome(fail_inc["id"], False, "service still down", state="verifying")

    r1 = verify_incident(fail_inc["id"], max_retries=3)
    assert r1["verified"] is False and r1["retries"] == 1
    assert get_incident(fail_inc["id"])["state"] == "verifying"

    r2 = verify_incident(fail_inc["id"], max_retries=3)
    assert r2["verified"] is False and r2["retries"] == 2
    assert get_incident(fail_inc["id"])["state"] == "verifying"

    r3 = verify_incident(fail_inc["id"], max_retries=3)
    assert r3["verified"] is False and r3["retries"] == 3 and r3["reason"] == "max retries exceeded"
    assert get_incident(fail_inc["id"])["state"] == "unresolved"

