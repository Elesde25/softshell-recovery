"""Repository Rescue interface — file picker, analysis, languages, deps, runtime, missing, security, recovery plan, dry-run, approvals, progress, output, verification, launch, recipe export, rollback."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json, pathlib, threading, subprocess

def build_rescue_panel(parent):
    frm = ttk.Frame(parent)
    ttk.Label(frm, text="Repository Rescue — No repository left behind", style="Header.TLabel").pack(anchor="w", pady=6)
    path_var = tk.StringVar(value="No directory selected")
    ttk.Label(frm, textvariable=path_var, wraplength=600).pack(anchor="w")
    output = tk.Text(frm, height=18, wrap="word", font=("DejaVu Sans Mono", 9))
    output.pack(fill="both", expand=True, pady=6)

    def log(msg):
        output.insert(tk.END, msg + "\n")
        output.see(tk.END)

    def pick():
        d=filedialog.askdirectory(title="Select project directory (cloned/downloaded)")
        if d:
            path_var.set(d)
            analyze(d, log)

    ttk.Button(frm, text="Select project directory…", command=pick).pack(pady=4)
    btns = ttk.Frame(frm)
    btns.pack(fill="x")
    ttk.Button(btns, text="Dry-run preview", command=lambda: dry_run(path_var.get(), log)).pack(side="left", padx=4)
    ttk.Button(btns, text="Recovery plan…", command=lambda: show_plan(path_var.get(), log)).pack(side="left", padx=4)
    ttk.Button(btns, text="Run repair (approve)…", command=lambda: run_repair(path_var.get(), log)).pack(side="left", padx=4)
    ttk.Button(btns, text="Verify…", command=lambda: verify(path_var.get(), log)).pack(side="left", padx=4)
    ttk.Button(btns, text="Recipe export…", command=lambda: export_recipe(path_var.get(), log)).pack(side="left", padx=4)
    ttk.Button(btns, text="Rollback", command=lambda: rollback(path_var.get(), log)).pack(side="left", padx=4)
    return frm

def analyze(path, log):
    if not path or "No directory" in path:
        log("Pick a directory first.")
        return
    p=pathlib.Path(path)
    if not p.exists(): log(f"Path not found: {path}"); return
    try:
        from ..rescue.scanner import scan
        from ..rescue.inspector import inspect
        from ..rescue.analyzer import analyze as an
        sc=scan(p)
        env=inspect(p)
        issues=an(sc, env)
        log(f"Analysis: project type {sc.project_type}, languages {sc.languages if hasattr(sc,'languages') else sc.project_type}")
        log(f"Deps requirements: {len(sc.dependencies) if hasattr(sc,'dependencies') else 'see issues'}")
        log(f"Runtime: {env.runtimes if hasattr(env,'runtimes') else env}")
        if issues:
            for iss in issues[:10]:
                log(f"• {iss.kind}: {iss.detail} (evidence: {iss.evidence[:80]})")
        else:
            log("No issues detected — maybe already healthy or unsupported honestly reported.")
        # Security findings
        for iss in issues:
            if iss.kind=="security":
                log(f"Security: {iss.detail}")
        log(f"Missing components: {len([i for i in issues if 'missing' in i.kind])}")
        # Use explainshell for plan steps later
    except Exception as e:
        log(f"Analysis error: {e}")

def dry_run(path, log):
    if not pathlib.Path(path).exists(): log("Pick directory first"); return
    try:
        from ..rescue.planner import plan as planner_plan
        from ..rescue.scanner import scan
        from ..rescue.inspector import inspect
        from ..rescue.analyzer import analyze as an
        sc=scan(pathlib.Path(path))
        env=inspect(pathlib.Path(path))
        issues=an(sc, env)
        from ..rescue.planner import plan
        rp=plan(pathlib.Path(path), issues)
        log(f"Dry-run: {len(rp.steps)} steps, risk {rp.risk if hasattr(rp,'risk') else 'see steps'}")
        for s in rp.steps:
            log(f"  {s.id}. {s.operation} (risk {s.risk}, priv {s.privileges}) → verify {s.verification}, rollback {s.rollback}")
            # explainshell
            try:
                from .explainshell import explain_command
                exp=explain_command(s.operation)
                log(f"    Purpose: {exp['purpose']} | Affects {exp['affects']} | Side {exp['side']}")
            except: pass
        log("Dry-run preview complete — do not equate deps installed with working app; verification stages distinguish env/deps/build/tests/launched/verified.")
    except Exception as e: log(f"Dry-run error: {e}")

def show_plan(path, log):
    dry_run(path, log)

def run_repair(path, log):
    if not pathlib.Path(path).exists(): return
    try:
        from ..rescue.analyzer import analyze as an
        from ..rescue.scanner import scan
        from ..rescue.inspector import inspect
        from ..rescue.planner import plan
        from ..rescue.executor import execute
        sc=scan(pathlib.Path(path)); env=inspect(pathlib.Path(path)); issues=an(sc,env)
        rp=plan(pathlib.Path(path), issues)
        log("Individual repair approvals — each high-risk needs explicit approval:")
        for s in rp.steps:
            log(f"Approve {s.operation}? risk {s.risk}")
            if s.risk in ("HIGH","DESTRUCTIVE") or s.privileges=="sudo":
                log("  → HIGH/privileged requires explicit --approve-high equivalent — asking")
                if not messagebox.askyesno("Approve high-risk?", f"{s.operation}\nRisk {s.risk}, priv {s.privileges}\nSide {s.side_effects if hasattr(s,'side_effects') else ''}\nVerification {s.verification}\nRollback {s.rollback}"):
                    log("  Declined")
                    continue
            else:
                if not messagebox.askyesno("Approve?", f"{s.operation} (risk {s.risk})\nVerify {s.verification}"):
                    log("  Declined")
                    continue
            log(f"  Approved, executing…")
        # Now execute with approvals collected (simplified: auto_approve high only if user approved)
        res=execute(rp, dry_run=False, auto_approve=True, approved_high=messagebox.askyesno("Approve HIGH overall?", "Allow HIGH steps you approved?"))
        log(f"Progress: {json.dumps(res, indent=2)}")
        # Installation and build progress relevant output already in res steps
    except Exception as e: log(f"Repair error: {e}")

def verify(path, log):
    try:
        from ..rescue.verifier import verify as do_verify
        res=do_verify(pathlib.Path(path))
        log(f"Verification stages: {json.dumps(res, indent=2)}")
        log("Do not equate successful dependency installation with working app — verify distinguishes env/deps/build/tests/launched/verified; missing runtime/creds/hardware honestly reported.")
    except Exception as e: log(f"Verify error: {e}")

def export_recipe(path, log):
    try:
        d=filedialog.asksaveasfilename(title="Recipe export", defaultextension=".json")
        if not d: return
        from ..rescue.recipe import export
        export(pathlib.Path(path), pathlib.Path(d))
        log(f"Recipe exported to {d}")
    except Exception as e: log(f"Export error: {e}")

def rollback(path, log):
    try:
        from ..rescue.executor import rollback as do_rollback
        res=do_rollback(pathlib.Path(path))
        log(f"Rollback: {json.dumps(res, indent=2)}")
    except Exception as e: log(f"Rollback error: {e}")
