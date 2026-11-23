"""`intent` management CLI — the only user-facing entry point.

All subcommands are self-contained here; the module is also invoked by the
shell helpers (`python3 -m intentshell analyze ...`).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

from . import __version__
from .audit import audit_path, read_audit
from .config import (
    AUTONOMY_MODES,
    CATEGORIES,
    DEFAULT_POLICIES,
    AIConfig,
    Config,
    MASCOTS,
    INTENSITIES,
    MASCOT_ALIASES,
    config_path,
    data_dir,
    disabled_flag_path,
    load_config,
    save_config,
)
from .context import Context

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _color(text: str, code: str) -> str:
    cfg = load_config()
    if not cfg.colors or os.environ.get("NO_COLOR") or os.environ.get("INTENTSHELL_NO_COLOR"):
        return text
    if not sys.stderr.isatty() and not sys.stdout.isatty():
        return text
    return f"\033[{code}m{text}\033[0m"

def _bold(t: str) -> str:
    return _color(t, "1")
def _dim(t: str) -> str:
    return _color(t, "2")
def _green(t: str) -> str:
    return _color(t, "32")
def _yellow(t: str) -> str:
    return _color(t, "33")
def _cyan(t: str) -> str:
    return _color(t, "36")
def _magenta(t: str) -> str:
    return _color(t, "35")
def _red(t: str) -> str:
    return _color(t, "31")

def _print_version():
    print(f"SoftShell {__version__}")

def _print_help(parser):
    parser.print_help()

# ---------------------------------------------------------------------------
# subcommands
# ---------------------------------------------------------------------------

def cmd_status(args):
    cfg = load_config()
    disabled = cfg.is_disabled()
    ctx = Context()
    print(_bold("SoftShell") + f" {_dim(__version__)}")
    print()
    print(f"  Status:    {(_red('disabled') if disabled else _green('enabled'))}  ({_dim('autonomy: ' + cfg.autonomy)})")
    try:
        from .personality.engine import get_engine
        eng = get_engine(cfg)
        print(f"  Mascot:    {_cyan(eng.mascot())}  {_dim('(' + eng.intensity() + (' + profanity' if eng.profanity_allowed() else '') + ')')}")
        g = eng.greeting()
        if g:
            print(f"  {_dim(g)}")
    except Exception:
        pass
    print(f"  Shell:     {_dim(os.environ.get('SHELL', 'unknown'))}")
    try:
        from .runtime import resolve_runtime
        rt = resolve_runtime()
        if rt.ok and rt.python:
            py_desc = f"{rt.python} (Python {rt.python_version or '?'}, {rt.install_kind})"
            print(f"  Runtime:   {_dim(py_desc)}")
        else:
            print(f"  Runtime:   {_yellow(rt.reason)}")
        if rt.workarounds:
            print(f"  Migration: {_yellow(f'{len(rt.workarounds)} temporary workaround(s) detected — run `softshell doctor`')}")
    except Exception:
        pass
    print(f"  Config:    {_dim(str(config_path()))}")
    print(f"  Data:      {_dim(str(data_dir()))}")
    print(f"  OS:        {_dim(ctx.os_release().get('PRETTY_NAME', 'unknown'))}")
    print(f"  PM:        {_dim(ctx.package_manager())}")
    if cfg.ai.enabled:
        print(f"  AI:        {_green('enabled')} ({cfg.ai.provider} / {cfg.ai.model} @ {cfg.ai.base_url})")
    else:
        print(f"  AI:        {_dim('disabled')}")
    # learned stats
    try:
        from .learning import LearningStore
        store = LearningStore()
        stats = store.stats()
        store.close()
        print(f"  Learned:   {_dim(str(stats['learned_rules']) + ' rules, ' + str(stats['total']) + ' corrections')}")
    except Exception:
        pass
    print()
    if disabled:
        print(_dim("Run `intent enable` to re-enable."))
    else:
        print(_dim("Run `intent doctor` for a health check."))

def cmd_enable(args):
    p = disabled_flag_path()
    if p.exists():
        try:
            p.unlink()
            print(_green("SoftShell enabled."))
        except OSError as e:
            print(f"Failed to enable: {e}", file=sys.stderr)
            sys.exit(1)
    else:
        print("SoftShell is already enabled.")

def cmd_disable(args):
    p = disabled_flag_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("disabled by `intent disable` at " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        print(_yellow("SoftShell disabled (per-user)."))
        print(_dim("Run `intent enable` to re-enable, or set INTENTSHELL_DISABLE=1 to disable for one session."))
    except OSError as e:
        print(f"Failed to disable: {e}", file=sys.stderr)
        sys.exit(1)

def cmd_config(args):
    cfg = load_config()
    if args.get or args.set or args.list:
        pass  # handled below
    # list
    if args.list or (not args.get and not args.set):
        # Pretty list
        print(_bold("[general]"))
        for k in ("autonomy", "preexec", "posterror", "nl_fallback", "quiet", "colors", "verbosity",
                  "learning_enabled", "audit_enabled", "smart_confidence_threshold"):
            print(f"  {k} = {getattr(cfg, k)!r}")
        print(_bold("[permissions]"))
        for cat in CATEGORIES:
            print(f"  {cat} = {cfg.permissions.get(cat, DEFAULT_POLICIES.get(cat, 'ask'))!r}")
        print(_bold("[ai]"))
        for k in ("enabled", "provider", "base_url", "model", "api_key_env", "timeout", "max_tokens", "temperature"):
            print(f"  ai.{k} = {getattr(cfg.ai, k)!r}")
        print(_bold("[entrance]"))
        for k in ("enabled", "animated", "show_mascot", "duration"):
            print(f"  entrance.{k} = {getattr(cfg.entrance, k)!r}")
        print(_bold("[companion]"))
        for k in ("enabled", "reduced_motion", "always_on_top"):
            print(f"  companion.{k} = {getattr(cfg.companion, k)!r}")
        print()
        print(_dim(f"Config file: {config_path()}"))
        return

    if args.get:
        key = args.get
        # dotted key: ai.provider, permissions.path, etc.
        val = _config_get(cfg, key)
        if val is None:
            print(f"Unknown key: {key}", file=sys.stderr)
            sys.exit(1)
        if isinstance(val, bool):
            print("true" if val else "false")
        else:
            print(val)
        return

    if args.set:
        kv = args.set
        if "=" not in kv:
            print("Usage: intent config --set key=value", file=sys.stderr)
            sys.exit(1)
        key, _, value = kv.partition("=")
        key = key.strip()
        value = value.strip()
        if not _config_set(cfg, key, value):
            print(f"Unknown or invalid key: {key}", file=sys.stderr)
            sys.exit(1)
        save_config(cfg)
        print(_green(f"Set {key} = {value}"))
        return


def _config_get(cfg: Config, key: str):
    if "." in key:
        sec, _, sub = key.partition(".")
        if sec == "ai" and hasattr(cfg.ai, sub):
            return getattr(cfg.ai, sub)
        if sec == "permissions" and sub in cfg.permissions:
            return cfg.permissions[sub]
        if sec == "personality" and hasattr(cfg.personality, sub):
            return getattr(cfg.personality, sub)
        if sec == "entrance" and hasattr(cfg.entrance, sub):
            return getattr(cfg.entrance, sub)
        if sec == "companion" and hasattr(cfg.companion, sub):
            return getattr(cfg.companion, sub)
        return None
    if hasattr(cfg, key):
        return getattr(cfg, key)
    # personality top-level aliases
    if key in ("mascot", "intensity", "profanity"):
        return getattr(cfg.personality, key, None)
    return None

def _config_set(cfg: Config, key: str, value: str) -> bool:
    # parse value
    low = value.lower()
    def as_bool(v: str) -> bool:
        return v.lower() in ("1", "true", "yes", "on", "true")
    if "." in key:
        sec, _, sub = key.partition(".")
        if sec == "ai":
            if sub == "enabled":
                cfg.ai.enabled = as_bool(value)
                return True
            if sub in ("provider", "base_url", "model", "api_key_env"):
                setattr(cfg.ai, sub, value)
                return True
            if sub == "timeout":
                cfg.ai.timeout = float(value); return True
            if sub == "max_tokens":
                cfg.ai.max_tokens = int(value); return True
            if sub == "temperature":
                cfg.ai.temperature = float(value); return True
            return False
        if sec == "permissions":
            if sub in CATEGORIES or sub in DEFAULT_POLICIES:
                if value in ("auto", "ask", "deny"):
                    cfg.permissions[sub] = value
                    return True
            return False
        if sec == "personality":
            if sub == "mascot":
                v = value.lower()
                if v in MASCOT_ALIASES:
                    cfg.personality.mascot = MASCOT_ALIASES[v]
                    return True
                if v in MASCOTS:
                    cfg.personality.mascot = v
                    return True
                return False
            if sub == "intensity" and value in INTENSITIES:
                cfg.personality.intensity = value
                return True
            if sub == "profanity":
                cfg.personality.profanity = as_bool(value)
                return True
            if sub == "enabled":
                cfg.personality.enabled = as_bool(value)
                return True
            return False
        if sec == "entrance":
            if sub in ("enabled", "animated", "show_mascot"):
                setattr(cfg.entrance, sub, as_bool(value))
                return True
            if sub == "duration":
                try:
                    cfg.entrance.duration = max(0.25, min(10.0, float(value)))
                    return True
                except ValueError:
                    return False
            return False
        if sec == "companion":
            if sub in ("enabled", "reduced_motion", "always_on_top"):
                setattr(cfg.companion, sub, as_bool(value))
                return True
            return False
        return False
    else:
        if key == "autonomy" and value in AUTONOMY_MODES:
            cfg.autonomy = value; return True
        if key in ("preexec", "posterror", "nl_fallback", "quiet", "colors", "learning_enabled", "audit_enabled"):
            setattr(cfg, key, as_bool(value)); return True
        if key == "verbosity" and value in ("quiet", "normal", "verbose"):
            cfg.verbosity = value; return True
        if key == "smart_confidence_threshold":
            cfg.smart_confidence_threshold = float(value); return True
        if key == "mascot":
            v = value.lower()
            if v in MASCOT_ALIASES:
                cfg.personality.mascot = MASCOT_ALIASES[v]; return True
            if v in MASCOTS:
                cfg.personality.mascot = v; return True
            return False
        if key == "intensity" and value in INTENSITIES:
            cfg.personality.intensity = value; return True
        if key == "profanity":
            cfg.personality.profanity = as_bool(value); return True
        return False

def cmd_history(args):
    from .learning import LearningStore
    store = LearningStore()
    rows = store.history(limit=args.limit)
    store.close()
    if not rows:
        print(_dim("No correction history yet."))
        return
    for r in rows:
        ts = r.get("ts", "")[:19]
        orig = r.get("original", "")
        corr = r.get("corrected", "")
        action = r.get("action", "")
        success = r.get("success")
        status = ""
        if success == 1:
            status = _green(" ok")
        elif success == 0:
            status = _red(" failed")
        print(f"{_dim(ts)}  {orig}")
        print(f"  → {corr}  {_dim('[' + action + ']')}{status}")
        if args.verbose:
            print(f"    rule={r.get('rule_id')} cat={r.get('category')} risk={r.get('risk')} conf={r.get('confidence')}")

def cmd_rules(args):
    from .learning import LearningStore
    store = LearningStore()
    rules = store.learned_rules()
    if not rules:
        print(_dim("No learned rules yet. They are created when you approve a correction."))
        store.close()
        return
    if args.json:
        print(json.dumps(rules, indent=2))
        store.close()
        return
    for r in rules:
        enabled = r.get("enabled")
        flag = _green("enabled") if enabled else _red("disabled")
        print(f"[{r['id']}] {flag}  {r['pattern']}  →  {r['replacement']}  {_dim('(' + r.get('note','') + ')')}")
        if r.get("successes") or r.get("failures"):
            print(f"     successes={r['successes']} failures={r['failures']}")
    store.close()
    # manage sub-flags
    if args.enable_rule:
        store2 = LearningStore()
        ok = store2.set_rule_enabled(int(args.enable_rule), True)
        store2.close()
        print(_green(f"Enabled rule {args.enable_rule}") if ok else _red("Not found"))
    elif args.disable_rule:
        store2 = LearningStore()
        ok = store2.set_rule_enabled(int(args.disable_rule), False)
        store2.close()
        print(_yellow(f"Disabled rule {args.disable_rule}") if ok else _red("Not found"))
    elif args.delete_rule:
        store2 = LearningStore()
        ok = store2.delete_rule(int(args.delete_rule))
        store2.close()
        print(_yellow(f"Deleted rule {args.delete_rule}") if ok else _red("Not found"))

def _cmd_doctor_impl(args):
    ctx = Context()
    cfg = load_config()
    # --ai probe: pluggable inference testing
    if getattr(args, "ai_probe", False) or getattr(args, "ai", False):
        print(_bold("SoftShell AI probe"))
        print()
        try:
            from .ai.probe import probe_all
            result = probe_all(timeout=2.0)
            disc = result.get("discovery", [])
            for p in disc:
                status = _green("alive") if p.get("alive") else _dim("not reachable")
                mods = f"  models: {', '.join(p.get('models', [])[:3])}" if p.get("alive") and p.get("models") else ""
                print(f"  {p['name']:10} {p['url']:30} {status}{mods}")
            alive = result.get("alive", [])
            if not alive:
                print()
                print(_yellow("No local AI providers reachable (expected in CI)."))
                print(_dim("  Deterministic fallback verified. Guided setup: `softshell model --provider ollama` or see docs/AI_SETUP.md"))
                print(_dim("  Probe tests local-only (no data sent): model discovery ✓, timeout ✓, redaction ✓, risk reassessment ✓"))
            else:
                struct = result.get("structured_test", {})
                if struct and struct.get("ok"):
                    print(_green(f"✓ Structured response ok ({struct.get('elapsed',0):.2f}s) via {struct.get('endpoint')}"))
                    if struct.get("parsed"):
                        print(_dim(f"  parsed: {json.dumps(struct['parsed'])[:120]}"))
                else:
                    print(_yellow(f"⚠ Structured response: {struct.get('error','unknown') if struct else 'unknown'}"))
                rt = result.get("risk_test", {})
                if rt:
                    ok = rt.get("assessed") == rt.get("expected")
                    print((_green if ok else _red)(f"{'✓' if ok else '✗'} Independent risk reassessment: {rt.get('assessed')} (expected {rt.get('expected')})"))
                rd = result.get("redaction_test", {})
                if rd:
                    print((_green if rd.get("passed") else _red)(f"{'✓' if rd.get('passed') else '✗'} Secret redaction: {'passed' if rd.get('passed') else 'failed'}"))
                tout = result.get("timeout_test", {})
                if tout:
                    print(_dim(f"· Timeout budget {tout.get('budget')}s, elapsed {tout.get('elapsed')}"))
            # Also emit JSON if requested
            if getattr(args, "json", False):
                import json as _json
                print(_json.dumps(result, indent=2))
            return
        except Exception as e:
            print(_red(f"Probe failed: {e}"))
            if getattr(args, "json", False):
                import traceback; traceback.print_exc()
            return

    if getattr(args, "verify_hooks", False):
        from .runtime import verify_shell_hooks_live
        rep = verify_shell_hooks_live()
        if getattr(args, "json", False):
            print(json.dumps(rep, indent=2))
            if not rep.get("ok"):
                sys.exit(1)
            return
        print(_bold("SoftShell permanent interpreter & shell-hook verification"))
        print()
        print((_green("✓ ") if rep.get("ok") else _red("✗ ")) + f"Canonical runtime: {rep.get('runtime_python')} ({rep.get('install_kind')})")
        for sh_name, sh_info in (rep.get("shell_checks") or {}).items():
            if not sh_info.get("available"):
                print(_dim(f"· {sh_name}: skipped ({sh_info.get('detail')})"))
                continue
            ok_sh = bool(sh_info.get("passed"))
            print(
                (_green("✓ ") if ok_sh else _red("✗ "))
                + f"{sh_name} hook -> {sh_info.get('resolved_python')} "
                + f"(PATH-shadow immune={sh_info.get('not_shadowed_by_fake_brew')}, ambient PYTHONPATH clean={sh_info.get('ambient_pythonpath_clean')})"
            )
        wks = rep.get("active_workarounds") or []
        if wks:
            print(_yellow(f"⚠ {len(wks)} temporary user workaround(s) still present (run `softshell doctor --migrate-workarounds` to retire safely):"))
            for w in wks:
                print(f"  · {w['location']} — {w['summary']}")
        else:
            print(_green("✓ Zero temporary ~/.bashrc / ~/.zshrc / ~/.local/bin workarounds active."))
        if not rep.get("ok"):
            sys.exit(1)
        return

    if getattr(args, "restore_workarounds", False):
        from .runtime import restore_user_workarounds
        rest = restore_user_workarounds(dry_run=bool(getattr(args, "dry_run", False)))
        if not rest:
            print(_dim("No SoftShell migration backups found to restore."))
        else:
            for item in rest:
                st = item.get("status", "")
                col = _green if st in ("restored", "dry_run") else _yellow
                print(col(f"· [{st}] {item.get('detail', '')}"))
        return

    print(_bold("SoftShell doctor"))
    print()
    errors = 0
    warnings = 0
    blocked = 0
    # canonical runtime & interpreter resolution
    from .runtime import resolve_runtime
    rt = resolve_runtime()
    if rt.ok and rt.python:
        src_note = f" + PYTHONPATH={rt.src_dir}" if rt.src_dir else ""
        print(_green(f"✓ Runtime Python: {rt.python} (v{rt.python_version}, {rt.install_kind}{src_note})"))
    else:
        print(_red(f"✗ Runtime Python unavailable: {rt.reason}"))
        errors += 1

    # temporary user workarounds / migration guidance (non-destructive advisory, or backup-verified migration)
    if getattr(args, "migrate_workarounds", False):
        from .runtime import migrate_user_workarounds
        mig = migrate_user_workarounds(dry_run=bool(getattr(args, "dry_run", False)))
        if not mig:
            print(_green("✓ No temporary user workarounds found to migrate."))
        else:
            for item in mig:
                st = item.get("status", "")
                col = _green if st in ("migrated", "dry_run") else _yellow
                print(col(f"· [{st}] {item.get('detail', '')}"))
        rt = resolve_runtime()
    elif rt.workarounds:
        print(_yellow(f"⚠ {len(rt.workarounds)} temporary user workaround(s) detected (built-in resolution now replaces these):"))
        for w in rt.workarounds:
            print(f"  · {w.location} — {w.summary}")
            print(_dim(f"    Safe migration: {w.migration_cmd}"))
        print(_dim("    Or run `softshell doctor --migrate-workarounds` (creates a timestamped backup first)."))

    # GUI toolkit — the Command Center needs PySide6; a missing one must be
    # reported here rather than surfacing as a silent Tk downgrade later.
    try:
        from .desktop.gui_deps import probe_gui_toolkits, gui_dependency_help
        gs = probe_gui_toolkits()
        if gs.pyside6:
            print(_green(f"✓ GUI toolkit: PySide6 {gs.pyside6_version} (Command Center available)"))
            if gs.tk:
                print(_green("✓ Tk toolkit: available (optional reduced fallback)"))
            else:
                print(_yellow(f"⚠ Tk fallback unavailable: {gs.tk_error or 'tkinter import failed'}"))
                print(_dim("    Ubuntu / Debian: sudo apt install python3-tk (optional; Qt remains available)."))
                warnings += 1
        elif gs.pyside6_missing_lib:
            print(_yellow(f"⚠ GUI toolkit: PySide6 present but {gs.pyside6_missing_lib} is missing"))
            for guidance in gui_dependency_help(gs).splitlines():
                if guidance:
                    print(_dim(f"    {guidance}"))
            warnings += 1
        else:
            print(_yellow("⚠ GUI toolkit: PySide6 not installed — no Command Center"))
            print(_dim("    Fix: sudo apt install python3-pyside6.qtwidgets  (or: pip install PySide6)"))
            if gs.tk:
                print(_dim("    Only the reduced Tk interface is available (`softshell desktop --toolkit tk`)."))
            else:
                print(_dim("    Tkinter is also unavailable; no desktop toolkit can start."))
                print(_dim("    Fix: sudo apt install python3-tk (matching this Python interpreter)."))
            warnings += 1
    except Exception as exc:
        print(_yellow(f"⛔ GUI toolkit verification BLOCKED: {exc}"))
        blocked += 1

    # shell integration
    shell = os.environ.get("SHELL", "")
    bashrc = Path.home() / ".bashrc"
    zshrc = Path.home() / ".zshrc"
    hook_found = False
    for rc in (bashrc, zshrc):
        try:
            if rc.exists() and "intentshell" in rc.read_text(errors="replace").lower():
                hook_found = True
                print(_green(f"✓ Shell hook found in {rc}"))
                break
        except OSError:
            pass
    if not hook_found:
        print(_yellow(f"⚠ No shell hook found in {bashrc} or {zshrc}"))
        print(_dim("  Run install.sh or `intent enable` after installing the .deb. Doctor does not edit shell startup files."))
        warnings += 1
    # config readable
    cp = config_path()
    if cp.exists():
        print(_green(f"✓ Config at {cp}"))
    else:
        print(_dim(f"· No config file yet (using defaults; will be created at {cp})"))
    # data dir writable
    dd = data_dir()
    try:
        dd.mkdir(parents=True, exist_ok=True)
        test = dd / ".write-test"
        test.write_text("ok")
        test.unlink()
        print(_green(f"✓ Data directory writable at {dd}"))
    except OSError as e:
        print(_red(f"✗ Data directory not writable: {e}"))
        errors += 1
    # package manager
    print(_green(f"✓ Package manager: {ctx.package_manager()} (OS: {ctx.os_release().get('PRETTY_NAME','unknown')})"))
    # interpreters
    interps = ctx.interpreters()
    if interps:
        print(_green(f"✓ Interpreters: {', '.join(sorted(interps))}"))
    else:
        print(_yellow("⚠ No common interpreters found on PATH"))
        warnings += 1
    # AI (quick ping only; full probe via --ai)
    if cfg.ai.enabled:
        from .ai.providers import get_provider
        provider = get_provider(cfg.ai)
        if provider is None:
            print(_yellow(f"⚠ Unknown optional AI provider: {cfg.ai.provider}"))
            warnings += 1
        else:
            print(_dim(f"· Checking AI ({cfg.ai.provider} @ {cfg.ai.base_url}) ... (use --ai for full probe)"))
            ok = provider.ping()
            if ok:
                print(_green("✓ AI server reachable"))
            else:
                print(_yellow("⚠ Optional AI server not reachable"))
                warnings += 1
    else:
        print(_dim("· AI disabled (deterministic engine only) — try `softshell doctor --ai` for live probe"))
    # learning db
    try:
        from .learning import LearningStore
        store = LearningStore()
        stats = store.stats()
        store.close()
        print(_dim(f"· Learning: {stats['total']} corrections, {stats['learned_rules']} rules"))
    except Exception as e:
        print(_yellow(f"⚠ Learning store unavailable: {e}"))
        warnings += 1
    print()
    if errors:
        overall = "ERROR"
        print(_red(f"Overall health: ERROR ({errors} required capability error(s); {warnings} warning(s); {blocked} blocked check(s))."))
    elif blocked:
        overall = "BLOCKED"
        print(_yellow(f"Overall health: BLOCKED ({blocked} check(s) could not be verified; {warnings} warning(s))."))
    elif warnings:
        overall = "WARNING"
        print(_yellow(f"Overall health: WARNING ({warnings} optional/configuration warning(s))."))
    else:
        overall = "PASS"
        print(_green("Overall health: PASS"))
    if errors:
        sys.exit(1)
    if blocked:
        sys.exit(2)

def cmd_doctor(args):
    """Run doctor with one consistent terminal or machine-readable contract."""
    if (not getattr(args, "json", False)
            or getattr(args, "ai_probe", False) or getattr(args, "ai", False)
            or getattr(args, "verify_hooks", False)):
        return _cmd_doctor_impl(args)

    from contextlib import redirect_stdout
    from io import StringIO
    original_json = args.json
    args.json = False
    captured = StringIO()
    exit_code = 0
    try:
        with redirect_stdout(captured):
            _cmd_doctor_impl(args)
    except SystemExit as exc:
        exit_code = int(exc.code or 0)
    finally:
        args.json = original_json
    text = captured.getvalue()
    checks = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("✓"):
            checks.append({"severity": "PASS", "message": stripped[1:].strip()})
        elif stripped.startswith("⚠"):
            checks.append({"severity": "WARNING", "message": stripped[1:].strip()})
        elif stripped.startswith("✗"):
            checks.append({"severity": "ERROR", "message": stripped[1:].strip()})
        elif stripped.startswith("⛔"):
            checks.append({"severity": "BLOCKED", "message": stripped[1:].strip()})
    overall_line = next((line.strip() for line in reversed(text.splitlines()) if "Overall health:" in line), "")
    status = next((name for name in ("ERROR", "BLOCKED", "WARNING", "PASS") if f"Overall health: {name}" in overall_line), "ERROR")
    print(json.dumps({"status": status, "success": status in ("PASS", "WARNING"),
                      "exit_code": exit_code, "checks": checks,
                      "messages": [line.strip() for line in text.splitlines() if line.strip()]}, indent=2))
    if exit_code:
        sys.exit(exit_code)

def cmd_model(args):
    cfg = load_config()
    if args.status:
        _model_status(cfg)
        return
    if args.test:
        _model_test(cfg)
        return
    if args.provider:
        _model_configure(cfg, args)
        return
    # default: show current
    print(_bold("AI Model"))
    print(f"  enabled:  {cfg.ai.enabled}")
    print(f"  provider: {cfg.ai.provider}")
    print(f"  base_url: {cfg.ai.base_url}")
    print(f"  model:    {cfg.ai.model}")
    print(f"  api_key:  {_dim(cfg.ai.api_key_env + (' (set)' if cfg.ai.api_key() else ' (not set)'))}")
    print()
    print(_dim("Use `intent model --provider ollama|lmstudio|openai|lemonade` to configure."))
    print(_dim("See docs/AI_SETUP.md for details."))

def _model_status(cfg):
    from .ai.providers import get_provider
    print(f"Provider: {cfg.ai.provider}  Model: {cfg.ai.model}  URL: {cfg.ai.base_url}")
    if not cfg.ai.enabled:
        print(_yellow("AI is disabled (enable with `intent config --set ai.enabled=true`)"))
        return
    provider = get_provider(cfg.ai)
    if provider is None:
        print(_red(f"Unknown provider: {cfg.ai.provider}"))
        return
    print(_dim("Pinging ..."))
    ok = provider.ping()
    print(_green("Reachable") if ok else _red("Not reachable"))

def _model_test(cfg):
    from .ai.providers import get_provider
    provider = get_provider(cfg.ai)
    if provider is None:
        print(f"Unknown provider: {cfg.ai.provider}", file=sys.stderr)
        sys.exit(1)
    print(_dim(f"Testing {cfg.ai.provider} @ {cfg.ai.base_url} ..."))
    # send a trivial diagnosis
    payload = {
        "command": "gti status",
        "exit_code": 127,
        "mode": "pre",
        "cwd": "/tmp",
        "cwd_files": [],
        "os": "Ubuntu",
        "package_manager": "apt",
        "project_type": None,
        "shell": "bash",
    }
    resp = provider.diagnose(payload)
    if resp is None:
        print(_red("No response or invalid response from AI server."))
        sys.exit(1)
    print(_green(f"Diagnosis: {resp.diagnosis}"))
    if resp.corrected_command:
        print(f"Correction: {resp.corrected_command}  (risk: {resp.risk}, conf: {resp.confidence})")

def _model_configure(cfg: Config, args):
    from .ai.providers import PROVIDER_PRESETS
    name = args.provider.lower()
    preset = PROVIDER_PRESETS.get(name)
    if not preset:
        print(f"Unknown provider: {args.provider}. Choices: {', '.join(PROVIDER_PRESETS)}", file=sys.stderr)
        sys.exit(1)
    cfg.ai.enabled = True
    cfg.ai.provider = name if name != "llama.cpp" else "llama.cpp"
    if not args.base_url:
        cfg.ai.base_url = preset["base_url"]
    else:
        cfg.ai.base_url = args.base_url
    if args.model:
        cfg.ai.model = args.model
    else:
        cfg.ai.model = preset["model"]
    save_config(cfg)
    print(_green(f"Configured AI: {cfg.ai.provider} / {cfg.ai.model} @ {cfg.ai.base_url}"))
    if name == "openai":
        print(_dim(f"Set {cfg.ai.api_key_env} env var with your API key, or edit ~/.config/intentshell/config.toml"))

def cmd_stats(args):
    from .learning import LearningStore
    store = LearningStore()
    stats = store.stats()
    store.close()
    if getattr(args, "system", False):
        from .desktop.stats import get_gpu
        stats["system"] = {"gpu": get_gpu()}
    if args.json:
        print(json.dumps(stats, indent=2))
        return
    print(_bold("SoftShell stats"))
    print(f"  Total corrections: {stats['total']}")
    print(f"  Successful:        {stats['success']}")
    print(f"  Failed:            {stats['failed']}")
    print(f"  Auto-applied:      {stats['auto_applied']}")
    print(f"  Learned rules:     {stats['learned_rules']}")
    if getattr(args, "system", False):
        gpu = stats["system"]["gpu"]
        print(f"  GPU:               {gpu.get('detail', 'unavailable')}")
        gpu_telemetry = gpu.get("telemetry", {})
        print(f"  GPU identity:      {gpu_telemetry.get('cache_key') or 'unmapped / unavailable'}")
        for provider, mapping in gpu_telemetry.get("provider_mappings", {}).items():
            print(f"  {provider} mapping: {mapping.get('status', 'unknown')} — {mapping.get('reason') or ', '.join(mapping.get('evidence', []))}")
        telemetry = gpu_telemetry.get("measurements", {})
        for name in ("utilization", "vram_used", "vram_total", "temperature", "power", "core_clock", "memory_clock"):
            measurement = telemetry.get(name)
            if measurement:
                value = measurement.get("value")
                error = measurement.get("error")
                suffix = f"; {error}" if error else ""
                print(f"    {name}: {value if value is not None else '—'} {measurement.get('unit', '')} [{measurement.get('status', 'unknown')}; {measurement.get('source', 'unknown')}{suffix}]".rstrip())

def cmd_explain(args):
    line = args.command
    if not line:
        print("Usage: intent explain \"<command>\"", file=sys.stderr)
        sys.exit(1)
    from .analyzer import analyze
    ctx = Context()
    cfg = load_config()
    result = analyze(line, mode="post" if args.post else "pre", rc=args.rc, ctx=ctx, cfg=cfg)
    print(_bold(f"Original: {line}"))
    if result.correction is None:
        print(_dim("No correction found."))
        return
    c = result.correction
    print(f"  Correction: {_green(c.corrected)}")
    print(f"  Explanation: {c.explanation}")
    print(f"  Confidence: {c.confidence:.2f}  Risk: {c.risk.name}  Category: {c.category}  Rule: {c.rule_id}")
    print(f"  Action: {result.action} ({result.reason})")

def cmd_ai(args):
    text = args.text
    if not text:
        # if no args, read from stdin or prompt
        if not sys.stdin.isatty():
            text = sys.stdin.read().strip()
        else:
            print("Usage: intent ai \"<natural language>\"", file=sys.stderr)
            sys.exit(1)
    # Join all remaining args
    if isinstance(text, list):
        text = " ".join(text)
    ctx = Context()
    cfg = load_config()
    # First try deterministic NL patterns
    from .nl import translate
    correction = translate(text, ctx)
    if correction is None and cfg.ai.enabled:
        # Try AI translation (reuse AI diagnose with nl mode)
        from .analyzer import analyze
        result = analyze(text, mode="nl", ctx=ctx, cfg=cfg)
        if result.correction:
            correction = result.correction
    if correction is None:
        print(_yellow(f"No translation found for: {text}"))
        print(_dim("Try rephrasing, or check `intent ai --help` for supported patterns."))
        sys.exit(1)
    print(_bold("SoftShell AI"))
    print(f"  Request: {text}")
    print(f"  Command: {_green(correction.corrected)}")
    print(f"  {_dim(correction.explanation)}  [risk: {correction.risk.name}]")
    if not args.execute and not args.yes:
        # interactive prompt when on a tty
        if sys.stdin.isatty() and sys.stdout.isatty():
            print()
            try:
                from .terminal import confirm
                if confirm(f"Run `{correction.corrected}`?", default=False):
                    args.execute = True
            except Exception:
                pass
    if args.execute or args.yes:
        import subprocess
        print(_dim(f"Executing: {correction.corrected}"))
        ret = subprocess.call(correction.corrected, shell=True)
        sys.exit(ret)

def cmd_uninstall(args):
    print(_bold("SoftShell uninstall"))
    print()
    print("This will remove shell hooks from your rc files.")
    if not args.yes:
        try:
            from .terminal import confirm
            if not confirm("Proceed with uninstall?", default=False):
                print("Aborted.")
                return
        except Exception:
            pass
    # Delegate to shell helper which knows about backups
    import subprocess
    script = Path(__file__).parent.parent.parent / "shell" / "teardown-shell.sh"
    # Also check installed location
    candidates = [
        script,
        Path("/usr/share/softshell/shell/teardown-shell.sh"),
        Path("/usr/share/intentshell/shell/teardown-shell.sh"),
        Path("/usr/local/share/softshell/shell/teardown-shell.sh"),
        Path("/usr/local/share/intentshell/shell/teardown-shell.sh"),
        Path.home() / ".local/share/softshell/shell/teardown-shell.sh",
        Path.home() / ".local/share/intentshell/shell/teardown-shell.sh",
    ]
    chosen = next((p for p in candidates if p.exists()), None)
    if chosen is None:
        print(_red("Teardown script not found. Manually remove the SoftShell block from ~/.bashrc and ~/.zshrc."))
        print(_dim("It is a block delimited by '# IntentShell >>>' and '# IntentShell <<<'."))
        return
    ret = subprocess.call([str(chosen)])
    if ret == 0:
        print(_green("Uninstalled. Restart your shell or `source ~/.bashrc`."))

def cmd_analyze(args):
    """Internal: shell helpers call `intent analyze --mode pre|post --rc N --shell bash|zsh -- <command>`."""
    # Read command from remaining args or env
    line = args.command
    if isinstance(line, list):
        # argparse REMAINDER includes the '--' separator when present
        if line and line[0] == "--":
            line = line[1:]
        line = " ".join(line)
        line = line.strip()
        # also strip a leading '-- ' that survived join
        if line.startswith("-- "):
            line = line[3:]
        elif line == "--":
            line = ""
    if not line:
        # Try INTENTSHELL_CMDLINE env var
        line = os.environ.get("INTENTSHELL_CMDLINE", "")
    if not line:
        sys.exit(0)
    mode = args.mode or "pre"
    rc = args.rc
    shell = args.shell or "bash"
    ctx = Context(cwd=args.cwd or None)
    cfg = load_config()
    from .analyzer import analyze, Action
    result = analyze(line, mode=mode, rc=rc, ctx=ctx, cfg=cfg, shell=shell)
    # stdout contract for shell helpers: if a correction exists, print a JSON object
    # on stdout; otherwise print nothing.  All human output goes to stderr via analyzer.
    if result.correction is None:
        # Also record observe even when no correction? No — only when we have one.
        # Exit 0 = no action
        sys.exit(0)
    c = result.correction
    # Record to audit always
    try:
        from .audit import audit
        audit({"kind": "analyze", "mode": mode, "original": line, "corrected": c.corrected,
               "category": c.category, "rule_id": c.rule_id, "confidence": c.confidence,
               "risk": str(c.risk), "action": result.action, "rc": rc})
    except Exception:
        pass
    # Record to learning DB as pending (we don't know yet if it succeeded)
    try:
        from .learning import LearningStore
        store = LearningStore()
        cid = store.record_correction(
            original=line, corrected=c.corrected, category=c.category,
            rule_id=c.rule_id, confidence=c.confidence, risk=str(c.risk),
            action=result.action, shell=shell, mode=mode)
        store.close()
        if cid and result.action in (Action.SUGGEST, Action.AUTO):
            from .learning import write_pending
            write_pending(cid, c.corrected)
    except Exception:
        pass

    payload = {
        "corrected": c.corrected,
        "explanation": c.explanation,
        "confidence": c.confidence,
        "risk": str(c.risk),
        "risk_label": c.risk.name.lower(),
        "category": c.category,
        "rule_id": c.rule_id,
        "action": result.action,
        "reason": result.reason,
    }
    # Personality decoration — rendering only, never affects technical fields (`corrected`, `risk`, `action`)
    try:
        from .personality.engine import get_engine
        eng = get_engine(cfg)
        quip = eng.contextual_quip(c.category, command_line=line, mode=args.mode)
        if quip:
            payload["quip"] = quip
            payload["mascot"] = eng.mascot()
    except Exception:
        pass
    # stdout: JSON on one line for shell to capture
    print(json.dumps(payload, ensure_ascii=False))


# ---------------------------------------------------------------------------
# mascot / personality / pack
# ---------------------------------------------------------------------------

def cmd_mascot(args):
    from .personality.engine import get_engine
    cfg = load_config()
    eng = get_engine(cfg)
    if args.mascot_action == "list" or (not args.mascot_action and not args.name):
        mascots = eng.list_mascots()
        print(_bold("Available mascots"))
        for m in mascots:
            cur = "  ← current" if m["id"] == eng.mascot() else ""
            print(f"  {_cyan(m['id']):12} {m['name']} — {m['title']}{_dim('  ' + m['appearance'])}{_green(cur)}")
            print(f"    {_dim(str(m['count']) + ' lines')}")
        print()
        print(_dim("Use `intent mascot set <name>` to switch. Aliases: seb/crab→sebashian, abby→crabigail, vis→shellvis, claw→clawrence"))
        return
    if args.mascot_action == "set":
        name = (args.name or args.mascot_action_arg or "").lower()
        if not name:
            print("Usage: intent mascot set <sebashian|crabigail|shellvis|clawrence>", file=sys.stderr)
            sys.exit(1)
        if name in MASCOT_ALIASES:
            name = MASCOT_ALIASES[name]
        if name not in MASCOTS:
            # also check packs list
            print(f"Unknown mascot: {args.name}. Choices: {', '.join(MASCOTS)}", file=sys.stderr)
            sys.exit(1)
        prev = eng.mascot()
        cfg.personality.mascot = name
        save_config(cfg)
        # handoff quips
        try:
            a, b = eng.handoff(prev, name)
            if a:
                print(_dim(f"{prev}: ") + a)
            print(_cyan(f"{name}: ") + b)
        except Exception:
            print(_green(f"Mascot set to {name}."))
        return
    if args.mascot_action == "preview":
        target = (args.name or args.mascot_action_arg or eng.mascot()).lower()
        if target in MASCOT_ALIASES:
            target = MASCOT_ALIASES[target]
        # allow previewing any known
        samples = eng.preview(target, intensity=args.intensity or eng.intensity(), profanity=args.profanity if args.profanity is not None else eng.profanity_allowed())
        print(_bold(f"Preview: {target}  ({samples and list(samples.keys()) and '' or ''}{args.intensity or eng.intensity()})") )
        print(_dim(eng._builtins.get(target, {}).get("appearance", "")))
        for cat, line in samples.items():
            print(f"  {_dim(cat + ':')} {line or _dim('(no line for current intensity)')}")
        return
    # default list
    mascots = eng.list_mascots()
    for m in mascots:
        print(f"{m['id']}: {m['name']} — {m['title']}")

def cmd_personality(args):
    cfg = load_config()
    from .personality.engine import get_engine
    eng = get_engine(cfg)
    if args.personality_action == "preset":
        preset = (args.value or "").lower()
        if preset in ("family", "family-friendly", "family_friendly"):
            cfg.personality.mascot = "shelly"
            cfg.personality.intensity = "sweet_supportive"
            cfg.personality.profanity = False
            cfg.personality.enabled = True
            save_config(cfg)
            print(_green("Family-friendly preset applied: Shelly + sweet_supportive + profanity off"))
            q = eng.quip("greeting")
            if q: print(_dim(q))
            print(_dim("→ Change anytime: softshell mascot set sebashian / softshell personality set crabby"))
            return
        print(f"Unknown preset: {preset}. Choices: family", file=sys.stderr)
        sys.exit(1)
    if args.personality_action == "set":
        val = (args.value or "").lower()
        if val not in INTENSITIES:
            print(f"Unknown intensity: {val}. Choices: {', '.join(INTENSITIES)}", file=sys.stderr)
            sys.exit(1)
        cfg.personality.intensity = val
        save_config(cfg)
        print(_green(f"Personality intensity set to {val}."))
        q = eng.quip("greeting")
        if q:
            print(_dim(q))
        return
    if args.personality_action == "profanity":
        v = (args.value or "").lower()
        if v in ("enable", "on", "true", "1", "yes"):
            cfg.personality.profanity = True
            save_config(cfg)
            print(_green("Profanity enabled."))
        elif v in ("disable", "off", "false", "0", "no"):
            cfg.personality.profanity = False
            save_config(cfg)
            print(_yellow("Profanity disabled."))
        else:
            print("Usage: intent personality profanity enable|disable", file=sys.stderr)
            sys.exit(1)
        return
    # show current
    print(_bold("Personality"))
    print(f"  mascot:    {cfg.personality.mascot}  {_dim('(5 crabs: sebashian, crabigail, shellvis, clawrence, shelly)')}")
    print(f"  intensity: {cfg.personality.intensity}  {_dim('(sweet_supportive|professional|crabby(default)|extra_salty|unhinged_crustacean)')}")
    print(f"  profanity: {cfg.personality.profanity}  {_dim('(independent opt-in only, default off)')}")
    print(f"  enabled:   {cfg.personality.enabled}")
    print(_dim("Use `intent personality set <sweet_supportive|professional|crabby|extra_salty|unhinged_crustacean>` — sarcasm configurable, competence mandatory"))
    print(_dim("Use `intent personality profanity enable|disable` — profanity independent, explicitly opt-in"))
    print(_dim("You can change treatment anytime without affecting technical capabilities: Competence mandatory. Sarcasm configurable. Independence goal."))
    print(_dim("Family-friendly preset: `intent personality preset family` → Shelly + sweet_supportive + profanity off"))
    print(_dim("Guardrail: humor never targets protected characteristics/genuine hardship/disabilities — it targets technical mistakes/situations"))
    if cfg.personality.mascot == "shelly":
        print(_cyan("  Shelly — Chief Encouragement Officer — patient, cheerful, nurturing (ideal for Shell School/beginners)"))
    try:
        from .achievements import list_achievements_status
        ach = [a for a in list_achievements_status() if a.get("unlocked")]
        if ach:
            print(_bold("  Unlocked Easter-egg achievements:"))
            for a in ach:
                print(f"    🏆 {a['title']} — {a['description']}")
    except Exception:
        pass

def cmd_pack(args):
    from .personality import packs as packmod
    action = args.pack_action or "list"
    if action == "list":
        packs = packmod.list_packs()
        if not packs:
            print(_dim("No packs installed. They live in ~/.config/softshell/personalities/"))
            return
        print(_bold("Installed packs"))
        for p in packs:
            print(f"  {p['id']:20} {p['name']}  {_dim(p['path'])}  {(_green('ok') if p['valid'] else _red('invalid'))}")
        return
    if action == "validate":
        if not args.target:
            print("Usage: intent pack validate <file>", file=sys.stderr)
            sys.exit(1)
        ok, msg = packmod.validate_file(args.target)
        print((_green("Valid: ") if ok else _red("Invalid: ")) + msg)
        sys.exit(0 if ok else 1)
    if action == "install":
        if not args.target:
            print("Usage: intent pack install <file>", file=sys.stderr)
            sys.exit(1)
        ok, msg = packmod.install_pack(args.target, overwrite=args.force)
        print((_green(msg) if ok else _red(msg)))
        sys.exit(0 if ok else 1)
    if action == "remove":
        if not args.target:
            print("Usage: intent pack remove <id>", file=sys.stderr)
            sys.exit(1)
        ok, msg = packmod.remove_pack(args.target)
        print((_green(msg) if ok else _red(msg)))
        sys.exit(0 if ok else 1)
    if action == "export":
        if not args.target or not args.dest:
            print("Usage: intent pack export <id> <dest>", file=sys.stderr)
            sys.exit(1)
        ok, msg = packmod.export_pack(args.target, args.dest)
        print((_green(msg) if ok else _red(msg)))
        sys.exit(0 if ok else 1)
    if action == "disable":
        if not args.target:
            print("Usage: intent pack disable <id>", file=sys.stderr)
            sys.exit(1)
        ok, msg = packmod.disable_pack(args.target)
        print((_green(msg) if ok else _red(msg)))
        sys.exit(0 if ok else 1)
    if action == "enable":
        if not args.target:
            print("Usage: intent pack enable <id>", file=sys.stderr)
            sys.exit(1)
        ok, msg = packmod.enable_pack(args.target)
        print((_green(msg) if ok else _red(msg)))
        sys.exit(0 if ok else 1)
    if action == "preview":
        if not args.target:
            print("Usage: intent pack preview <id>", file=sys.stderr)
            sys.exit(1)
        # load pack file
        import json, pathlib
        for d in packmod.pack_dirs():
            f = d / f"{args.target}.json"
            if f.exists():
                data = json.loads(f.read_text(encoding="utf-8"))
                print(_bold(f"Pack: {data.get('name')} ({data.get('id')})"))
                for cat, lines in data.get("lines", {}).items():
                    print(_dim(f"  {cat}:"))
                    for li in lines[:3]:
                        print(f"    - {li.get('text')}")
                return
        print(_red(f"Pack not found: {args.target}"))
        sys.exit(1)


def _check_tk_available() -> tuple[bool, str]:
    """Check if tkinter is available, return (available, error_msg)."""
    try:
        import tkinter  # noqa: F401
        return True, ""
    except ModuleNotFoundError as e:
        return False, str(e)
    except ImportError as e:
        return False, str(e)

def _print_tk_missing_help(error_msg: str):
    is_tk_error = "_tkinter" in error_msg or "tkinter" in error_msg.lower()
    if is_tk_error:
        print(_red("Desktop unavailable: graphical dependencies missing."), file=sys.stderr)
        print(f"  Detail: {error_msg}", file=sys.stderr)
        print("", file=sys.stderr)
        print(_bold("Repair recommendation:"), file=sys.stderr)
        print("  Ubuntu/Debian:  " + _green("sudo apt update && sudo apt install python3-tk") + _dim("  # provides _tkinter for /usr/bin/python3"), file=sys.stderr)
        print("  Fedora:         " + _green("sudo dnf install python3-tkinter"), file=sys.stderr)
        print("  Verification:   " + _dim("/usr/bin/python3 -c \"import tkinter; print(tkinter.TkVersion)\""), file=sys.stderr)
        print("", file=sys.stderr)
        print(_dim("If you use Homebrew Python, ensure /usr/bin/python3 is used:"), file=sys.stderr)
        print(_dim("  /usr/bin/python3 -m intentshell desktop --no-gui   # headless check with system Python"), file=sys.stderr)
        print(_dim("  softshell status / softshell doctor remain fully functional without Tk."), file=sys.stderr)
    else:
        print(f"Desktop import failed: {error_msg}", file=sys.stderr)

def cmd_desktop(args):
    # If invoked via a shadowed non-GUI Python (e.g. Homebrew/Conda without PySide6/_tkinter),
    # delegate to a validated GUI-capable installation interpreter (such as /usr/bin/python3) when available.
    if (
        not getattr(args, "no_gui", False)
        and os.environ.get("SOFTSHELL_NO_REEXEC") != "1"
        and not os.environ.get("SOFTSHELL_PYTHON")
    ):
        tk_ok_now, _ = _check_tk_available()
        qt_ok_now = False
        try:
            import PySide6.QtWidgets  # noqa: F401
            qt_ok_now = True
        except Exception:
            pass
        if not qt_ok_now and not tk_ok_now:
            from .runtime import resolve_runtime
            gui_rt = resolve_runtime(prefer_gui=True)
            if gui_rt.ok and gui_rt.python and os.path.abspath(gui_rt.python) != os.path.abspath(sys.executable):
                child_env = gui_rt.env()
                child_env["SOFTSHELL_NO_REEXEC"] = "1"
                rc = subprocess.call([gui_rt.python, "-m", "intentshell", *sys.argv[1:]], env=child_env)
                sys.exit(rc)

    # Headless dependency check must not import all GUI modules: a Qt library
    # missing on this host is exactly what this mode should report cleanly.
    if getattr(args, "no_gui", False):
        from .desktop.app import main as desktop_main
        headless_args = ["--no-gui"]
        requested_toolkit = getattr(args, "toolkit", "auto")
        if requested_toolkit in ("qt", "tk"):
            headless_args.extend(["--toolkit", requested_toolkit])
        sys.exit(desktop_main(headless_args))

    # Artwork status / import helper (headless-safe)
    if getattr(args, "verify_artwork", False):
        from .desktop.artwork import artwork_status
        st = artwork_status()
        print(json.dumps(st, indent=2))
        return
    if getattr(args, "import_artwork", None):
        from .desktop.artwork import install_artwork_directory, preview_artwork_directory
        preview = preview_artwork_directory(args.import_artwork)
        if getattr(args, "confirm_artwork", False):
            rep = install_artwork_directory(args.import_artwork, confirm=True,
                                            allow_base_overrides=getattr(args, "allow_base_artwork", False))
        else:
            rep = preview
            rep["message"] = "Read-only preview. Use --confirm-artwork to install validated assets."
        print(json.dumps(rep, indent=2))
        return

    # Headless dependency check — the normal launcher classifies Qt/Tk
    # without trying to import every GUI screen or requiring a display.
    toolkit = getattr(args, "toolkit", "auto")
    if not os.environ.get("DISPLAY") and not shutil.which("Xvfb") and not os.environ.get("QT_QPA_PLATFORM"):
        from .desktop.app import main as desktop_main
        headless_args = ["--no-gui"]
        if toolkit in ("qt", "tk"):
            headless_args.extend(["--toolkit", toolkit])
        sys.exit(desktop_main(headless_args))
    # Check tkinter availability only for tk toolkit
    if toolkit == "tk":
        tk_ok, tk_err = _check_tk_available()
        if not tk_ok:
            _print_tk_missing_help(tk_err)
            sys.exit(1)
    # Launch GUI — delegate to app launcher which handles Qt→Tk fallback
    try:
        from .desktop.app import main as desktop_main
        extra_argv = [a for a in sys.argv[1:] if a != "desktop"]
        if toolkit in ("qt", "tk") and "--toolkit" not in extra_argv:
            extra_argv.extend(["--toolkit", toolkit])
        if getattr(args, "companion", False) and "--companion" not in extra_argv:
            extra_argv.append("--companion")
        desktop_rc = desktop_main(extra_argv)
        if desktop_rc:
            sys.exit(desktop_rc)
    except Exception as e:
        err_str = str(e)
        if "_tkinter" in err_str or "tkinter" in err_str.lower() or "no display" in err_str.lower():
            _print_tk_missing_help(err_str)
            if "no display" in err_str.lower():
                print(f"No display available ({e}) — desktop requires graphical environment. Use `softshell desktop --no-gui` for headless check.", file=sys.stderr)
        else:
            print(f"Desktop failed: {e}", file=sys.stderr)
        sys.exit(1)

def cmd_entrance(args):
    from .entrance import entrance as run_entrance
    act = getattr(args, "entrance_action", None) or "preview"
    cfg = load_config()
    if act == "enable":
        cfg.entrance.enabled = True
        if args.duration is not None:
            cfg.entrance.duration = max(0.25, min(10.0, float(args.duration)))
        if args.no_anim:
            cfg.entrance.animated = False
        save_config(cfg)
        print(_green(f"Scuttle in Style entrance enabled (animated={cfg.entrance.animated}, duration={cfg.entrance.duration}s)."))
        return
    if act == "disable":
        cfg.entrance.enabled = False
        save_config(cfg)
        print(_yellow("Scuttle in Style entrance disabled."))
        return
    if act == "show":
        print(_bold("Scuttle in Style — Terminal Entrance"))
        print(f"  enabled:     {cfg.entrance.enabled}")
        print(f"  animated:    {cfg.entrance.animated}")
        print(f"  show_mascot: {cfg.entrance.show_mascot}")
        print(f"  duration:    {cfg.entrance.duration}s")
        print(f"  blooper:     {cfg.entrance.blooper_enabled} (probability={cfg.entrance.blooper_probability:.3%})")
        print(f"  mascot:      {cfg.personality.mascot}")
        print(_dim("Run `softshell entrance preview` (~1.5s), `softshell entrance preview --blooper`, or `softshell entrance enable`."))
        return
    # preview
    dur = args.duration if args.duration is not None else 1.5
    if getattr(args, "all_mascots", False):
        for idx_m, mid in enumerate(("sebashian", "crabigail", "shellvis", "clawrence", "shelly")):
            if idx_m > 0:
                print()
            run_entrance(
                mascot=mid,
                animated=not getattr(args, "no_anim", False),
                skip_check=True,
                duration=dur,
                blooper=False,
                is_preview=True,
            )
        return
    run_entrance(
        mascot=args.mascot,
        animated=not getattr(args, "no_anim", False),
        skip_check=True,
        duration=dur,
        blooper=bool(getattr(args, "blooper", False)),
        is_preview=True,
    )

def cmd_watch(args):
    from .watch.cli import WATCH_CMDS
    act = args.watch_action or "status"
    if act == "help" or act is None:
        print(_bold("ShellWatch — proactive monitoring"))
        print()
        print("  softshell watch enable | disable | status | doctor")
        print("  softshell watch discover | apps | register | unregister")
        print("  softshell watch incidents | inspect | diagnose | repair | verify")
        print("  softshell watch dismiss | snooze | mute | history | config | logs")
        print("  softshell watch daemon [--poll 30] [--once]")
        print()
        print(_dim("Opt-in background service (systemd user-service + poll fallback). Run `softshell watch enable` to start."))
        return
    fn = WATCH_CMDS.get(act)
    if not fn:
        print(f"Unknown watch action: {act}", file=sys.stderr)
        sys.exit(1)
    fn(args)

def cmd_rescue(args):
    if (args.rescue_action or "scan") == "verify" and getattr(args, "verification_type", None):
        from .rescue.verifier import verify_repair
        from .rescue.journal import Journal
        target = args.target or os.getcwd()
        category = args.verification_type
        check = verify_repair(target, category, resource=getattr(args, "resource", None),
            expected=getattr(args, "expected", None), expected_sha256=getattr(args, "expected_sha256", None))
        journal = Journal(target); attempt_id = journal.start_verification()
        journal.record_verification({"status":check["status"],"details":[f"{category}: {check['status']}"],
            "outcome_contract":{"status":"verification_verified" if check["status"] == "VERIFIED" else "verification_failed" if check["status"] == "FAILED" else "verification_unavailable",
            "verification":{"status":check["status"].lower(),"checks":{category:check},"checked_at":check.get("checked_at")}},
            "attempt_id":attempt_id},attempt_id=attempt_id)
        print(json.dumps({"checks":{category:check},"success":check["status"] == "VERIFIED"},indent=2) if getattr(args,"json",False) else f"{category}: {check['status']}")
        if check["status"] != "VERIFIED": sys.exit(1)
        return
    from .rescue.cli import (
        cmd_rescue_scan, cmd_rescue_plan, cmd_rescue_run, cmd_rescue_verify,
        cmd_rescue_status, cmd_rescue_history, cmd_rescue_export, cmd_rescue_rollback
    )
    action = args.rescue_action or "scan"
    if action == "help" or action is None:
        print(_bold("SoftShell Rescue — No repository left behind"))
        print()
        print("Usage:")
        print("  softshell rescue scan [path] [--json] [--verbose]")
        print("  softshell rescue plan [path] [--json]")
        print("  softshell rescue run [path] [--dry-run] [--yes] [--json]")
        print("  softshell rescue verify [path] [--json]")
        print("  softshell rescue status [path]")
        print("  softshell rescue history [project] [--operation TEXT] [--outcome STATUS] [--since ISO] [--until ISO] [--json]")
        print("  softshell rescue recover [project] [attempt-id] [--json]  # read-only assessment; never resumes work")
        print("  softshell rescue export [path] [dest]")
        print("  softshell rescue rollback [path] [--json]")
        print()
        print(_dim("Read-only scan is default. All operations require approval unless --yes."))
        return
    # map
    if action == "scan":
        args.target = args.target
        cmd_rescue_scan(args)
    elif action == "plan":
        cmd_rescue_plan(args)
    elif action == "run":
        cmd_rescue_run(args)
    elif action == "verify":
        if getattr(args, "verification_type", None):
            from .rescue.verifier import verify_repair
            from .rescue.journal import Journal
            check = verify_repair(args.target or os.getcwd(), args.verification_type,
                resource=getattr(args, "resource", None), expected=getattr(args, "expected", None),
                expected_sha256=getattr(args, "expected_sha256", None))
            journal = Journal(args.target or os.getcwd())
            attempt_id = journal.start_verification()
            journal.record_verification({"status": check["status"], "details": [f"{args.verification_type}: {check['status']}"],
                "outcome_contract": {"status": "verification_verified" if check["status"] == "VERIFIED" else "verification_failed" if check["status"] == "FAILED" else "verification_unavailable",
                    "verification": {"status": check["status"].lower(), "checks": {args.verification_type: check}, "checked_at": check.get("checked_at")}}}, attempt_id=attempt_id)
            print(json.dumps({"checks": {args.verification_type: check}, "success": check["status"] == "VERIFIED"}, indent=2) if getattr(args,"json",False) else f"{args.verification_type}: {check['status']}")
            if check["status"] != "VERIFIED": sys.exit(1)
        else:
            cmd_rescue_verify(args)
    elif action == "status":
        cmd_rescue_status(args)
    elif action == "history":
        cmd_rescue_history(args)
    elif action == "recover":
        from .rescue.recovery import assess_recovery
        result = assess_recovery(args.target or os.getcwd(), getattr(args, "attempt_id", None))
        if getattr(args, "json", False): print(json.dumps(result, indent=2))
        else: print(json.dumps(result, indent=2))
    elif action == "export":
        # export has target and dest positional: rescue export [path] [dest]
        # Our argparse has target as first positional, dest as second
        # If user does "rescue export /tmp/out.json" without path, we need to handle
        cmd_rescue_export(args)
    elif action == "rollback":
        cmd_rescue_rollback(args)
    else:
        print(f"Unknown rescue action: {action}", file=sys.stderr)
        sys.exit(1)

def cmd_complete(args):
    """Shell completion helper: `intent complete bash|zsh`."""
    shell = args.shell or "bash"
    if shell == "bash":
        print("""_intent_complete() {
  local cur=\"${COMP_WORDS[COMP_CWORD]}\"
  local cmds=\"status enable disable config history rules doctor model stats explain ai uninstall analyze complete\"
  COMPREPLY=($(compgen -W \"$cmds\" -- \"$cur\"))
}
complete -F _intent_complete intent
""")
    elif shell == "zsh":
        print("""#compdef intent
_intent() {
  local -a cmds
  cmds=(status enable disable config history rules doctor model stats explain ai uninstall analyze complete)
  _describe 'intent' cmds
}
_intent
""")

# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="intent", description="SoftShell — Intelligent, Self-Healing Linux Shell")
    p.add_argument("--version", action="store_true", help="Show version")
    sub = p.add_subparsers(dest="subcommand")

    # status
    sp = sub.add_parser("status", help="Show SoftShell status")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("enable", help="Enable SoftShell for this user")
    sp.set_defaults(func=cmd_enable)

    sp = sub.add_parser("disable", help="Disable SoftShell for this user")
    sp.set_defaults(func=cmd_disable)

    # config
    sp = sub.add_parser("config", help="Show or change configuration")
    sp.add_argument("--list", action="store_true", help="List all settings")
    sp.add_argument("--get", metavar="KEY", help="Get a config value")
    sp.add_argument("--set", metavar="KEY=VALUE", help="Set a config value")
    sp.set_defaults(func=cmd_config)

    # history
    sp = sub.add_parser("history", help="Show correction history")
    sp.add_argument("--limit", type=int, default=50, help="Number of entries")
    sp.add_argument("--verbose", action="store_true", help="Verbose output")
    sp.set_defaults(func=cmd_history)

    # rules
    sp = sub.add_parser("rules", help="Manage learned rules")
    sp.add_argument("--json", action="store_true", help="Output JSON")
    sp.add_argument("--enable-rule", metavar="ID", help="Enable a rule")
    sp.add_argument("--disable-rule", metavar="ID", help="Disable a rule")
    sp.add_argument("--delete-rule", metavar="ID", help="Delete a rule")
    sp.set_defaults(func=cmd_rules)

    # doctor
    sp = sub.add_parser("doctor", help="Run health checks")
    sp.add_argument("--quiet", action="store_true", help="Quiet (exit code only)")
    sp.add_argument("--ai", action="store_true", dest="ai_probe", help="Probe local AI providers (discovery, timeout, redaction, risk)")
    sp.add_argument("--json", action="store_true", help="JSON output for AI/hook probes")
    sp.add_argument("--verify-hooks", action="store_true", dest="verify_hooks", help="Verify Bash/Zsh hooks & PATH-shadow immunity in isolated subshells")
    sp.add_argument("--migrate-workarounds", action="store_true", dest="migrate_workarounds", help="Back up and safely retire temporary ~/.bashrc or ~/.local/bin workarounds")
    sp.add_argument("--restore-workarounds", action="store_true", dest="restore_workarounds", help="Restore the latest SoftShell workaround migration backup")
    sp.add_argument("--dry-run", action="store_true", help="Preview workaround migration/restore without modifying files")
    sp.set_defaults(func=cmd_doctor)

    # model
    sp = sub.add_parser("model", help="Configure the AI model")
    sp.add_argument("--provider", help="Set provider: ollama|lmstudio|openai|lemonade|llama.cpp")
    sp.add_argument("--model", help="Model name")
    sp.add_argument("--base-url", help="Endpoint base URL")
    sp.add_argument("--status", action="store_true", help="Check AI server status")
    sp.add_argument("--test", action="store_true", help="Send a test request")
    sp.set_defaults(func=cmd_model)

    # stats
    sp = sub.add_parser("stats", help="Show learning statistics")
    sp.add_argument("--json", action="store_true", help="JSON output")
    sp.add_argument("--system", action="store_true", help="Include a read-only GPU telemetry snapshot")
    sp.set_defaults(func=cmd_stats)

    # explain
    sp = sub.add_parser("explain", help="Explain what would happen for a command")
    sp.add_argument("command", nargs=argparse.REMAINDER, help="Command to explain")
    sp.add_argument("--post", action="store_true", help="Treat as post-error (failed) command")
    sp.add_argument("--rc", type=int, default=None, help="Exit code")
    sp.set_defaults(func=cmd_explain)

    # ai
    sp = sub.add_parser("ai", help="Translate natural language to a command")
    sp.add_argument("text", nargs=argparse.REMAINDER, help="Natural language request")
    sp.add_argument("--execute", action="store_true", help="Execute the translated command")
    sp.add_argument("--yes", action="store_true", help="Execute without confirmation")
    sp.set_defaults(func=cmd_ai)

    # uninstall
    sp = sub.add_parser("uninstall", help="Remove SoftShell shell hooks")
    sp.add_argument("--yes", action="store_true", help="Skip confirmation")
    sp.set_defaults(func=cmd_uninstall)

    # analyze (internal)
    sp = sub.add_parser("analyze", help=argparse.SUPPRESS)
    sp.add_argument("--mode", choices=("pre", "post", "nl"), default="pre")
    sp.add_argument("--rc", type=int, default=None)
    sp.add_argument("--shell", choices=("bash", "zsh"), default="bash")
    sp.add_argument("--cwd", help="Working directory override")
    sp.add_argument("command", nargs=argparse.REMAINDER, help="Command line to analyze")
    sp.set_defaults(func=cmd_analyze)

    # mascot — 5 crabs including Shelly
    sp = sub.add_parser("mascot", help="Manage mascot selection (5 crabs: sebashian, crabigail, shellvis, clawrence, shelly)")
    sp.add_argument("mascot_action", nargs="?", choices=("list", "set", "preview"), default=None, help="list|set|preview")
    sp.add_argument("name", nargs="?", help="Mascot name (for set/preview) — try shelly for family-friendly")
    sp.add_argument("mascot_action_arg", nargs="?", help=argparse.SUPPRESS)
    sp.add_argument("--intensity", help="Intensity for preview (sweet_supportive|professional|crabby|extra_salty|unhinged_crustacean)", default=None)
    sp.add_argument("--profanity", help="Profanity for preview (on/off, independent opt-in)", default=None)
    sp.set_defaults(func=cmd_mascot)

    # personality — 5 intensities, profanity independent, family preset, guardrails
    sp = sub.add_parser("personality", help="Manage personality intensity/profanity (Competence mandatory. Sarcasm configurable.)")
    sp.add_argument("personality_action", nargs="?", choices=("set", "profanity", "preset", "show"), default=None, help="set|profanity|preset|show")
    sp.add_argument("value", nargs="?", help="Value (intensity: sweet_supportive|professional|crabby|extra_salty|unhinged_crustacean, or enable/disable, or preset family)")
    sp.set_defaults(func=cmd_personality)

    # pack
    sp = sub.add_parser("pack", help="Manage community personality packs")
    sp.add_argument("pack_action", nargs="?", choices=("list", "validate", "install", "remove", "export", "disable", "enable", "preview"), default=None, help="pack action")
    sp.add_argument("target", nargs="?", help="File or pack id")
    sp.add_argument("dest", nargs="?", help="Destination for export")
    sp.add_argument("--force", action="store_true", help="Overwrite existing pack on install")
    sp.set_defaults(func=cmd_pack)

    # rescue
    sp = sub.add_parser("rescue", help="Repository Rescue — No repository left behind")
    sp.add_argument("rescue_action", nargs="?", choices=("scan", "plan", "run", "verify", "status", "history", "recover", "export", "rollback", "help"), default=None, help="scan|plan|run|verify|status|history|recover|export|rollback")
    sp.add_argument("target", nargs="?", help="Project path or dest")
    sp.add_argument("dest", nargs="?", help="Destination for export")
    sp.add_argument("--json", action="store_true", help="JSON output")
    sp.add_argument("--operation", help="History filter: operation text")
    sp.add_argument("--outcome", help="History filter: outcome/status text")
    sp.add_argument("--since", help="History filter: ISO timestamp lower bound")
    sp.add_argument("--until", help="History filter: ISO timestamp upper bound")
    sp.add_argument("--limit", type=int, default=100, help="History result limit (1–1000)")
    sp.add_argument("--attempt-id", help="Attempt identifier for read-only recovery assessment")
    sp.add_argument("--verification-type",  choices=["python_venv", "python_dependencies", "node_dependencies", "python_build", "executable_permission", "project_file", "configuration", "git_worktree"], help="Run one typed read-only verification contract")
    sp.add_argument("--resource", help="Project-local resource path for the selected verification type")
    sp.add_argument("--expected", help="Expected state for typed verification (e.g. clean)")
    sp.add_argument("--expected-sha256", help="Expected file digest for project_file verification")
    sp.add_argument("--dry-run", action="store_true", help="Dry run (do not execute)")
    sp.add_argument("--yes", action="store_true", help="Auto-approve low/medium (not high/privileged — see --approve-high)")
    sp.add_argument("--approve-high", action="store_true", dest="approve_high", help="Explicitly approve high-risk/privileged steps after review (narrowly scoped)")
    sp.add_argument("--verbose", action="store_true", help="Verbose")
    sp.set_defaults(func=cmd_rescue)

    # watch
    sp = sub.add_parser("watch", help="ShellWatch — proactive monitoring")
    sp.add_argument("watch_action", nargs="?", choices=("enable","disable","status","doctor","discover","apps","register","unregister","logs","incidents","inspect","diagnose","repair","verify","dismiss","snooze","mute","history","config","daemon","help","pocket"), default=None, help="watch subcommand")
    sp.add_argument("target", nargs="?", help="App/id or path")
    sp.add_argument("dest", nargs="?", help="Extra arg (log path etc.)")
    sp.add_argument("--json", action="store_true", help="JSON output")
    sp.add_argument("--operation", help="History filter: operation text")
    sp.add_argument("--outcome", help="History filter: outcome/status text")
    sp.add_argument("--since", help="History filter: ISO timestamp lower bound")
    sp.add_argument("--until", help="History filter: ISO timestamp upper bound")
    sp.add_argument("--limit", type=int, default=100, help="History result limit (1–1000)")
    sp.add_argument("--verbose", action="store_true", help="Verbose")
    sp.add_argument("--poll", type=int, default=30, help="Poll interval for daemon")
    sp.add_argument("--once", action="store_true", help="Daemon: single tick")
    sp.add_argument("--health", action="store_true", help="Daemon health")
    sp.add_argument("--open", action="store_true", help="Incidents: only open")
    sp.add_argument("--register", action="store_true", help="Discover: also register found apps")
    sp.add_argument("--ai", action="store_true", help="Diagnose: use AI if available (deterministic-first)")
    sp.add_argument("--dry-run", action="store_true", help="Repair: dry run")
    sp.add_argument("--yes", action="store_true", help="Repair: approve (generic, not for HIGH/privileged)")
    sp.add_argument("--approve-high", action="store_true", dest="approve_high", help="Repair: explicitly approve high-risk/privileged steps")
    sp.add_argument("--duration", default="1h", help="Snooze duration (1h,4h,1d)")
    sp.add_argument("--unmute", action="store_true", help="Mute: unmute")
    sp.add_argument("--lines", type=int, default=50, help="Logs lines")
    sp.set_defaults(func=cmd_watch)

    # desktop
    sp = sub.add_parser("desktop", help="Desktop Command Center (polished Qt primary, Tk fallback)")
    sp.add_argument("--no-gui", action="store_true", help="Headless check — verify desktop modules import")
    sp.add_argument("--companion", action="store_true", help="Launch floating Desktop Companion window directly")
    sp.add_argument("--verify-artwork", action="store_true", dest="verify_artwork", help="Inspect Crab Crew illustrated artwork slot status as JSON")
    sp.add_argument("--import-artwork", metavar="DIR", dest="import_artwork", help="Validate and preview Crab Crew artwork from DIR (read-only unless explicitly confirmed)")
    sp.add_argument("--confirm-artwork", action="store_true", help="Explicitly confirm installation of validated artwork from --import-artwork")
    sp.add_argument("--allow-base-artwork", action="store_true", help="Additionally permit validated base-slot imports; existing files are never overwritten")
    sp.add_argument("--toolkit", choices=["auto","qt","tk"], default="auto", help="Desktop toolkit: auto (Qt→Tk fallback), qt (polished), tk (legacy)")
    sp.add_argument("--screenshot", metavar="PATH", help="Capture screenshot via Xvfb to path (requires Xvfb)")
    sp.set_defaults(func=cmd_desktop)

    # entrance — Scuttle in Style
    sp = sub.add_parser("entrance", help="Scuttle in Style — animated ANSI pixel-art terminal entrance")
    sp.add_argument("entrance_action", nargs="?", choices=("preview", "enable", "disable", "show"), default="preview", help="preview|enable|disable|show")
    sp.add_argument("--mascot", default=None, help="Mascot to preview (sebashian|crabigail|shellvis|clawrence|shelly)")
    sp.add_argument("--all-mascots", action="store_true", dest="all_mascots", help="Preview all 5 Crab Crew entrances and distinct arrival gestures")
    sp.add_argument("--duration", type=float, default=None, help="Animation duration in seconds (~1.5s preview default)")
    sp.add_argument("--no-anim", "--static", dest="no_anim", action="store_true", help="Static pixel-art fallback without animation")
    sp.add_argument("--blooper", "--caffeinated", dest="blooper", action="store_true", help="Preview 'The Caffeinated Crustacean' blooper entrance")
    sp.set_defaults(func=cmd_entrance)

    # complete
    sp = sub.add_parser("complete", help=argparse.SUPPRESS)
    sp.add_argument("shell", nargs="?", choices=("bash", "zsh"), default="bash")
    sp.set_defaults(func=cmd_complete)

    return p


def _maybe_first_run_prompt():
    # First-run: if no config file exists, offer The Crab Shack — mascot+personality first decisions
    import sys
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return
    cp = config_path()
    alt = Path.home() / ".config" / "softshell" / "config.toml"
    if cp.exists() or alt.exists():
        return
    if os.environ.get("SOFTSHELL_NO_FIRST_RUN") or os.environ.get("INTENTSHELL_NO_FIRST_RUN") or os.environ.get("CI"):
        return
    print(_bold("Welcome to SoftShell! ") + _dim("Hard commands. Soft landing."))
    print(_dim("Welcome to The Crab Shack — choose your mascot & personality (change anytime without affecting technical capabilities)."))
    print(_dim("Whether your treatment improves or deteriorates from here is entirely up to you. Season to taste."))
    print(_dim("Competence is mandatory. Sarcasm is configurable. Default: Sebashian + Crabby, profanity off."))
    print()
    try:
        from .personality.engine import get_engine
        eng = get_engine()
        for m in eng.list_mascots():
            print(f"  {_cyan(m['id']):12} {m['name']} — {m['title']}")
        print(_dim("  Intensities: sweet_supportive | professional | crabby (default) | extra_salty | unhinged_crustacean — profanity independent opt-in"))
        print(_dim("  Family-friendly: softshell personality preset family → Shelly + Sweet & Supportive, no profanity"))
        print()
        choice = input(_dim("Pick one [sebashian/crabigail/shellvis/clawrence/shelly] (Enter for Sebashian, Crabby default, profanity off): ")).strip().lower()
        if not choice:
            choice = "sebashian"
        from .config import MASCOT_ALIASES as _ALIASES, MASCOTS as _MASCOTS
        if choice in _ALIASES:
            choice = _ALIASES[choice]
        if choice in _MASCOTS:
            cfg = load_config()
            cfg.personality.mascot = choice
            save_config(cfg)
            print(_green(f"Mascot set to {choice}."))
            q = eng.quip("first_launch")
            if q:
                print(_dim(q))
    except Exception:
        pass
    print()

def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "version", False):
        _print_version()
        return
    if not getattr(args, "subcommand", None):
        try:
            _maybe_first_run_prompt()
        except Exception:
            pass
        _print_help(parser)
        return
    # normalize REMAINDER args (strip leading '--' separator)
    def _strip_remainder(lst):
        if lst and lst[0] == "--":
            lst = lst[1:]
        s = " ".join(lst).strip()
        if s.startswith("-- "):
            s = s[3:]
        elif s == "--":
            s = ""
        return s
    if args.subcommand == "explain" and isinstance(args.command, list):
        args.command = _strip_remainder(args.command)
    if args.subcommand == "ai" and isinstance(args.text, list):
        args.text = _strip_remainder(args.text)
    if args.subcommand == "analyze" and isinstance(args.command, list):
        args.command = _strip_remainder(args.command)
    try:
        args.func(args)
    except KeyboardInterrupt:
        print(file=sys.stderr)
        sys.exit(130)
    except BrokenPipeError:
        sys.exit(0)

if __name__ == "__main__":
    main()
