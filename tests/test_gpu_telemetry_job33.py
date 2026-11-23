from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

FIXTURE=Path(__file__).parent/"fixtures"/"amd_smi_rx7900xtx.json"


def make_sysfs(root, *, utilization="12", used="5368709120", total="25753026560"):
    device=root/"card0"/"device"
    hwmon=device/"hwmon"/"hwmon0"
    hwmon.mkdir(parents=True)
    (device/"vendor").write_text("0x1002")
    (device/"device").write_text("0x744c")
    (device/"gpu_busy_percent").write_text(utilization)
    (device/"mem_info_vram_used").write_text(used)
    (device/"mem_info_vram_total").write_text(total)
    (hwmon/"temp1_input").write_text("54000")
    (hwmon/"power1_input").write_text("96000000")
    (hwmon/"freq1_input").write_text("2400")
    return device


def test_sysfs_rx7900xtx_normalizes_units_and_retains_raw(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path)
    before={p.relative_to(tmp_path):p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    monkeypatch.setattr(gt.shutil,"which",lambda name:None)
    report=gt.collect_amd_telemetry(tmp_path,now=1000)
    assert before=={p.relative_to(tmp_path):p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    m=report["measurements"]
    assert report["device_count"]==1 and m["identity"]["value"]=="AMD Radeon RX 7900 XTX"
    assert m["utilization"]["value"]==12
    assert m["vram_used"]["value"]==5120
    assert m["temperature"]["value"]==54
    assert m["power"]["value"]==96
    assert m["core_clock"]["value"]==2400
    assert m["power"]["raw"]=="96000000"
    assert m["power"]["source"]=="drm_sysfs" and m["power"]["unit"]=="W"


def test_sysfs_permission_error_is_per_field(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path)
    monkeypatch.setattr(gt.shutil,"which",lambda name:None)
    original=gt._read
    def permission(path):
        if path.name=="gpu_busy_percent": return None,"permission denied: fixture"
        return original(path)
    monkeypatch.setattr(gt,"_read",permission)
    report=gt.collect_amd_telemetry(tmp_path,now=1000)
    assert report["measurements"]["utilization"]["status"]=="error"
    assert report["measurements"]["power"]["status"]=="available"


def test_amd_smi_fixture_parses_identity_partial_metrics_and_units():
    from intentshell.desktop.gpu_telemetry import parse_amd_smi_json
    report=parse_amd_smi_json(FIXTURE.read_text(),"2026-01-01T00:00:00+00:00")
    assert report["identity"]["value"]=="AMD Radeon RX 7900 XTX"
    assert report["utilization"]["value"]==37
    assert report["vram_used"]["value"]==5120
    assert report["temperature"]["value"]==54
    assert report["power"]["value"]==96
    assert report["core_clock"]["value"]==2400
    assert report["memory_clock"]["value"]==2500
    assert report["vram_total"]["status"]=="available"


def test_malformed_json_and_unknown_units_are_not_fabricated():
    from intentshell.desktop.gpu_telemetry import parse_amd_smi_json
    malformed=parse_amd_smi_json("not-json")
    assert malformed["utilization"]["status"]=="malformed"
    unknown=parse_amd_smi_json(json.dumps({"gpu_usage":37,"vram_used":1234}))
    assert unknown["utilization"]["value"]==37
    assert unknown["vram_used"]["status"]=="malformed" and unknown["vram_used"]["value"] is None
    assert unknown["temperature"]["status"]=="unsupported"
    decimal=parse_amd_smi_json(json.dumps({"vram_used":"1 GB", "vram_total":"1000 MB"}))
    assert decimal["vram_used"]["value"]==pytest.approx(953.6743, rel=1e-5)
    assert decimal["vram_total"]["value"]==pytest.approx(953.6743, rel=1e-5)


def test_missing_device_does_not_probe_unavailable_tools(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    monkeypatch.setattr(gt.shutil,"which",lambda name: (_ for _ in ()).throw(AssertionError("unexpected provider probe")))
    report=gt.collect_amd_telemetry(tmp_path,now=1000)
    assert report["device_count"]==0 and report["driver_available"] is False
    assert report["provider_errors"]=={}


def test_multiple_cards_are_mapped_by_pci_not_provider_array_order(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path,utilization="20")
    first=tmp_path/"card0/device";(first/"uevent").write_text("PCI_SLOT_NAME=0000:03:00.0")
    second=tmp_path/"card1"/"device";second.mkdir(parents=True)
    for name,value in (("vendor","0x1002"),("device","0x744c"),("uevent","PCI_SLOT_NAME=0000:04:00.0")):(second/name).write_text(value)
    monkeypatch.setattr(gt.shutil,"which",lambda name:"/fake/"+name)
    payload=json.dumps({"gpu":[{"gpu_id":9,"product_name":"RX 7900 XTX","pci_bdf":"0000:04:00.0","gpu_usage":80},
        {"gpu_id":3,"product_name":"RX 7900 XTX","pci_bdf":"0000:03:00.0","gpu_usage":20}]})
    def provider(args,**kwargs):
        return subprocess.CompletedProcess(args,0,payload,"") if "amd-smi" in args[0] else subprocess.CompletedProcess(args,1,"","unsupported")
    result=gt.collect_amd_telemetry(tmp_path,now=1000,runner=provider)
    assert result["device_count"]==2 and result["provider_mappings"]["amd-smi"]["status"]=="MATCHED"
    per_device={d["identity"]["pci_bdf"]:d for d in result["devices"]}
    assert per_device["0000:04:00.0"]["measurements"]["utilization"]["value"]==80
    assert per_device["0000:03:00.0"]["measurements"]["utilization"]["value"]==20
    assert all(d["mapping_status"]=="MATCHED" for d in per_device.values())


def test_rocm_reordered_indices_map_each_record_by_pci(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path,utilization="20")
    (tmp_path/"card0/device/uevent").write_text("PCI_SLOT_NAME=0000:03:00.0")
    second=tmp_path/"card1/device";second.mkdir(parents=True)
    for name,value in (("vendor","0x1002"),("device","0x744c"),("uevent","PCI_SLOT_NAME=0000:04:00.0")):(second/name).write_text(value)
    monkeypatch.setattr(gt.shutil,"which",lambda name:"/fake/"+name)
    rocm="""GPU[1] : Card series: Navi [Radeon RX 7900 XTX]
GPU[1] : PCI Bus: 0000:04:00.0
GPU[1] : GPU use (%): 80
GPU[0] : Card series: Navi [Radeon RX 7900 XTX]
GPU[0] : PCI Bus: 0000:03:00.0
GPU[0] : GPU use (%): 20
"""
    def provider(args,**kwargs):
        return subprocess.CompletedProcess(args,1,"","no AMD SMI") if "amd-smi" in args[0] else subprocess.CompletedProcess(args,0,rocm,"")
    report=gt.collect_amd_telemetry(tmp_path,now=1000,runner=provider)
    devices={d["identity"]["pci_bdf"]:d for d in report["devices"]}
    assert devices["0000:04:00.0"]["measurements"]["utilization"]["value"]==80
    assert devices["0000:03:00.0"]["measurements"]["utilization"]["value"]==20
    assert report["provider_mappings"]["rocm-smi"]["status"]=="MATCHED"


def test_duplicate_model_provider_records_are_ambiguous_not_assigned(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path)
    second=tmp_path/"card1/device";second.mkdir(parents=True)
    for name,value in (("vendor","0x1002"),("device","0x744c")):(second/name).write_text(value)
    monkeypatch.setattr(gt.shutil,"which",lambda name:"/fake/"+name)
    payload=json.dumps({"gpu":[{"product_name":"RX 7900 XTX","gpu_usage":80},{"product_name":"RX 7900 XTX","gpu_usage":20}]})
    def provider(args,**kwargs):
        return subprocess.CompletedProcess(args,0,payload,"") if "amd-smi" in args[0] else subprocess.CompletedProcess(args,1,"","unsupported")
    result=gt.collect_amd_telemetry(tmp_path,now=1000,runner=provider)
    assert result["provider_mappings"]["amd-smi"]["status"]=="AMBIGUOUS"
    assert all(d["measurements"]["utilization"]["source"]=="drm_sysfs" for d in result["devices"] if d["identity"]["vendor_name"]=="AMD")


def test_amd_plus_integrated_graphics_inventory_keeps_vendor_and_device_identity(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path)
    intel=tmp_path/"card1"/"device";intel.mkdir(parents=True)
    (intel/"vendor").write_text("0x8086");(intel/"device").write_text("0x9a49");(intel/"product_name").write_text("Intel Iris Xe")
    monkeypatch.setattr(gt.shutil,"which",lambda name:None)
    result=gt.collect_amd_telemetry(tmp_path,now=1000)
    assert result["device_count"]==2 and result["amd_device_count"]==1
    assert {d["identity"]["vendor_name"] for d in result["devices"]}=={"AMD","Intel"}


def test_collector_maps_provider_by_pci_even_when_provider_index_differs(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path)
    (tmp_path/"card0/device/uevent").write_text("PCI_SLOT_NAME=0000:07:00.0")
    monkeypatch.setattr(gt.shutil,"which",lambda name:"/fake/"+name)
    payload=json.dumps({"gpu":[{"gpu_id":9,"product_name":"RX 7900 XTX","pci_bdf":"0000:07:00.0","gpu_usage":12}]})
    def provider(args,**kwargs):
        return subprocess.CompletedProcess(args,0,payload,"") if "amd-smi" in args[0] else subprocess.CompletedProcess(args,1,"","not installed")
    result=gt.collect_amd_telemetry(tmp_path,now=1000,runner=provider)
    assert result["provider_mappings"]["amd-smi"]["status"]=="MATCHED"
    assert result["provider_mappings"]["amd-smi"]["evidence"]==["exact_pci_bdf"]
    assert result["measurements"]["utilization"]["source"]=="amd-smi"
    assert result["devices"][0]["identity"]["pci_bdf"]=="0000:07:00.0"


def test_contradictory_sources_are_explicit_not_silently_combined(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path,utilization="10")
    monkeypatch.setattr(gt.shutil,"which",lambda name:"/fake/"+name)
    fixture=json.dumps({"gpu":[{"product_name":"RX 7900 XTX","gpu_usage":90}]})
    def run(args,**kwargs):
        if "amd-smi" in args[0]: return subprocess.CompletedProcess(args,0,fixture,"")
        return subprocess.CompletedProcess(args,1,"","not available")
    report=gt.collect_amd_telemetry(tmp_path,now=1000,runner=run)
    assert report["measurements"]["utilization"]["status"]=="contradictory"
    conflict=next(values for key,values in report["conflicts"].items() if key.endswith(":utilization"))
    assert set(x["source"] for x in conflict)=={"drm_sysfs","amd-smi"}


def test_provider_timeout_and_exit_errors_are_retained(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path)
    monkeypatch.setattr(gt.shutil,"which",lambda name:"/fake/"+name)
    def timeout(*args,**kwargs): raise subprocess.TimeoutExpired(args[0],kwargs.get("timeout"))
    timed=gt.collect_amd_telemetry(tmp_path,now=1000,runner=timeout)
    assert "timeout" in timed["provider_errors"]["amd-smi"]
    def denied(*args,**kwargs): raise PermissionError("permission denied")
    denied_report=gt.collect_amd_telemetry(tmp_path,now=1000,runner=denied)
    assert "permission denied" in denied_report["provider_errors"]["amd-smi"]
    def bad_exit(*args,**kwargs): return subprocess.CompletedProcess(args[0],13,"","not permitted")
    failed=gt.collect_amd_telemetry(tmp_path,now=1000,runner=bad_exit)
    assert "exited 13" in failed["provider_errors"]["amd-smi"]


def test_stale_readings_are_not_marked_current_and_device_drop_is_safe(tmp_path,monkeypatch):
    from intentshell.desktop import gpu_telemetry as gt
    make_sysfs(tmp_path)
    monkeypatch.setattr(gt.shutil,"which",lambda name:None)
    sample=gt.collect_amd_telemetry(tmp_path,now=1000)
    stale=gt.mark_stale(sample,now=1016,stale_after=15)
    assert stale["measurements"]["utilization"]["status"]=="stale"
    assert sample["measurements"]["utilization"]["status"]=="available"
    for path in (tmp_path/"card0/device").rglob("*"):
        if path.is_file(): path.unlink()
    (tmp_path/"card0/device/vendor").write_text("0x1234")
    dropped=gt.collect_amd_telemetry(tmp_path,now=1017)
    assert dropped["amd_device_count"]==0 and dropped["measurements"]["utilization"]["status"]=="unsupported"


def test_rocm_parser_clock_units_and_malformed_values():
    from intentshell.desktop.stats import _parse_rocm_smi_metrics
    parsed=_parse_rocm_smi_metrics("GPU[0] : GFX Clock (MHz): 2400 MHz\nGPU[0] : Memory Clock (MHz): 2.5 GHz")
    assert parsed["core_clock_mhz"]==2400 and parsed["memory_clock_mhz"]==2500
    assert parsed["raw"]["core_clock"]=="2400 MHz"
    malformed=_parse_rocm_smi_metrics("GPU[0] : GFX Clock: 2400")
    assert malformed["core_clock_mhz"] is None


def test_desktop_gpu_snapshot_is_nonblocking_and_sampler_stops_cleanly(monkeypatch):
    from intentshell.desktop import stats
    stats.shutdown_gpu_sampler()
    stats._gpu_cached=None;stats._gpu_cached_at=0;stats._gpu_cached_key=None
    monkeypatch.setattr(stats,"get_gpu",lambda:{"kind":"amd","present":True,"name":"RX","label":"RX","detail":"RX — 12% util","method":"fixture","telemetry":{"cache_key":"pci:0000:03:00.0","measurements":{}}})
    pending=stats.get_gpu_async()
    assert pending["method"]=="pending"
    stats._gpu_future.result(timeout=2)
    ready=stats.get_gpu_async()
    assert ready["name"]=="RX"
    monkeypatch.setattr(stats,"get_gpu",lambda:{"kind":"amd","present":True,"name":"RX2","label":"RX2","detail":"RX2","method":"fixture","telemetry":{"cache_key":"pci:0000:04:00.0","measurements":{}}})
    stats._gpu_cached_at=0
    stats.get_gpu_async()
    stats._gpu_future.result(timeout=2)
    changed=stats.get_gpu_async()
    assert changed["name"]=="RX2" and changed["telemetry_cache_invalidated"] is True
    stats.shutdown_gpu_sampler()
    assert stats.get_gpu_async()["name"]=="RX2"
    stats.shutdown_gpu_sampler()


def test_cli_stats_json_and_dashboard_use_same_measurement_contract(monkeypatch,capsys):
    from intentshell import cli
    from intentshell.desktop import stats
    class Store:
        def stats(self): return {"total":0,"success":0,"failed":0,"auto_applied":0,"learned_rules":0}
        def close(self): pass
    monkeypatch.setattr("intentshell.learning.LearningStore",Store)
    fixture={"kind":"amd","present":True,"name":"RX 7900 XTX","label":"RX 7900 XTX","detail":"RX 7900 XTX — 37% util · partial telemetry","method":"drm_sysfs",
        "utilization_pct":37,"telemetry":{"measurements":{"utilization":{"source":"drm_sysfs","unit":"%","value":37,"status":"available"}}}}
    monkeypatch.setattr(stats,"get_gpu",lambda:fixture)
    cli.cmd_stats(SimpleNamespace(json=True,system=True))
    output=json.loads(capsys.readouterr().out)
    assert output["system"]["gpu"]["telemetry"]["measurements"]["utilization"]["value"]==37
    assert stats._amd_gpu_result({"device_count":1,"measurements":{"identity":{"status":"available","value":"RX 7900 XTX","source":"drm_sysfs"},
        "utilization":{"status":"available","value":37},"vram_used":{"status":"unsupported"},"vram_total":{"status":"unsupported"},"temperature":{"status":"unsupported"}}})["detail"]==fixture["detail"]
