"""Stable, evidence-backed GPU identities and provider-to-DRM mapping."""
from __future__ import annotations
from dataclasses import asdict, dataclass
import json
import re
from pathlib import Path
from typing import Any, Iterable, Optional

_PCI = re.compile(r"^(?:0x)?([0-9a-fA-F]{4}):(?:0x)?([0-9a-fA-F]{2}):(?:0x)?([0-9a-fA-F]{2})\.?([0-7])$")
_VENDOR_NAMES = {"0x1002":"AMD", "1002":"AMD", "0x10de":"NVIDIA", "10de":"NVIDIA", "0x8086":"Intel", "8086":"Intel"}


def normalize_pci(value: Optional[str]) -> Optional[str]:
    if not value: return None
    text=value.strip().lower()
    match=_PCI.match(text)
    if not match: return None
    domain,bus,device,function=match.groups()
    return f"{domain}:{bus}:{device}.{function}"


def _normalize_id(value: Optional[str]) -> Optional[str]:
    if not value: return None
    text=value.strip().lower()
    try:
        number=int(text,16) if text.startswith("0x") or re.fullmatch(r"[0-9a-f]{4}",text) else int(text,10)
        return f"0x{number:04x}" if 0<=number<=0xffff else None
    except ValueError: return None


def _read(path: Path) -> Optional[str]:
    try: return path.read_text(encoding="utf-8").strip()
    except OSError: return None


def _pci_from_sysfs(device: Path) -> Optional[str]:
    try:
        resolved=device.resolve(strict=True)
        pci=normalize_pci(resolved.name)
        if pci: return pci
    except OSError: pass
    uevent=_read(device/"uevent") or ""
    for line in uevent.splitlines():
        key,sep,value=line.partition("=")
        if sep and key in {"PCI_SLOT_NAME", "PCI_BDF"}: return normalize_pci(value)
    return None


@dataclass(frozen=True)
class GPUIdentity:
    pci_bdf: Optional[str]
    vendor_id: Optional[str]
    device_id: Optional[str]
    vendor_name: Optional[str]
    render_node: Optional[str]
    sysfs_path: Optional[str]
    provider: Optional[str]
    provider_id: Optional[str]
    model: Optional[str]
    description: Optional[str]
    driver: Optional[str] = None

    @property
    def stable_key(self) -> Optional[str]:
        if self.pci_bdf: return "pci:"+self.pci_bdf
        if self.vendor_id and self.device_id and self.sysfs_path:
            return f"sysfs:{self.vendor_id}:{self.device_id}:{self.sysfs_path}"
        return None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self) | {"stable_key":self.stable_key}


def from_sysfs(card: Path, root: Optional[Path] = None) -> GPUIdentity:
    device=card/"device"
    vendor=_read(device/"vendor"); device_id=_read(device/"device")
    try: real_device=device.resolve(strict=True)
    except OSError: real_device=device
    render=None; search_root=root or card.parent
    try:
        for candidate in sorted(search_root.glob("renderD*")):
            try:
                if (candidate/"device").resolve(strict=True)==real_device:
                    render=candidate.name; break
            except OSError: continue
    except OSError: pass
    pci=_pci_from_sysfs(device); vendor_norm=_normalize_id(vendor); device_norm=_normalize_id(device_id); vendor_name=_VENDOR_NAMES.get(vendor_norm or "")
    product=_read(device/"product_name")
    known_models={("0x1002","0x744c"):"AMD Radeon RX 7900 XTX"}
    if not product and vendor_name and device_id:
        product=known_models.get((vendor_norm,device_norm),f"{vendor_name} GPU ({device_id})")
    try: driver=(device/"driver").resolve(strict=True).name
    except OSError: driver=None
    return GPUIdentity(pci,vendor_norm,device_norm,vendor_name,render,
        str(real_device) if real_device.exists() else None,"drm_sysfs",card.name,product,driver,driver)


def identity_from_provider(record: dict[str, Any], provider: str) -> GPUIdentity:
    normalized={re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_"):value for key,value in record.items()}
    def first(*names):
        for name in names:
            value=normalized.get(name)
            if value is not None and str(value).strip(): return str(value).strip()
        return None
    bus=first("pci_bdf","bdf","pci_bus_id","bus_id","pci_address","pci_bus")
    if bus:
        match=re.search(r"(?:0x)?[0-9a-fA-F]{4}:(?:0x)?[0-9a-fA-F]{2}:(?:0x)?[0-9a-fA-F]{2}\.?[0-7]",bus)
        bus=match.group(0) if match else None
    if bus is None and all(normalized.get(k) is not None for k in ("domain","bus","device","function")):
        try: bus=f"{int(str(normalized['domain']),0):04x}:{int(str(normalized['bus']),0):02x}:{int(str(normalized['device']),0):02x}.{int(str(normalized['function']),0)}"
        except (TypeError,ValueError): pass
    vendor=first("vendor_id","vendor")
    if not vendor and "amd" in provider.lower(): vendor="0x1002"
    device=first("device_id","pci_device_id","device_identifier"); model=first("product_name","model","name","gpu_name")
    vendor_norm=_normalize_id(vendor);device_norm=_normalize_id(device)
    return GPUIdentity(normalize_pci(bus),vendor_norm,device_norm,
        _VENDOR_NAMES.get(vendor_norm or ""),first("render_node"),None,provider,
        first("provider_id","gpu_id","index","id"),model,first("description"),None)


def provider_records_from_json(text: str, provider: str) -> list[tuple[GPUIdentity, dict[str, Any]]]:
    try: document=json.loads(text)
    except (TypeError,ValueError): return []
    records=[]
    id_keys={"product_name","model","name","gpu_name","pci_bus_id","pci_bdf","bdf","bus_id","vendor_id","device_id"}
    def walk(obj: Any, inherited_id: Optional[str]=None):
        if isinstance(obj,dict):
            direct={re.sub(r"[^a-z0-9]+","_",str(k).lower()).strip("_"):v for k,v in obj.items()}
            if id_keys.intersection(direct):
                record=dict(obj)
                if inherited_id is not None and not any(k in direct for k in ("provider_id","gpu_id","index","id")):
                    record["provider_id"]=inherited_id
                records.append((identity_from_provider(record,provider),record))
                return
            for key,value in obj.items():
                match=re.search(r"(?:gpu|device)[^0-9]*(\d+)$",str(key),re.I)
                walk(value,match.group(1) if match else inherited_id)
        elif isinstance(obj,list):
            for index,value in enumerate(obj): walk(value,inherited_id if inherited_id is not None else str(index))
    walk(document)
    return records


def provider_identities_from_json(text: str, provider: str) -> list[GPUIdentity]:
    try: document=json.loads(text)
    except (TypeError,ValueError): return []
    aliases={key:key for key in ("product_name","gpu_name","pci_bus_id","pci_bdf","bdf","bus_id","vendor_id","device_id","render_node","gpu_id","index","domain","bus","device","function","description")}
    records=[]
    def walk(obj: Any, inherited_id: Optional[str]=None):
        if isinstance(obj,dict):
            record={}
            for key,value in obj.items():
                normalized=re.sub(r"[^a-z0-9]+","_",str(key).lower()).strip("_")
                if normalized in aliases and isinstance(value,(str,int,float)): record[aliases[normalized]]=str(value)
            if inherited_id is not None and not any(key in record for key in ("provider_id","gpu_id","index","id")):
                record["provider_id"]=inherited_id
            if any(k in record for k in ("product_name","gpu_name","pci_bus_id","pci_bdf","bdf","bus_id","vendor_id","device_id")):
                identity=identity_from_provider(record,provider)
                if identity not in records: records.append(identity)
            for key,value in obj.items():
                match=re.search(r"(?:gpu|device)[^0-9]*(\d+)$",str(key),re.I)
                walk(value,match.group(1) if match else inherited_id)
        elif isinstance(obj,list):
            for index,value in enumerate(obj): walk(value,inherited_id if inherited_id is not None else str(index))
    walk(document)
    return records


def provider_identities_from_rocm_text(text: str, provider: str="rocm-smi") -> list[GPUIdentity]:
    records: dict[str,dict[str,str]]={}
    for line in text.splitlines():
        match=re.match(r"\s*GPU\[(\d+)\]\s*:\s*(.*?)\s*:\s*(.*?)\s*$",line,re.I)
        if not match: continue
        index,label,value=match.groups(); record=records.setdefault(index,{"provider_id":index})
        low=label.lower()
        if "card series" in low or "product name" in low or "device name" in low:
            name=re.search(r"\[(.+?)\]",value)
            record["product_name"]=name.group(1) if name else value
        elif "card model" in low or "device id" in low: record["device_id"]=value
        elif "vendor id" in low: record["vendor_id"]=value
        if "pci" in low or "bus" in low:
            bdf=re.search(r"(?:0x)?[0-9a-fA-F]{4}:(?:0x)?[0-9a-fA-F]{2}:(?:0x)?[0-9a-fA-F]{2}\.?[0-7]",value)
            if bdf: record["pci_bdf"]=bdf.group(0)
    return [identity_from_provider(record,provider) for _,record in sorted(records.items(),key=lambda pair:int(pair[0]))]


def _model_key(model: Optional[str]) -> Optional[str]:
    if not model: return None
    text=re.sub(r"\b(advanced micro devices|amd|ati|radeon|graphics|inc\.?|corporation)\b", " ", model.lower())
    text=re.sub(r"[^a-z0-9]+", " ", text).strip()
    return text or None


def map_provider_identity(provider: GPUIdentity, devices: Iterable[GPUIdentity],
                          provider_population: Optional[Iterable[GPUIdentity]]=None) -> dict[str, Any]:
    """Match exact PCI, otherwise only unique hardware IDs/model evidence."""
    candidates=list(devices)
    if provider.pci_bdf:
        exact=[d for d in candidates if d.pci_bdf==provider.pci_bdf]
        if len(exact)>1: return {"status":"AMBIGUOUS","device_key":None,"evidence":["pci_bdf"],"reason":"duplicate physical PCI identities in sysfs"}
        if len(exact)==1:
            target=exact[0]; conflicts=[]
            if provider.vendor_id and target.vendor_id and provider.vendor_id!=target.vendor_id: conflicts.append("vendor ID mismatch")
            if provider.device_id and target.device_id and provider.device_id!=target.device_id: conflicts.append("device ID mismatch")
            if conflicts: return {"status":"AMBIGUOUS","device_key":None,"evidence":["pci_bdf"],"reason":"; ".join(conflicts)}
            return {"status":"MATCHED","device_key":target.stable_key,"evidence":["exact_pci_bdf"],"reason":None}
        return {"status":"UNMAPPED" if not exact else "AMBIGUOUS","device_key":None,"evidence":["pci_bdf"],"reason":"provider PCI address has no unique sysfs match"}
    if provider.render_node:
        render=Path(provider.render_node).name
        exact=[d for d in candidates if d.render_node==render]
        if len(exact)==1:
            target=exact[0]
            if provider.vendor_id and target.vendor_id and provider.vendor_id!=target.vendor_id:
                return {"status":"AMBIGUOUS","device_key":None,"evidence":["render_node"],"reason":"vendor ID mismatch"}
            return {"status":"MATCHED","device_key":target.stable_key,"evidence":["exact_render_node"],"reason":None}
        if exact: return {"status":"AMBIGUOUS","device_key":None,"evidence":["render_node"],"reason":"render node is not unique"}
    if provider.vendor_id and provider.device_id:
        pair=[d for d in candidates if d.vendor_id==provider.vendor_id and d.device_id==provider.device_id]
        peers=[p for p in (provider_population or [provider]) if p.vendor_id==provider.vendor_id and p.device_id==provider.device_id]
        if len(pair)==1 and len(peers)==1: return {"status":"MATCHED","device_key":pair[0].stable_key,"evidence":["unique_vendor_device_ids"],"reason":None}
        if pair or peers: return {"status":"AMBIGUOUS","device_key":None,"evidence":["vendor_device_ids"],"reason":"hardware IDs are not unique"}
    model_key=_model_key(provider.model)
    if model_key:
        matching=[d for d in candidates if _model_key(d.model)==model_key]
        peers=[p for p in (provider_population or [provider]) if _model_key(p.model)==model_key]
        if len(matching)==1 and len(peers)==1: return {"status":"MATCHED","device_key":matching[0].stable_key,"evidence":["unique_model_in_both_inventories"],"reason":None}
        if matching or peers: return {"status":"AMBIGUOUS","device_key":None,"evidence":["model_only"],"reason":"model is missing or not unique"}
    return {"status":"UNMAPPED","device_key":None,"evidence":[],"reason":"provider record lacks verifiable shared identity fields"}
