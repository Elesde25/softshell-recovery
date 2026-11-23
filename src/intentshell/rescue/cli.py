"""Rescue CLI commands — scan/plan/run/verify/status/history/export/rollback"""
from __future__ import annotations
import json, sys, os, pathlib
from pathlib import Path

from ..config import load_config
from .scanner import scan
from .inspector import inspect
from .analyzer import analyze
from .planner import plan
from .executor import execute, rollback
from .verifier import verify, to_summary, verify_repair
from .journal import Journal
from .recipe import export_recipe
from .personality import rescue_quip

def _explain_step(op: str) -> str:
    low = op.lower()
    if "python" in low and "venv" in low:
        return "Create isolated Python environment (project-local, does not affect system Python)"
    if "pip install" in low:
        return "Install Python packages into isolated environment"
    if "npm install" in low or "yarn" in low:
        return "Install Node dependencies (may run lifecycle scripts — reviewed separately)"
    if "cp " in low and ".env" in low:
        return "Copy example config template (you will edit secrets)"
    if "apt install" in low:
        return "Install system packages (requires admin privileges)"
    if op.strip().startswith("# BLOCKED"):
        return "Blocked: missing runtime — manual install required"
    return op[:60]

def _color(text, code):
    cfg = load_config()
    if not cfg.colors or os.environ.get("NO_COLOR"):
        return text
    if not sys.stderr.isatty() and not sys.stdout.isatty():
        return text
    return f"\033[{code}m{text}\033[0m"
def _bold(t): return _color(t, "1")
def _dim(t): return _color(t, "2")
def _green(t): return _color(t, "32")
def _yellow(t): return _color(t, "33")
def _cyan(t): return _color(t, "36")
def _red(t): return _color(t, "31")

def cmd_rescue_scan(args):
    target = args.target or os.getcwd()
    jout = getattr(args, "json", False)
    try:
        sc = scan(target)
        env = inspect(target)
        issues = analyze(sc, env)
        quip = rescue_quip("rescue_scan")
        if jout:
            print(json.dumps({"scan": sc.to_dict(), "env": env.to_dict(), "issues": [i.__dict__ for i in issues], "quip": quip}, indent=2))
            return
        print(_bold(f"SoftShell Rescue — Scan {target}"))
        if quip:
            print(_dim(quip))
        print()
        print(f"  Projects detected: {_cyan(str(len(sc.projects)))}")
        for p in sc.projects:
            print(f"    - {p.type} (confidence {p.confidence:.2f}) evidence: {', '.join(p.evidence)}")
        if sc.unsupported:
            print(_yellow("  Unsupported project type — no recognized manifests"))
        if sc.warnings:
            print(_yellow("  Warnings:"))
            for w in sc.warnings:
                print(f"    ⚠ {w}")
        print()
        print(f"  Environment: {env.os_pretty} {env.arch}")
        print(f"    Python {env.python.version or 'missing'} | Node {env.node.version or 'missing'} | Rust {env.rust.version or 'missing'}")
        print(f"    Disk free: {env.disk_free_gb}GB")
        if env.port_conflicts:
            print(_yellow(f"    Port conflicts: {env.port_conflicts}"))
        if env.missing_env_vars:
            print(_yellow(f"    Missing env vars: {env.missing_env_vars}"))
        if issues:
            print()
            print(_bold("  Issues:"))
            for iss in issues:
                print(f"    [{iss.severity}] {iss.kind}: {iss.message}")
                print(_dim(f"      Evidence: {iss.evidence}"))
        else:
            print(_green("  No issues detected — ready to verify launch"))
        # Save scan for later plan
        journal = Journal(target)
        journal.entries.append({"timestamp": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"), "title": "__scan__", "scan": sc.to_dict(), "env": env.to_dict(), "issues": [i.__dict__ for i in issues]})
        journal.save()
    except Exception as e:
        print(_red(f"Scan failed: {e}"), file=sys.stderr)
        sys.exit(1)

def cmd_rescue_plan(args):
    target = args.target or os.getcwd()
    jout = getattr(args, "json", False)
    try:
        sc = scan(target)
        env = inspect(target)
        issues = analyze(sc, env)
        pl = plan(sc, env, issues)
        quip = rescue_quip("rescue_plan")
        if jout:
            print(json.dumps(pl.to_dict(), indent=2))
            return
        print(_bold(f"Repository: {pl.repo_name}"))
        print()
        print("Problems detected:")
        for prob in pl.problems:
            print(f"- {prob}")
        print()
        print("Proposed recovery:")
        for s in pl.steps:
            print(f"{s.id}. {s.title}")
            print(f"   Operation: {s.operation}")
            print(_dim(f"   Risk: {s.risk} | Privileges: {s.privileges} | Rollback: {s.rollback}"))
            print(_dim(f"   Verification: {s.verification}"))
        if pl.warnings:
            print()
            print(_yellow("Warnings:"))
            for w in pl.warnings:
                print(f"- {w}")
        if quip:
            print()
            print(_dim(quip))
        print()
        print(_dim("Never claimed to guarantee success. Review and approve with 'softshell rescue run'"))
        # persist plan
        journal = Journal(target)
        journal.entries.append({"timestamp": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"), "title": "__plan__", "plan": pl.to_dict()})
        journal.save()
    except Exception as e:
        print(_red(f"Plan failed: {e}"), file=sys.stderr)
        sys.exit(1)

def cmd_rescue_run(args):
    target = args.target or os.getcwd()
    dry = getattr(args, "dry_run", False)
    jout = getattr(args, "json", False)
    auto = getattr(args, "yes", False)
    approved_high = getattr(args, "approve_high", False)
    try:
        sc = scan(target)
        env = inspect(target)
        issues = analyze(sc, env)
        pl = plan(sc, env, issues)
        # Security: if issues contain security, require explicit yes
        has_security = any(i.kind == "security" for i in issues)
        if has_security and not auto and not dry:
            print(_red("Security review required: potentially unsafe instructions detected. Re-run with --yes to approve after review, or use --dry-run."))
            sys.exit(1)
        # Beginner-friendly: show plain-English summary before execution
        if not jout and not dry:
            print(_bold(f"Execution plan for {pl.repo_name} — {len(pl.steps)} steps"))
            for s in pl.steps:
                expl = _explain_step(s.operation)
                print(f"  {s.id}. {s.title}  {_dim(expl)}  [risk: {s.risk} priv: {s.privileges}]")
                if s.risk in ("HIGH","DESTRUCTIVE") or s.privileges == "sudo":
                    print(_yellow(f"     → Requires explicit --approve-high (generic --yes is not enough for high-risk/privileged)"))
            print(_dim("  Technical details: --json shows full plan; rollback available via `softshell rescue rollback`"))
        quip = rescue_quip("rescue_install")
        if quip and not jout:
            print(_dim(quip))
        res = execute(pl, dry_run=dry, auto_approve=auto, approved_high=approved_high)
        if jout:
            print(json.dumps(res, indent=2))
            return
        print(_bold(f"Execution {'(dry-run)' if dry else ''}"))
        for s in res["steps"]:
            st = s["status"]
            color = _green if st == "success" else _yellow if st == "dry_run" else _red
            print(f"  Step {s['step']['id']}: {s['step']['title']} -> {color(st)}")
            if s.get("error"):
                print(_dim(f"    {s['error']}"))
        if res["success"]:
            print(_green("Execution completed successfully"))
        elif any(s["status"] == "requires_approval" for s in res["steps"]):
            print(_yellow("Some steps require approval — re-run with --yes"))
        else:
            print(_red("Execution completed with failures — see journal"))
    except KeyboardInterrupt:
        print(_yellow("Interrupted — progress saved to journal. Resume with 'softshell rescue run' or rollback."))
        sys.exit(130)
    except Exception as e:
        print(_red(f"Run failed: {e}"), file=sys.stderr)
        sys.exit(1)

def cmd_rescue_verify(args):
    target = args.target or os.getcwd()
    jout = getattr(args, "json", False)
    category = getattr(args, "verification_type", None)
    if category:
        check = verify_repair(target, category, resource=getattr(args, "resource", None),
            expected=getattr(args, "expected", None), expected_sha256=getattr(args, "expected_sha256", None))
        attempt_id = Journal(target).start_verification()
        Journal(target).record_verification({"status":check["status"], "details":[f"{category}: {check['status']}"],
            "outcome_contract":{"status":"verification_verified" if check["status"] == "VERIFIED" else "verification_failed" if check["status"] == "FAILED" else "verification_unavailable",
            "verification":{"status":check["status"].lower(),"checks":{category:check},"checked_at":check.get("checked_at")}},
            "attempt_id":attempt_id}, attempt_id=attempt_id)
        ver = {"checks":{category:check},"success":check["status"] == "VERIFIED", "status":check["status"],
               "details":[f"{category}: {check['status']}"],"blockers":check.get("limitations",[])}
    else:
        ver = verify(target)
    from .presentation import present_verification
    checks = ver.get("checks", {})
    presentations = {name: present_verification(outcome=ver.get("outcome_contract"), check=check,
        repair_category=name).to_dict() for name, check in checks.items()}
    ver["presentations"] = presentations
    quip = rescue_quip("rescue_verify")
    if jout:
        print(json.dumps(ver, indent=2))
        return
    print(_bold(f"Verification — {Path(target).name}"))
    if quip:
        print(_dim(quip))
    print(to_summary(ver))
    if ver["blockers"]:
        print(_yellow("Blockers:"))
        for b in ver["blockers"]:
            print(f"  - {b}")

def cmd_rescue_status(args):
    target = args.target or os.getcwd()
    journal = Journal(target)
    if not journal.entries:
        print(_dim(f"No rescue history for {target}"))
        return
    print(_bold(f"Rescue history — {target}"))
    for e in journal.entries[-20:]:
        title = e.get("title", "step")
        status = e.get("status", "")
        ts = e.get("timestamp", "")
        print(f"  {ts} {title} -> {status}")

def cmd_rescue_history(args):
    """Render the common normalized history projection; preserve legacy journals."""
    from .history import query_history
    from ..config import data_dir
    base = data_dir() / "rescue"
    try:
        result = query_history(
            project_path=getattr(args, "target", None),
            base_dir=base if not getattr(args, "target", None) else None,
            operation=getattr(args, "operation", None), outcome=getattr(args, "outcome", None),
            since=getattr(args, "since", None), until=getattr(args, "until", None),
            limit=getattr(args, "limit", 100),
        )
    except (OSError, RuntimeError, ValueError) as exc:
        print(_red(f"Unable to read repair history: {exc}"), file=sys.stderr)
        sys.exit(2)
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2))
        return
    title = f"Repair history — {getattr(args, 'target', None)}" if getattr(args, "target", None) else "Rescue history (all projects)"
    print(_bold(title))
    if not result["attempts"]:
        print(_dim("No rescue history"))
    for row in result["attempts"]:
        print(f"  {row.get('started_at','')} {row.get('attempt_id','')} -> {row.get('status','unknown')}")
        presentation = row.get("presentation") or {}
        if presentation:
            from .presentation import VerificationView
            print(f"    {VerificationView(**presentation).summary()}")
            if presentation.get("recommended_next_action"): print(f"    Next: {presentation['recommended_next_action']}")
        for incident in row.get("linked_incidents", []):
            print(f"    ShellWatch incident: {incident.get('incident_id')} ({incident.get('state')})")

def cmd_rescue_export(args):
    target = args.target or os.getcwd()
    dest = getattr(args, "dest", None) or f"{Path(target).name}-rescue-recipe.json"
    sc = scan(target)
    env = inspect(target)
    issues = analyze(sc, env)
    pl = plan(sc, env, issues)
    out = export_recipe(pl, dest)
    print(_green(f"Exported recipe to {out}"))

def cmd_rescue_rollback(args):
    target = args.target or os.getcwd()
    sc = scan(target)
    env = inspect(target)
    issues = analyze(sc, env)
    pl = plan(sc, env, issues)
    res = rollback(pl)
    jout = getattr(args, "json", False)
    if jout:
        print(json.dumps(res, indent=2))
        return
    print(_bold("Rollback"))
    for r in res["rolled_back"]:
        print(f"  Step {r['step']}: {r['rollback']} -> {r['status']}")
    if not res["rolled_back"]:
        print(_dim("Nothing to rollback"))
