"""ShellSpeak groundwork — reusable command explanation components."""
from __future__ import annotations
import re

# authoritative deterministic explanations for common commands
EXPLANATIONS = {
    "docker restart": {"purpose": "Restart a container", "args": {"<name>": "container name"}, "affects": "container", "priv": "user", "side": "brief downtime"},
    "docker system prune": {"purpose": "Remove unused containers, networks, images", "args": {"-f": "do not prompt"}, "affects": "docker storage", "priv": "user", "side": "prunes unused data — not recoverable"},
    "journalctl": {"purpose": "Query systemd journal", "args": {"--vacuum-size": "limit journal size"}, "affects": "journal", "priv": "sudo for vacuum", "side": "trims logs"},
    "ss -tulpn": {"purpose": "List listening ports and owning processes", "args": {}, "affects": "network", "priv": "user", "side": "read-only"},
    "df -h": {"purpose": "Show disk free space", "args": {}, "affects": "disk", "priv": "user", "side": "read-only"},
    "nvidia-smi": {"purpose": "Show GPU memory and processes", "args": {}, "affects": "GPU", "priv": "user", "side": "read-only"},
    "apt update": {"purpose": "Refresh package lists", "args": {}, "affects": "package manager", "priv": "sudo", "side": "updates apt cache"},
    "ollama serve": {"purpose": "Start local AI server", "args": {}, "affects": "AI service", "priv": "user", "side": "starts background process"},
}

def explain_command(cmd: str) -> dict:
    cmd = cmd.strip()
    if not cmd:
        return {"command": cmd, "purpose": "No command", "args": {}, "affects": "none", "priv": "none", "side": "none"}
    # try exact then prefix
    for k, v in EXPLANATIONS.items():
        if cmd.startswith(k):
            return {"command": cmd, **v}
    # generic fallback — do not invent
    return {"command": cmd, "purpose": "Run command (details vary by context)", "args": {}, "affects": "system", "priv": "check command", "side": "see verification/rollback"}

def render_explanation(parent, cmd: str):
    import tkinter as tk
    from tkinter import ttk
    exp = explain_command(cmd)
    frm = ttk.Frame(parent)
    frm.pack(fill="x", pady=4)
    ttk.Label(frm, text=f"Command: {exp['command']}", font=("DejaVu Sans Mono", 9)).pack(anchor="w")
    ttk.Label(frm, text=f"Purpose: {exp['purpose']}").pack(anchor="w")
    if exp["args"]:
        ttk.Label(frm, text="Args: " + ", ".join(f"{k} — {v}" for k,v in exp["args"].items())).pack(anchor="w")
    ttk.Label(frm, text=f"Affects: {exp['affects']} | Privileges: {exp['priv']} | Side effects: {exp['side']}", wraplength=500).pack(anchor="w")
    return frm
