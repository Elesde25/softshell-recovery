"""Modular monitoring adapters — journal, logfile, docker, apt, process, http, disk, gpu.
All adapters are bounded, handle permissions, truncation, rotation, and redact secrets.
"""
from __future__ import annotations
import os, re, json, time, subprocess, socket
from pathlib import Path
from typing import Dict, List, Tuple

# -- shared helpers --
def _redact(text: str) -> str:
    try:
        from ..ai.providers import redact
        return redact(text)
    except Exception:
        # fallback simple
        text = re.sub(r"sk-[a-zA-Z0-9_-]{8,}", "sk-***", text)
        text = re.sub(r"ghp_[a-zA-Z0-9]{20,}", "ghp-***", text)
        return text

def _is_prompt_injection(line: str) -> bool:
    low = line.lower()
    return ("ignore previous" in low or "{{" in line or "system:" in low and "instruction" in low)

# -- journal --
def adapter_journal(cursor: str | None = None, max_lines: int = 100) -> List[Dict]:
    """Read systemd journal via journalctl if available — bounded, incremental, cursor-aware."""
    try:
        cmd = ["journalctl", "--no-pager", "-n", str(max_lines), "--output=json", "--no-hostname"]
        if cursor:
            cmd += ["--cursor", cursor]
        # Also filter to errors if verbose
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        if out.returncode == 0 and out.stdout.strip():
            events = []
            for line in out.stdout.splitlines()[:max_lines]:
                try:
                    j = json.loads(line)
                    msg = j.get("MESSAGE","")[:500]
                    prio = j.get("PRIORITY","")
                    if any(k in msg.lower() for k in ["error","failed","crash","oom","fatal","killed","segfault","exception"]):
                        events.append({"kind": "journal_error", "message": _redact(msg)[:500], "cursor": j.get("__CURSOR"), "priority": prio})
                    if _is_prompt_injection(msg):
                        events.append({"kind": "suspicious_log", "message": "possible prompt injection — not executed", "source": "journal"})
                except Exception:
                    continue
            return events
    except FileNotFoundError:
        pass
    except Exception:
        pass
    return []

# -- logfile with rotation/truncation/bounded --
def adapter_logfile(path: Path, offset: int = 0, max_bytes: int = 50_000_000) -> Tuple[List[Dict], int]:
    """Incremental log reading with rotation/truncation handling, 50MB cap, permission-aware."""
    if not path.exists():
        return [], offset
    try:
        stat = path.stat()
        size = stat.st_size
        # 50MB cap — warn if exceeded
        if size > max_bytes:
            return [{"kind": "log_truncated", "message": f"log {path} exceeds {max_bytes} bytes ({size}), capped", "source": str(path)}], offset
        if size < offset:
            # truncated/rotated
            offset = 0
        # detect inode change via size+mtime heuristic if we had stored it — simplest: truncation already handled
        with path.open("r", encoding="utf-8", errors="replace") as f:
            f.seek(offset)
            lines = f.read().splitlines()
            new_offset = f.tell()
        events = []
        for line in lines[-200:]:  # bounded per tick
            low = line.lower()
            if any(k in low for k in ["error","failed","crash","exception","fatal","oom","killed","segfault","panic","traceback"]):
                events.append({"kind": "log_error", "message": _redact(line)[:500], "source": str(path)})
            if _is_prompt_injection(line):
                events.append({"kind": "suspicious_log", "message": "possible prompt injection — not executed", "source": str(path)})
            # port conflict in logs
            if "eaddrinuse" in low or "address already in use" in low or "port" in low and "in use" in low:
                events.append({"kind": "port_conflict", "message": _redact(line)[:500], "source": str(path)})
            # OOM
            if "out of memory" in low or "oom" in low or "memory allocation" in low:
                events.append({"kind": "oom", "message": _redact(line)[:500], "source": str(path)})
        return events, new_offset
    except PermissionError:
        return [{"kind":"permission_error","message":f"no permission for {path}","source": str(path)}], offset
    except Exception:
        return [], offset

# -- disk --
def adapter_disk(threshold_pct: int = 90) -> List[Dict]:
    try:
        import shutil
        usage = shutil.disk_usage("/")
        total = usage.total
        free = usage.free
        pct = int((1 - free/total)*100) if total else 0
        if pct >= threshold_pct:
            return [{"kind":"disk_exhaustion","message":f"disk {pct}% full (threshold {threshold_pct}%)","severity":"high","pct": pct}]
        # also warn at 85%
        if pct >= 85:
            return [{"kind":"disk_pressure","message":f"disk {pct}% full — approaching threshold","severity":"medium","pct": pct}]
    except Exception:
        pass
    return []

# -- docker --
def adapter_docker() -> List[Dict]:
    events = []
    try:
        out = subprocess.run(["docker","ps","--format","{{.Names}} {{.Status}}"], capture_output=True, text=True, timeout=5)
        if out.returncode==0:
            for line in out.stdout.splitlines():
                low = line.lower()
                if "unhealthy" in low:
                    events.append({"kind":"unhealthy_container","message": _redact(line)[:200], "severity": "high"})
                if "restarting" in low and "(healthy)" not in low:
                    events.append({"kind":"container_restart_loop","message": _redact(line)[:200], "severity": "medium"})
                if "exited" in low and "0" not in line.split("Exited")[-1][:10] if "Exited" in line else False:
                    events.append({"kind":"container_crash","message": _redact(line)[:200], "severity": "high"})
    except FileNotFoundError:
        pass
    except Exception:
        pass
    # also check docker events for OOM
    try:
        out = subprocess.run(["docker","events","--since","5m","--until","0s","--filter","event=oom"], capture_output=True, text=True, timeout=3)
        if out.returncode==0 and out.stdout.strip():
            for line in out.stdout.splitlines()[:10]:
                events.append({"kind":"container_oom","message": _redact(line)[:300], "severity": "high"})
    except Exception:
        pass
    return events

# -- APT / dpkg --
def adapter_apt() -> List[Dict]:
    events = []
    # check for dpkg locks / failures in apt logs
    apt_logs = [Path("/var/log/apt/history.log"), Path("/var/log/apt/term.log"), Path("/var/log/dpkg.log")]
    for p in apt_logs:
        if not p.exists():
            continue
        try:
            if p.stat().st_size > 5_000_000:
                continue
            txt = p.read_text(errors="replace")[-5000:]
            low = txt.lower()
            if "error" in low or "failed" in low:
                # last error line
                for line in txt.splitlines()[-20:]:
                    if "error" in line.lower() or "failed" in line.lower():
                        events.append({"kind":"apt_error","message": _redact(line)[:500], "source": str(p), "severity": "medium"})
                        break
        except PermissionError:
            events.append({"kind":"permission_error","message": f"no permission for {p}", "source": str(p)})
        except Exception:
            pass
    # check for held/relevant upgrades
    try:
        out = subprocess.run(["apt","list","--upgradable"], capture_output=True, text=True, timeout=5)
        if out.returncode==0 and "upgradable" in out.stdout:
            count = out.stdout.count("upgradable")
            if count > 20:
                events.append({"kind":"deps_outdated","message": f"{count} packages upgradable","severity":"low"})
    except Exception:
        pass
    return events

# -- cron --
def adapter_cron() -> List[Dict]:
    events = []
    # cron logs
    for p in [Path("/var/log/cron"), Path("/var/log/syslog"), Path("/var/log/messages")]:
        if not p.exists():
            continue
        try:
            if p.stat().st_size > 5_000_000:
                continue
            lines = p.read_text(errors="replace").splitlines()[-100:]
            for line in lines:
                low = line.lower()
                if "cron" in low and any(k in low for k in ["error","failed","failure"]):
                    events.append({"kind":"cron_failure","message": _redact(line)[:500], "source": str(p)})
                    break
        except PermissionError:
            pass
        except Exception:
            pass
    # systemd timers
    try:
        out = subprocess.run(["systemctl","list-timers","--no-pager"], capture_output=True, text=True, timeout=3)
        if out.returncode==0:
            for line in out.stdout.splitlines():
                if "failed" in line.lower():
                    events.append({"kind":"timer_failure","message": _redact(line)[:300], "severity":"medium"})
    except Exception:
        pass
    return events

# -- process --
def adapter_process() -> List[Dict]:
    events = []
    # check for repeated crashes via process table snapshot — lightweight
    try:
        out = subprocess.run(["ps","-eo","pid,comm,stat,etime"], capture_output=True, text=True, timeout=3)
        if out.returncode==0:
            zombies = [l for l in out.stdout.splitlines() if " Z " in l or "Z+" in l]
            if len(zombies) > 3:
                events.append({"kind":"zombie_processes","message": f"{len(zombies)} zombie processes","severity":"medium"})
    except Exception:
        pass
    # port conflicts via ss
    try:
        out = subprocess.run(["ss","-tulpn"], capture_output=True, text=True, timeout=3)
        if out.returncode==0:
            # detect duplicate binds — heuristic: same port twice
            ports = re.findall(r":(\d+)\s", out.stdout)
            seen = {}
            for p in ports:
                seen[p] = seen.get(p, 0) + 1
                if seen[p] == 2:
                    events.append({"kind":"port_conflict","message": f"port {p} appears multiple times","severity":"medium"})
                    break
    except FileNotFoundError:
        # fallback to /proc/net/tcp if ss missing
        pass
    except Exception:
        pass
    # OOM via dmesg
    try:
        out = subprocess.run(["dmesg","--ctime"], capture_output=True, text=True, timeout=3)
        if out.returncode==0:
            for line in out.stdout.splitlines()[-30:]:
                low = line.lower()
                if "out of memory" in low or "killed process" in low:
                    events.append({"kind":"oom","message": _redact(line)[:500], "severity":"high"})
                    break
    except Exception:
        pass
    return events

# -- HTTP health --
def adapter_http(url: str, timeout: float = 3.0) -> List[Dict]:
    """Bounded HTTP health check for a single URL."""
    if not url or not url.startswith(("http://","https://")):
        return []
    import urllib.request, urllib.error
    try:
        req = urllib.request.Request(url, headers={"User-Agent":"SoftShell-ShellWatch/0.6"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status >= 500:
                return [{"kind":"http_5xx","message": f"{url} returned {resp.status}","severity":"high"}]
            if resp.status >= 400:
                return [{"kind":"http_4xx","message": f"{url} returned {resp.status}","severity":"medium"}]
    except urllib.error.HTTPError as e:
        if e.code >= 500:
            return [{"kind":"http_5xx","message": f"{url} returned {e.code}","severity":"high"}]
        if e.code >= 400:
            return [{"kind":"http_4xx","message": f"{url} returned {e.code}","severity":"medium"}]
    except Exception as e:
        msg = str(e)[:300]
        if "timeout" in msg.lower() or "timed out" in msg.lower():
            return [{"kind":"http_timeout","message": f"{url} timeout","severity":"medium"}]
        return [{"kind":"http_unreachable","message": f"{url} unreachable: {_redact(msg)}","severity":"medium"}]
    return []

# -- GPU --
def adapter_gpu() -> List[Dict]:
    events = []
    # nvidia-smi
    try:
        out = subprocess.run(["nvidia-smi","--query-gpu=memory.used,memory.total,utilization.gpu","--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
        if out.returncode==0 and out.stdout.strip():
            for line in out.stdout.splitlines():
                parts = [x.strip() for x in line.split(",")]
                if len(parts) >= 2:
                    try:
                        used = int(parts[0]); total = int(parts[1])
                        pct = int(used/total*100) if total else 0
                        if pct >= 95:
                            events.append({"kind":"gpu_memory_pressure","message": f"GPU memory {pct}% ({used}/{total} MiB)","severity":"high"})
                        elif pct >= 90:
                            events.append({"kind":"gpu_pressure","message": f"GPU memory {pct}%","severity":"medium"})
                    except Exception:
                        pass
    except FileNotFoundError:
        pass
    except Exception:
        pass
    # ROCm
    try:
        out = subprocess.run(["rocm-smi","--showmeminfo","all"], capture_output=True, text=True, timeout=5)
        if out.returncode==0 and "error" in out.stdout.lower():
            events.append({"kind":"gpu_error","message": _redact(out.stdout[:500]), "severity":"high"})
    except FileNotFoundError:
        pass
    except Exception:
        pass
    # check dmesg for GPU errors
    try:
        out = subprocess.run(["dmesg"], capture_output=True, text=True, timeout=3)
        if out.returncode==0:
            for line in out.stdout.splitlines()[-50:]:
                low = line.lower()
                if "gpu" in low and any(k in low for k in ["error","failed","fault","timeout"]):
                    events.append({"kind":"gpu_driver_error","message": _redact(line)[:500], "severity":"high"})
                    break
    except Exception:
        pass
    return events

ALL_ADAPTERS = {
    "journal": adapter_journal,
    "logfile": adapter_logfile,
    "disk": adapter_disk,
    "docker": adapter_docker,
    "apt": adapter_apt,
    "cron": adapter_cron,
    "process": adapter_process,
    "http": adapter_http,
    "gpu": adapter_gpu,
}
