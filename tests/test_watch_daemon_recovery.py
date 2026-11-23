"""ShellWatch poll-loop recovery diagnostics."""
from types import SimpleNamespace

from intentshell.watch import daemon


def test_poll_loop_records_error_then_clears_after_recovery(tmp_path, monkeypatch):
    path = tmp_path / "watch" / "daemon_state.json"
    monkeypatch.setattr(daemon, "daemon_state_path", lambda: path)
    monkeypatch.setattr(
        daemon, "load_watch_config",
        lambda: SimpleNamespace(poll_interval_min_sec=10, poll_interval_max_sec=300),
    )
    calls = 0

    def tick():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("temporary adapter failure")
        return {"enabled": True}

    monkeypatch.setattr(daemon, "daemon_tick", tick)
    monkeypatch.setattr(daemon.time, "sleep", lambda _seconds: None)
    daemon.run_daemon(poll_interval=10, max_ticks=1)
    saved = __import__("json").loads(path.read_text())
    assert "RuntimeError: temporary adapter failure" == saved["_last_error"]
    assert isinstance(saved["_last_error_time"], float)

    daemon.run_daemon(poll_interval=10, max_ticks=1)
    saved = __import__("json").loads(path.read_text())
    assert "_last_error" not in saved
    assert "_last_error_time" not in saved


def test_tick_surfaces_adapter_failure_and_clears_after_adapter_recovers(tmp_path, monkeypatch):
    from intentshell.watch import adapters
    from intentshell.watch.config import WatchConfig

    state_path = tmp_path / "watch" / "daemon_state.json"
    monkeypatch.setattr(daemon, "daemon_state_path", lambda: state_path)
    monkeypatch.setattr(daemon, "watch_data_dir", lambda: tmp_path / "watch")
    monkeypatch.setattr(daemon, "load_watch_config", lambda: WatchConfig(enabled=True, enable_apt=False))
    monkeypatch.setattr(daemon, "load_incidents", lambda: [])
    monkeypatch.setattr(daemon, "load_registry", lambda: [])
    monkeypatch.setattr(adapters, "adapter_disk", lambda **_kw: (_ for _ in ()).throw(OSError("sensor unavailable")))
    monkeypatch.setattr(adapters, "adapter_cron", lambda: [])
    monkeypatch.setattr(adapters, "adapter_process", lambda: [])

    failed = daemon.daemon_tick()
    assert failed["adapter_errors"] == ["disk: OSError: sensor unavailable"]
    assert daemon.health_status()["adapter_errors"] == failed["adapter_errors"]

    monkeypatch.setattr(adapters, "adapter_disk", lambda **_kw: [])
    recovered = daemon.daemon_tick()
    assert recovered["adapter_errors"] == []
    assert daemon.health_status()["adapter_errors"] == []


def test_health_status_exposes_saved_daemon_error(tmp_path, monkeypatch):
    path = tmp_path / "watch" / "daemon_state.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"_last_tick": 1, "_events_seen": 0, "_last_error": "OSError: disk", "_last_error_time": 2.0}')
    monkeypatch.setattr(daemon, "daemon_state_path", lambda: path)
    monkeypatch.setattr(daemon, "watch_data_dir", lambda: tmp_path / "watch")
    monkeypatch.setattr(
        daemon, "load_watch_config",
        lambda: SimpleNamespace(enabled=True, effective_interval=lambda: 30),
    )
    # Optional systemd/budget health integrations are unavailable in unit tests.
    status = daemon.health_status()
    assert status["last_error"] == "OSError: disk"
    assert status["last_error_time"] == 2.0
