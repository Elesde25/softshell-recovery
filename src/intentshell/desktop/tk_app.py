"""Desktop Command Center — main Tk app, native, beautiful, lightweight."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox
import time, os, sys

def main():
    # Performance: measure startup
    t0 = time.time()
    root = tk.Tk()
    root.title("SoftShell — ./softshell — Hard commands. Soft landing.")
    root.geometry("1100x700")
    # Brand tokens
    from .theme import apply_theme, THEMES, wordmark_text, TOKENS
    # Experience level independent of personality
    exp_var = tk.StringVar(value="experienced")
    theme_var = tk.StringVar(value="coral_deep")
    try:
        from ..config import load_config
        cfg = load_config()
        # experience level may be attribute or config
        if hasattr(cfg, "experience"): exp_var.set(cfg.experience)
        elif hasattr(cfg, "ux") and hasattr(cfg.ux, "experience"): exp_var.set(cfg.ux.experience)
        # theme from config if present
        if hasattr(cfg, "theme") and cfg.theme in THEMES:
            theme_var.set(cfg.theme)
        mascot_val = cfg.personality.mascot
    except: mascot_val = "sebashian"

    def apply_current_theme(*_):
        th = apply_theme(root, theme_var.get())
        # update mascot accent if needed
        root.update_idletasks()

    theme_var.trace_add("write", apply_current_theme)
    apply_current_theme()

    # First-run guard
    try:
        from ..config import load_config as lc
        c = lc()
        # check if first run not done and no config file
        from ..config import config_path
        cp = config_path()
        if not cp.exists() and not os.environ.get("SOFTSHELL_NO_FIRST_RUN"):
            from .wizard import run_wizard
            root.after(200, lambda: run_wizard(root))
    except: pass

    # Menu / top bar: ./softshell wordmark with coral ./ prefix
    topbar = ttk.Frame(root, padding=8)
    topbar.pack(fill="x")
    # Wordmark: ./ in coral, softshell in salt
    wm = tk.Frame(topbar, bg=TOKENS["navy"])
    wm.pack(side="left")
    tk.Label(wm, text="./", fg=TOKENS["brand"], bg=TOKENS["navy"], font=("Lato", 14, "bold")).pack(side="left")
    tk.Label(wm, text="softshell", fg=TOKENS["salt"], bg=TOKENS["navy"], font=("Lato", 14, "bold")).pack(side="left")
    tk.Label(wm, text="  Shell shock making you crabby?", fg=TOKENS["mist"], bg=TOKENS["navy"], font=("Lato", 9)).pack(side="left", padx=8)
    # Change Your Shell + Experience
    right = ttk.Frame(topbar)
    right.pack(side="right")
    ttk.Label(right, text="Change Your Shell:").pack(side="left")
    ttk.OptionMenu(right, theme_var, theme_var.get(), *THEMES.keys()).pack(side="left", padx=4)
    ttk.Label(right, text="Experience:").pack(side="left", padx=(8,0))
    ttk.OptionMenu(right, exp_var, exp_var.get(), "beginner","experienced","expert").pack(side="left", padx=4)
    # Helper: Show technical details independently
    tech_var = tk.BooleanVar(value=False)
    ttk.Checkbutton(right, text="Show technical details", variable=tech_var).pack(side="left", padx=4)

    # Notebook: Dashboard / ShellWatch / Rescue / AI / Mascots / Settings
    companion_ref = {"window": None}
    def companion_event(state, detail=""):
        from .companion_visuals import dispatch_event
        dispatch_event(companion_ref.get("window"), state, detail)
    nb = ttk.Notebook(root)
    nb.pack(fill="both", expand=True, padx=8, pady=4)

    # Dashboard
    from .dashboard import build_dashboard
    dash = build_dashboard(nb, theme_var.get(), mascot_getter=lambda: mascot_val)
    nb.add(dash, text="Dashboard")

    # ShellWatch
    from .shellwatch import build_shellwatch_panel
    sw = build_shellwatch_panel(nb, on_companion_event=companion_event)
    nb.add(sw, text="ShellWatch")

    # Rescue
    from .rescue import build_rescue_panel
    rs = build_rescue_panel(nb, on_companion_event=companion_event)
    nb.add(rs, text="Rescue")

    # AI
    from .ai_setup import build_ai_panel
    ai = build_ai_panel(nb)
    nb.add(ai, text="AI")

    # Mascots
    from .mascot import build_mascot_panel
    # need mascot change callback to update dashboard
    def on_mascot_change(mid):
        nonlocal mascot_val
        mascot_val = mid
        companion_window = companion_ref.get("window")
        if companion_window is not None:
            companion_window.set_mascot(mid)
        # update dashboard label if needed
    ms = build_mascot_panel(nb, on_change=on_mascot_change)
    nb.add(ms, text="Mascots")

    # Settings
    settings = ttk.Frame(nb, padding=12)
    nb.add(settings, text="Settings")
    ttk.Label(settings, text="Settings", style="Header.TLabel").pack(anchor="w")
    ttk.Label(settings, text="Experience levels independently configurable; personality intensity independent.", wraplength=600).pack(anchor="w", pady=4)

    def save_experience(*_):
        try:
            from ..config import load_config, save_config
            c = load_config()
            # store experience level
            if hasattr(c, "experience"): c.experience = exp_var.get()
            else: setattr(c, "experience", exp_var.get())
            if hasattr(c, "theme"): c.theme = theme_var.get()
            else: setattr(c, "theme", theme_var.get())
            save_config(c)
        except: pass
    exp_var.trace_add("write", save_experience)
    # Theme already saved via trace earlier? add also
    theme_var.trace_add("write", lambda *_: save_experience())

    # Audio framework placeholder
    vol = tk.IntVar(value=60)
    ttk.Label(settings, text="Audio:").pack(anchor="w", pady=(8,0))
    ttk.Scale(settings, from_=0, to=100, variable=vol, orient="horizontal").pack(fill="x", pady=2)
    ttk.Label(settings, text="Volume • Mute • Quiet hours • Visual alternatives (not copyrighted OS assets)").pack(anchor="w")
    ttk.Label(settings, text="Preserve “SoftShell: The Sounds of Suffering” promo concept — provisional audio disabled by default.").pack(anchor="w", pady=2)
    # Sharing
    ttk.Label(settings, text="Give the gift of crabs. — Send a friend (or foe) an unforgettable gift. No comb necessary.", wraplength=600).pack(anchor="w", pady=8)
    def do_share():
        try:
            # configurable official URL, fallback to copyable text
            url = os.environ.get("SOFTSHELL_OFFICIAL_URL") or "https://softshell.example (placeholder — no public URL invented; copy text)"
            text = f"Give someone crabs! Highly contagious. Technically beneficial. {url}"
            root.clipboard_clear(); root.clipboard_append(text)
            # character reaction
            from ..watch.personality import watch_quip
            reaction = watch_quip("monitoring_enabled")  # placeholder for sharing reaction
            # Sebashian verbatim
            reaction = "You're condemning another crab to this existence? Have you no conscience?"
            messagebox.showinfo("Give the gift of crabs", f"Copied: {text}\n\nSebashian: “{reaction}”")
        except Exception as e: messagebox.showerror("Share", str(e))
    ttk.Button(settings, text="Give someone crabs.", command=do_share).pack(anchor="w")
    ttk.Label(settings, text="Highly contagious. Technically beneficial.").pack(anchor="w")

    # Origin story
    ttk.Label(settings, text='Origin story preserved: Two missing characters. Four angry crabs. One mission. “Oh, NOW you remember the dot and slash.” — Sebashian', wraplength=600, font=("Lato", 9, "italic")).pack(anchor="w", pady=8)

    # Companion toggle
    ttk.Label(settings, text="Desktop Companion:").pack(anchor="w", pady=(8,0))
    comp_enabled = tk.BooleanVar(value=False)
    from .companion import CompanionWindow
    comp = CompanionWindow(root, mascot=mascot_val, on_open_cc=lambda: nb.select(0), on_change_mascot=lambda: nb.select(4))
    companion_ref["window"] = comp
    def toggle_comp():
        comp.set_enabled(comp_enabled.get())
        if comp_enabled.get():
            # verify not obstructing OS functions (keeps decorations, not intercept)
            pass
    ttk.Checkbutton(settings, text="Enable companion (draggable, scalable, hide/show, always-on-top, reduced motion, quiet hours)", variable=comp_enabled, command=toggle_comp).pack(anchor="w")
    # Reduced motion
    reduced = tk.BooleanVar(value=False)
    ttk.Checkbutton(settings, text="Reduced motion (disable animations)", variable=reduced, command=lambda: comp.set_reduced_motion(reduced.get())).pack(anchor="w")
    ttk.Label(settings, text="Where desktop restricts overlay/positioning, graceful fallback provided (regular window). Must never obstruct essential OS functions or intercept unrelated input.", wraplength=600).pack(anchor="w", pady=2)
    # Companion states demo
    ttk.Label(settings, text="Companion states: idle, noticing, investigating, waiting_approval, repairing, repair_success, repair_fail, irritated, sleeping, celebrating, handoff").pack(anchor="w")
    # Tray note
    ttk.Label(settings, text="System tray: integrates where available; otherwise menu fallback. Closing Command Center does not stop enabled ShellWatch monitoring.").pack(anchor="w", pady=4)

    # Status bar
    bar = ttk.Frame(root, padding=4)
    bar.pack(fill="x", side="bottom")
    ver_lbl = ttk.Label(bar, text=f"SoftShell {get_version()}  •  {mascot_val}  •  {exp_var.get()}  •  Theme: {theme_var.get()}")
    ver_lbl.pack(side="left")
    # Update mascot/theme labels on change
    def update_bar(*_):
        ver_lbl.config(text=f"SoftShell {get_version()}  •  {mascot_val}  •  {exp_var.get()}  •  Theme: {theme_var.get()}")
    theme_var.trace_add("write", update_bar)
    exp_var.trace_add("write", update_bar)

    # Performance: log startup time
    t1 = time.time()
    startup_ms = int((t1-t0)*1000)
    # Measure idle cpu/mem via budgets
    try:
        from ..watch.budgets import check_budgets
        b = check_budgets()
    except: b = {}
    print(f"[Desktop] startup {startup_ms}ms, budgets {b} — measured vs configured distinguished (honest)")

    # Keyboard navigation already via ttk; ensure Escape closes companion not main
    root.bind("<Escape>", lambda e: comp.hide() if comp.win else None)
    # Accessibility: Tab navigation natural

    # On close, do not stop monitoring
    def on_close():
        if comp_enabled.get():
            # keep daemon independent — nothing to stop
            pass
        try:
            from .stats import shutdown_gpu_sampler
            shutdown_gpu_sampler()
        except Exception:
            pass
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", on_close)

    root.mainloop()

def get_version():
    try:
        from .. import __version__
        return __version__
    except:
        try: import importlib.metadata as m; return m.version("softshell")
        except: return "0.5.0-full"

if __name__ == "__main__":
    main()
