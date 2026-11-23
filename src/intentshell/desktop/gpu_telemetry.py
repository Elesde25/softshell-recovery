"""Read-only Linux AMD GPU telemetry with per-field provenance.

This module never installs tools or writes sysfs. Optional command providers are
probed only when present; sysfs remains useful when ROCm utilities are absent.
"""
from __future__ import annotations
import json
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

FIELDS = ("identity", "utilization", "vram_used", "vram_total", "temperature", "power", "core_clock", "memory_clock")


def _stamp(now: Optional[float] = None) -> str:
    return datetime.fromtimestamp(time.time() if now is None else now, timezone.utc).isoformat(timespec="milliseconds")


def _measurement(source: str, timestamp: str, unit: str, raw: Any = None, value: Any = None,
                 status: str = "available", error: Optional[str] = None) -> dict[str, Any]:
    return {"source": source, "collected_at": timestamp, "unit": unit, "raw": raw,
            "value": value, "status": status, "error": error}


def _unavailable(source: str, timestamp: str, unit: str, status: str, error: Optional[str] = None) -> dict[str, Any]:
    return _measurement(source, timestamp, unit, status=status, error=error)


def _read(path: Path) -> tuple[Optional[str], Optional[str]]:
    try:
        return path.read_text(encoding="utf-8").strip(), None
    except FileNotFoundError:
        return None, "unsupported interface"
    except PermissionError as exc:
        return None, f"permission denied: {exc}"
    except OSError as exc:
        return None, f"{type(exc).__name__}: {exc}"


def _float(text: Optional[str]) -> Optional[float]:
    if text is None: return None
    match = re.search(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)", text.replace(",", ""))
    try: return float(match.group(0)) if match else None
    except ValueError: return None


def _sysfs_card(card: Path, timestamp: str) -> Optional[dict[str, Any]]:
    device = card / "device"
    vendor, err = _read(device / "vendor")
    if err or not vendor or vendor.lower() not in {"0x1002", "1002"}: return None
    product, _ = _read(device / "product_name")
    device_id, _ = _read(device / "device")
    model = product or ({"0x744c": "AMD Radeon RX 7900 XTX", "744c": "AMD Radeon RX 7900 XTX"}.get((device_id or "").lower()) or f"AMD GPU ({device_id or 'model unavailable'})")
    from .gpu_identity import from_sysfs
    stable_identity=from_sysfs(card,card.parent)
    try: driver = (device / "driver").resolve(strict=True).name
    except FileNotFoundError: driver = None
    except OSError: driver = None
    result: dict[str, Any] = {"index": int(re.search(r"\d+", card.name).group(0)), "device": device,
        "driver": driver, "gpu_identity":stable_identity, "identity": _measurement("drm_sysfs", timestamp, "model", product or device_id, model)}
    direct = (("utilization", "gpu_busy_percent", "%", 1.0),
              ("vram_used", "mem_info_vram_used", "MiB", 1 / (1024.0 * 1024.0)),
              ("vram_total", "mem_info_vram_total", "MiB", 1 / (1024.0 * 1024.0)))
    for field, filename, unit, scale in direct:
        raw, error = _read(device / filename)
        number = _float(raw)
        status = "available" if number is not None else ("error" if error and "permission" in error else "unsupported")
        result[field] = _measurement("drm_sysfs", timestamp, unit, raw, number * scale if number is not None else None, status, error if status != "available" else None)
    hwmon_roots = sorted((device / "hwmon").glob("hwmon*")) if (device / "hwmon").is_dir() else []
    sensors: list[tuple[str, Path, str, float]] = []
    for hwmon in hwmon_roots:
        for pattern, field, unit, scale in (("temp*_input", "temperature", "°C", 0.001), ("power*_input", "power", "W", 0.000001), ("freq1_input", "core_clock", "MHz", 1.0), ("freq2_input", "memory_clock", "MHz", 1.0)):
            for sensor in sorted(hwmon.glob(pattern)):
                sensors.append((field, sensor, unit, scale))
    for field, path, unit, scale in sensors:
        if field in result and result[field].get("status") == "available": continue
        raw, error = _read(path); number = _float(raw)
        status = "available" if number is not None else ("error" if error and "permission" in error else "unsupported")
        result[field] = _measurement("drm_sysfs", timestamp, unit, raw, number * scale if number is not None else None, status, error if status != "available" else None)
    for field, unit in (("temperature", "°C"), ("power", "W"), ("core_clock", "MHz"), ("memory_clock", "MHz")):
        result.setdefault(field, _unavailable("drm_sysfs", timestamp, unit, "unsupported"))
    return result


def parse_amd_smi_json(text: str, timestamp: Optional[str] = None) -> dict[str, dict[str, Any]]:
    """Best-effort parse AMD SMI JSON by semantic key; unknown keys stay absent."""
    stamp = timestamp or _stamp()
    try: doc = json.loads(text)
    except (TypeError, ValueError) as exc:
        return {field: _unavailable("amd-smi", stamp, unit, "malformed", str(exc)) for field, unit in _field_units().items()}
    found: dict[str, Any] = {}
    aliases = {
        "identity": {"product_name", "name", "gpu_name", "card_series"},
        "utilization": {"gfx_activity", "gpu_usage", "gpu_utilization", "utilization", "gpu_use"},
        "vram_used": {"vram_used", "memory_used", "used_vram", "vram_usage"},
        "vram_total": {"vram_total", "memory_total", "total_vram"},
        "temperature": {"temperature", "temp", "edge_temperature"},
        "power": {"power", "socket_power", "current_socket_graphics_package_power"},
        "core_clock": {"gfx_clock", "gpu_clock", "sclk", "core_clock"},
        "memory_clock": {"mem_clock", "mclk", "memory_clock"},
    }
    def walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for key, value in obj.items():
                normalized = re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")
                for field, options in aliases.items():
                    if normalized in options and field not in found: found[field] = value
                walk(value)
        elif isinstance(obj, list):
            for item in obj: walk(item)
    walk(doc)
    output = {}
    for field, unit in _field_units().items():
        raw = found.get(field)
        if raw is None:
            output[field] = _unavailable("amd-smi", stamp, unit, "unsupported")
            continue
        if field == "identity":
            output[field] = _measurement("amd-smi", stamp, unit, str(raw), str(raw))
            continue
        number = _float(str(raw)); raw_unit = str(raw).lower()
        if number is None:
            output[field] = _unavailable("amd-smi", stamp, unit, "malformed", "measurement is not numeric")
            continue
        # Convert known provider units only. Bare memory values are not guessed.
        if field in ("vram_used", "vram_total"):
            if "gib" in raw_unit: number *= 1024
            elif re.search(r"\bgb\b", raw_unit): number *= 1_000_000_000 / (1024 * 1024)
            elif "kib" in raw_unit: number /= 1024
            elif re.search(r"\bkb\b", raw_unit): number *= 1000 / (1024 * 1024)
            elif "mib" in raw_unit: pass
            elif re.search(r"\bmb\b", raw_unit): number *= 1_000_000 / (1024 * 1024)
            elif "byte" in raw_unit or re.search(r"\bb\b", raw_unit): number /= 1024 * 1024
            else:
                output[field] = _unavailable("amd-smi", stamp, unit, "malformed", "memory unit missing")
                continue
        elif field in ("utilization",) and "%" in raw_unit:
            pass
        elif field == "temperature" and ("f" in raw_unit and "°c" not in raw_unit):
            number = (number - 32) * 5 / 9
        elif field == "power" and "mw" in raw_unit: number /= 1000
        elif field in ("core_clock", "memory_clock") and "ghz" in raw_unit: number *= 1000
        output[field] = _measurement("amd-smi", stamp, unit, raw, number)
    return output


def _field_units() -> dict[str, str]:
    return {"identity": "model", "utilization": "%", "vram_used": "MiB", "vram_total": "MiB",
            "temperature": "°C", "power": "W", "core_clock": "MHz", "memory_clock": "MHz"}


def _provider_metrics(root: Path, runner: Callable[..., Any], timestamp: str, tool: str) -> tuple[list[tuple[Any,dict[str,dict[str,Any]]]], Optional[str]]:
    executable=shutil.which(tool)
    if not executable: return [],"missing dependency"
    command=[executable,"metric","--json"] if tool=="amd-smi" else [executable,"--showproductname","--showuse","--showmemuse","--showmeminfo","vram","--showtemp","--showpower"]
    try: completed=runner(command,capture_output=True,text=True,timeout=2,check=False)
    except subprocess.TimeoutExpired: return [],"provider timeout"
    except PermissionError as exc: return [],f"permission denied: {exc}"
    except OSError as exc: return [],f"{type(exc).__name__}: {exc}"
    if completed.returncode!=0: return [],f"provider exited {completed.returncode}: {(completed.stderr or '')[:300]}"
    if tool=="amd-smi":
        from .gpu_identity import provider_records_from_json
        records=provider_records_from_json(completed.stdout or "",tool)
        return [(identity,parse_amd_smi_json(json.dumps(record),timestamp)) for identity,record in records],None
    from .stats import _parse_rocm_smi_metrics
    from .gpu_identity import provider_identities_from_rocm_text,identity_from_provider
    text=completed.stdout or ""
    groups:dict[str,list[str]]={}
    for line in text.splitlines():
        match=re.match(r"\s*GPU\[(\d+)\]",line,re.I)
        if match: groups.setdefault(match.group(1),[]).append(line)
    rows=[]
    if groups:
        for index,lines in sorted(groups.items(),key=lambda pair:int(pair[0])):
            block="\n".join(lines);parsed=_parse_rocm_smi_metrics(block)
            idents=provider_identities_from_rocm_text(block,tool)
            if idents: identity=idents[0]
            else: identity=identity_from_provider({"model":parsed.get("name"),"provider_id":index},tool)
            rows.append((identity,_rocm_metric_measurements(parsed,timestamp,tool)))
        return rows,None
    parsed=_parse_rocm_smi_metrics(text)
    identity=identity_from_provider({"model":parsed.get("name")},tool)
    return [(identity,_rocm_metric_measurements(parsed,timestamp,tool))],None


def _rocm_metric_measurements(parsed:dict[str,Any],timestamp:str,tool:str)->dict[str,dict[str,Any]]:
    values={"identity":(parsed.get("name"),"model"),"utilization":(parsed.get("utilization_pct"),"%"),
        "vram_used":(parsed.get("vram_used"),"MiB"),"vram_total":(parsed.get("vram_total"),"MiB"),
        "temperature":(parsed.get("temp_c"),"°C"),"power":(parsed.get("power_w"),"W"),
        "core_clock":(parsed.get("core_clock_mhz"),"MHz"),"memory_clock":(parsed.get("memory_clock_mhz"),"MHz")}
    output={};raw_fields=parsed.get("raw",{})
    for field,(value,unit) in values.items():
        raw=raw_fields.get(field,value)
        output[field]=(_measurement(tool,timestamp,unit,raw,value) if value is not None else _unavailable(tool,timestamp,unit,"unsupported"))
    return output


def mark_stale(snapshot: dict[str, Any], *, now: Optional[float] = None, stale_after: float = 15.0) -> dict[str, Any]:
    """Return a copy whose old measurements are explicitly stale, never refreshed implicitly."""
    reference = time.time() if now is None else now
    result = json.loads(json.dumps(snapshot))
    collections=[result.get("measurements", {})]
    collections.extend(device.get("measurements", {}) for device in result.get("devices", []))
    for measurements in collections:
        for item in measurements.values():
            if item.get("status") != "available": continue
            try: age = max(0.0, reference - datetime.fromisoformat(item["collected_at"]).timestamp())
            except (KeyError, ValueError, TypeError):
                item["status"] = "error"; item["error"] = "invalid sample timestamp"; continue
            item["age_seconds"] = age
            if age > stale_after:
                item["status"] = "stale"; item["error"] = f"sample age {age:.1f}s exceeds {stale_after:.1f}s"
    return result


def collect_amd_telemetry(sysfs_root: Path | str = "/sys/class/drm", *, now: Optional[float] = None,
                          runner: Callable[..., Any] = subprocess.run, freshness_seconds: float = 15.0) -> dict[str, Any]:
    """Collect AMD sysfs readings and merge optional provider data only after identity matching."""
    from .gpu_identity import from_sysfs, map_provider_identity
    stamp=_stamp(now); root=Path(sysfs_root); cards=[]; identities=[]
    try:
        for card in sorted(root.glob("card[0-9]*")):
            if not re.fullmatch(r"card\d+",card.name): continue
            identity=from_sysfs(card,root)
            if identity.vendor_id: identities.append(identity)
            item=_sysfs_card(card,stamp)
            if item is not None: cards.append(item)
    except OSError: pass
    selected={field:cards[0][field] for field in _field_units() if cards and field in cards[0]}
    if not selected: selected={field:_unavailable("drm_sysfs",stamp,unit,"unsupported") for field,unit in _field_units().items()}
    provider_errors:dict[str,str]={}; conflicts:dict[str,list[dict[str,Any]]]={}; mappings={}
    providers=("amd-smi","rocm-smi")
    card_readings={card["gpu_identity"].stable_key:{field:card[field] for field in _field_units() if field in card} for card in cards}
    if not cards:
        for tool in providers: mappings[tool]={"status":"UNMAPPED","device_key":None,"evidence":[],"reason":"no AMD sysfs device discovered"}
    for tool in (providers if cards else []):
        rows,err=_provider_metrics(root,runner,stamp,tool)
        if err:
            provider_errors[tool]=err
            mappings[tool]={"status":"UNMAPPED","device_key":None,"evidence":[],"reason":err}
            continue
        if not rows:
            reason="provider response contains no identity-bearing measurement records"
            provider_errors[tool]=reason
            mappings[tool]={"status":"UNMAPPED","device_key":None,"evidence":[],"reason":reason}
            continue
        population=[identity for identity,_ in rows]; outcomes=[]
        for provider_identity,provided in rows:
            mapping=map_provider_identity(provider_identity,identities,population)
            target_key=mapping.get("device_key")
            if mapping["status"]!="MATCHED" or target_key not in card_readings:
                if mapping["status"]=="MATCHED":
                    mapping={**mapping,"status":"AMBIGUOUS","device_key":None,"reason":"provider identity matched a non-AMD DRM device"}
                outcomes.append({**mapping,"provider_id":provider_identity.provider_id,"provider_model":provider_identity.model})
                continue
            malformed=[field for field,item in provided.items() if item.get("status")=="malformed"]
            if malformed: provider_errors[tool]="malformed measurements: "+", ".join(sorted(malformed))
            outcomes.append({**mapping,"provider_id":provider_identity.provider_id,"provider_model":provider_identity.model})
            target=card_readings[target_key]
            for field,item in provided.items():
                if item.get("status")!="available": continue
                old=target.get(field)
                if old and old.get("status")=="available" and field!="identity":
                    a,b=old.get("value"),item.get("value")
                    if isinstance(a,(int,float)) and isinstance(b,(int,float)) and abs(a-b)>max(2.0,abs(a)*0.15):
                        conflicts.setdefault(target_key+":"+field,[]).extend(({"source":old.get("source"),"value":a,"unit":old.get("unit")},
                            {"source":item.get("source"),"value":b,"unit":item.get("unit")}))
                        target[field]=dict(old);target[field]["status"]="contradictory"
                        target[field]["error"]=f"conflicting providers: {old.get('source')} vs {item.get('source')}"
                        continue
                target[field]=item
        mappings[tool]=outcomes[0] if len(outcomes)==1 else {"status":"MATCHED" if outcomes and all(o["status"]=="MATCHED" for o in outcomes) else ("AMBIGUOUS" if any(o["status"]=="AMBIGUOUS" for o in outcomes) else "UNMAPPED"),"records":outcomes,"device_key":None,"evidence":["per-record identity mapping"],"reason":None}
        if any(outcome["status"]!="MATCHED" for outcome in outcomes):
            provider_errors[tool]="one or more provider records are ambiguous or unmapped; unmatched measurements were not applied"
    if cards: selected=card_readings[cards[0]["gpu_identity"].stable_key]
    selected.setdefault("identity",_unavailable("unknown",stamp,"model","unsupported"))
    reference=time.time() if now is None else now
    for item in selected.values():
        if item.get("status")=="available":
            try: age=max(0.0,reference-datetime.fromisoformat(item["collected_at"]).timestamp())
            except Exception: age=0.0
            item["age_seconds"]=age
            if age>freshness_seconds: item["status"]="stale";item["error"]=f"sample age {age:.1f}s exceeds {freshness_seconds:.1f}s"
    driver=cards[0].get("driver") if cards else None
    device_reports=[]
    for identity in identities:
        matched={}
        statuses=[]
        for tool,mapping in mappings.items():
            records=mapping.get("records",[]) if isinstance(mapping,dict) else []
            if mapping.get("device_key")==identity.stable_key and mapping.get("status")=="MATCHED": matched[tool]=mapping
            for record in records:
                statuses.append(record.get("status"))
                if record.get("device_key")==identity.stable_key and record.get("status")=="MATCHED": matched[tool]=record
            if not records: statuses.append(mapping.get("status"))
        status="MATCHED" if matched else ("AMBIGUOUS" if "AMBIGUOUS" in statuses and identity.vendor_name=="AMD" else ("UNMAPPED" if identity.vendor_name=="AMD" and mappings else "SYSFS_ONLY"))
        report={"identity":identity.to_dict(),"mapping_status":status,"provider_mappings":matched,"measurements":{}}
        card=next((c for c in cards if c["gpu_identity"].stable_key==identity.stable_key),None)
        if card: report["measurements"]=card_readings.get(identity.stable_key,{})
        device_reports.append(report)
    cache_key=cards[0]["gpu_identity"].stable_key if cards else None
    cache_keys=[card["gpu_identity"].stable_key for card in cards]
    return {"schema_version":1,"collected_at":stamp,"device_count":len(identities),"amd_device_count":len(cards),
        "cache_key":cache_key,"cache_keys":cache_keys,"devices":device_reports,"driver":driver,"driver_available":bool(driver),"measurements":selected,
        "provider_errors":provider_errors,"provider_mappings":mappings,"conflicts":conflicts,
        "provider_order":["amd-smi","rocm-smi","drm_sysfs"],"freshness_seconds":freshness_seconds}
