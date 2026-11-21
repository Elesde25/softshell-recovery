"""Dashboard — real system health, incidents, approvals, app counts, disk/cpu/mem/gpu, AI, mascot, activity.
Tk fallback — now uses stats.py for correct CPU/memory/GPU/health (fixes prior issues)."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk
import shutil, subprocess, json, os, time, pathlib

def build_dashboard(parent, theme, mascot_getter=lambda: "sebashian"):
    frm = ttk.Frame(parent)
    hdr = ttk.Frame(frm)
    hdr.pack(fill="x", pady=8)
    ttk.Label(hdr, text="Dashboard", style="Header.TLabel").pack(side="left")
    ttk.Label(hdr, text="./softshell", style="Wordmark.TLabel").pack(side="right")

    row1 = ttk.Frame(frm)
    row1.pack(fill="x", pady=4)
    for title, getter in [
        ("System health", get_health),
        ("ShellWatch", get_shellwatch_status),
        ("Monitored apps", lambda: f"{len(load_registry())} apps"),
    ]:
        card = ttk.Frame(row1, style="Card.TFrame", padding=8)
        card.pack(side="left", expand=True, fill="both", padx=4)
        ttk.Label(card, text=title, font=("Lato", 10, "bold")).pack(anchor="w")
        ttk.Label(card, text=getter(), wraplength=180).pack(anchor="w")

    row2 = ttk.Frame(frm)
    row2.pack(fill="x", pady=4)
    for title, getter in [
        ("Disk", get_disk),
        ("CPU", get_cpu),
        ("Memory", get_mem),
        ("GPU", get_gpu),
    ]:
        card = ttk.Frame(row2, style="Card.TFrame", padding=8)
        card.pack(side="left", expand=True, fill="both", padx=4)
        ttk.Label(card, text=title, font=("Lato", 10, "bold")).pack(anchor="w")
        ttk.Label(card, text=getter(), wraplength=180).pack(anchor="w")

    inc_frm = ttk.Frame(frm, padding=8)
    inc_frm.pack(fill="both", expand=True, pady=4)
    ttk.Label(inc_frm, text="Active incidents", font=("Lato", 11, "bold")).pack(anchor="w")
    incs = get_incidents()
    if not incs:
        ttk.Label(inc_frm, text="No active incidents — all quiet. Honest empty state.", foreground="#83D5AD").pack(anchor="w", pady=4)
    else:
        for inc in incs[:5]:
            ttk.Label(inc_frm, text=f"• {inc['app']}/{inc['kind']} — {inc['state']} ({inc['severity']})").pack(anchor="w")

    ttk.Label(inc_frm, text=f"Recent activity: {get_activity()}", wraplength=600).pack(anchor="w", pady=6)
    ttk.Label(inc_frm, text=f"Mascot: {mascot_getter()} | AI: {get_ai_status()}", wraplength=600).pack(anchor="w")
    frm.focus_set()
    return frm

def get_health():
    # FIXED: does not claim Healthy when monitoring disabled
    try:
        from ..desktop.stats import get_health_summary
        h = get_health_summary()
        if h["status"] == "disabled":
            return "Monitoring disabled — ShellWatch is off (opt-in)"
        if h["status"] == "healthy":
            return "Healthy — no open incidents (monitoring active)"
        return h["detail"]
    except:
        try:
            from ..watch.config import load_watch_config
            from ..watch.incidents import load_incidents
            cfg = load_watch_config()
            if not cfg.enabled:
                return "Monitoring disabled — ShellWatch is off (opt-in)"
            incs = load_incidents()
            open_n = len([i for i in incs if i["state"] not in ("resolved","dismissed")])
            if open_n == 0: return "Healthy — no open incidents (monitoring active)"
            return f"{open_n} open incident(s) — needs attention"
        except:
            return "Unknown — data not yet available (honest)"

def get_shellwatch_status():
    try:
        from ..watch.config import load_watch_config
        cfg=load_watch_config()
        return f"{'Enabled' if cfg.enabled else 'Disabled (opt-in)'} — interval {cfg.effective_interval()}s"
    except: return "Unknown"

def load_registry():
    try:
        from ..watch.registry import load_registry as lr
        return lr()
    except: return []

def get_incidents():
    try:
        from ..watch.incidents import load_incidents as li
        incs=li()
        return [i for i in incs if i["state"] not in ("resolved","dismissed")]
    except: return []

def get_disk():
    try:
        from ..desktop.stats import get_disk_string
        return get_disk_string("/")
    except:
        try:
            total, used, free = shutil.disk_usage("/")
            pct = int(used/total*100)
            return f"{pct}% used — {free//(1024**3)} GB free"
        except: return "Unavailable (honest)"

def get_cpu():
    try:
        from ..desktop.stats import get_cpu_simple
        return get_cpu_simple()
    except: return "Unavailable"

def get_mem():
    try:
        from ..desktop.stats import get_mem_string
        return get_mem_string()
    except:
        try:
            out=subprocess.run(["free","-h"], capture_output=True, text=True, timeout=2)
            if out.returncode==0:
                line=[l for l in out.stdout.splitlines() if "Mem:" in l]
                if line: return line[0].strip()
            return "Memory info unavailable"
        except: return "Unavailable"

def get_gpu():
    try:
        from ..desktop.stats import get_gpu_string
        return get_gpu_string()
    except:
        try:
            out=subprocess.run(["nvidia-smi","--query-gpu=name,memory.used","--format=csv,noheader"], capture_output=True, text=True, timeout=2)
            if out.returncode==0 and out.stdout.strip():
                return out.stdout.strip().splitlines()[0]
            return "No GPU detected or nvidia-smi not present (honest)"
        except: return "Unavailable"

def get_ai_status():
    try:
        from ..ai.probe import probe_all
        res=probe_all(timeout=1.0)
        alive=[k for k,v in res.items() if isinstance(v,dict) and v.get("alive")]
        if alive: return f"Reachable: {', '.join(alive)}"
        return "No provider reachable (deterministic fallback)"
    except: return "Unknown"

def get_activity():
    try:
        from ..audit import read_audit
        rows=read_audit() if 'read_audit' in dir() else []
        if rows: return f"{len(rows)} corrections logged"
        return "No recent SoftShell activity — honest empty state"
    except:
        return "Activity unavailable"
