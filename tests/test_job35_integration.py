"""Cross-component, headless Job 35 regressions using isolated state and sysfs fixtures."""
from __future__ import annotations
import json, os, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def test_gpu_identity_reorder_drop_reappear_does_not_reuse_old_snapshot(tmp_path, monkeypatch):
    from intentshell.desktop import gpu_telemetry as telemetry
    card=tmp_path/"card0"; device=card/"device"; device.mkdir(parents=True)
    (device/"vendor").write_text("0x1002");(device/"device").write_text("0x744c")
    (device/"uevent").write_text("PCI_SLOT_NAME=0000:03:00.0")
    monkeypatch.setattr(telemetry.shutil,"which",lambda name:"/fake/"+name)
    payload=json.dumps({"gpu":[{"gpu_id":7,"pci_bdf":"0000:03:00.0","product_name":"RX 7900 XTX","gpu_usage":71}]})
    def provider(args,**kwargs):
        if "amd-smi" in args[0]: return subprocess.CompletedProcess(args,0,payload,"")
        return subprocess.CompletedProcess(args,1,"","unavailable")
    first=telemetry.collect_amd_telemetry(tmp_path,now=1000,runner=provider)
    assert first["devices"][0]["measurements"]["utilization"]["value"]==71
    assert first["devices"][0]["mapping_status"]=="MATCHED"
    (device/"uevent").write_text("PCI_SLOT_NAME=0000:04:00.0")
    changed=telemetry.collect_amd_telemetry(tmp_path,now=1001,runner=provider)
    assert changed["devices"][0]["identity"]["stable_key"]=="pci:0000:04:00.0"
    assert changed["devices"][0]["mapping_status"]=="UNMAPPED"
    assert changed["measurements"]["utilization"]["source"]=="drm_sysfs"
    for f in device.iterdir():
        if f.is_file(): f.unlink()
    dropped=telemetry.collect_amd_telemetry(tmp_path,now=1002,runner=provider)
    assert dropped["device_count"]==0
    (device/"vendor").write_text("0x1002");(device/"device").write_text("0x744c")
    (device/"uevent").write_text("PCI_SLOT_NAME=0000:03:00.0")
    returned=telemetry.collect_amd_telemetry(tmp_path,now=1003,runner=provider)
    assert returned["devices"][0]["mapping_status"]=="MATCHED"
    assert returned["devices"][0]["measurements"]["utilization"]["value"]==71


def test_notification_route_is_deduplicated_and_durable(tmp_path):
    from intentshell.desktop.notification_router import NotificationRouter
    path=tmp_path/"state"/"notifications.json"; calls=[]
    incident={"id":"incident-1","app":"fixture","severity":"high","kind":"test","state":"detected","evidence":"fixture"}
    router=NotificationRouter(path,in_app_sender=lambda *args:(calls.append(args) or {"sent":True}),backend_enabled={"native":False,"tray":False})
    first=router.route(incident)
    duplicate=NotificationRouter(path,in_app_sender=lambda *args:(calls.append(args) or {"sent":True}),backend_enabled={"native":False,"tray":False}).route(incident)
    assert first["status"]=="delivered" and duplicate["status"]=="duplicate_suppressed"
    assert len(calls)==1
    stored=json.loads(path.read_text())
    assert stored["records"][0]["incident_id"]=="incident-1" and stored["seen"]["incident-1"]["status"]=="delivered"


def test_rescue_outcome_and_verification_survive_journal_reload(tmp_path, monkeypatch):
    monkeypatch.setattr("intentshell.config.data_dir",lambda:tmp_path/"data")
    from intentshell.rescue.journal import Journal
    from intentshell.rescue.outcome import execution_outcome,verification_outcome
    plan_id="fixture-plan"
    executed=execution_outcome(plan_id=plan_id,steps=[{"status":"success","title":"fixture"}])
    verified=verification_outcome(executed,verified=False,method="read_only_fixture",observations=["application health not probed"],error="NOT TESTED")
    journal=Journal(tmp_path/"project")
    attempt=journal.start_verification(plan_id=plan_id)
    journal.record_verification({"outcome_contract":verified,"checks":{"fixture":{"status":"NOT_TESTED","observation":"application health not probed"}}},plan_id=plan_id,attempt_id=attempt)
    reloaded=Journal(tmp_path/"project")
    record=next(item for item in reloaded.entries if item.get("event_type")=="verification_completed")
    assert record["verification"]["status"]==verified["status"]
    assert record["verification"]["success"] is False
    assert record["checks"]["fixture"]["observation"]=="application health not probed"


def test_acceptance_guidance_is_actionable_but_never_runs_install(monkeypatch):
    from intentshell import acceptance
    from intentshell.desktop.gui_deps import ToolkitStatus
    monkeypatch.setattr(acceptance,"_command",lambda name:{"available":False,"path":None})
    monkeypatch.setattr(acceptance,"_run",lambda command,**kw:{"command":command,"started_at":"s","finished_at":"f","exit_code":127,"status":"missing_dependency","output":"missing"})
    monkeypatch.setattr("intentshell.desktop.gui_deps.probe_gui_toolkits",lambda:ToolkitStatus(tk=False,tk_error="missing",pyside6_error="missing"))
    monkeypatch.setattr("intentshell.desktop.gpu_telemetry.collect_amd_telemetry",lambda:{"devices":[],"device_count":0,"amd_device_count":0})
    report=acceptance.collect_report(run_tests=False)
    serialized=json.dumps(report)
    assert "remediation_guidance" in report
    assert all("apt-cache policy" in item["guidance"] or item["blocker"]=="native acceptance host" for item in report["remediation_guidance"])
    assert "apt install" not in serialized
