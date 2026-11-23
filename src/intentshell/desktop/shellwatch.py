"""ShellWatch graphical management — enable/disable, discovered/registered, per-app prefs, logs, incidents, diagnosis, repair, verification, snooze/mute, notification prefs, retention."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json, pathlib

def build_shellwatch_panel(parent, on_companion_event=None):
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
    ttk.Button(btns, text="Diagnose…", command=lambda: do_diagnose(inc_list, on_event=on_companion_event)).pack(side="left", padx=2)
    ttk.Button(btns, text="Repair…", command=lambda: do_repair(inc_list, on_event=on_companion_event)).pack(side="left", padx=2)
    ttk.Button(btns, text="Verify", command=lambda: do_verify(inc_list, on_event=on_companion_event)).pack(side="left", padx=2)
    ttk.Button(btns, text="Dismiss", command=lambda: do_dismiss(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Snooze…", command=lambda: do_snooze(inc_list)).pack(side="left", padx=2)
    ttk.Button(btns, text="Mute app…", command=lambda: do_mute(inc_list)).pack(side="left", padx=2)

    # Notification prefs + retention
    prefs = ttk.Frame(frm)
    prefs.pack(fill="x", pady=4)
    ttk.Button(prefs, text="Notification prefs…", command=do_notif_prefs).pack(side="left", padx=4)
    ttk.Button(prefs, text="Notification history…", command=lambda: do_notification_history(inc_list)).pack(side="left", padx=4)
    ttk.Button(prefs, text="Retention mgmt…", command=do_retention).pack(side="left", padx=4)
    ttk.Button(prefs, text="Open logs…", command=lambda: do_logs(reg_list)).pack(side="left", padx=4)
    notification_banner = ttk.Label(frm, text="", takefocus=True, wraplength=720)
    notification_banner.pack(fill="x", pady=3)
    delivery_timer = {"id": None}
    def poll_notification_delivery():
        if not frm.winfo_exists(): return
        try:
            from ..watch.notifications import retry_pending
            def in_app_sender(_title, message, _incident):
                notification_banner.configure(text=message)
                return {"sent": True}
            retry_pending(in_app_sender=in_app_sender, limit=5)
        except Exception as exc:
            notification_banner.configure(text=f"Notification delivery unavailable: {type(exc).__name__}")
        delivery_timer["id"] = frm.after(5000, poll_notification_delivery)
    def cancel_delivery_timer(event):
        if event.widget is frm and delivery_timer["id"] is not None:
            try: frm.after_cancel(delivery_timer["id"])
            except Exception: pass
            delivery_timer["id"] = None
    frm.bind("<Destroy>", cancel_delivery_timer, add="+")
    delivery_timer["id"] = frm.after(1000, poll_notification_delivery)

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

def do_diagnose(lb, on_event=None):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.diagnosis import diagnose
        from ..watch.incidents import get_incident, set_diagnosis
        real=get_incident(inc["id"]) or inc
        if on_event: on_event("watch_diagnosis", f"Diagnosing incident {real['id']}")
        diag=diagnose(real)
        set_diagnosis(real["id"], diag)
        messagebox.showinfo("Diagnosis", json.dumps(diag, indent=2))
        if on_event: on_event("watch_approval", "Diagnosis complete; review repair options")
    except Exception as e:
        messagebox.showerror("Diagnose", str(e))
        if on_event: on_event("watch_unverified", f"Incident diagnosis failed: {e}")

def do_repair(lb, on_event=None):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.repair import plan_repair
        from ..watch.incidents import get_incident, set_repair_plan
        real=get_incident(inc["id"]) or inc
        if on_event: on_event("watch_diagnosis", f"Building scoped repair for {real['id']}")
        plan=plan_repair(real)
        plan_dict={"risk":plan.risk,"steps":plan.steps,"hash":plan.plan_hash,"requires_approval":plan.requires_approval}
        set_repair_plan(real["id"], {"hash":plan.plan_hash,"steps":plan.steps,"risk":plan.risk})
        # Show exact commands, affected resources, side effects, rollback before approval
        txt=f"Risk {plan.risk}, requires approval {plan.requires_approval}\n"
        for s in plan.steps:
            txt+=f"\n• {s['operation']} (risk {s['risk']}, priv {s['privileges']})\n  verify: {s['verification']} | rollback: {s['rollback']} | side: {s['side_effects']}\n"
        if on_event: on_event("watch_approval", "Scoped repair plan requires your review")
        if messagebox.askyesno("Proposed repair", txt + "\nApprove? (explicit, narrow, expiring)"):
            # Need explicit high approval if required
            if plan.requires_approval and plan.risk=="HIGH":
                if not messagebox.askyesno("High-risk", "HIGH risk requires explicit --approve-high equivalent. Approve high?"):
                    return
                approved_high=True
            else:
                approved_high=False
            from ..watch.repair import execute_repair
            from ..watch.incidents import record_outcome, set_incident_state
            set_incident_state(real["id"],"repairing")
            if on_event: on_event("watch_repair", "Approved repair is executing")
            res=execute_repair(plan, auto_approve=True, approved_high=approved_high)
            messagebox.showinfo("Repair result", json.dumps(res, indent=2))
            record_outcome(real["id"], res.get("success",False), str(res), state="verifying" if res.get("success") else "unresolved")
            if on_event: on_event("watch_diagnosis" if res.get("success") else "watch_unverified", "Awaiting independent verification" if res.get("success") else "Repair operation failed")
    except Exception as e:
        messagebox.showerror("Repair", str(e))
        if on_event: on_event("watch_unverified", f"Repair operation failed: {e}")

def do_verify(lb, on_event=None):
    try:
        sel=lb.curselection()
        if not sel: return
        inc=lb._incs[-20:][sel[0]]
        from ..watch.incidents import verify_incident
        if on_event: on_event("watch_diagnosis", f"Verifying incident {inc['id']}")
        res=verify_incident(inc["id"])
        from ..rescue.presentation import present_verification
        view = present_verification(outcome={"status":"verified_successful" if res.get("verified") else "executed_but_unverified",
            "verification":{"status":"verified" if res.get("verified") else res.get("status", "unavailable"),
            "method":res.get("method"),"observations":[res.get("reason") or res.get("detail") or "No independent evidence"]}},
            attempt_id=inc.get("outcome_contract", {}).get("attempt_id"), plan_id=inc.get("outcome_contract", {}).get("plan_id"),
            repair_category=inc.get("diagnosis", {}).get("category") if isinstance(inc.get("diagnosis"),dict) else None)
        messagebox.showinfo("Verify", view.summary() + "\\n\\n" + (view.failure_or_uncertainty or view.recommended_next_action) + "\\n\\n" + json.dumps(res, indent=2))
        if on_event: on_event("watch_verified" if view.verified_success else "watch_unverified", view.summary())
    except Exception as e:
        messagebox.showerror("Verify", str(e))
        if on_event: on_event("watch_unverified", f"Verification failed: {e}")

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

def do_notification_history(incident_list):
    """Interactive, keyboard-usable delivery history; actions only navigate or acknowledge."""
    try:
        from ..desktop.notification_router import NotificationRouter, project_notification_history
        router=NotificationRouter()
        rows=router.history()
        win=tk.Toplevel(incident_list.winfo_toplevel()); win.title("SoftShell notification center"); win.geometry("680x420")
        win.transient(incident_list.winfo_toplevel())
        filter_bar=ttk.Frame(win); filter_bar.pack(fill="x",padx=8,pady=4)
        ttk.Label(filter_bar,text="Filter by incident/status:").pack(side="left",padx=3)
        search_var=tk.StringVar(); search=ttk.Entry(filter_bar,textvariable=search_var,takefocus=True)
        search.insert(0,""); search.configure(); search.pack(side="left",fill="x",expand=True)
        search.configure(takefocus=True)
        status_var=tk.StringVar(value="All")
        status_filter=ttk.Combobox(filter_bar,textvariable=status_var,state="readonly",values=("All","Active","Acknowledged","Dismissed","Delivered","Queued","Failed"),takefocus=True,width=16)
        status_filter.pack(side="left",padx=4)
        listing=tk.Listbox(win,height=12,takefocus=True,exportselection=False)
        listing.pack(fill="both",expand=True,padx=8,pady=8)
        visible_rows=[]
        def populate(*_args):
            listing.delete(0,"end"); visible_rows.clear()
            for row in project_notification_history(rows,query=search_var.get(),status=status_var.get()):
                state="dismissed" if row.get("dismissed") else "acknowledged" if row.get("acknowledged") else row.get("status","unknown")
                listing.insert("end",f"{row.get('severity','info').upper()} · {state} · {row.get('message','')}")
                visible_rows.append(row)
        search_var.trace_add("write",populate); status_filter.bind("<<ComboboxSelected>>",populate); populate()
        detail=tk.StringVar(value="Select a notification. Inspect is read-only; approval opens the normal gated workflow.")
        label=ttk.Label(win,textvariable=detail,wraplength=640,takefocus=True); label.pack(fill="x",padx=8,pady=4)
        def selected():
            sel=listing.curselection()
            return visible_rows[sel[0]] if sel and sel[0]<len(visible_rows) else None
        def show_detail(_event=None):
            row=selected()
            if row: detail.set(f"{row.get('message')}\nSeverity {row.get('severity')} · {row.get('status')} via {row.get('delivery_method') or 'none'} · attempt {row.get('attempt_id') or 'unlinked'}\n{row.get('delivery_error') or 'No delivery failure recorded.'}")
        def get_incident():
            row=selected()
            if not row:return None
            from ..watch.incidents import get_incident as fetch
            return fetch(row.get("incident_id"))
        def inspect():
            value=get_incident()
            if value is None: messagebox.showinfo("Incident unavailable","This incident is not retained anymore.")
            else: messagebox.showinfo("Incident evidence",json.dumps(value,indent=2)[:12000])
        def go(handler):
            value=get_incident()
            if value is None: messagebox.showinfo("Incident unavailable","This incident is not retained anymore."); return
            refresh_incidents(incident_list)
            matches=[i for i,item in enumerate(getattr(incident_list,"_incs",[])) if item.get("id")==value.get("id")]
            if matches:
                incident_list.selection_clear(0,"end"); incident_list.selection_set(matches[-1]); incident_list.activate(matches[-1])
            win.destroy()
            handler(incident_list)
        def open_history(lb):
            value=get_incident()
            if value is None: messagebox.showinfo("History unavailable","Incident no longer retained."); return
            from ..rescue.history import query_history
            timeline=query_history(incidents=[value])
            messagebox.showinfo("Repair history",json.dumps(timeline,indent=2)[:12000])
        def dismiss_notification():
            row=selected()
            if row:
                router.handle_action(row["notification_id"],"dismiss")
                row["dismissed"]=True
                index=listing.curselection()[0]
                listing.delete(index); listing.insert(index,f"{row.get('severity','info').upper()} · dismissed · {row.get('message','')}")
                listing.selection_set(index); show_detail()
        def acknowledge():
            row=selected()
            if row:
                index=listing.curselection()[0]
                router.acknowledge(row["notification_id"]); row["acknowledged"]=True
                listing.delete(index); listing.insert(index,f"{row.get('severity','info').upper()} · acknowledged · {row.get('message','')}")
                listing.selection_set(index); show_detail()
        listing.bind("<<ListboxSelect>>",show_detail); listing.bind("<Double-Button-1>",lambda _e:inspect())
        bar=ttk.Frame(win);bar.pack(fill="x",padx=8,pady=6)
        ttk.Button(bar,text="Inspect",command=inspect).pack(side="left",padx=2)
        ttk.Button(bar,text="Open approval workflow",command=lambda:go(do_repair)).pack(side="left",padx=2)
        ttk.Button(bar,text="View repair history",command=lambda:open_history(incident_list)).pack(side="left",padx=2)
        ttk.Button(bar,text="Acknowledge",command=acknowledge).pack(side="left",padx=2)
        ttk.Button(bar,text="Dismiss notification",command=dismiss_notification).pack(side="left",padx=2)
        ttk.Button(bar,text="Close",command=win.destroy).pack(side="right",padx=2)
        if rows: listing.selection_set(0); show_detail()
        listing.focus_set()
    except Exception as exc:
        messagebox.showerror("Notification history",str(exc))

def do_retention():
    try:
        from ..watch.incidents import retention_prune
        res=retention_prune()
        messagebox.showinfo("Retention", json.dumps(res, indent=2))
    except Exception as e: messagebox.showerror("Retention", str(e))

def do_logs(lb):
    messagebox.showinfo("Logs", "Logs shown via ShellWatch → Registered → select app → logs are at log_sources (bounded 50MB, redacted). Use `softshell watch logs <app> --lines 50` for CLI.")
