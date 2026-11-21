"""Crab Crew management — character selection, preview, intensity, profanity, packs."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk

MASCOTS = {
    "sebashian": {"name": "Sebashian", "title": "The Burned-Out Sysadmin", "desc": "Red crab, black hoodie, coffee mug, exhausted. Secretly cares.", "color": "#DB7741"},
    "crabigail": {"name": "Crabigail", "title": "The Passive-Aggressive Perfectionist", "desc": "Purple/burgundy, cat-eye glasses, immaculate, devastatingly polite.", "color": "#A56CC1"},
    "shellvis": {"name": "Shellvis", "title": "The Overconfident Rockstar", "desc": "Pompadour, sunglasses, extravagant, sold-out builds.", "color": "#D9AA48"},
    "clawrence": {"name": "Clawrence", "title": "The Ancient Unix Veteran", "desc": "Gray mustache, reading glasses, cardigan, 40 years computing.", "color": "#5D9A96"},
    "shelly": {"name": "Shelly", "title": "Chief Encouragement Officer", "desc": "Warm coral-pink, soft cardigan — patient, cheerful, nurturing. Ideal for beginners & Shell School.", "color": "#E88A9A"},
}

def build_mascot_panel(parent, on_change=None):
    frm = ttk.Frame(parent)
    ttk.Label(frm, text="Crab Crew — 5 Crabs", style="Header.TLabel").pack(anchor="w", pady=6)
    ttk.Label(frm, text="Change Your Shell — mascot, theme, experience, intensity, profanity independently configurable. Whether your treatment improves or deteriorates is entirely up to you. Season to taste. Default: Sebashian + Crabby, profanity off. Change anytime without affecting technical capabilities.", style="SubHeader.TLabel", wraplength=500).pack(anchor="w")
    ttk.Label(frm, text="Competence mandatory. Sarcasm configurable. Humor targets technical mistakes — never protected characteristics.", style="SubHeader.TLabel", wraplength=500).pack(anchor="w")
    try:
        from ..config import load_config
        cfg=load_config()
        cur=cfg.personality.mascot; cint=cfg.personality.intensity; cprof=cfg.personality.profanity
    except: cur="sebashian"; cint="crabby"; cprof=False
    ttk.Label(frm, text=f"Current: {cur} · {cint} · profanity {'on' if cprof else 'off'}").pack(anchor="w", pady=4)

    for mid, info in MASCOTS.items():
        card = ttk.Frame(frm, style="Card.TFrame", padding=8)
        card.pack(fill="x", pady=4)
        ttk.Label(card, text=f"{info['name']} — {info['title']}", font=("Lato", 10, "bold")).pack(anchor="w")
        ttk.Label(card, text=info["desc"], wraplength=500).pack(anchor="w")
        ttk.Label(card, text=f"Personal accent: {info['color']}", foreground=info["color"]).pack(anchor="w")
        # Preview dialogue — isolated, never modifies real cooldowns/state
        try:
            from ..config import Config as _Cfg
            from ..personality.engine import PersonalityEngine as _PE
            _cfg = _Cfg(); _cfg.personality.mascot = mid; _cfg.personality.intensity = cint; _cfg.personality.profanity = cprof
            _eng = _PE(_cfg, seed=1, persist=False)
            _q = _eng.quip("greeting") or _eng.quip("typo") or _eng.quip("general") or "(no preview)"
            ttk.Label(card, text=f"Preview: “{_q[:100]}”", wraplength=480, font=("Lato", 9, "italic")).pack(anchor="w", pady=2)
        except: pass
        ttk.Button(card, text="Select character", command=lambda mm=mid: select_mascot(mm, on_change)).pack(anchor="w", pady=2)

    # Intensity + profanity
    ctl = ttk.Frame(frm, padding=8)
    ctl.pack(fill="x", pady=8)
    ttk.Label(ctl, text="Personality intensity (Sweet & Supportive → Unhinged Crustacean):").pack(anchor="w")
    for lvl in ["sweet_supportive","professional","crabby","extra_salty","unhinged_crustacean"]:
        ttk.Button(ctl, text=lvl, command=lambda ll=lvl: set_intensity(ll)).pack(side="left", padx=4)
    ttk.Label(ctl, text="Profanity independent opt-in (off by default):").pack(anchor="w", pady=(8,0))
    ttk.Button(ctl, text="Enable", command=lambda: set_profanity(True)).pack(side="left", padx=4)
    ttk.Button(ctl, text="Disable", command=lambda: set_profanity(False)).pack(side="left", padx=4)
    ttk.Button(ctl, text="Family-friendly (Shelly + supportive, no profanity)", command=lambda: apply_family()).pack(side="left", padx=4)
    ttk.Button(ctl, text="Disable personality entirely", command=lambda: disable_personality()).pack(side="left", padx=4)

    # Packs
    ttk.Label(frm, text="Community packs (JSON, no code execution):").pack(anchor="w", pady=6)
    ttk.Button(frm, text="Manage packs…", command=manage_packs).pack(anchor="w")
    return frm

def select_mascot(mid, cb):
    try:
        from ..config import load_config, save_config
        cfg=load_config()
        prev=cfg.personality.mascot
        cfg.personality.mascot=mid
        save_config(cfg)
        # handoff dialogue
        try:
            from ..personality.engine import get_engine
            eng=get_engine(cfg)
            a,b=eng.handoff(prev, mid)
            import tkinter.messagebox as mb
            mb.showinfo("Mascot changed", f"{prev}: {a}\n{mid}: {b}")
        except: pass
        if cb: cb(mid)
    except Exception as e:
        import tkinter.messagebox as mb; mb.showerror("Error", str(e))

def set_intensity(v):
    try:
        from ..config import load_config, save_config
        cfg=load_config(); cfg.personality.intensity=v; save_config(cfg)
    except: pass

def set_profanity(v):
    try:
        from ..config import load_config, save_config
        cfg=load_config(); cfg.personality.profanity=v; save_config(cfg)
    except: pass

def disable_personality():
    try:
        from ..config import load_config, save_config
        cfg=load_config(); cfg.personality.enabled=False; save_config(cfg)
    except: pass

def apply_family():
    try:
        from ..config import load_config, save_config
        cfg=load_config(); cfg.personality.mascot="shelly"; cfg.personality.intensity="sweet_supportive"; cfg.personality.profanity=False; save_config(cfg)
        import tkinter.messagebox as mb; mb.showinfo("Family-friendly", "Applied: Shelly + Sweet & Supportive + no profanity — ideal for beginners & Shell School")
    except Exception as e:
        import tkinter.messagebox as mb; mb.showerror("Error", str(e))

def manage_packs():
    import tkinter.messagebox as mb
    mb.showinfo("Packs", "Packs live in ~/.config/softshell/personalities/ — use `softshell pack list|install|validate|preview|disable|enable|remove|export` or drag JSON here (future).")
