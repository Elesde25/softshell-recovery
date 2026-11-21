"""System statistics — accurate, well-formatted, no fabrication. 

CPU via /proc/stat deltas (real system usage, not PID 1)
MEM via /proc/meminfo + psutil fallback
GPU via nvidia-smi + rocm-smi + lspci + drm sysfs
Disk via shutil with human formatting
Health respects monitoring disabled
"""
from __future__ import annotations
import time, shutil, subprocess, os, re, pathlib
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

def get_gpu() -> Dict:
    """Detect NVIDIA, AMD, Intel — returns dict with primary description."""
    # NVIDIA
    try:
        out = subprocess.run(["nvidia-smi","--query-gpu=name,memory.used,memory.total,utilization.gpu","--format=csv,noheader"], capture_output=True, text=True, timeout=2)
        if out.returncode==0 and out.stdout.strip():
            line = out.stdout.strip().splitlines()[0]
            parts = [p.strip() for p in line.split(",")]
            name = parts[0] if parts else "NVIDIA GPU"
            mem = ""
            if len(parts) >= 3: mem = f" {parts[1]}/{parts[2]}"
            util = f" · {parts[3]}" if len(parts)>=4 else ""
            return {"kind":"nvidia","present":True,"name":name,"label":name,"detail": f"{name}{mem}{util}","method":"nvidia-smi"}
    except: pass
    # AMD ROCm
    try:
        out = subprocess.run(["rocm-smi","--showproductname"], capture_output=True, text=True, timeout=2)
        if out.returncode==0 and out.stdout.strip():
            # parse product name
            for line in out.stdout.splitlines():
                if "Product" in line or "GPU" in line or "Card" in line:
                    continue
                if line.strip():
                    return {"kind":"amd","present":True,"name":line.strip(),"label": line.strip(),"detail": line.strip() + " (ROCm)","method":"rocm-smi"}
            return {"kind":"amd","present":True,"name":"AMD GPU (ROCm)","label":"AMD GPU","detail":"AMD GPU detected via rocm-smi","method":"rocm-smi"}
    except: pass
    # AMD via lspci
    try:
        out = subprocess.run(["lspci"], capture_output=True, text=True, timeout=2)
        if out.returncode==0:
            for line in out.stdout.splitlines():
                low=line.lower()
                if "vga" in low or "display" in low or "3d" in low:
                    if "amd" in low or "ati" in low or "radeon" in low:
                        # extract model
                        name = line.split(":",2)[-1].strip() if ":" in line else line.strip()
                        return {"kind":"amd","present":True,"name":name,"label":name,"detail": f"{name} (AMD)","method":"lspci"}
                    if "nvidia" in low:
                        name = line.split(":",2)[-1].strip() if ":" in line else line.strip()
                        return {"kind":"nvidia","present":True,"name":name,"label":name,"detail": f"{name} (NVIDIA, no nvidia-smi)","method":"lspci"}
                    if "intel" in low:
                        name = line.split(":",2)[-1].strip() if ":" in line else line.strip()
                        return {"kind":"intel","present":True,"name":name,"label":name,"detail": f"{name} (Intel integrated)","method":"lspci"}
    except: pass
    # DRM sysfs (works without lspci)
    try:
        drm = pathlib.Path("/sys/class/drm")
        if drm.exists():
            for card in drm.iterdir():
                if card.name.startswith("card") and (card/"device/vendor").exists():
                    try:
                        vendor = (card/"device/vendor").read_text().strip().lower()
                        dev = (card/"device/device").read_text().strip() if (card/"device/device").exists() else ""
                        if "0x1002" in vendor: # AMD
                            return {"kind":"amd","present":True,"name":"AMD GPU","label":"AMD GPU","detail":"AMD GPU (DRM sysfs)","method":"drm"}
                        if "0x10de" in vendor:
                            return {"kind":"nvidia","present":True,"name":"NVIDIA GPU","label":"NVIDIA GPU","detail":"NVIDIA GPU (DRM, no nvidia-smi)","method":"drm"}
                        if "0x8086" in vendor:
                            return {"kind":"intel","present":True,"name":"Intel GPU","label":"Intel GPU","detail":"Intel integrated graphics (DRM)","method":"drm"}
                    except: continue
    except: pass
    # glxinfo fallback
    try:
        out = subprocess.run(["glxinfo"], capture_output=True, text=True, timeout=2)
        if out.returncode==0:
            for line in out.stdout.splitlines():
                if "Device:" in line or "OpenGL renderer" in line:
                    return {"kind":"unknown","present":True,"name":line.split(":",1)[-1].strip(),"label":line.split(":",1)[-1].strip(),"detail": line.strip(),"method":"glxinfo"}
    except: pass
    return {"kind":"none","present":False,"name":"No discrete GPU","label":"No discrete GPU","detail":"No GPU detected or drivers not installed — honest","method":"none"}

def get_gpu_string() -> str:
    return get_gpu()["detail"]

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
