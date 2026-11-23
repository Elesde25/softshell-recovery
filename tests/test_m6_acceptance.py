from __future__ import annotations
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def test_json_preflight_and_manual_items_never_pass(monkeypatch):
    from intentshell import acceptance
    from intentshell.desktop.gui_deps import ToolkitStatus
    monkeypatch.setattr(acceptance, "_command", lambda name: {"available": False, "path": None})
    monkeypatch.setattr(acceptance, "_run", lambda command, **kw: {"command": command, "started_at": "s", "finished_at": "f", "exit_code": 127, "status": "missing_dependency", "output": "missing"})
    monkeypatch.setattr("intentshell.desktop.gui_deps.probe_gui_toolkits", lambda: ToolkitStatus(tk=True, tk_error=None, pyside6_error="No module named 'PySide6'"))
    monkeypatch.setattr("intentshell.desktop.gpu_telemetry.collect_amd_telemetry", lambda: {"devices":[],"device_count":0,"amd_device_count":0})
    report=acceptance.collect_report(run_tests=False)
    serialized=json.dumps(report)
    parsed=json.loads(serialized)
    assert parsed["checks"]["qt"]["status"]=="BLOCKED"
    assert parsed["checks"]["tk"]["status"]=="PASS"
    assert parsed["checks"]["ubuntu_target"]["status"] in {"PASS","BLOCKED"}
    assert all(item["status"]=="NOT TESTED" for item in parsed["manual_acceptance"])
    assert parsed["classification"]=="preflight_only_not_native_acceptance"
    assert parsed["checks"]["artwork_inventory"]["packaged_base_png_count"]==20
    assert parsed["checks"]["artwork_inventory"]["custom_state_png_count"]==0
    assert parsed["checks"]["artwork_inventory"]["visual_approval"]=="NOT TESTED"


def test_unsupported_gpu_and_missing_services_are_reported_without_success_claim(monkeypatch):
    from intentshell import acceptance
    monkeypatch.setattr(acceptance, "_command", lambda name: {"available": False, "path": None})
    monkeypatch.setattr(acceptance, "_run", lambda command, **kw: {"command":command,"started_at":"s","finished_at":"f","exit_code":127,"status":"missing_dependency","output":"missing"})
    monkeypatch.setattr("intentshell.desktop.gpu_telemetry.collect_amd_telemetry", lambda: {"devices":[],"device_count":0,"amd_device_count":0})
    report=acceptance.collect_report(run_tests=False)
    assert report["checks"]["gpu_telemetry"]["status"]=="NOT TESTED"
    assert report["checks"]["systemd"]["status"]=="BLOCKED"
    assert report["checks"]["docker"]["status"]=="BLOCKED"
    assert report["checks"]["notifications"]["status"]=="BLOCKED"


def test_commands_are_timestamped_and_no_environment_mutation(monkeypatch):
    import os
    from intentshell import acceptance
    monkeypatch.setattr(acceptance, "_command", lambda name: {"available": False, "path": None})
    monkeypatch.setattr(acceptance, "_run", lambda command, **kw: {"command":command,"started_at":"before","finished_at":"after","exit_code":127,"status":"missing_dependency","output":"missing"})
    monkeypatch.setattr("intentshell.desktop.gpu_telemetry.collect_amd_telemetry", lambda: {"devices":[],"device_count":0,"amd_device_count":0})
    before=dict(os.environ)
    report=acceptance.collect_report(run_tests=False)
    assert report["cli_routes"][0]["started_at"] and report["cli_routes"][1]["exit_code"]==127
    assert dict(os.environ)==before
    assert not any("environ" in key.lower() or "token" in key.lower() for key in report["host"])
    assert report["capabilities"]["gui_session"]["available"]==bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def test_json_report_file_is_written_only_to_explicit_path(tmp_path, monkeypatch, capsys):
    from intentshell import acceptance
    expected={"classification":"preflight_only_not_native_acceptance", "generated_at":"test",
              "host":{"distribution":{"pretty_name":"fixture"},"python":"3.x"},
              "checks":{"sample":{"status":"BLOCKED"}}, "manual_acceptance":[]}
    monkeypatch.setattr(acceptance, "collect_report", lambda **kwargs: expected)
    target=tmp_path/"acceptance.json"
    assert acceptance.main(["--skip-tests", "--output", str(target)])==0
    assert json.loads(target.read_text())==expected
    assert "BLOCKED=1" in capsys.readouterr().out
    assert list(tmp_path.iterdir())==[target]
