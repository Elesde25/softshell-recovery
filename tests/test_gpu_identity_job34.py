from __future__ import annotations
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))


def ident(pci=None,vendor="0x1002",device="0x744c",model="AMD Radeon RX 7900 XTX",key="drm_sysfs",provider_id=None):
    from intentshell.desktop.gpu_identity import GPUIdentity
    return GPUIdentity(pci,vendor,device,"AMD",None,"/sys/devices/fixture",key,provider_id,model,None)


def test_pci_normalization_and_provider_reordering_matches_bdf_not_index():
    from intentshell.desktop.gpu_identity import normalize_pci, identity_from_provider, map_provider_identity
    first=ident("0000:03:00.0",provider_id="card3")
    second=ident("0000:04:00.0",provider_id="card4")
    provider=identity_from_provider({"gpu_id":0,"product_name":"RX 7900 XTX","pci_bus_id":"0000:04:00.0","vendor_id":"0x1002","device_id":"0x744c"},"amd-smi")
    assert normalize_pci("0X0000:0X04:0X00.0")=="0000:04:00.0"
    result=map_provider_identity(provider,[first,second])
    assert result["status"]=="MATCHED" and result["device_key"]==second.stable_key
    assert result["evidence"]==["exact_pci_bdf"]


def test_render_node_mapping_is_used_only_when_unique():
    from intentshell.desktop.gpu_identity import identity_from_provider,map_provider_identity
    a=ident("0000:03:00.0");b=ident("0000:04:00.0")
    from dataclasses import replace
    a=replace(a,render_node="renderD128");b=replace(b,render_node="renderD129")
    provider=identity_from_provider({"render_node":"/dev/dri/renderD129"},"amd-smi")
    assert map_provider_identity(provider,[a,b])["device_key"]==b.stable_key
    duplicate=map_provider_identity(provider,[replace(a,render_node="renderD129"),replace(b,render_node="renderD129")])
    assert duplicate["status"]=="AMBIGUOUS"


def test_duplicate_models_and_hardware_ids_are_ambiguous():
    from intentshell.desktop.gpu_identity import identity_from_provider,map_provider_identity
    a=ident("0000:03:00.0");b=ident("0000:04:00.0")
    no_pci=identity_from_provider({"index":0,"product_name":"AMD Radeon RX 7900 XTX"},"rocm-smi")
    result=map_provider_identity(no_pci,[a,b],[no_pci,identity_from_provider({"index":1,"product_name":"AMD Radeon RX 7900 XTX"},"rocm-smi")])
    assert result["status"]=="AMBIGUOUS" and result["device_key"] is None
    vendor_device=identity_from_provider({"vendor_id":"0x1002","device_id":"0x744c"},"amd-smi")
    assert map_provider_identity(vendor_device,[a,b])["status"]=="AMBIGUOUS"


def test_missing_pci_can_match_only_unique_vendor_device_or_model():
    from intentshell.desktop.gpu_identity import identity_from_provider,map_provider_identity
    only=ident(None,key="drm_sysfs")
    via_ids=identity_from_provider({"vendor_id":"0x1002","device_id":"0x744c"},"amd-smi")
    result=map_provider_identity(via_ids,[only])
    assert result["status"]=="MATCHED" and result["evidence"]==["unique_vendor_device_ids"]
    unknown=identity_from_provider({"provider_id":0},"rocm-smi")
    assert map_provider_identity(unknown,[only])["status"]=="UNMAPPED"


def test_conflicting_bdf_vendor_or_device_does_not_map():
    from intentshell.desktop.gpu_identity import identity_from_provider,map_provider_identity
    amd=ident("0000:03:00.0")
    bad=identity_from_provider({"pci_bdf":"0000:03:00.0","vendor_id":"0x8086","device_id":"0x744c"},"amd-smi")
    result=map_provider_identity(bad,[amd])
    assert result["status"]=="AMBIGUOUS" and "vendor ID mismatch" in result["reason"]


def test_json_and_rocm_identity_records_retain_provider_ids():
    from intentshell.desktop.gpu_identity import provider_identities_from_json,provider_identities_from_rocm_text
    payload=json.dumps({"gpu":[{"gpu_id":8,"product_name":"RX A","pci_bus_id":"0000:04:00.0"},
        {"gpu_id":3,"product_name":"RX B","pci_bus_id":"0000:03:00.0"}]})
    records=provider_identities_from_json(payload,"amd-smi")
    assert [r.pci_bdf for r in records]==["0000:04:00.0","0000:03:00.0"]
    assert records[0].provider_id=="8"
    text="GPU[1] : Card series: Navi [Radeon RX A]\nGPU[1] : PCI Bus: 0000:04:00.0\nGPU[0] : Card series: Navi [Radeon RX B]\nGPU[0] : PCI Bus: 0000:03:00.0"
    parsed=provider_identities_from_rocm_text(text)
    assert [(x.provider_id,x.pci_bdf) for x in parsed]==[("0","0000:03:00.0"),("1","0000:04:00.0")]


def test_sysfs_identity_includes_pci_render_node_vendor_device_and_driver(tmp_path):
    from intentshell.desktop.gpu_identity import from_sysfs
    card=tmp_path/"card5";card.mkdir();dev=tmp_path/"devices"/"0000:06:00.0";dev.mkdir(parents=True)
    (card/"device").symlink_to(dev)
    (dev/"vendor").write_text("0x1002");(dev/"device").write_text("0x744c")
    (dev/"product_name").write_text("Radeon RX 7900 XTX")
    (tmp_path/"renderD132").mkdir();(tmp_path/"renderD132"/"device").symlink_to(dev)
    driver=tmp_path/"drivers"/"amdgpu";driver.mkdir(parents=True)
    (dev/"driver").symlink_to(driver)
    result=from_sysfs(card,tmp_path)
    assert result.pci_bdf=="0000:06:00.0" and result.vendor_id=="0x1002" and result.device_id=="0x744c"
    assert result.render_node=="renderD132" and result.provider_id=="card5"
    assert result.model=="Radeon RX 7900 XTX" and result.description=="amdgpu"
    assert result.stable_key=="pci:0000:06:00.0"
