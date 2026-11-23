"""Job 4 regression coverage for truthful M6 companion events, art fallback, and teardown."""
from __future__ import annotations

import shutil
import json
import hashlib
import threading
import time
from pathlib import Path

import pytest


def _qt_app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _isolated_xdg(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("SOFTSHELL_NO_FIRST_RUN", "1")


def test_job4_engine_requires_verification_and_ignores_disabled_dispatch():
    from intentshell.desktop.companion import CompanionStateEngine

    engine = CompanionStateEngine()
    transitions = []
    engine.subscribe(transitions.append)

    direct_success = engine.dispatch_event("repair_success", generate_speech=False)
    direct_celebration = engine.dispatch_event("celebrating", generate_speech=False)
    assert direct_success.ignored is True
    assert direct_celebration.ignored is True
    assert engine.state == "idle"
    assert transitions == []

    # Execution completion and an untrusted state label are not verification.
    assert engine.dispatch_event("repair_execution_succeeded", generate_speech=False).state == "investigating"
    assert engine.dispatch_event("incident_resolved", generate_speech=False).state == "investigating"
    assert engine.dispatch_event("repair_verified", generate_speech=False).state == "repair_success"

    # Critical alerts are spoken but do not replace an active assistance state.
    assert engine.dispatch_event("repair_approved", generate_speech=False).state == "repairing"
    alert = engine.dispatch_event("critical_condition", "disk pressure", generate_speech=False)
    assert alert.state == "repairing"
    assert alert.alert_state == "overheating"
    assert engine.state == "repairing"

    disabled = CompanionStateEngine(enabled=False)
    disabled_events = []
    disabled.subscribe(disabled_events.append)
    before = (disabled.state, disabled.failure_streak, disabled.last_activity_at)
    ignored = disabled.dispatch_event("incident_detected", "must not be processed")
    assert ignored.ignored is True
    assert disabled.state == before[0]
    assert disabled.failure_streak == before[1]
    assert disabled.last_activity_at == before[2]
    assert disabled.history == []
    assert disabled_events == []


def test_job4_art_inventory_rejects_duplicates_and_corrupt_state_art(tmp_path, monkeypatch):
    _qt_app(monkeypatch)
    from PySide6.QtGui import QColor, QImage
    from intentshell.desktop.artwork import (
        MASCOT_SPECS,
        packaged_assets_root,
        resolve_mascot_state_artwork,
        state_artwork_inventory,
    )
    from intentshell.desktop.qt_companion import CompanionStageWidget

    _isolated_xdg(monkeypatch, tmp_path)
    monkeypatch.delenv("SOFTSHELL_PLAIN_UI", raising=False)
    art_root = tmp_path / "art"
    state_dir = art_root / "sebashian" / "states"
    state_dir.mkdir(parents=True)
    monkeypatch.setenv("SOFTSHELL_ARTWORK_DIR", str(art_root))

    core_portrait = packaged_assets_root() / "mascots" / "sebashian" / "portrait.png"
    shutil.copy2(core_portrait, state_dir / "repair_success.png")
    (state_dir / "repair_fail.png").write_bytes(b"not a decodable PNG image payload")
    unique = QImage(48, 48, QImage.Format_RGBA8888)
    unique.fill(QColor("#2D7BF0"))
    assert unique.save(str(state_dir / "noticing.png"))
    # Runtime state art is trusted only when recorded by the confirmed importer.
    state_path = state_dir / "noticing.png"
    (art_root / "provenance.json").write_text(json.dumps({"schema_version": 2, "files": [{
        "kind": "state", "mascot": "sebashian", "slot": "noticing",
        "installed": str(state_path), "sha256": hashlib.sha256(state_path.read_bytes()).hexdigest()}]}))

    inventory = state_artwork_inventory(force_refresh=True)
    assert inventory["behavioral_states_count"] == 12
    assert inventory["state_artwork_files_found"] == 3
    assert inventory["corrupt_or_unsupported_state_artwork_count"] == 1
    assert inventory["distinct_state_artwork_count"] == 1
    assert inventory["fallback_state_count"] == len(MASCOT_SPECS) * 12 - 1
    assert inventory["mascots"]["sebashian"]["states"]["repair_success"]["status"] == "duplicate_core_artwork"
    assert inventory["mascots"]["sebashian"]["states"]["repair_fail"]["status"] == "corrupt_or_unsupported"
    assert resolve_mascot_state_artwork("sebashian", "repair_success") is None
    assert resolve_mascot_state_artwork("sebashian", "repair_fail") is None
    assert resolve_mascot_state_artwork("sebashian", "noticing") is not None

    state_stage = CompanionStageWidget("sebashian", state="noticing", size=100)
    assert state_stage.has_artwork is True
    assert state_stage.using_bespoke_state_art is True
    assert state_stage.artwork_caption == "Character-specific state illustration"

    fallback_stage = CompanionStageWidget("sebashian", state="repair_fail", size=100)
    assert fallback_stage.has_artwork is True
    assert fallback_stage.using_bespoke_state_art is False
    assert fallback_stage.using_neutral_approved_portrait is True
    assert fallback_stage.resolved_path == str(core_portrait)
    assert "neutral portrait" in fallback_stage.artwork_caption.lower()


def test_job4_stage_retries_approved_portrait_if_qt_cannot_decode_state_asset(tmp_path, monkeypatch):
    _qt_app(monkeypatch)
    from PySide6.QtGui import QPixmap
    from intentshell.desktop.artwork import ResolvedAsset, packaged_assets_root
    import intentshell.desktop.qt_companion as qt_companion

    _isolated_xdg(monkeypatch, tmp_path)
    monkeypatch.delenv("SOFTSHELL_PLAIN_UI", raising=False)
    invalid_state_path = tmp_path / "plugin-rejects-this.png"
    invalid_state_path.write_bytes(b"syntactically plausible but plugin-rejected image data")
    bogus_state = ResolvedAsset(
        "sebashian", "full", "state:repair_fail", "repair_fail", invalid_state_path, ".png"
    )
    monkeypatch.setattr(qt_companion, "resolve_mascot_state_artwork", lambda *_args, **_kwargs: bogus_state)

    stage = qt_companion.CompanionStageWidget("sebashian", state="repair_fail", size=96)
    real_loader = stage._load_pixmap

    def plugin_boundary_loader(path, target_px, dpr):
        if path == str(invalid_state_path):
            return QPixmap()
        return real_loader(path, target_px, dpr)

    monkeypatch.setattr(stage, "_load_pixmap", plugin_boundary_loader)
    stage.refresh_artwork(state="repair_fail")
    portrait = packaged_assets_root() / "mascots" / "sebashian" / "portrait.png"
    assert stage.has_artwork is True
    assert stage.using_neutral_approved_portrait is True
    assert stage.resolved_path == str(portrait)


def test_job4_qt_motion_visibility_and_disabled_render_gate(tmp_path, monkeypatch):
    app = _qt_app(monkeypatch)
    _isolated_xdg(monkeypatch, tmp_path)
    monkeypatch.delenv("SOFTSHELL_PLAIN_UI", raising=False)
    from intentshell.desktop.qt_companion import QtCompanionWindow

    initially_hidden = QtCompanionWindow(persist_config=False, reduced_motion=False)
    try:
        assert initially_hidden.enabled is True
        assert initially_hidden.isVisible() is False
        assert not initially_hidden._idle_timer.isActive()
    finally:
        initially_hidden.shutdown()

    companion = QtCompanionWindow(enabled=False, persist_config=False, reduced_motion=False)
    try:
        assert companion.stageWidget.render_enabled is False
        assert not companion._idle_timer.isActive()
        assert not companion._motion_timer.isActive()
        assert companion.dispatch_event("incident_detected") is None
        assert companion.state == "idle"

        companion.set_enabled(True)
        assert companion.stageWidget.render_enabled is True
        assert not companion._idle_timer.isActive()  # hidden widgets do not run idle work
        companion.show_companion()
        app.processEvents()
        assert companion._idle_timer.isActive()
        assert companion._motion_timer.isActive()
        assert companion.artSlot.using_neutral_approved_portrait is True
        assert companion.artworkStatusLabel.text() == "Approved neutral portrait · state artwork pending"

        companion.set_reduced_motion(True)
        assert not companion._motion_timer.isActive()
        phase = companion.stageWidget._phase
        companion.stageWidget.advance_phase()
        assert companion.stageWidget._phase == phase

        companion.hide_companion()
        assert not companion._idle_timer.isActive()
        assert not companion._motion_timer.isActive()
        companion.show_companion()
        app.processEvents()
        assert companion._idle_timer.isActive()
        assert not companion._motion_timer.isActive()
    finally:
        companion.shutdown()
    assert not companion._idle_timer.isActive()
    assert not companion._motion_timer.isActive()
    assert not companion._bubble_timer.isActive()


def test_job4_incident_bridge_only_marks_verified_resolution_as_success(tmp_path, monkeypatch):
    _qt_app(monkeypatch)
    _isolated_xdg(monkeypatch, tmp_path)
    monkeypatch.setenv("SOFTSHELL_NO_COMPANION_AUTO", "1")
    monkeypatch.delenv("SOFTSHELL_PLAIN_UI", raising=False)

    from intentshell.config import Config, save_config
    from intentshell.desktop.qt_app import MainWindow
    from intentshell.watch.incidents import (
        _record_verified_resolution,
        create_incident,
        set_incident_state,
    )

    cfg = Config()
    cfg.companion.enabled = True
    save_config(cfg)
    window = MainWindow()
    try:
        assert window._watch_bridge_timer.isActive()
        incident = create_incident("demo-api", "http_5xx", "HTTP 503", severity="high")
        window._snapshot_incidents(emit=True)
        assert window.companion.state == "noticing"

        set_incident_state(incident["id"], "awaiting_approval")
        window._snapshot_incidents(emit=True)
        assert window.companion.state == "waiting_approval"

        # A manually written resolved label must not claim success.
        set_incident_state(incident["id"], "resolved")
        window._snapshot_incidents(emit=True)
        assert window.companion.state == "investigating"

        # Only a persisted independent verifier result can transition to repair_success.
        assert _record_verified_resolution(
            incident["id"], "registered_http_health", "all registered health checks passed"
        )
        window._snapshot_incidents(emit=True)
        assert window.companion.state == "repair_success"

        window._set_companion_enabled(False, persist=False, show=False)
        assert not window._watch_bridge_timer.isActive()
        assert not window._companion_event_connections
    finally:
        window.shutdown()


def test_job4_mainwindow_shutdown_disconnects_events_and_detaches_panel_callbacks(tmp_path, monkeypatch):
    app = _qt_app(monkeypatch)
    _isolated_xdg(monkeypatch, tmp_path)
    monkeypatch.setenv("SOFTSHELL_NO_COMPANION_AUTO", "1")
    from intentshell.config import Config, save_config
    from intentshell.desktop.qt_app import MainWindow

    cfg = Config()
    cfg.companion.enabled = False
    save_config(cfg)
    window = MainWindow()
    rescue = window.panels["rescue"]
    started = threading.Event()
    release = threading.Event()
    called = []

    def slow_work():
        started.set()
        release.wait(2.0)
        return "completed"

    try:
        assert not window._watch_bridge_timer.isActive()
        window._set_companion_enabled(True, persist=False, show=False)
        assert window._watch_bridge_timer.isActive()
        assert len(window._companion_event_connections) == 3
        window._set_companion_enabled(False, persist=False, show=False)
        assert not window._watch_bridge_timer.isActive()
        assert not window._companion_event_connections

        rescue._start_background_task(slow_work, called.append)
        assert started.wait(1.0)
        thread = next(iter(rescue._background_threads.values()))
        window.shutdown()
        assert rescue._background_tasks_closed is True
        assert rescue._background_tasks == {}
        assert window._managed_signal_connections == []
        assert window._companion_event_connections == []
        assert not window._watch_bridge_timer.isActive()
        release.set()
        thread.join(timeout=1.0)
        app.processEvents()
        assert called == []
    finally:
        release.set()
        window.shutdown()


def test_job4_shellwatch_verification_needs_independent_evidence(tmp_path, monkeypatch):
    _isolated_xdg(monkeypatch, tmp_path)
    from intentshell.watch.incidents import create_incident, get_incident, record_outcome, set_incident_state, verify_incident
    from intentshell.watch.registry import register_app
    import intentshell.watch.adapters as adapters

    incident = create_incident("web-api", "http_5xx", "HTTP 503", severity="high")
    record_outcome(incident["id"], True, "repair process returned success", state="verifying")
    result = verify_incident(incident["id"])
    assert result["verified"] is False
    assert get_incident(incident["id"])["state"] == "verifying"
    assert get_incident(incident["id"])["verification"]["verified"] is False

    # A bare resolved label is not proof either.
    set_incident_state(incident["id"], "resolved")
    result = verify_incident(incident["id"])
    assert result["verified"] is False
    assert get_incident(incident["id"])["state"] == "verifying"

    register_app(
        name="web-api",
        discovery_method="manual",
        health_endpoints=["http://127.0.0.1:8123/health"],
    )
    monkeypatch.setattr(adapters, "adapter_http", lambda _url: [])
    result = verify_incident(incident["id"])
    current = get_incident(incident["id"])
    assert result["verified"] is True
    assert result["method"] == "registered_http_health"
    assert current["state"] == "resolved"
    assert current["verification"]["verified"] is True
    assert current["verification"]["method"] == "registered_http_health"
    assert current["retry_count"] == 0


def test_job4_health_evidence_can_resolve_failed_repair_and_retry_limit_is_bounded(tmp_path, monkeypatch):
    _isolated_xdg(monkeypatch, tmp_path)
    from intentshell.watch.incidents import create_incident, get_incident, load_incidents, record_outcome, save_incidents, verify_incident
    from intentshell.watch.registry import register_app
    import intentshell.watch.adapters as adapters

    incident = create_incident("web-api", "http_5xx", "HTTP 503", severity="high")
    record_outcome(incident["id"], False, "repair command failed", state="unresolved")
    register_app(
        name="web-api",
        discovery_method="manual",
        health_endpoints=["http://127.0.0.1:8123/health"],
    )
    calls = []
    monkeypatch.setattr(adapters, "adapter_http", lambda url: calls.append(url) or [])

    result = verify_incident(incident["id"])
    current = get_incident(incident["id"])
    assert result["verified"] is True
    assert current["state"] == "resolved"
    assert current["outcome"]["success"] is False
    assert calls == ["http://127.0.0.1:8123/health"]

    records = load_incidents()
    next(record for record in records if record["id"] == incident["id"])["retry_count"] = 3
    save_incidents(records)
    calls.clear()
    result = verify_incident(incident["id"], max_retries=3)
    current = get_incident(incident["id"])
    assert result["verified"] is False
    assert result["reason"] == "max retries exceeded"
    assert calls == []
    assert current["state"] == "unresolved"
    assert "verification" not in current


def test_job4_shellwatch_repair_plan_quotes_untrusted_targets(tmp_path, monkeypatch):
    import shlex
    _isolated_xdg(monkeypatch, tmp_path)
    from intentshell.watch.repair import plan_repair

    incident = {
        "id": "test-incident",
        "app": "web; touch /tmp/softshell-should-not-exist",
        "kind": "container_crash",
        "evidence": "http://example.invalid/health;touch /tmp/softshell-url-pwned returned 503",
    }
    plan = plan_repair(incident)
    restart = next(step["operation"] for step in plan.steps if step["operation"].startswith("docker restart"))
    argv = shlex.split(restart)
    assert argv == ["docker", "restart", incident["app"]]

    http_incident = dict(incident, kind="http_5xx")
    curl = plan_repair(http_incident).steps[0]["operation"]
    curl_argv = shlex.split(curl)
    assert curl_argv[0] == "curl"
    assert not any(token == "touch" for token in curl_argv)
    assert any(";touch" in token for token in curl_argv)


def test_job4_rescue_clean_exit_is_not_application_health(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import intentshell.rescue.verifier as verifier

    project = tmp_path / "one_shot_app"
    project.mkdir()
    (project / "app.py").write_text("print('done')\n", encoding="utf-8")
    monkeypatch.setattr(verifier, "_resolve_project_python", lambda _root: "/usr/bin/python3")
    monkeypatch.setattr(verifier.time, "sleep", lambda _seconds: None)
    monkeypatch.setattr(verifier.subprocess, "run", lambda *_args, **_kwargs: SimpleNamespace(returncode=0))

    class CleanExit:
        returncode = 0

        def poll(self):
            return 0

    monkeypatch.setattr(verifier.subprocess, "Popen", lambda *_args, **_kwargs: CleanExit())
    result = verifier.verify(project)
    assert result["application_launched"] is None
    assert result["application_verified"] is False
    assert "were not executed" in result["details"][0]


def test_job4_success_requires_all_repair_steps_to_finish():
    from intentshell.desktop.qt_app import _execution_is_fully_successful

    assert _execution_is_fully_successful({
        "success": True,
        "dry_run": False,
        "aborted": False,
        "steps": [{"status": "success"}, {"status": "success"}],
    })
    assert not _execution_is_fully_successful({
        "success": True,
        "dry_run": False,
        "aborted": False,
        "steps": [{"status": "success"}, {"status": "skipped"}],
    })
    assert not _execution_is_fully_successful({
        "success": True,
        "dry_run": True,
        "aborted": False,
        "steps": [{"status": "dry_run"}],
    })
