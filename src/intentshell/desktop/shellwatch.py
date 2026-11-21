"""ShellWatch graphical management — enable/disable, discovered/registered, per-app prefs, logs, incidents, diagnosis, repair, verification, snooze/mute, notification prefs, retention."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json, pathlib

def build_shellwatch_panel(parent):
    frm = ttk.Frame(parent)
    ttk.Label(frm, text="ShellWatch", style="Header.TLabel").pack(anchor="w", pady=6)
    # Enable/disable
    ctrl = ttk.Frame(frm)
    ctrl.pack(fill="x")
    def refresh_status():
        try:
            from ..watch.config import load_watch_config
            cfg=load_watch_config()
            status_lbl.config(text=f"Monitoring: {'Enabled' if cfg.enabled else 'Disabled (opt-in)'} — interval {cfg.effective_interval()}s")
        except Exception as e: status_lbl.config(text=f"Status error: {e}")
        refresh_lists()
    status_lbl = ttk.Label(ctrl, text="Monitoring: …")
    status_lbl.pack(side="left")
    ttk.Button(ctrl, text="Enable", command=lambda: do_enable(refresh_status)).pack(side="left", padx=4)
    ttk.Button(ctrl, text="Disable", command=lambda: do_disable(refresh_status)).pack(side="left", padx=4)
    ttk.Button(ctrl, text="Doctor", command=lambda: do_doctor()).pack(side="left", padx=4)

    # Discovered / Registered
    cols = ttk.Frame(frm)
    cols.pack(fill="both", expand=True, pady=8)
    left = ttk.Frame(cols, style="Card.TFrame", padding=6)
    left.pack(side="left", fill="both", expand=True, padx=4)
    ttk.Label(left, text="Discovered applications", font=("Lato", 10, "bold")).pack(anchor="w")
    disc_list = tk.Listbox(left, height=8)
    disc_list.pack(fill="both", expand=True)
    ttk.Button(left, text="Discover", command=lambda: do_discover(disc_list)).pack(pady=4)
    ttk.Button(left, text="Register selected", command=lambda: do_register_selected(disc_list, refresh_status)).pack()

    right = ttk.Frame(cols, style="Card.TFrame", padding=6)
    right.pack(side="left", fill="both", expand=True, padx=4)
    ttk.Label(right, text="Registered applications", font=("Lato", 10, "bold")).pack(anchor="w")
    reg_list = tk.Listbox(right, height=8)
    reg_list.pack(fill="both", expand=True)
    ttk.Button(right, text="Manual register…", command=lambda: do_manual_register(refresh_status)).pack(pady=4)
    ttk.Button(right, text="Unregister selected", command=lambda: do_unregister_selected(reg_list, refresh_status)).pack()
    ttk.Button(right, text="Log source mgmt…", command=lambda: do_log_mgmt(reg_list)).pack(pady=2)
    ttk.Button(right, text="Per-app prefs…", command=lambda: do_per_app_prefs(reg_list)).pack(pady=2)

    # Incidents
    inc_frm = ttk.Frame(frm, style="Card.TFrame", padding=6)
    inc_frm.pack(fill="both", expand=True, pady=8)
    ttk.Label(inc_frm, text="Incidents — investigate without terminal", font=("Lato", 10, "bold")).pack(anchor="w")
    inc_list = tk.Listbox(inc_frm, height=8)
    inc_list.pack(fill="both", expand=True)
    btns = ttk.Frame(inc_frm)
    btns.pack(fill="x", pady=4)
    ttk.Button(btns, text="Refresh", command=lambda: refresh_incidents(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Inspect…", command=lambda: do_inspect(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Diagnose…", command=lambda: do_diagnose(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Repair…", command=lambda: do_repair(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Verify", command=lambda: do_verify(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Dismiss", command=lambda: do_dismiss(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Snooze…", command=lambda: do_snooze(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Mute app…", command=lambda: do_mute(inc_list)).pack(side="left", padx=2)

    # Notification prefs + retention
    prefs = ttk.Frame(frm)
    prefs.pack(fill="x", pady=4)
    ttk.Button(prefs, text="Notification prefs…", command=do_notif_prefs).pack(side="left", padx=4)
    ttk.Button(prefs, text="Retention mgmt…", command=do_retention).pack(side="left", padx=4)
    ttk.Button(prefs, text="Open logs…", command=lambda: do_logs(reg_list)).pack(side="left", padx=4)

    refresh_status()
    refresh_incidents(inc_list)
    return frm

def do_enable(cb):
    try:
        from ..watch.cli import cmd_watch_enable
        class A: json=False
        cmd_watch_enable(A())
        messagebox.showinfo("ShellWatch", "Enabled — daemon will monitor (systemd or poll fallback).")
        cb()
    except Exception as e: messagebox.showerror("Enable failed", str(e))

def do_disable(cb):
    try:
        from ..watch.cli import cmd_watch_disable
        class A: json=False
        cmd_watch_disable(A())
        messagebox.showinfo("ShellWatch", "Disabled — monitoring stopped, daemon not killed if external.")
        cb()
    except Exception as e: messagebox.showerror("Disable failed", str(e))

def do_doctor():
    try:
        from ..watch.daemon import health_status
        import json
        messagebox.showinfo("Doctor", json.dumps(health_status(), indent=2))
    except Exception as e: messagebox.showerror("Doctor", str(e))

def do_discover(lb):
    try:
        from ..watch.discovery import discover_all
        found=discover_all()
        lb.delete(0, tk.END)
        for f in found:
            lb.insert(tk.END, f"{f['name']} via {f['method']}")
        lb._found=found
    except Exception as e: messagebox.showerror("Discover", str(e))

def do_register_selected(lb, cb):
    try:
        if not hasattr(lb, "_found"): return
        sel=lb.curselection()
        if not sel: return
        app=lb._found[sel[0]]
        from ..watch.registry import upsert_discovered
        upsert_discovered([app])
        messagebox.showinfo("Registered", f"Registered {app['name']}")
        cb()
    except Exception as e: messagebox.showerror("Register", str(e))

def do_manual_register(cb):
    try:
        name=tk.simpledialog.askstring("Manual register", "App name:")
        if not name: return
        log=filedialog.askopenfilename(title="Select log file (optional)")
        from ..watch.registry import register_app
        register_app(name=name, discovery_method="manual", log_sources=[log] if log else [])
        messagebox.showinfo("Registered", f"Registered {name}")
        cb()
    except Exception as e: messagebox.showerror("Register", str(e))

def do_unregister_selected(lb, cb):
    try:
        sel=lb.curselection()
        if not sel: return
        txt=lb.get(sel[0])
        name=txt.split()[0]
        from ..watch.registry import unregister_app
        unregister_app(name)
        cb()
    except Exception as e: messagebox.showerror("Unregister", str(e))

def do_log_mgmt(lb):
    messagebox.showinfo("Log sources", "Select registered app then edit log_sources in ~/.local/share/intentshell/watch/registry.json (GUI editor coming). Bounded 50MB cap, rotation handled.")

def do_per_app_prefs(lb):
    messagebox.showinfo("Per-app prefs", "Per-app monitoring enabled/disabled, health endpoints, adapters — stored in registry.json monitoring.enabled. Toggle via CLI: softshell watch register/unregister or edit registry.")

def refresh_lists():
    # Called externally
    pass

def refresh_incidents(lb):
    try:
        from ..watch.incidents import load_incidents
        incs=load_incidents()
        lb.delete(0, tk.END)
        for i in incs[-20:]:
            lb.insert(tk.END, f"{i['id']} {i['app']}/{i['kind']} {i['state']} {i['severity']}")
        lb._incs=incs
    except Exception as e: lb.insert(tk.END, f"Error: {e}")

def do_inspect(lb):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]] if hasattr(lb,"_incs") else lb._incs[sel[0]]
        from ..watch.incidents import get_incident
        detail=get_incident(inc["id"]) or inc
        messagebox.showinfo("Evidence", json.dumps(detail, indent=2)[:2000])
    except Exception as e: messagebox.showerror("Inspect", str(e))

def do_diagnose(lb):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.diagnosis import diagnose
        from ..watch.incidents import get_incident, set_diagnosis
        real=get_incident(inc["id"]) or inc
        diag=diagnose(real)
        set_diagnosis(real["id"], diag)
        messagebox.showinfo("Diagnosis", json.dumps(diag, indent=2))
    except Exception as e: messagebox.showerror("Diagnose", str(e))

def do_repair(lb):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.repair import plan_repair
        from ..watch.incidents import get_incident, set_repair_plan
        real=get_incident(inc["id"]) or inc
        plan=plan_repair(real)
        plan_dict={"risk":plan.risk,"steps":plan.steps,"hash":plan.plan_hash,"requires_approval":plan.requires_approval}
        set_repair_plan(real["id"], {"hash":plan.plan_hash,"steps":plan.steps,"risk":plan.risk})
        # Show exact commands, affected resources, side effects, rollback before approval
        txt=f"Risk {plan.risk}, requires approval {plan.requires_approval}\n"
        for s in plan.steps:
            txt+=f"\n• {s['operation']} (risk {s['risk']}, priv {s['privileges']})\n  verify: {s['verification']} | rollback: {s['rollback']} | side: {s['side_effects']}\n"
        if messagebox.askyesno("Proposed repair", txt + "\nApprove? (explicit, narrow, expiring)"):
            # Need explicit high approval if required
            if plan.requires_approval and plan.risk=="HIGH":
                if not messagebox.askyesno("High-risk", "HIGH risk requires explicit --approve-high equivalent. Approve high?"):
                    return
                approved_high=True
            else:
                approved_high=False
            from ..watch.repair import execute_repair
            res=execute_repair(plan, auto_approve=True, approved_high=approved_high)
            messagebox.showinfo("Repair result", json.dumps(res, indent=2))
            # verification
            from ..watch.incidents import record_outcome, set_incident_state
            set_incident_state(real["id"],"repairing")
            record_outcome(real["id"], res.get("success",False), str(res), state="verifying" if res.get("success") else "unresolved")
    except Exception as e: messagebox.showerror("Repair", str(e))

def do_verify(lb):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.incidents import verify_incident
        res=verify_incident(inc["id"])
        messagebox.showinfo("Verify", json.dumps(res, indent=2))
    except Exception as e: messagebox.showerror("Verify", str(e))

def do_dismiss(lb):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.incidents import set_incident_state
        set_incident_state(inc["id"],"dismissed", outcome="user dismissed via GUI")
        refresh_incidents(lb)
    except Exception as e: messagebox.showerror("Dismiss", str(e))

def do_snooze(lb):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.notifications import snooze_incident
        snooze_incident(inc["id"], 3600)
        messagebox.showinfo("Snoozed", "1h snooze")
        refresh_incidents(lb)
    except Exception as e: messagebox.showerror("Snooze", str(e))

def do_mute(lb):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.notifications import mute_app
        mute_app(inc["app"])
        messagebox.showinfo("Muted", f"Muted {inc['app']}")
    except Exception as e: messagebox.showerror("Mute", str(e))

def do_notif_prefs():
    messagebox.showinfo("Notification prefs", "Quiet hours, snooze/mute honored. Edit watch.toml quiet_hours_start/end, rate_limit_per_app_per_hour. Desktop notifications via notify-send where available.")

def do_retention():
    try:
        from ..watch.incidents import retention_prune
        res=retention_prune()
        messagebox.showinfo("Retention", json.dumps(res, indent=2))
    except Exception as e: messagebox.showerror("Retention", str(e))

def do_logs(lb):
    messagebox.showinfo("Logs", "Logs shown via ShellWatch → Registered → select app → logs are at log_sources (bounded 50MB, redacted). Use `softshell watch logs <app> --lines 50` for CLI.")
