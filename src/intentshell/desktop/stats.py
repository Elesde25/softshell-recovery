"""System statistics — accurate, well-formatted, no fabrication. 

CPU via /proc/stat deltas (real system usage, not PID 1)
MEM via /proc/meminfo + psutil fallback
GPU via nvidia-smi + rocm-smi + lspci + drm sysfs
Disk via shutil with human formatting
Health respects monitoring disabled
"""
from __future__ import annotations
import time, shutil, subprocess, os, re, pathlib, atexit, threading
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Optional, Tuple

# cache for CPU delta calculation
_last_cpu = None  # (total, idle, timestamp)

def _read_proc_stat() -> Optional[Tuple[int,int]]:
    try:
        with open("/proc/stat") as f:
            line = f.readline()
        parts = line.split()
        if parts[0] != "cpu": return None
        vals = list(map(int, parts[1:8]))  # user nice system idle iowait irq softirq
        total = sum(vals)
        idle = vals[3] + vals[4]  # idle + iowait
        return total, idle
    except: return None

def get_cpu_percent(sample_ms: int = 150) -> Dict:
    """Return dict {pct, label, detail} with real system CPU or honest fallback."""
    # try psutil if present (best)
    try:
        import psutil
        pct = psutil.cpu_percent(interval=sample_ms/1000)
        return {"pct": pct, "label": f"{pct:.1f}%", "detail": f"{pct:.1f}% utilization", "method": "psutil"}
    except: pass
    # /proc/stat delta
    try:
        a = _read_proc_stat()
        if not a: raise ValueError("no proc")
        time.sleep(sample_ms/1000)
        b = _read_proc_stat()
        if not b: raise ValueError("no proc2")
        total_d = b[0]-a[0]
        idle_d = b[1]-a[1]
        if total_d <= 0: pct = 0.0
        else: pct = (1 - idle_d/total_d)*100
        pct = max(0, min(100, pct))
        # also get per-core count and load avg
        try:
            load = os.getloadavg()[0]
            cpus = os.cpu_count() or 1
        except: load, cpus = 0, 1
        detail = f"{pct:.1f}% · load {load:.2f} on {cpus} cores"
        return {"pct": pct, "label": f"{pct:.1f}%", "detail": detail, "method": "proc_stat"}
    except Exception as e:
        return {"pct": None, "label": "—", "detail": f"CPU unavailable ({e}) — honest", "method": "none"}

def get_cpu_simple() -> str:
    """Legacy string API for Tk dashboard — prefers real percent."""
    d = get_cpu_percent(sample_ms=120)
    if d["pct"] is not None:
        return f"{d['detail']}"
    return d["detail"]

def get_memory() -> Dict:
    """Return {total, used, avail, pct, label, detail} with formatted GB."""
    try:
        import psutil
        vm = psutil.virtual_memory()
        total = vm.total
        avail = vm.available
        used = vm.total - vm.available
        pct = vm.percent
        return _mem_dict(total, used, avail, pct, "psutil")
    except: pass
    # /proc/meminfo
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":",1)
                info[k] = int(v.strip().split()[0])*1024  # kB -> B
        total = info.get("MemTotal", 0)
        avail = info.get("MemAvailable", info.get("MemFree",0))
        used = total - avail
        pct = (used/total*100) if total else 0
        return _mem_dict(total, used, avail, pct, "proc_meminfo")
    except: pass
    # free -b fallback
    try:
        out = subprocess.run(["free","-b"], capture_output=True, text=True, timeout=2)
        if out.returncode==0:
            for line in out.stdout.splitlines():
                if line.startswith("Mem:"):
                    parts = line.split()
                    total, used, free_ = int(parts[1]), int(parts[2]), int(parts[3])
                    avail = int(parts[6]) if len(parts)>6 else free_
                    pct = used/total*100 if total else 0
                    return _mem_dict(total, used, avail, pct, "free")
    except: pass
    return {"total":0,"used":0,"avail":0,"pct":None,"label":"—","detail":"Memory unavailable — honest","method":"none"}

def _mem_dict(total, used, avail, pct, method):
    def fmt(b): 
        if b >= 1<<30: return f"{b/(1<<30):.1f} GB"
        return f"{b/(1<<20):.0f} MB"
    label = f"{fmt(used)} / {fmt(total)}"
    detail = f"{fmt(used)} / {fmt(total)} ({pct:.0f}%)"
    return {"total":total,"used":used,"avail":avail,"pct":pct,"label":label,"detail":detail,"method":method}

def get_mem_string() -> str:
    d = get_memory()
    return d["detail"]

def get_disk(path: str = "/") -> Dict:
    try:
        total, used, free = shutil.disk_usage(path)
        pct = used/total*100 if total else 0
        def fmt(b): return f"{b/(1<<30):.1f} GB" if b >= 1<<30 else f"{b/(1<<20):.0f} MB"
        return {"total":total,"used":used,"free":free,"pct":pct,"label": f"{pct:.0f}% used","detail": f"{pct:.0f}% used — {fmt(free)} free of {fmt(total)}","method":"disk_usage"}
    except Exception as e:
        return {"pct":None,"label":"—","detail":f"Disk unavailable ({e})","method":"none"}

def get_disk_string(path="/") -> str:
    return get_disk(path)["detail"]

def _parse_rocm_smi_metrics(text: str) -> Dict:
    """Parse `rocm-smi --showproductname --showuse --showmemuse --showtemp --showpower`
    output into structured metrics.

    rocm-smi emits blocks like:

        ============================ ROCm System Management Interface ============================
        ================================== Concise Info ==========================================
        GPU[0]          : Card series:          Navi 31 [Radeon RX 7900 XTX]
        GPU[0]          : Card model:           0x744c
        ...
        GPU[0]          : GPU use (%):          37
        GPU[0]          : GPU memory use (%):   21
        GPU[0]          : Temperature (Sensor edge) (C): 54.0
        GPU[0]          : Current Socket Graphics Package Power (W): 96.0

    Older versions use a table with a header line instead. Both shapes are
    handled by keying on the label text rather than column position, so a
    layout change degrades to "unavailable" instead of producing junk.
    """
    metrics: Dict = {"name": None, "utilization_pct": None, "vram_used": None,
                     "vram_total": None, "temp_c": None, "power_w": None, "core_clock_mhz": None,
                     "memory_clock_mhz": None, "raw": {}}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("="):
            continue
        # Split "GPU[0] : Label: value" into label + value.
        if ":" not in line:
            continue
        parts = line.split(":")
        # Drop the leading "GPU[n]          " selector when present.
        if len(parts) >= 3 and parts[0].strip().upper().startswith("GPU["):
            label = ":".join(parts[1:-1]).strip()
            value = parts[-1].strip()
        else:
            label = ":".join(parts[:-1]).strip()
            value = parts[-1].strip()
        low = label.lower()
        if not value:
            continue
        # Card / product name — never a metric.
        if "card series" in low or "card model" in low or low in ("product name", "device name"):
            m = re.search(r"\[(.+?)\]", value)
            if m:
                metrics["name"] = m.group(1).strip()
            elif metrics["name"] is None and "series" in low:
                metrics["name"] = value
            continue
        if "gpu use" in low or ("utilization" in low and "memory" not in low):
            metrics["utilization_pct"] = _rocm_number(value); metrics["raw"]["utilization"] = value
        elif "memory use" in low or "vram use" in low:
            metrics["vram_pct"] = _rocm_number(value); metrics["raw"]["vram_pct"] = value
        elif any(token in low for token in ("gfx clock", "gpu clock", "sclk", "core clock")):
            metrics["core_clock_mhz"] = _clock_mhz(value); metrics["raw"]["core_clock"] = value
        elif any(token in low for token in ("memory clock", "mem clock", "mclk")):
            metrics["memory_clock_mhz"] = _clock_mhz(value); metrics["raw"]["memory_clock"] = value
        elif "temperature" in low and "sensor" not in low.replace("sensor edge", ""):
            t = _rocm_number(value)
            if t is not None and (metrics["temp_c"] is None or ("edge" in low and "edge" not in metrics["raw"].get("temperature_sensor", "").lower())):
                metrics["temp_c"] = t; metrics["raw"]["temperature"] = value; metrics["raw"]["temperature_sensor"] = label
        elif "temperature" in low:
            t = _rocm_number(value)
            if t is not None and (metrics["temp_c"] is None or ("edge" in low and "edge" not in metrics["raw"].get("temperature_sensor", "").lower())):
                metrics["temp_c"] = t; metrics["raw"]["temperature"] = value; metrics["raw"]["temperature_sensor"] = label
        elif "power" in low and "w)" in low:
            p = _rocm_number(value)
            if p is not None and metrics["power_w"] is None:
                metrics["power_w"] = p; metrics["raw"]["power"] = value
        # NOTE: check "used" before "total" — rocm-smi emits the label
        # "vram Total Used Memory (B)" which contains both words.
        elif ("used" in low and "memory" in low and "use (" not in low):
            # rocm-smi --showmeminfo vram labels the unit as "(B)" — raw bytes.
            metrics["vram_used"] = _rocm_memory_bytes(value, force_bytes="(b)" in low); metrics["raw"]["vram_used"] = value
        elif "vram total" in low or "total memory" in low:
            metrics["vram_total"] = _rocm_memory_bytes(value, force_bytes="(b)" in low); metrics["raw"]["vram_total"] = value
    return metrics


def _clock_mhz(value: str) -> Optional[float]:
    """Convert an explicitly-unitized clock to MHz; bare values stay unavailable."""
    number = _rocm_number(value)
    low = value.lower()
    if number is None: return None
    if "ghz" in low: return number * 1000.0
    if "mhz" in low: return number
    if "khz" in low: return number / 1000.0
    return None


def _rocm_number(value: str) -> Optional[float]:
    """First numeric token in a value string, or None."""
    m = re.search(r"-?\d+(?:\.\d+)?", value.replace(",", ""))
    if not m:
        return None
    try:
        return float(m.group())
    except ValueError:
        return None


def _rocm_memory_bytes(value: str, force_bytes: bool = False) -> Optional[float]:
    """Parse a memory value into MiB (float).

    Handles '1234 MB', '1.2 GB', '512MiB', and rocm-smi's raw-byte form
    ('25753026560(23.98GB)(B)') where the label already declares bytes.
    `force_bytes=True` treats a bare number as bytes — required because
    `--showmeminfo vram` prints raw bytes with a "(B)" unit on the label.
    """
    nums = re.findall(r"\d+(?:\.\d+)?", value.replace(",", ""))
    if not nums:
        return None
    if force_bytes:
        return float(nums[0]) / (1024.0 * 1024.0)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(GiB|GB|MiB|MB|KiB|KB|B)\b", value, re.IGNORECASE)
    if not m:
        # Bare values have no declared unit; do not guess MiB vs bytes.
        return None
    num = float(m.group(1))
    unit = m.group(2).lower()
    if unit == "gib": return num * 1024.0
    if unit == "gb": return num * 1_000_000_000.0 / (1024.0 * 1024.0)
    if unit == "kib": return num / 1024.0
    if unit == "kb": return num * 1000.0 / (1024.0 * 1024.0)
    if unit == "b": return num / (1024.0 * 1024.0)
    if unit == "mb": return num * 1_000_000.0 / (1024.0 * 1024.0)
    if unit == "mib": return num
    return None


def _fmt_mib(mib: Optional[float]) -> str:
    """Render MiB as '1.4 GB' style, honest about unknown."""
    if mib is None:
        return "unknown"
    if mib >= 1024:
        return f"{mib / 1024.0:.1f} GB"
    return f"{mib:.0f} MB"


def _gpu_metric_line(util: Optional[float], vram_used: Optional[float],
                     vram_total: Optional[float], temp_c: Optional[float]) -> str:
    """Build the compact 'util · vram · temp' sub-line shown in the GPU card.

    Only includes parts that are actually available, so an unavailable metric
    never renders as 'None' or a raw diagnostic line.
    """
    bits = []
    if util is not None:
        bits.append(f"{util:.0f}% util")
    if vram_used is not None and vram_total is not None:
        pct = (vram_used / vram_total * 100.0) if vram_total else None
        bits.append(f"VRAM {_fmt_mib(vram_used)}/{_fmt_mib(vram_total)}"
                    + (f" ({pct:.0f}%)" if pct is not None else ""))
    elif vram_used is not None:
        bits.append(f"VRAM {_fmt_mib(vram_used)}")
    elif vram_total is not None:
        bits.append(f"VRAM {_fmt_mib(vram_total)} total")
    if temp_c is not None:
        bits.append(f"{temp_c:.0f}°C")
    return " · ".join(bits)


def _get_gpu_legacy() -> Dict:
    """Detect NVIDIA, AMD, Intel — returns structured metrics where available.

    Contract: callers may always read `kind`, `present`, `name`, `label`,
    `detail`, `method`. `detail` is always a short human summary and must
    never be raw diagnostic output. Metric keys (`utilization_pct`,
    `vram_used_mib`, `vram_total_mib`, `temp_c`, `power_w`) are None when the
    metric is unavailable rather than absent, so callers can render a
    placeholder instead of crashing.
    """
    def _result(kind, name, detail, method, present=True, **metrics):
        base = {"kind": kind, "present": present, "name": name,
                "label": name, "detail": detail, "method": method,
                "utilization_pct": None, "vram_used_mib": None,
                "vram_total_mib": None, "temp_c": None, "power_w": None}
        base.update({k: v for k, v in metrics.items() if v is not None})
        return base

    # NVIDIA
    try:
        out = subprocess.run(["nvidia-smi","--query-gpu=name,memory.used,memory.total,utilization.gpu,temperature.gpu","--format=csv,noheader"],
                             capture_output=True, text=True, timeout=2)
        # Only trust real CSV output. A wrapper or a misconfigured driver can
        # exit 0 and print a banner/error block; feeding that into the parser
        # would put a diagnostic line in the dashboard card.
        first_line = (out.stdout or "").strip().splitlines()[0] if (out.stdout or "").strip() else ""
        if (out.returncode==0 and first_line and "," in first_line
                and not any(c in first_line for c in "[]=")):
            parts = [p.strip() for p in first_line.split(",")]
            name = parts[0] if parts and parts[0] else "NVIDIA GPU"
            used = _rocm_memory_bytes(parts[1]) if len(parts) >= 2 else None
            total = _rocm_memory_bytes(parts[2]) if len(parts) >= 3 else None
            util = _rocm_number(parts[3]) if len(parts) >= 4 else None
            temp = _rocm_number(parts[4]) if len(parts) >= 5 else None
            sub = _gpu_metric_line(util, used, total, temp) or "metrics unavailable"
            return _result("nvidia", name, f"{name} — {sub}", "nvidia-smi",
                           utilization_pct=util, vram_used_mib=used,
                           vram_total_mib=total, temp_c=temp)
    except Exception:
        pass

    # AMD ROCm — structured
    try:
        out = subprocess.run(["rocm-smi","--showproductname","--showuse","--showmemuse",
                              "--showmeminfo","vram","--showtemp","--showpower"],
                             capture_output=True, text=True, timeout=3)
        if out.returncode==0 and out.stdout.strip():
            m = _parse_rocm_smi_metrics(out.stdout)
            name = m.get("name") or "AMD GPU (ROCm)"
            used = m.get("vram_used")
            total = m.get("vram_total")
            util = m.get("utilization_pct")
            temp = m.get("temp_c")
            vram_pct = m.get("vram_pct")
            # If only a percentage was reported, keep the sub-line useful
            # without inventing byte counts.
            sub = _gpu_metric_line(util, used, total, temp)
            if not sub and vram_pct is not None:
                sub = f"VRAM {vram_pct:.0f}% used"
            if not sub:
                sub = "metrics unavailable"
            return _result("amd", name, f"{name} — {sub}", "rocm-smi",
                           utilization_pct=util, vram_used_mib=used,
                           vram_total_mib=total, temp_c=temp,
                           power_w=m.get("power_w"))
    except Exception:
        pass

    # AMD via lspci (name only — never claim metrics)
    try:
        out = subprocess.run(["lspci"], capture_output=True, text=True, timeout=2)
        if out.returncode==0:
            for line in out.stdout.splitlines():
                low=line.lower()
                if "vga" in low or "display" in low or "3d" in low:
                    if "amd" in low or "ati" in low or "radeon" in low:
                        name = line.split(":",2)[-1].strip() if ":" in line else line.strip()
                        return _result("amd", name, f"{name} — metrics unavailable (install rocm-smi)", "lspci")
                    if "nvidia" in low:
                        name = line.split(":",2)[-1].strip() if ":" in line else line.strip()
                        return _result("nvidia", name, f"{name} — metrics unavailable (nvidia-smi not running)", "lspci")
                    if "intel" in low:
                        name = line.split(":",2)[-1].strip() if ":" in line else line.strip()
                        return _result("intel", name, f"{name} — Intel integrated", "lspci")
    except Exception:
        pass

    # DRM sysfs (works without lspci)
    try:
        drm = pathlib.Path("/sys/class/drm")
        if drm.exists():
            for card in drm.iterdir():
                if card.name.startswith("card") and (card/"device/vendor").exists():
                    try:
                        vendor = (card/"device/vendor").read_text().strip().lower()
                        if "0x1002" in vendor:
                            return _result("amd", "AMD GPU", "AMD GPU — metrics unavailable (DRM detection only)", "drm")
                        if "0x10de" in vendor:
                            return _result("nvidia", "NVIDIA GPU", "NVIDIA GPU — metrics unavailable (DRM detection only)", "drm")
                        if "0x8086" in vendor:
                            return _result("intel", "Intel GPU", "Intel integrated graphics", "drm")
                    except Exception:
                        continue
    except Exception:
        pass

    # glxinfo fallback (renderer string only, never raw dump)
    try:
        out = subprocess.run(["glxinfo"], capture_output=True, text=True, timeout=2)
        if out.returncode==0:
            for line in out.stdout.splitlines():
                if "OpenGL renderer string" in line or line.strip().startswith("Device:"):
                    renderer = line.split(":",1)[-1].strip()
                    if renderer:
                        return _result("unknown", renderer, renderer, "glxinfo")
    except Exception:
        pass

    return _result("none", "No discrete GPU",
                   "No GPU detected or drivers not installed",
                   "none", present=False)


def _amd_gpu_result(snapshot: Dict) -> Optional[Dict]:
    if snapshot.get("device_count", 0) <= 0:
        return None
    measurements = snapshot["measurements"]
    def value(key):
        item = measurements.get(key, {})
        return item.get("value") if item.get("status") == "available" else None
    name = value("identity") or "AMD GPU"
    util, used, total, temp = value("utilization"), value("vram_used"), value("vram_total"), value("temperature")
    line = _gpu_metric_line(util, used, total, temp)
    detail = f"{name} — {line}" if line else f"{name} — metrics unavailable"
    method = measurements.get("identity", {}).get("source", "drm_sysfs")
    sources = {item.get("source") for item in measurements.values() if item.get("status") == "available" and item.get("source")}
    method = "mixed telemetry" if len(sources) > 1 else (next(iter(sources)) if sources else method)
    states = {item.get("status") for item in measurements.values()}
    mapping_states = {item.get("status") for item in snapshot.get("provider_mappings", {}).values()}
    if "AMBIGUOUS" in mapping_states: detail += " · provider mapping ambiguous"
    elif "UNMAPPED" in mapping_states: detail += " · provider mapping unverified"
    if "contradictory" in states: detail += " · conflicting readings"
    elif "stale" in states: detail += " · stale readings"
    elif "error" in states or "malformed" in states: detail += " · partial telemetry"
    elif "available" in states and "unsupported" in states: detail += " · partial telemetry"
    return {"kind":"amd", "present":True, "name":name, "label":name, "detail":detail[:180],
            "method":method, "utilization_pct":util, "vram_used_mib":used, "vram_total_mib":total,
            "temp_c":temp, "power_w":value("power"), "core_clock_mhz":value("core_clock"),
            "memory_clock_mhz":value("memory_clock"), "driver":snapshot.get("driver"),
            "driver_available":snapshot.get("driver_available", False), "telemetry":snapshot}


def get_gpu() -> Dict:
    """Synchronous GPU snapshot for CLI/tests; values preserve per-field provenance."""
    from .gpu_telemetry import collect_amd_telemetry
    snapshot = collect_amd_telemetry()
    amd = _amd_gpu_result(snapshot)
    if amd is not None:
        return amd
    result = _get_gpu_legacy()
    stamp = time.time()
    mapping = {"utilization":"utilization_pct", "vram_used":"vram_used_mib", "vram_total":"vram_total_mib",
               "temperature":"temp_c", "power":"power_w", "core_clock":"core_clock_mhz", "memory_clock":"memory_clock_mhz"}
    units = {"utilization":"%", "vram_used":"MiB", "vram_total":"MiB", "temperature":"°C",
             "power":"W", "core_clock":"MHz", "memory_clock":"MHz"}
    measurements = {"identity":{"source":result.get("method", "unknown"), "collected_at":stamp, "unit":"model",
        "raw":result.get("name"), "value":result.get("name"), "status":"available" if result.get("present") else "unsupported", "error":None}}
    for field, key in mapping.items():
        val = result.get(key)
        measurements[field] = {"source":result.get("method", "unknown"), "collected_at":stamp,
                               "unit":units[field], "raw":val, "value":val,
                               "status":"available" if val is not None else "unsupported", "error":None}
    result["driver"] = None; result["driver_available"] = False
    result["telemetry"] = {"schema_version":1, "collected_at":stamp, "measurements":measurements,
                           "provider_errors":{}, "conflicts":{}, "device_count":int(bool(result.get("present"))),
                           "driver":None, "driver_available":False}
    return result


_gpu_executor: Optional[ThreadPoolExecutor] = ThreadPoolExecutor(max_workers=1, thread_name_prefix="softshell-gpu")
_gpu_lock = threading.Lock()
_gpu_future = None
_gpu_cached: Optional[Dict] = None
_gpu_cached_at = 0.0
_gpu_cached_key: Optional[tuple[str, ...]] = None
_GPU_CACHE_SECONDS = 3.0
_GPU_STALE_SECONDS = 15.0


def get_gpu_async() -> Dict:
    """Return immediately with the last snapshot and refresh in one bounded worker."""
    global _gpu_future, _gpu_cached, _gpu_cached_at, _gpu_executor, _gpu_cached_key
    with _gpu_lock:
        if _gpu_executor is None:
            _gpu_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="softshell-gpu")
        if _gpu_future is not None and _gpu_future.done():
            try:
                fresh = _gpu_future.result()
                new_key = tuple(fresh.get("telemetry", {}).get("cache_keys") or ([fresh.get("telemetry", {}).get("cache_key")] if fresh.get("telemetry", {}).get("cache_key") else []))
                if _gpu_cached is not None and _gpu_cached_key != new_key:
                    fresh = dict(fresh); fresh["telemetry_cache_invalidated"] = True
                _gpu_cached = fresh; _gpu_cached_key = new_key; _gpu_cached_at = time.time()
            except Exception as exc:
                _gpu_cached = {"kind":"unknown", "present":False, "name":"GPU telemetry unavailable",
                    "label":"GPU telemetry unavailable", "detail":f"GPU collection failed ({type(exc).__name__})",
                    "method":"error", "telemetry":{"error":str(exc)}}
                _gpu_cached_key = None; _gpu_cached_at = time.time()
            _gpu_future = None
        if _gpu_future is None and (not _gpu_cached or time.time() - _gpu_cached_at >= _GPU_CACHE_SECONDS):
            _gpu_future = _gpu_executor.submit(get_gpu)
        if _gpu_cached:
            result = dict(_gpu_cached)
            if result.get("telemetry"):
                from .gpu_telemetry import mark_stale
                result["telemetry"] = mark_stale(result["telemetry"], stale_after=_GPU_STALE_SECONDS)
            if time.time() - _gpu_cached_at > _GPU_STALE_SECONDS:
                result["detail"] = f"{result.get('name', 'GPU')} — stale telemetry; refresh pending"
                result["telemetry_stale"] = True
            return result
        return {"kind":"unknown", "present":False, "name":"GPU telemetry pending", "label":"GPU telemetry pending",
                "detail":"GPU telemetry pending — collecting asynchronously", "method":"pending", "telemetry":{}}


def shutdown_gpu_sampler() -> None:
    """Stop queued telemetry work at desktop shutdown; idempotent."""
    global _gpu_future, _gpu_executor
    with _gpu_lock:
        if _gpu_future is not None and not _gpu_future.done(): _gpu_future.cancel()
        _gpu_future = None
        executor = _gpu_executor
        _gpu_executor = None
    if executor is not None: executor.shutdown(wait=False, cancel_futures=True)


atexit.register(shutdown_gpu_sampler)


def gpu_telemetry_tooltip(gpu: Dict) -> str:
    telemetry = gpu.get("telemetry", {})
    measurements = telemetry.get("measurements", {})
    lines = [gpu.get("detail", "GPU telemetry unavailable"), f"Provider: {gpu.get('method', 'unknown')}; driver: {gpu.get('driver') or 'unavailable'}"]
    for provider, mapping in telemetry.get("provider_mappings", {}).items():
        lines.append(f"{provider} mapping: {mapping.get('status','unknown')} ({mapping.get('reason') or ', '.join(mapping.get('evidence',[]))})")
    for device in telemetry.get("devices", []):
        ident=device.get("identity", {})
        lines.append(f"Device {ident.get('stable_key') or ident.get('sysfs_path') or 'identity unavailable'}: {ident.get('model') or 'model unavailable'} [{device.get('mapping_status','unknown')}]" )
    for key in ("utilization", "vram_used", "vram_total", "temperature", "power", "core_clock", "memory_clock"):
        item = measurements.get(key, {})
        if not item: continue
        value = item.get("value")
        rendered = "—" if value is None else str(value)
        age = item.get("age_seconds")
        age_text = f"; age {age:.1f}s" if isinstance(age, (int, float)) else ""
        lines.append(f"{key}: {rendered} {item.get('unit','')} [{item.get('status','unknown')}; {item.get('source','unknown')}; {item.get('collected_at','timestamp unavailable')}{age_text}]".rstrip())
        if item.get("error"): lines.append(f"  {item['error']}")
    for field, observations in telemetry.get("conflicts", {}).items():
        lines.append(f"{field}: conflicting sources {observations}")
    return "\n".join(lines)


def get_gpu_string() -> str:
    gpu=get_gpu_async(); detail=gpu.get("detail", "GPU telemetry unavailable")
    if gpu.get("method") and gpu.get("method")!="pending": detail += f" (via {gpu['method']})"
    telemetry=gpu.get("telemetry", {})
    keys=telemetry.get("cache_keys") or ([telemetry.get("cache_key")] if telemetry.get("cache_key") else [])
    if keys: detail += " · identities " + ", ".join(keys)
    mappings={item.get("status") for item in telemetry.get("provider_mappings", {}).values()}
    if "AMBIGUOUS" in mappings: detail += " · mapping ambiguous"
    elif "UNMAPPED" in mappings: detail += " · mapping unverified"
    return detail

def get_health_summary() -> Dict:
    """Correct health that does not claim Healthy when monitoring disabled."""
    try:
        from ..watch.config import load_watch_config
        cfg = load_watch_config()
        if not cfg.enabled:
            return {"status":"disabled","label":"Monitoring disabled","detail":"ShellWatch is off — enable to monitor. No status to report.","color":"muted","icon":"⏸"}
        from ..watch.incidents import load_incidents
        incs = load_incidents()
        open_n = len([i for i in incs if i["state"] not in ("resolved","dismissed")])
        if open_n == 0:
            return {"status":"healthy","label":"Healthy","detail":"No open incidents — monitoring active","color":"ok","icon":"✔"}
        # count high severity
        high = len([i for i in incs if i.get("severity")=="high" and i["state"] not in ("resolved","dismissed")])
        if high:
            return {"status":"attention","label":f"{open_n} incident(s) — attention","detail": f"{open_n} open ({high} high severity)","color":"warn","icon":"⚠"}
        return {"status":"attention","label": f"{open_n} open incident(s)","detail": f"{open_n} open incident(s) — needs review","color":"warn","icon":"●"}
    except Exception as e:
        return {"status":"unknown","label":"Unknown","detail": f"Health unavailable: {e} — honest","color":"muted","icon":"?"}
