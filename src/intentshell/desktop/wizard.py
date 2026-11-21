"""The Crab Shack — redesigned onboarding and mascot selection experience.

Formerly 'First-run wizard'; now branded as The Crab Shack.
Includes installation completion audio concept: "You've got crabs!" (original audio, not copyrighted AOL).
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk

STEPS = [
    ("Welcome to The Crab Shack", "Hard commands. Soft landing.\nShell shock making you crabby? We fix that.\n\nWelcome to SoftShell's official onboarding — The Crab Shack.\n\nWhether your treatment improves or deteriorates from here is entirely up to you. Season to taste.\nCompetence is mandatory. Sarcasm is configurable. You can change treatment anytime without affecting technical capabilities."),
    ("Choose your emotional support crustacean", "Pick a mascot — you can change anytime via Change Your Shell.\nAll 5 crabs support all 5 intensities. Your host will guide you."),
    ("Select your experience level", "Beginner / Experienced / Expert — controls verbosity, not capability.\nBeginner + Shelly is perfect for Shell School."),
    ("Personality intensity & profanity", "Sweet & Supportive / Professional / Crabby (default) / Extra Salty / Unhinged Crustacean — sarcasm is configurable, competence is mandatory.\nProfanity is independently opt-in only. Humor never targets protected characteristics."),
    ("Enable ShellWatch?", "Proactive monitoring even when terminal is closed. Opt-in; no privileged monitoring without consent."),
    ("Enable AI assistance?", "Auto-detect Ollama/Lemonade/LM Studio/llama.cpp/OpenAI. Useful without AI; credentials stored securely."),
    ("Enable desktop companion?", "Small mascot on desktop — draggable, scalable, hide/show, reduced motion, quiet hours."),
    ("Open Command Center", "You're ready. ./softshell awaits. Five crabs, on payroll.\n\nAudio concept: \"You've got crabs!\" — original SoftShell sound, not the copyrighted AOL recording."),
]

def run_wizard(root: tk.Tk, on_complete=None):
    top = tk.Toplevel(root)
    top.title("SoftShell — The Crab Shack")
    top.geometry("560x440")
    top.transient(root)
    top.grab_set()
    idx = {"i": 0}
    mascot_choice = {"v": "sebashian"}
    exp_choice = {"v": "experienced"}
    intensity_choice = {"v": "crabby"}

    def render():
        for w in top.winfo_children(): w.destroy()
        title, body = STEPS[idx["i"]]
        ttk.Label(top, text=title, font=("Lato", 14, "bold")).pack(pady=12)
        ttk.Label(top, text=body, wraplength=480, justify="center").pack(pady=8)
        if idx["i"]==1:
            top._wizard_photos = []
            row = ttk.Frame(top)
            row.pack(pady=4)
            for m in ["sebashian","crabigail","shellvis","clawrence","shelly"]:
                col = ttk.Frame(row)
                col.pack(side="left", padx=4)
                try:
                    from .artwork import resolve_mascot_asset
                    _asset = resolve_mascot_asset(m, slot="avatar")
                    if _asset and _asset.ext == ".png":
                        _raw = tk.PhotoImage(file=str(_asset.path))
                        _sub = max(1, _raw.width() // 56)
                        _ph = _raw.subsample(_sub, _sub) if _sub > 1 else _raw
                        top._wizard_photos.append(_ph)
                        ttk.Label(col, image=_ph).pack()
                except Exception:
                    pass
                ttk.Button(col, text=m.capitalize(), command=lambda mm=m: (mascot_choice.__setitem__("v", mm), render())).pack(pady=2)
            ttk.Label(top, text=f"Selected: {mascot_choice['v']}").pack()
            # preview quote
            try:
                from ..config import Config as _Cfg
                from ..personality.engine import PersonalityEngine as _PE
                _cfg = _Cfg(); _cfg.personality.mascot = mascot_choice["v"]; _cfg.personality.intensity = intensity_choice.get("v","crabby")
                _eng = _PE(_cfg, seed=1, persist=False)
                _q = _eng.quip("greeting") or _eng.quip("general") or ""
                if _q: ttk.Label(top, text=f"Preview: “{_q[:90]}”", wraplength=460, font=("Lato", 8, "italic")).pack(pady=4)
            except: pass
        if idx["i"]==2:
            for lvl in ["beginner","experienced","expert"]:
                ttk.Button(top, text=lvl, command=lambda ll=lvl: exp_choice.__setitem__("v", ll)).pack(pady=2)
        if idx["i"]==3:
            for lvl in ["sweet_supportive","professional","crabby","extra_salty","unhinged_crustacean"]:
                ttk.Button(top, text=lvl, command=lambda ll=lvl: intensity_choice.__setitem__("v", ll)).pack(pady=2)
            ttk.Label(top, text=f"Selected: {intensity_choice['v']} (profanity off by default — independent opt-in)").pack()
            # live preview per intensity
            try:
                from ..config import Config as _Cfg2
                from ..personality.engine import PersonalityEngine as _PE2
                _samples = {"sweet_supportive": "That didn't work — and that's okay! Let's try together.","professional": "Command did not succeed. Let's diagnose and retry.","crabby": "Another typo. Corrected — you're welcome.","extra_salty": "Fantastic. Another port squatter.","unhinged_crustacean": "Release the Kraken. I'm done."}
                ttk.Label(top, text=f"Preview ({intensity_choice['v']}): “{_samples.get(intensity_choice['v'],'') }”", wraplength=460, font=("Lato", 8, "italic")).pack(pady=2)
            except: pass
            ttk.Label(top, text="Humor never targets protected characteristics. Change anytime: softshell personality set <level>", wraplength=460, font=("Lato", 7)).pack(pady=2)
        btnf = ttk.Frame(top)
        btnf.pack(side="bottom", pady=12)
        ttk.Button(btnf, text="Skip", command=next_step).pack(side="left", padx=6)
        cur = STEPS[idx["i"]][0]
        if idx["i"]==0: ttk.Button(btnf, text="Skip optional steps", command=lambda: idx.__setitem__("i", 7) or render()).pack(side="left", padx=6)
        ttk.Button(btnf, text="Next" if idx["i"]<len(STEPS)-1 else "Finish", command=next_step).pack(side="left", padx=6)
        # Keyboard
        top.bind("<Return>", lambda e: next_step())
        top.bind("<Escape>", lambda e: top.destroy())

    def next_step():
        if idx["i"] < len(STEPS)-1:
            idx["i"]+=1
            render()
        else:
            # persist choices where possible
            try:
                from ..config import load_config, save_config
                cfg=load_config()
                from ..config import MASCOT_ALIASES, MASCOTS, INTENSITIES
                if mascot_choice["v"] in MASCOTS: cfg.personality.mascot=mascot_choice["v"]
                if intensity_choice["v"] in INTENSITIES: cfg.personality.intensity=intensity_choice["v"]
                # experience level in config if exists
                if hasattr(cfg, "experience"): cfg.experience=exp_choice["v"]
                cfg.first_run_done=True if hasattr(cfg, "first_run_done") else None
                save_config(cfg)
            except: pass
            # ShellWatch opt-in only if user enabled on step 4 (we ask explicitly)
            try:
                from ..watch.config import load_watch_config, watch_config_path
                # Do not auto-enable privileged monitoring — leave disabled unless user toggled
                pass
            except: pass
            top.destroy()
            if on_complete: on_complete()

    render()
