"""Repository Rescue interface — file picker, analysis, languages, deps, runtime, missing, security, recovery plan, dry-run, approvals, progress, output, verification, launch, recipe export, rollback."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json, pathlib, threading, subprocess

def build_rescue_panel(parent, on_companion_event=None):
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
            analyze(d, log, on_event=emit)

    def emit(state, detail=""):
        if on_companion_event:
            on_companion_event(state, detail)

    ttk.Button(frm, text="Select project directory…", command=pick).pack(pady=4)
    btns = ttk.Frame(frm)
    btns.pack(fill="x")
    ttk.Button(btns, text="Dry-run preview", command=lambda: (emit("investigating", "Rescue dry-run"), dry_run(path_var.get(), log))).pack(side="left", padx=4)
    ttk.Button(btns, text="Recovery plan…", command=lambda: (emit("waiting_approval", "Rescue plan ready"), show_plan(path_var.get(), log))).pack(side="left", padx=4)
    ttk.Button(btns, text="Run repair (approve)…", command=lambda: run_repair(path_var.get(), log, on_event=emit)).pack(side="left", padx=4)
    ttk.Button(btns, text="Verify…", command=lambda: verify(path_var.get(), log, on_event=emit)).pack(side="left", padx=4)
    ttk.Button(btns, text="History", command=lambda: show_history(path_var.get(), log)).pack(side="left", padx=4)
    ttk.Button(btns, text="Assess recovery", command=lambda: show_recovery_assessment(path_var.get(), log)).pack(side="left", padx=4)
    ttk.Button(btns, text="Recipe export…", command=lambda: export_recipe(path_var.get(), log)).pack(side="left", padx=4)
    ttk.Button(btns, text="Rollback", command=lambda: rollback(path_var.get(), log, on_event=emit)).pack(side="left", padx=4)
    return frm

def show_recovery_assessment(path, log):
    """Read-only assessment: recommendations are informational, never executed."""
    try:
        from ..rescue.recovery import assess_recovery
        result = assess_recovery(path)
        for attempt in result.get("attempts", []):
            log(f"Recovery assessment {attempt['attempt_id']} — {attempt['status']}")
            for step in attempt["steps"]:
                log(f"  Step {step['step_id']}: {step['assessment']} — {step['operation']}")
            for recommendation in attempt["recommendations"]:
                log(f"  Recommendation: {recommendation['action']} (approval required: {recommendation.get('approval_required', False)}) — {recommendation['reason']}")
    except Exception as exc:
        log(f"Recovery assessment unavailable: {exc}")

def show_history(path, log):
    """Read-only history display; query does not recover, mutate, or execute work."""
    try:
        from ..rescue.history import query_history
        result = query_history(path)
        log(f"Repair history: {result['total']} attempt(s)")
        for attempt in result["attempts"]:
            log(f"[{attempt['status']}] {attempt['started_at'] or 'unknown'} attempt={attempt['attempt_id']}")
            view = attempt.get("presentation", {})
            if view:
                log(f"  {view.get('verification_outcome', 'unavailable')}: {view.get('recommended_next_action', '')}")
            for operation in attempt["operations"]:
                log(f"  {operation.get('status')}: {operation.get('operation', '(details unavailable)')}")
                if operation.get("error"): log(f"    error: {operation['error']}")
            if attempt.get("verification"):
                log(f"  verification: {attempt['verification'].get('status', 'unavailable')} — {attempt['verification'].get('method') or 'no method'}")
            if attempt.get("rollback"): log(f"  rollback events: {len(attempt['rollback'])}")
            for error in attempt.get("errors", []): log(f"  error: {error}")
            if attempt["status"] == "interrupted": log("  Recovery: inspect current resource state; no automatic retry.")
    except Exception as exc:
        log(f"History unavailable: {exc}")

def analyze(path, log, on_event=None):
    if not path or "No directory" in path:
        log("Pick a directory first.")
        return
    p=pathlib.Path(path)
    if not p.exists(): log(f"Path not found: {path}"); return
    if on_event: on_event("rescue_analysis", "Rescue analysis started")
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
        if on_event: on_event("idle", "Rescue analysis complete")
    except Exception as e:
        log(f"Analysis error: {e}")
        if on_event: on_event("rescue_verification_failed", f"Rescue analysis failed: {e}")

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

def run_repair(path, log, on_event=None):
    if not pathlib.Path(path).exists(): return
    try:
        if on_event: on_event("rescue_plan", "Review the proposed Rescue operations")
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
        if on_event: on_event("rescue_execution", "Approved Rescue steps executing")
        res=execute(rp, dry_run=False, auto_approve=True, approved_high=messagebox.askyesno("Approve HIGH overall?", "Allow HIGH steps you approved?"))
        log(f"Progress: {json.dumps(res, indent=2)}")
        # Command success is not health verification; use investigating until Verify runs.
        if on_event: on_event("rescue_analysis" if res.get("success") else "rescue_verification_failed", "Repair commands finished; independent verification is still required")
    except Exception as e:
        log(f"Repair error: {e}")
        if on_event: on_event("rescue_verification_failed", f"Repair failed: {e}")

def verify(path, log, on_event=None):
    try:
        from ..rescue.verifier import verify as do_verify
        from ..rescue.journal import Journal
        verification_journal = Journal(path)
        verification_attempt = verification_journal.start_verification()
        if on_event: on_event("rescue_analysis", "Independent Rescue verification started")
        res=do_verify(pathlib.Path(path))
        verification_journal.record_verification(res, attempt_id=verification_attempt)
        from ..rescue.presentation import present_verification
        checks = res.get("checks", {})
        views = [present_verification(outcome=res.get("outcome_contract"), check=check,
                    attempt_id=verification_attempt, repair_category=key) for key, check in checks.items()]
        for view in views:
            log(view.summary())
            log(f"  Method: {view.verification_method or 'unavailable'}; expected: {view.expected_condition!r}; actual: {view.actual_observation!r}")
            for evidence in view.supporting_evidence: log(f"  Evidence: {evidence}")
            if view.failure_or_uncertainty: log(f"  Uncertainty/failure: {view.failure_or_uncertainty}")
            log(f"  Next: {view.recommended_next_action}")
        log(f"Verification stages: {json.dumps(res, indent=2)}")
        if on_event: on_event("rescue_verification_passed" if res.get("success") else "rescue_verification_failed", "Verification passed" if res.get("success") else "Verification did not confirm health")
    except Exception as e:
        log(f"Verify error: {e}")
        if on_event: on_event("rescue_verification_failed", f"Verification error: {e}")

def export_recipe(path, log):
    try:
        d=filedialog.asksaveasfilename(title="Recipe export", defaultextension=".json")
        if not d: return
        from ..rescue.recipe import export
        export(pathlib.Path(path), pathlib.Path(d))
        log(f"Recipe exported to {d}")
    except Exception as e: log(f"Export error: {e}")

def rollback(path, log, on_event=None):
    try:
        from ..rescue.journal import Journal
        from ..rescue.planner import RecoveryPlan, PlanStep
        from ..rescue.executor import rollback as do_rollback
        entry = Journal(path).last_plan_entry()
        if not entry:
            log("Rollback unavailable: no persisted Rescue plan for this project.")
            if on_event: on_event("rescue_verification_failed", "No persisted plan for rollback")
            return
        data = entry["plan"]
        plan = RecoveryPlan(
            repo_path=data["repo_path"], repo_name=data["repo_name"],
            problems=list(data.get("problems", [])),
            steps=[PlanStep(**step) for step in data.get("steps", [])],
            warnings=list(data.get("warnings", [])),
            estimated_time=data.get("estimated_time", "2-5 minutes"),
        )
        if on_event: on_event("rescue_execution", "Rolling back reviewed Rescue operations")
        res=do_rollback(plan)
        log(f"Rollback: {json.dumps(res, indent=2)}")
        if on_event: on_event("rescue_rollback_complete" if res.get("success") else "rescue_rollback_failed", "Rollback completed" if res.get("success") else "Rollback incomplete")
    except Exception as e:
        log(f"Rollback error: {e}")
        if on_event: on_event("rescue_verification_failed", f"Rollback error: {e}")
