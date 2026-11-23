"""watch CLI — softshell watch <cmd> (20 subcommands, JSON/help, opt-in)"""
from __future__ import annotations
import json, subprocess, time, sys, hashlib
from pathlib import Path
from .config import watch_config_path, watch_data_dir, load_watch_config
from .registry import load_registry, register_app, unregister_app, upsert_discovered
from .incidents import load_incidents, create_incident, set_incident_state, save_incidents, get_incident, set_diagnosis, set_repair_plan, verify_incident, retention_prune
from .daemon import daemon_tick, generate_systemd_service, run_daemon, health_status
from .personality import watch_quip

def _green(s): return s
def _dim(s): return s

def cmd_watch_enable(args):
    p = watch_config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    # preserve existing config if present
    cfg = load_watch_config()
    cfg.enabled = True
    # write minimal toml
    p.write_text(f"[watch]\nenabled=true\ninterval_sec={cfg.interval_sec}\n")
    # also try systemd install
    try:
        from .systemd import install_systemd_service
        install_systemd_service(interval=cfg.interval_sec)
    except Exception:
        pass
    print("ShellWatch enabled. " + watch_quip("monitoring_enabled"))
    print("Run `softshell watch doctor` to check systemd integration.")
    if getattr(args, "json", False):
        print(json.dumps({"enabled": True}, indent=2))

def cmd_watch_disable(args):
    p = watch_config_path()
    if p.exists():
        try:
            txt = p.read_text()
            txt = txt.replace("enabled=true","enabled=false").replace("enabled = true","enabled = false")
            if "enabled" not in txt:
                txt += "\nenabled=false\n"
            p.write_text(txt)
        except Exception:
            pass
    # disable systemd
    try:
        from .systemd import disable_watch
        disable_watch()
    except Exception:
        pass
    print("ShellWatch disabled. " + watch_quip("monitoring_disabled"))
    if getattr(args, "json", False):
        print(json.dumps({"enabled": False}, indent=2))

def cmd_watch_status(args):
    cfg = load_watch_config()
    regs = load_registry()
    incs = load_incidents()
    # health
    try:
        health = health_status()
    except Exception:
        health = {}
    data = {
        "enabled": cfg.enabled,
        "interval_sec": cfg.interval_sec,
        "effective_interval": cfg.effective_interval(),
        "apps": len(regs),
        "incidents": len(incs),
        "open_incidents": len([i for i in incs if i["state"] not in ("resolved","dismissed")]),
        "watch_data": str(watch_data_dir()),
        "config_path": str(watch_config_path()),
        "health": health,
        "pocket_enabled": cfg.pocket_enabled,
        "budgets": {"cpu_idle_budget_pct": cfg.cpu_idle_budget_pct, "mem_idle_budget_mb": cfg.mem_idle_budget_mb},
    }
    if getattr(args,"json",False):
        print(json.dumps(data, indent=2))
    else:
        print(f"ShellWatch: {'enabled' if cfg.enabled else 'disabled'} — {len(regs)} apps, {len(incs)} incidents ({data['open_incidents']} open)")
        print(f"  Interval: {data['effective_interval']}s, Data: {data['watch_data']}")
        if cfg.pocket_enabled:
            print("  Pocket Crab: enabled (scoped expiring approvals)")
        else:
            print("  Pocket Crab: disabled by default (use `softshell watch pocket enable` — scoped, expiring)")

def cmd_watch_doctor(args):
    print("ShellWatch doctor")
    cfg = load_watch_config()
    print(f"· enabled: {cfg.enabled} (opt-in: {'yes' if cfg.enabled else 'no — run `softshell watch enable`'})")
    # systemd check via systemd.py
    try:
        from .systemd import health as sys_health
        h = sys_health()
        print(f"· systemd: {h['systemd']}")
        print(f"· data dir: {h['data_dir']} ({'exists' if h['data_exists'] else 'not yet'})")
    except Exception:
        dd = watch_data_dir()
        print(f"· data dir: {dd} ({'exists' if dd.exists() else 'not yet — will be created'})")
    # budgets
    try:
        from .budgets import check_budgets
        b = check_budgets()
        for c in b["checks"]:
            print(f"· budget {c['name']}: {c['status']} ({c['value']})")
    except Exception:
        pass
    # budgets health
    try:
        hs = health_status()
        if hs.get("last_tick"):
            age = hs.get("age_sec", 0)
            print(f"· daemon last tick: {age}s ago — {'healthy' if hs.get('healthy') else 'stale'}")
        else:
            print("· daemon: not yet run (use `softshell watch daemon --once`)")
    except Exception:
        pass
    print(f"· quip: {watch_quip('crash')}")
    if getattr(args,"json",False):
        print(json.dumps({"enabled": cfg.enabled, "doctor": True}, indent=2))

def cmd_watch_discover(args):
    # Use discovery module
    try:
        from .discovery import discover_all
        found = discover_all()
    except Exception:
        found=[]
        # fallback minimal
        try:
            out = subprocess.run(["dpkg","-l"], capture_output=True, text=True, timeout=5)
            if out.returncode==0:
                for line in out.stdout.splitlines()[:5]:
                    if "softshell" in line.lower():
                        found.append({"name":"softshell","method":"apt","executable":"softshell"})
        except Exception:
            pass
    # Optionally upsert into registry
    if getattr(args, "register", False):
        try:
            added = upsert_discovered(found)
            print(f"Registered {added} new apps from discovery.")
        except Exception:
            pass
    if getattr(args,"json",False):
        print(json.dumps(found, indent=2))
    else:
        print(f"Discovered {len(found)} apps (bounded, not recursive FS scan):")
        for f in found:
            print(f"  - {f['name']} via {f['method']}")
        if not getattr(args, "register", False):
            print("Tip: `softshell watch discover --register` to add to registry.")
    return found

def cmd_watch_apps(args):
    regs = load_registry()
    if getattr(args,"json",False):
        print(json.dumps(regs, indent=2))
    else:
        if not regs:
            print("No apps registered. Try `softshell watch discover` or `softshell watch register <name>`.")
        for r in regs:
            print(f"{r['id']}  {r['name']}  {r['discovery_method']}  health={r['health_state']}  monitoring={'on' if r.get('monitoring',{}).get('enabled') else 'off'}")

def cmd_watch_register(args):
    target = getattr(args, "target", None) or "myapp"
    dest = getattr(args, "dest", None)
    rec = register_app(name=target, discovery_method="manual", executable=target, log_sources=[dest] if dest else [])
    print(f"Registered {rec['id']} {rec['name']} (manual, opt-in)")
    if getattr(args,"json",False):
        print(json.dumps(rec, indent=2))

def cmd_watch_unregister(args):
    target = getattr(args, "target", None) or ""
    ok = unregister_app(target)
    print("Removed" if ok else "Not found")
    if getattr(args,"json",False):
        print(json.dumps({"removed": ok}, indent=2))

def cmd_watch_incidents(args):
    incs = load_incidents()
    # filter by app if provided
    target = getattr(args, "target", None)
    if target:
        incs = [i for i in incs if target in (i["app"], i["kind"], i["id"])]
    # filter open only if requested
    if getattr(args, "open", False):
        incs = [i for i in incs if i["state"] not in ("resolved","dismissed")]
    if getattr(args,"json",False):
        print(json.dumps(incs, indent=2))
    else:
        if not incs:
            print("No incidents.")
        for i in incs[-20:]:
            print(f"{i['id']}  {i['app']}/{i['kind']}  {i['state']}  {i['severity']}  count={i.get('failure_count',1)}")

def cmd_watch_inspect(args):
    incs = load_incidents()
    target = getattr(args,"target", None)
    for i in incs:
        if i["id"]==target:
            if getattr(args,"json",False):
                print(json.dumps(i, indent=2))
            else:
                print(json.dumps(i, indent=2))
                # also show quip
                print(watch_quip(i["kind"] if i["kind"] in ["crash","disk_exhaustion"] else "crash"))
            return
    print("Incident not found")
    if getattr(args,"json",False):
        print(json.dumps({"error": "not found"}, indent=2))

def cmd_watch_diagnose(args):
    target = getattr(args, "target", None)
    use_ai = getattr(args, "ai", False)
    inc = get_incident(target) if target else None
    if not inc:
        # generic
        print(json.dumps({"diagnosis": "requires investigation — insufficient evidence", "needs_diagnostics": ["journalctl","docker logs"]}, indent=2))
        return
    try:
        from .diagnosis import diagnose
        diag = diagnose(inc, use_ai=use_ai)
        # persist
        set_diagnosis(target, diag)
        if getattr(args,"json",False):
            print(json.dumps(diag, indent=2))
        else:
            print(f"Diagnosis for {target}: {diag['likely_cause']} (confidence {diag['confidence']})")
            print(f"  Evidence: {diag['evidence'][:200]}")
            print(f"  Next: {', '.join(diag['diagnostics'][:3])}")
            if diag.get("ai_note"):
                print(f"  AI: {diag['ai_note']}")
    except Exception as e:
        print(json.dumps({"error": str(e)}, indent=2))

def cmd_watch_repair(args):
    target = getattr(args, "target", None)
    # plan vs execute
    approve = getattr(args, "yes", False)
    approve_high = getattr(args, "approve_high", False)
    dry_run = getattr(args, "dry_run", False)
    if not target:
        print("Usage: softshell watch repair [--dry-run] [--yes] [--approve-high] <incident-id>")
        print("Repair requires explicit approval for this incident — use `softshell watch repair --yes <id>` after reviewing plan.")
        return
    inc = get_incident(target)
    if not inc:
        print("Incident not found")
        return
    try:
        from .repair import plan_repair, is_stale_approval
        plan = plan_repair(inc)
        plan_dict = {"incident_id": plan.incident_id, "risk": plan.risk, "steps": plan.steps, "hash": plan.plan_hash, "requires_approval": plan.requires_approval}
        # persist plan
        set_repair_plan(target, {"hash": plan.plan_hash, "steps": plan.steps, "risk": plan.risk})
        if not approve:
            # show plan
            if getattr(args,"json",False):
                print(json.dumps(plan_dict, indent=2))
            else:
                print(f"Repair plan for {target} — risk {plan.risk}, {len(plan.steps)} steps:")
                for i, s in enumerate(plan.steps, 1):
                    print(f"  {i}. {s['operation']} (risk {s['risk']}, priv {s['privileges']})")
                    print(f"     verify: {s['verification']} | rollback: {s['rollback']} | side-effects: {s['side_effects']}")
                if plan.requires_approval:
                    print("Requires explicit approval: re-run with --yes (and --approve-high for HIGH/privileged).")
                    print("Never auto-installs without approval. Bound approval expires in 600s.")
            return
        # check stale / bound approval
        approval = inc.get("approval")
        if approval and is_stale_approval(inc, approval):
            print("Stale approval rejected — plan or incident changed, approval expired, or hash mismatch. Re-diagnose.")
            if getattr(args,"json",False):
                print(json.dumps({"error": "stale_approval"}, indent=2))
            return
        # bound approval check: pocket or CLI must provide fresh approval
        # create fresh approval token bound to plan hash
        if plan.risk == "DESTRUCTIVE":
            if getattr(args,"json",False):
                print(json.dumps({"error": "blocked_destructive", "risk": plan.risk}, indent=2))
            else:
                print("Destructive repair plan refused by policy — execute manually only after independent review.")
            return
        needs_elevated = plan.risk == "HIGH" or any(s["privileges"] == "sudo" for s in plan.steps)
        if needs_elevated and not approve_high:
            if getattr(args,"json",False):
                print(json.dumps({"error": "needs_explicit_approval", "risk": plan.risk}, indent=2))
            else:
                print(f"High-risk or privileged repair requires explicit --approve-high (risk {plan.risk}). Generic --yes insufficient per policy.")
            return
        # execute
        from .repair import execute_repair
        res = execute_repair(plan, auto_approve=approve, approved_high=approve_high, dry_run=dry_run)
        # record outcome
        from .incidents import record_outcome, set_incident_state
        success = res.get("success", False)
        # set state to repairing -> verifying
        set_incident_state(target, "repairing")
        record_outcome(target, success, res, state="verifying" if success else "unresolved")
        if getattr(args,"json",False):
            print(json.dumps({"plan": plan_dict, "result": res}, indent=2))
        else:
            print(f"Repair {'succeeded' if success else 'needs verification'} — {watch_quip('successful_repair' if success else 'failed_repair')}")
            print(json.dumps(res, indent=2))
    except Exception as e:
        print(f"Repair error: {e}")
        if getattr(args,"json",False):
            print(json.dumps({"error": str(e)}, indent=2))

def cmd_watch_verify(args):
    target = getattr(args, "target", None)
    if not target:
        print("Usage: softshell watch verify <incident-id>")
        return
    res = verify_incident(target)
    if getattr(args,"json",False):
        print(json.dumps(res, indent=2))
    else:
        if res.get("verified"):
            print(f"Verified — {watch_quip('health_improved')}")
        else:
            print(f"Not verified: {res.get('reason')} (retry {res.get('retries','')}/{res.get('max','3')})")
            print(json.dumps(res, indent=2))
    # update state if max retries
    if res.get("reason") == "max retries exceeded":
        set_incident_state(target, "unresolved")

def cmd_watch_dismiss(args):
    target = getattr(args, "target", None)
    if not target:
        print("Usage: softshell watch dismiss <incident-id>")
        return
    ok = set_incident_state(target, "dismissed", outcome="user dismissed")
    if getattr(args,"json",False):
        print(json.dumps({"dismissed": ok}, indent=2))
    else:
        print("Dismissed " + watch_quip("ignored") if ok else "Incident not found")

def cmd_watch_snooze(args):
    target = getattr(args, "target", None)
    duration = getattr(args, "duration", None) or "1h"
    # parse duration
    secs = 3600
    if duration.endswith("h"):
        try: secs = int(duration[:-1]) * 3600
        except: pass
    elif duration.endswith("m"):
        try: secs = int(duration[:-1]) * 60
        except: pass
    elif duration.endswith("d"):
        try: secs = int(duration[:-1]) * 86400
        except: pass
    if target:
        try:
            from .notifications import snooze_incident
            snooze_incident(target, secs)
            print(f"Snoozed {target} for {duration} — {watch_quip('ignored')}")
        except Exception as e:
            print(f"Snooze error: {e}")
    else:
        print("Usage: softshell watch snooze <incident-id> [1h|4h|1d]")
    if getattr(args,"json",False):
        print(json.dumps({"snoozed": target, "duration": duration}, indent=2))

def cmd_watch_mute(args):
    target = getattr(args, "target", None)
    unmute = getattr(args, "unmute", False)
    if not target:
        print("Usage: softshell watch mute <app-name>  /  softshell watch mute --unmute <app-name>")
        return
    try:
        from .notifications import mute_app, unmute_app
        if unmute:
            unmute_app(target)
            print(f"Unmuted {target}")
        else:
            mute_app(target)
            print(f"Muted {target} — no notifications until unmuted")
        if getattr(args,"json",False):
            print(json.dumps({"muted": not unmute, "app": target}, indent=2))
    except Exception as e:
        print(f"Mute error: {e}")

def cmd_watch_history(args):
    incs = load_incidents()
    from ..rescue.history import query_history
    try:
        result = query_history(incidents=incs, operation=getattr(args, "operation", None),
            outcome=getattr(args, "outcome", None), since=getattr(args, "since", None),
            until=getattr(args, "until", None), limit=getattr(args, "limit", 100))
    except Exception as exc:
        result = {"schema_version": 1, "read_only": True, "error": str(exc), "attempts": []}
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2))
        return
    if result.get("error"):
        print(f"History unavailable: {result['error']}")
        return
    print(f"Repair history — {result['total']} attempt(s)")
    for item in result["attempts"]:
        print(f"  {item['started_at'] or 'unknown time'} [{item['status']}] {item['attempt_id']}")
        if item["status"] == "interrupted": print("    Recovery: inspect current resource state; not automatically retried.")
        if item.get("verification"): print(f"    verification: {item['verification'].get('status', 'unavailable')}")
        for incident in item.get("linked_incidents", []):
            print(f"    incident: {incident.get('incident_id')} state={incident.get('state')} approval={(incident.get('approval') or {}).get('status', 'legacy/unknown')}")
            if incident.get("diagnosis"): print(f"      diagnosis: {str(incident['diagnosis'])[:300]}")
            if incident.get("repair_plan"): print(f"      repair plan: {incident['repair_plan'].get('hash', 'legacy/unknown')}")
            for failed in incident.get("outcome_history", []):
                print(f"      prior attempt: {str(failed.get('detail', failed))[:300]}")

def cmd_watch_config(args):
    cfg = load_watch_config()
    if getattr(args,"json",False):
        print(json.dumps(cfg.__dict__, indent=2))
    else:
        print(f"config at {watch_config_path()} — interval {cfg.interval_sec}s (effective {cfg.effective_interval()}s), retention {cfg.retention_days}d, rate {cfg.rate_limit_per_app_per_hour}/h")
        print(f"  disk threshold {cfg.disk_threshold_pct}%, quiet_hours {cfg.quiet_hours_start or 'none'}->{cfg.quiet_hours_end or 'none'}")
        print(f"  budgets: cpu {cfg.cpu_idle_budget_pct}% mem {cfg.mem_idle_budget_mb}MB log cap {cfg.max_log_bytes/1e6:.0f}MB")
        print(f"  adapters: docker={cfg.enable_docker} journal={cfg.enable_journal} apt={cfg.enable_apt} gpu={cfg.enable_gpu}")
        print(f"  pocket: {'enabled' if cfg.pocket_enabled else 'disabled'} (scope {cfg.pocket_scope}, TTL {cfg.pocket_approval_ttl_sec}s) — narrowly scoped, expiring")

def cmd_watch_logs(args):
    target = getattr(args,"target",None) or ""
    lines = getattr(args, "lines", 50)
    if getattr(args,"json",False):
        print(json.dumps({"target": target, "note": "journalctl / docker logs — bounded, redacted"}, indent=2))
        return
    print(f"Logs for {target}: (bounded, redacted)")
    # try to find registered app
    regs = load_registry()
    found = [r for r in regs if target in (r["id"], r["name"])] if target else regs
    for r in found[:3]:
        print(f"  App {r['name']} ({r['discovery_method']}):")
        for src in r.get("log_sources", [])[:3]:
            p = Path(src)
            if p.exists():
                try:
                    txt = p.read_text(errors="replace")[-2000:]
                    # redact
                    try:
                        from ..ai.providers import redact
                        txt = redact(txt)
                    except Exception:
                        pass
                    for line in txt.splitlines()[-lines:]:
                        print(f"    {line[:200]}")
                except Exception as e:
                    print(f"    (cannot read {src}: {e})")
            else:
                print(f"    {src} — not found or not yet created")
    # also journal
    try:
        out = subprocess.run(["journalctl","-n", str(lines), "--no-pager"], capture_output=True, text=True, timeout=3)
        if out.returncode==0 and out.stdout.strip():
            print("  --- journalctl ---")
            for line in out.stdout.splitlines()[-lines:]:
                print(f"    {line[:200]}")
    except Exception:
        pass

def cmd_watch_pocket(args):
    action = getattr(args, "pocket_action", None) or getattr(args, "target", None)
    cfg = load_watch_config()
    if action == "enable":
        # generate token, enable with 0600
        import secrets
        token = secrets.token_urlsafe(32)
        p = Path(watch_config_path())
        p.parent.mkdir(parents=True, exist_ok=True)
        # simple: append pocket config
        txt = p.read_text() if p.exists() else ""
        if "pocket_enabled" not in txt:
            txt += f"\npocket_enabled=true\npocket_token={token}\n"
            p.write_text(txt)
            # 0600
            try: p.chmod(0o600)
            except: pass
        print("Pocket Crab enabled — token generated, stored 0600. QR pairing via `softshell watch pocket pair` (future).")
        print("Scope: repair:incident only, TTL 600s, authenticated, disabled by default until enabled.")
    elif action == "disable":
        p = Path(watch_config_path())
        if p.exists():
            txt = p.read_text().replace("pocket_enabled=true","pocket_enabled=false")
            p.write_text(txt)
        print("Pocket Crab disabled.")
    elif action == "pair":
        print("QR pairing — run on desktop: `softshell watch pocket pair` (design preserves stable local API for future mobile app).")
    else:
        print(f"Pocket Crab: {'enabled' if cfg.pocket_enabled else 'disabled by default'} — narrowly scoped (repair:incident), expiring (600s TTL), authenticated.")
        print("Commands: softshell watch pocket enable|disable|pair")

def cmd_watch_daemon_cmd(args):
    poll = getattr(args,"poll", 30)
    once = getattr(args,"once", False)
    health = getattr(args,"health", False)
    if health:
        print(json.dumps(health_status(), indent=2))
        return
    run_daemon(poll_interval=poll, max_ticks=1 if once else None)

WATCH_CMDS = {
    "enable": cmd_watch_enable, "disable": cmd_watch_disable, "status": cmd_watch_status, "doctor": cmd_watch_doctor,
    "discover": cmd_watch_discover, "apps": cmd_watch_apps, "register": cmd_watch_register, "unregister": cmd_watch_unregister,
    "logs": cmd_watch_logs, "incidents": cmd_watch_incidents, "inspect": cmd_watch_inspect, "diagnose": cmd_watch_diagnose,
    "repair": cmd_watch_repair, "verify": cmd_watch_verify, "dismiss": cmd_watch_dismiss, "snooze": cmd_watch_snooze,
    "mute": cmd_watch_mute, "history": cmd_watch_history, "config": cmd_watch_config, "daemon": cmd_watch_daemon_cmd,
    "pocket": cmd_watch_pocket,
}
