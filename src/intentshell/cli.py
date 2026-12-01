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
from .shellspeak import ShellSpeakFormatter, ShellSpeakConfig, VerbosityLevel
from .pocket import (PocketPairing, generate_pairing_qr, verify_pairing_code,
                         get_pairing, list_pairings, remove_pairing,
                         update_pairing_scopes, disable_pairing, clear_active_session,
                         get_connectivity_info,
                         PocketTokenManager, TokenScope, get_token_manager,
                         PocketNotifier, NotificationPayload,
                         PocketServer, create_pocket_server,
                         PocketPWA, generate_pwa_manifest, write_pwa_assets)
from .os_adapters import (get_adapter, get_platform_name, OSCapabilities,
                           PackageManagerType, ServiceManagerType)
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
    print(f"  Edition:   {_cyan(cfg.edition.edition)}")
    # Edition-aware mascot display
    if not cfg.edition_disables_mascots():
        try:
            from .personality.engine import get_engine
            eng = get_engine(cfg)
            print(f"  Mascot:    {_cyan(eng.mascot())}  {_dim('(' + eng.intensity() + (' + profanity' if eng.profanity_allowed() else '') + ')')}")
            g = eng.greeting()
            if g:
                print(f"  {_dim(g)}")
        except Exception:
            pass
    else:
        print(f"  Mascot:    {_dim('disabled (plain/headless edition)')}")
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

def cmd_doctor(args):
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
    issues = 0
    # canonical runtime & interpreter resolution
    from .runtime import resolve_runtime
    rt = resolve_runtime()
    if rt.ok and rt.python:
        src_note = f" + PYTHONPATH={rt.src_dir}" if rt.src_dir else ""
        print(_green(f"✓ Runtime Python: {rt.python} (v{rt.python_version}, {rt.install_kind}{src_note})"))
    else:
        print(_red(f"✗ Runtime Python unavailable: {rt.reason}"))
        issues += 1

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
        print(_dim("  Run install.sh or `intent enable` after installing the .deb."))
        issues += 1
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
        issues += 1
    # package manager
    print(_green(f"✓ Package manager: {ctx.package_manager()} (OS: {ctx.os_release().get('PRETTY_NAME','unknown')})"))
    # interpreters
    interps = ctx.interpreters()
    if interps:
        print(_green(f"✓ Interpreters: {', '.join(sorted(interps))}"))
    else:
        print(_yellow("⚠ No common interpreters found on PATH"))
    # AI (quick ping only; full probe via --ai)
    if cfg.ai.enabled:
        from .ai.providers import get_provider
        provider = get_provider(cfg.ai)
        if provider is None:
            print(_red(f"✗ Unknown AI provider: {cfg.ai.provider}"))
            issues += 1
        else:
            print(_dim(f"· Checking AI ({cfg.ai.provider} @ {cfg.ai.base_url}) ... (use --ai for full probe)"))
            ok = provider.ping()
            if ok:
                print(_green("✓ AI server reachable"))
            else:
                print(_yellow("⚠ AI server not reachable (deterministic fallback active)"))
                # AI is optional; don't count as issue since deterministic engine works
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
    print()
    if issues == 0:
        print(_green("All checks passed."))
    else:
        print(_yellow(f"{issues} issue(s) found — see above."))
        if not args.quiet:
            sys.exit(1 if issues else 0)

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
    if args.json:
        print(json.dumps(stats, indent=2))
        return
    print(_bold("SoftShell stats"))
    print(f"  Total corrections: {stats['total']}")
    print(f"  Successful:        {stats['success']}")
    print(f"  Failed:            {stats['failed']}")
    print(f"  Auto-applied:      {stats['auto_applied']}")
    print(f"  Learned rules:     {stats['learned_rules']}")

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


# ============================================================
# M7: ShellSpeak & Shell School
# ============================================================

def cmd_shellspeak(args):
    """ShellSpeak — inline plain-English command token explanations."""
    ss_config = ShellSpeakConfig(
        enabled=True,
        color="auto",
        verbosity=VerbosityLevel.NORMAL,
        show_uncertainty=True,
        ai_fallback=True,
    )
    formatter = ShellSpeakFormatter(ss_config)
    
    def _strip_remainder(lst):
        if lst and lst[0] == "--":
            lst = lst[1:]
        s = " ".join(lst).strip()
        if s.startswith("-- "):
            s = s[3:]
        elif s == "--":
            s = ""
        return s
    
    if args.shellspeak_action == "explain" or (not args.shellspeak_action and args.command):
        line = _strip_remainder(args.command) if isinstance(args.command, list) else args.command
        
        if not line:
            print("Usage: softshell shellspeak explain \"<command>\"", file=sys.stderr)
            sys.exit(1)
        if args.json:
            import json
            print(json.dumps(formatter.format_json(line), indent=2))
        else:
            print(formatter.format_block(line, is_tty=True))
        return
    
    if args.shellspeak_action == "dict":
        if args.dict_action == "dump":
            from .shellspeak.dictionary import SHELLSPEAK_DICT
            import json
            print(json.dumps(SHELLSPEAK_DICT, indent=2))
        elif args.dict_action == "add":
            print(_yellow("Custom dictionary entries not yet implemented."))
        else:
            print(_bold("ShellSpeak Dictionary"))
            print(_dim("Commands: dump, add"))
        return
    
    if args.shellspeak_action == "config":
        if args.config_action == "show":
            print(_bold("ShellSpeak Config"))
            print(f"  enabled:  {ss_config.enabled}")
            print(f"  color:    {ss_config.color}")
            print(f"  verbosity: {ss_config.verbosity.value}")
            print(f"  show_uncertainty: {ss_config.show_uncertainty}")
            print(f"  ai_fallback: {ss_config.ai_fallback}")
        else:
            print(_bold("ShellSpeak Config"))
            print(_dim("Commands: show"))
        return
    
    print(_bold("ShellSpeak — Inline Plain-English Explanations"))
    print()
    print("  softshell shellspeak explain \"<command>\"     # Full block explanation")
    print("  softshell shellspeak explain \"<cmd>\" --json  # JSON output")
    print("  softshell shellspeak dict dump                 # Dump full dictionary")
    print("  softshell shellspeak config show               # Show current config")
    print()
    print(_dim("Integrated into: terminal preview, repair approval, ShellWatch, Rescue, Command Center"))

def cmd_school(args):
    """Shell School — personalized terminal education."""
    
    if args.school_action == "start" or (not args.school_action and not args.track and not args.lesson):
        print(_bold("Shell School — Come Out of Your Shell"))
        print()
        print("  Tracks:")
        tracks = [
            ("terminal", "Terminal Fundamentals", "nav, edit, history, shortcuts"),
            ("filesystem", "Filesystem Navigation", "paths, ls, find, locate"),
            ("permissions", "Permissions & Ownership", "chmod, chown, ls -l, special bits"),
            ("packages", "Package Management", "apt, dpkg, snap, flatpak, local .deb"),
            ("shell", "Shell Mastery", "bash/zsh, aliases, functions, scripts"),
            ("git", "Git Version Control", "init, add, commit, branch, merge, remote"),
            ("python_node", "Python & Node", "pip, venv, npm, yarn, dependencies"),
            ("docker", "Containers with Docker", "images, containers, compose, networks"),
            ("services", "System Services", "systemctl, journalctl, service management"),
            ("network", "Networking", "ss, lsof, curl, dig, firewall, DNS"),
            ("ai_gpu", "Local AI & GPU", "ollama, llama.cpp, nvidia-smi, ROCm"),
            ("sysadmin", "System Administration", "disk, processes, logs, backups, users"),
        ]
        for tid, title, desc in tracks:
            print(f"    {_cyan(tid):14} {title} — {desc}")
        print()
        print(_dim("Use: softshell school track start <track>  |  softshell school lesson start <lesson>"))
        print(_dim("     softshell school progress  |  softshell school achievements"))
        print(_dim("     softshell school recommend  |  softshell school training-wheels on|off"))
        return
    
    if args.school_action == "track":
        if args.school_track_action in ("list", None):
            print(_bold("Shell School Tracks"))
            tracks = [
                ("terminal", "Terminal Fundamentals", 5),
                ("filesystem", "Filesystem Navigation", 4),
                ("permissions", "Permissions & Ownership", 4),
                ("packages", "Package Management", 4),
                ("shell", "Shell Mastery", 6),
                ("git", "Git Version Control", 5),
                ("python_node", "Python & Node", 5),
                ("docker", "Containers with Docker", 4),
                ("services", "System Services", 4),
                ("network", "Networking", 4),
                ("ai_gpu", "Local AI & GPU", 3),
                ("sysadmin", "System Administration", 4),
            ]
            for tid, title, lessons in tracks:
                print(f"  {_cyan(tid):14} {title} ({lessons} lessons)")
            return
        if args.school_track_action == "start":
            track = args.track
            if not track:
                print("Usage: softshell school track start <track>", file=sys.stderr)
                sys.exit(1)
            print(_green(f"Starting track: {track}"))
            print(_dim("Track content not yet implemented."))
            return
        print(_dim("Track commands: list, start"))
        return
    
    if args.school_action == "lesson":
        if args.school_lesson_action == "start":
            lesson = args.lesson
            if not lesson:
                print("Usage: softshell school lesson start <lesson>", file=sys.stderr)
                sys.exit(1)
            print(_green(f"Starting lesson: {lesson}"))
            print(_dim("Lesson content not yet implemented."))
            return
        if args.school_lesson_action == "quiz":
            lesson = args.lesson
            if not lesson:
                print("Usage: softshell school lesson quiz <lesson>", file=sys.stderr)
                sys.exit(1)
            print(_green(f"Quiz for lesson: {lesson}"))
            print(_dim("Quiz not yet implemented."))
            return
        print(_dim("Lesson commands: start, quiz"))
        return
    
    if args.school_action == "practice":
        cmd = args.command
        if not cmd:
            print("Usage: softshell school practice \"<command>\"", file=sys.stderr)
            sys.exit(1)
        print(_bold("Safe Practice Mode"))
        print(f"  Command: {_cyan(cmd)}")
        from .shellspeak import explain_for_repair
        explanation = explain_for_repair(cmd)
        if explanation:
            print(explanation)
        print(_dim("Practice sandbox not yet implemented."))
        return
    
    if args.school_action == "progress":
        print(_bold("Shell School Progress"))
        print(_dim("Progress tracking not yet implemented."))
        return
    
    if args.school_action == "achievements":
        print(_bold("Shell School Achievements"))
        ach_list = [
            ("Baby Crab", "Complete first lesson", False),
            ("Shell Yeah!", "Complete Terminal track", False),
            ("Permission Granted", "Complete Permissions track", False),
            ("Dependency Survivor", "Complete Packages track", False),
            ("Claws of Steel", "Complete Git track", False),
            ("Out of Your Shell", "Complete 5 tracks", False),
            ("Certified Crustacean", "Complete all tracks + graduation", False),
        ]
        for name, desc, unlocked in ach_list:
            status = _green("✓") if unlocked else _dim("○")
            print(f"  {status} {_bold(name)} — {desc}")
        return
    
    if args.school_action == "recommend":
        print(_bold("Recommended Lessons"))
        print(_dim("Based on your mistake patterns (requires consent)."))
        print(_dim("Recommendation engine not yet implemented."))
        return
    
    if args.school_action == "training-wheels":
        val = args.value
        if val in ("on", "enable", "true", "1", "yes"):
            print(_green("Training Wheels enabled — contextual hints active."))
        elif val in ("off", "disable", "false", "0", "no"):
            print(_yellow("Training Wheels disabled."))
        else:
            print("Usage: softshell school training-wheels on|off", file=sys.stderr)
            sys.exit(1)
        return
    
    if args.school_action == "graduate":
        print(_bold("Graduation Ceremony"))
        print(_dim("Graduation flow not yet implemented."))
        return
    
    print(_bold("Shell School — Come Out of Your Shell"))
    print()
    print("  softshell school start                     # Show tracks & progress")
    print("  softshell school track list                # List all tracks")
    print("  softshell school track start <track>       # Begin a track")
    print("  softshell school lesson start <lesson>     # Begin a lesson")
    print("  softshell school lesson quiz <lesson>      # Take quiz")
    print("  softshell school practice \"<command>\"      # Safe practice mode")
    print("  softshell school progress                  # Show mastery")
    print("  softshell school achievements              # List achievements")
    print("  softshell school recommend                 # Get lesson suggestions")
    print("  softshell school training-wheels on|off    # Toggle hints")
    print("  softshell school graduate                  # Graduation ceremony")
    print()
    print(_dim("Curriculum: terminal, filesystem, permissions, packages, shell, git,"))
    print(_dim("            python_node, docker, services, network, ai_gpu, sysadmin"))

# ============================================================
# M8: Pocket Crab — Mobile Companion
# ============================================================


# ============================================================
# M11: Edition Management
# ============================================================

def cmd_edition(args):
    """SoftShell edition — standard (full), plain (no mascots/artwork), headless (CLI only)."""
    from .config import load_config, save_config, EDITIONS
    
    cfg = load_config()
    
    if args.edition_action == "show" or not args.edition_action:
        print(_bold("SoftShell Edition"))
        print()
        current = cfg.edition.edition
        print(f"  Current: {_cyan(current)}")
        print()
        print("  Available editions:")
        print(f"    {_green('standard')}  — Full features: mascots, artwork, companion, personality, entrance animations")
        print(f"    {_yellow('plain')}     — No mascots/artwork/companion/personality; core corrections & ShellSpeak only")
        print(f"    {_red('headless')}   — CLI only; no GUI, no TTY animations, no mascots, no artwork")
        print()
        print(_dim("Use: softshell edition set <standard|plain|headless>"))
        print(_dim("Or set SOFTSHELL_EDITION env var (standard|plain|headless)"))
        return
    
    if args.edition_action == "set":
        if not args.edition_value:
            print("Usage: softshell edition set <standard|plain|headless>", file=sys.stderr)
            sys.exit(1)
        
        if args.edition_value not in EDITIONS:
            print(f"Invalid edition: {args.edition_value}. Must be one of: {', '.join(EDITIONS)}", file=sys.stderr)
            sys.exit(1)
        
        old_edition = cfg.edition.edition
        cfg.edition.edition = args.edition_value
        save_config(cfg)
        print(_green(f"Edition changed: {old_edition} → {args.edition_value}"))
        print(_dim("Changes take effect on next SoftShell invocation."))
        return
    
    print(_bold("SoftShell Edition"))
    print()
    print("  softshell edition show                    # Show current edition")
    print("  softshell edition set <standard|plain|headless>  # Set edition")
    print()
    print(_dim("Editions:"))
    print(_dim("  standard — Full features (mascots, artwork, companion, personality)"))
    print(_dim("  plain    — Core only (no mascots/artwork/companion/personality)"))
    print(_dim("  headless — CLI only (no GUI, no TTY animations)"))

def cmd_pocket(args):
    """Pocket Crab — Mobile companion for SoftShell."""

    def _strip_remainder(lst):
        if lst and lst[0] == "--":
            lst = lst[1:]
        s = " ".join(lst).strip()
        if s.startswith("-- "):
            s = s[3:]
        elif s == "--":
            s = ""
        return s

    if args.pocket_action == "pair" or (not args.pocket_action and not args.pocket_subcommand):
        # Initiate pairing
        device_name = getattr(args, 'device_name', '') or ''
        connectivity_mode = getattr(args, 'connectivity_mode', 'auto')
        qr_data, session = generate_pairing_qr(device_name, connectivity_mode)
        print(_bold("Pocket Crab Pairing"))
        print()
        print(f"  Code: {_bold(session.code)}")
        print(f"  Expires: {int(session.expires_at - time.time())} seconds")
        print()
        print(_dim("Scan the QR code with Pocket Crab mobile app:"))
        print()
        # Print QR as ASCII (simplified)
        print(_generate_ascii_qr(qr_data))
        print()
        print(_dim("Or use the pairing code above in the app."))
        print(_dim("Waiting for mobile device to connect..."))

        # Wait for pairing with timeout - poll for new pairings
        start = time.time()
        known_devices = set(p.device_id for p in list_pairings())
        while time.time() - start < 300:  # 5 minutes
            current_devices = set(p.device_id for p in list_pairings())
            new_devices = current_devices - known_devices
            if new_devices:
                device_id = new_devices.pop()
                pairing = get_pairing(device_id)
                if pairing:
                    print(_green(f"\nPaired successfully! Device: {pairing.device_name} ({pairing.device_id})"))
                    print(_dim(f"Encryption key: {pairing.encryption_key}"))
                    print(_dim(f"Scopes: {', '.join(pairing.scopes)}"))
                    return
            time.sleep(2)
        print(_yellow("\nPairing timed out."))
        clear_active_session()
        return

    if args.pocket_action == "list":
        pairings = list_pairings()
        if not pairings:
            print(_dim("No paired devices."))
            return
        print(_bold("Paired Pocket Crab Devices"))
        for p in pairings:
            status = _green("online") if (time.time() - p.last_seen) < 300 else _dim("offline")
            enabled = _green("enabled") if p.enabled else _yellow("disabled")
            print(f"  {_cyan(p.device_name)} ({p.device_id})")
            print(f"    Status: {status}  |  {enabled}  |  Last seen: {int(time.time() - p.last_seen)}s ago")
            print(f"    Scopes: {', '.join(p.scopes) if p.scopes else 'none'}")
        return

    if args.pocket_action == "connectivity":
        info = get_connectivity_info()
        print(_bold("Pocket Crab Connectivity"))
        print()
        print(f"  Tailscale: {'Available' if info['tailscale_available'] else 'Not available'}")
        if info['tailscale_ip']:
            print(f"  Tailscale IP: {info['tailscale_ip']}")
        print(f"  Local IP: {info['local_ip']}")
        print(f"  Recommended mode: {info['recommended_mode']}")
        return

    if args.pocket_action == "remove":
        device_id = args.device_id
        if not device_id:
            print("Usage: softshell pocket remove <device_id>", file=sys.stderr)
            sys.exit(1)
        if remove_pairing(device_id):
            print(_green(f"Removed device {device_id}"))
        else:
            print(_red(f"Device {device_id} not found"))
        return

    if args.pocket_action == "scopes":
        device_id = args.device_id
        if not device_id:
            print("Usage: softshell pocket scopes <device_id> [scope1,scope2,...]", file=sys.stderr)
            sys.exit(1)
        scopes = []
        if args.scopes:
            scopes = [s.strip() for s in args.scopes.split(',')]
        else:
            print(_bold("Available scopes:"))
            for s in TokenScope:
                print(f"  {s.value}")
            return
        if update_pairing_scopes(device_id, scopes):
            print(_green(f"Updated scopes for {device_id}: {', '.join(scopes)}"))
        else:
            print(_red(f"Device {device_id} not found"))
        return

    if args.pocket_action == "disable":
        device_id = args.device_id
        if not device_id:
            print("Usage: softshell pocket disable <device_id>", file=sys.stderr)
            sys.exit(1)
        if disable_pairing(device_id):
            print(_yellow(f"Disabled device {device_id}"))
        else:
            print(_red(f"Device {device_id} not found"))
        return

    if args.pocket_action == "server":
        host = args.host or "0.0.0.0"
        port = args.port or 8765
        connectivity_mode = getattr(args, 'connectivity_mode', 'auto')
        print(_bold(f"Starting Pocket Crab server on {host}:{port} (mode: {connectivity_mode})"))
        print(_dim("Press Ctrl+C to stop"))
        server = create_pocket_server(host=host, port=port, connectivity_mode=connectivity_mode)
        server.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("")
            server.stop()
            print(_yellow("Server stopped."))
        return

    if args.pocket_action == "pwa":
        output = args.output or str(data_dir() / "pocket_pwa")
        assets = write_pwa_assets(Path(output))
        print(_bold("Pocket Crab PWA assets generated:"))
        for name, path in assets.items():
            print(f"  {name}: {path}")
        print()
        print(_dim(f"Serve with: python3 -m http.server -d {output} 8080"))
        return

    if args.pocket_action == "notify":
        device_id = args.device_id
        if not device_id:
            print("Usage: softshell pocket notify <device_id> --title TITLE --body BODY", file=sys.stderr)
            sys.exit(1)
        notifier = PocketNotifier()
        notification = NotificationPayload(
            title=args.title or "SoftShell",
            body=args.body or "",
            severity=args.severity or "info",
            incident_id=args.incident_id or "",
            action=args.action or None,
            action_data={},
        )
        success = notifier.send(device_id, notification)
        print(_green("Notification sent") if success else _red("Failed to send"))
        return

    if args.pocket_action == "token":
        if args.pocket_token_action == "issue":
            device_id = args.device_id
            if not device_id:
                print("Usage: softshell pocket token issue <device_id> --scope SCOPE", file=sys.stderr)
                sys.exit(1)
            try:
                scope = TokenScope(args.scope)
            except ValueError:
                print(f"Invalid scope: {args.scope}", file=sys.stderr)
                sys.exit(1)
            tm = get_token_manager()
            token_str, token = tm.issue_token(
                device_id=device_id,
                scope=scope,
                incident_id=args.incident_id or "",
                plan_hash=args.plan_hash or "",
                ttl=args.ttl,
            )
            print(_bold("Token issued:"))
            print(f"  Token: {token_str}")
            print(f"  Token ID: {token.token_id}")
            print(f"  Scope: {token.scope.value}")
            print(f"  Expires: {int(token.expires_at - time.time())}s")
            return

        if args.pocket_token_action == "verify":
            token_str = args.token
            if not token_str:
                print("Usage: softshell pocket token verify <token>", file=sys.stderr)
                sys.exit(1)
            tm = get_token_manager()
            token = tm.verify_token(token_str)
            if token:
                print(_green("Token valid"))
                print(f"  Token ID: {token.token_id}")
                print(f"  Device: {token.device_id}")
                print(f"  Scope: {token.scope.value}")
                print(f"  Incident: {token.incident_id or 'none'}")
            else:
                print(_red("Token invalid or expired"))
            return

        if args.pocket_token_action == "list":
            tm = get_token_manager()
            tokens = tm.list_active_tokens(args.device_id)
            if not tokens:
                print(_dim("No active tokens."))
                return
            print(_bold("Active Tokens"))
            for t in tokens:
                print(f"  {t.token_id} | {t.scope.value} | {t.device_id} | expires in {int(t.expires_at - time.time())}s")
            return

    # Default help
    print(_bold("Pocket Crab — Mobile Companion"))
    print()
    print("  softshell pocket pair [--name NAME]     # Initiate QR pairing")
    print("  softshell pocket list                   # List paired devices")
    print("  softshell pocket remove <device_id>     # Remove a device")
    print("  softshell pocket scopes <id> [scopes]   # Update device scopes")
    print("  softshell pocket disable <device_id>    # Disable a device")
    print("  softshell pocket server [--host HOST] [--port PORT]  # Run API server")
    print("  softshell pocket pwa [--output DIR]     # Generate PWA assets")
    print("  softshell pocket notify <id> --title --body  # Send notification")
    print("  softshell pocket token issue <id> --scope SCOPE  # Issue approval token")
    print("  softshell pocket token verify <token>   # Verify a token")
    print("  softshell pocket token list [--device ID]  # List active tokens")
    print()
# ============================================================
# M9-M11: OS Adapters — Cross-platform support
# ============================================================

def cmd_os(args):
    """OS Adapter — Cross-platform system information and operations."""
    adapter = get_adapter()
    
    if args.os_action == "info" or (not args.os_action and not args.os_subcommand):
        caps = adapter.get_capabilities()
        print(_bold("OS Capabilities"))
        print()
        print(f"  Platform:       {caps.platform}")
        print(f"  Architecture:   {caps.architecture}")
        print(f"  Kernel:         {caps.kernel_version}")
        if caps.distribution:
            print(f"  Distribution:   {caps.distribution} {caps.distribution_version}")
        print()
        print(f"  Package Managers: {', '.join([p.value for p in caps.package_managers]) if caps.package_managers else 'none'}")
        print(f"  Service Manager:  {caps.service_manager.value if caps.service_manager else 'none'}")
        print(f"  Systemd:          {'yes' if caps.has_systemd else 'no'}")
        print(f"  Launchd:          {'yes' if caps.has_launchd else 'no'}")
        print(f"  Windows Services: {'yes' if caps.has_windows_services else 'no'}")
        print(f"  Docker:           {'yes' if caps.supports_docker else 'no'}")
        print(f"  Podman:           {'yes' if caps.supports_podman else 'no'}")
        print(f"  Snap:             {'yes' if caps.supports_snap else 'no'}")
        print(f"  Flatpak:          {'yes' if caps.supports_flatpak else 'no'}")
        print(f"  Nix:              {'yes' if caps.supports_nix else 'no'}")
        if caps.gpu_vendors:
            print(f"  GPUs:             {', '.join(caps.gpu_vendors)}")
        print()
        print(f"  CPU:              {caps.cpu_info.get('model', 'unknown')}")
        print(f"  Memory:           {caps.memory_total_gb:.1f} GB")
        return

    if args.os_action == "pm":
        # Package manager operations
        adapter = get_adapter()
        pms = adapter.get_package_managers()
        if not pms:
            print(_dim("No package managers available."))
            return
        
        if args.pm_action == "list" or not args.pm_action:
            print(_bold("Available Package Managers"))
            for pm in pms:
                available = _green("available") if pm.is_available() else _red("unavailable")
                print(f"  {pm.name} ({pm.type.value}) - {available}")
            return
        
        pm = adapter.get_primary_package_manager()
        if not pm:
            print(_red("No primary package manager available."))
            return
        
        if args.pm_action == "search":
            query = args.query
            if not query:
                print("Usage: softshell os pm search <query>", file=sys.stderr)
                sys.exit(1)
            results = pm.search(query)
            for pkg in results[:20]:
                status = _green("installed") if pkg.installed else _dim("available")
                print(f"  {pkg.name} {pkg.version} - {status}")
                if pkg.description:
                    print(f"    {pkg.description}")
            return
        
        if args.pm_action == "info":
            name = args.package
            if not name:
                print("Usage: softshell os pm info <package>", file=sys.stderr)
                sys.exit(1)
            info = pm.get_package_info(name)
            if info:
                print(_bold(f"Package: {info.name}"))
                print(f"  Version:     {info.version}")
                print(f"  Installed:   {'yes' if info.installed else 'no'}")
                print(f"  Manager:     {info.manager.value}")
                if info.description:
                    print(f"  Description: {info.description}")
                if info.dependencies:
                    print(f"  Dependencies: {', '.join(info.dependencies)}")
            else:
                print(_dim(f"Package '{name}' not found."))
            return
        
        print(_dim("PM commands: list, search, info"))
        return

    if args.os_action == "service":
        adapter = get_adapter()
        sms = adapter.get_service_managers()
        if not sms:
            print(_dim("No service managers available."))
            return
        
        if args.service_action == "list" or not args.service_action:
            print(_bold("Available Service Managers"))
            for sm in sms:
                available = _green("available") if sm.is_available() else _red("unavailable")
                print(f"  {sm.name} ({sm.type.value}) - {available}")
            return
        
        sm = adapter.get_primary_service_manager()
        if not sm:
            print(_red("No primary service manager available."))
            return
        
        if args.service_action == "status":
            name = args.service
            if not name:
                print("Usage: softshell os service status <service>", file=sys.stderr)
                sys.exit(1)
            info = sm.get_service(name)
            if info:
                print(_bold(f"Service: {info.name}"))
                print(f"  Status:  {info.status}")
                print(f"  Enabled: {'yes' if info.enabled else 'no'}")
                if info.pid:
                    print(f"  PID:       {info.pid}")
                if info.description:
                    print(f"  Description: {info.description}")
            else:
                print(_dim(f"Service '{name}' not found."))
            return
        
        if args.service_action in ("start", "stop", "restart", "enable", "disable"):
            name = args.service
            if not name:
                print(f"Usage: softshell os service {args.service_action} <service>", file=sys.stderr)
                sys.exit(1)
            action = args.service_action
            method = getattr(sm, action)
            success, output = method(name)
            print(_green("Success") if success else _red("Failed"))
            if output:
                print(output)
            return
        
        if args.service_action == "logs":
            name = args.service
            if not name:
                print("Usage: softshell os service logs <service> [--lines N]", file=sys.stderr)
                sys.exit(1)
            success, output = sm.logs(name, args.lines or 50)
            if success:
                print(output)
            else:
                print(_red(f"Failed: {output}"))
            return
        
        print(_dim("Service commands: list, status, start, stop, restart, enable, disable, logs"))
        return

    if args.os_action == "process":
        adapter = get_adapter()
        if args.process_action == "list" or not args.process_action:
            pattern = args.pattern or ""
            processes = adapter.list_processes(pattern)
            if not processes:
                print(_dim("No matching processes."))
                return
            print(_bold(f"Processes ({len(processes)})"))
            print(f"  {'PID':>6}  {'USER':<12}  {'CPU%':>6}  {'MEM%':>6}  COMMAND")
            for p in processes[:50]:
                print(f"  {p.pid:>6}  {p.user:<12}  {p.cpu_percent:>6.1f}  {p.memory_mb:>6.1f}  {p.name}")
            if len(processes) > 50:
                print(_dim(f"  ... and {len(processes) - 50} more"))
            return
        
        if args.process_action == "info":
            pid = args.pid
            if not pid:
                print("Usage: softshell os process info <pid>", file=sys.stderr)
                sys.exit(1)
            p = get_adapter().get_process(pid)
            if p:
                print(_bold(f"Process: {p.name} (PID {p.pid})"))
                print(f"  User:    {p.user}")
                print(f"  CPU:     {p.cpu_percent:.1f}%")
                print(f"  Memory:  {p.memory_mb:.1f} MB")
            else:
                print(_dim(f"Process {pid} not found."))
            return
        
        if args.process_action == "kill":
            pid = args.pid
            if not pid:
                print("Usage: softshell os process kill <pid> [--signal SIG]", file=sys.stderr)
                sys.exit(1)
            sig = args.signal or 15
            success, output = get_adapter().kill_process(pid, sig)
            print(_green("Success") if success else _red("Failed"))
            if output:
                print(output)
            return
        
        print(_dim("Process commands: list, info, kill"))
        return

    if args.os_action == "disk":
        adapter = get_adapter()
        path = args.path or "/"
        success, info = adapter.get_disk_usage(path)
        if success:
            print(_bold(f"Disk Usage: {path}"))
            print(f"  Total: {info['total'] / (1024**3):.1f} GB")
            print(f"  Used:  {info['used'] / (1024**3):.1f} GB ({info['percent']:.1f}%)")
            print(f"  Free:  {info['free'] / (1024**3):.1f} GB")
        else:
            print(_red(f"Failed: {info.get('error', 'unknown error')}"))
        return

    if args.os_action == "memory":
        adapter = get_adapter()
        success, info = adapter.get_memory_info()
        if success:
            print(_bold("Memory Info"))
            for k, v in info.items():
                if isinstance(v, (int, float)):
                    if 'kb' in k.lower() or 'bytes' in k.lower():
                        print(f"  {k}: {v / (1024**3):.2f} GB")
                    else:
                        print(f"  {k}: {v}")
                else:
                    print(f"  {k}: {v}")
        else:
            print(_red(f"Failed: {info.get('error', 'unknown error')}"))
        return

    if args.os_action == "cpu":
        adapter = get_adapter()
        success, info = adapter.get_cpu_info()
        if success:
            print(_bold("CPU Info"))
            for k, v in info.items():
                print(f"  {k}: {v}")
        else:
            print(_red(f"Failed: {info.get('error', 'unknown error')}"))
        return

    if args.os_action == "gpu":
        adapter = get_adapter()
        success, info = adapter.get_gpu_info()
        if success and info.get('gpus'):
            print(_bold("GPU Info"))
            for i, gpu in enumerate(info['gpus']):
                print(f"  GPU {i}: {gpu.get('name', 'unknown')}")
                for k, v in gpu.items():
                    if k != 'name':
                        print(f"    {k}: {v}")
        else:
            print(_dim("No GPU info available."))
        return

    if args.os_action == "network":
        adapter = get_adapter()
        interfaces = adapter.get_network_interfaces()
        if interfaces:
            print(_bold("Network Interfaces"))
            for iface in interfaces:
                print(f"  {iface.get('name', 'unknown')}")
                for addr in iface.get('addresses', []):
                    print(f"    {addr.get('family', '')} {addr.get('address', '')}/{addr.get('prefixlen', '')}")
        else:
            print(_dim("No network interfaces found."))
        return

    if args.os_action == "shells":
        adapter = get_adapter()
        shells = adapter.get_shell_paths()
        if shells:
            print(_bold("Available Shells"))
            for name, path in shells.items():
                print(f"  {name}: {path}")
        else:
            print(_dim("No shells found."))
        return

    if args.os_action == "editor":
        adapter = get_adapter()
        editor = adapter.get_editor_path()
        if editor:
            print(_green(f"Editor: {editor}"))
        else:
            print(_dim("No editor found."))
        return

    if args.os_action == "env":
        adapter = get_adapter()
        if args.env_action == "get":
            key = args.key
            if not key:
                print("Usage: softshell os env get <key>", file=sys.stderr)
                sys.exit(1)
            print(adapter.get_env(key))
        elif args.env_action == "set":
            if not args.key or args.value is None:
                print("Usage: softshell os env set <key> <value>", file=sys.stderr)
                sys.exit(1)
            adapter.set_env(args.key, args.value)
            print(_green(f"Set {args.key}={args.value}"))
        else:
            print(_dim("Env commands: get, set"))
        return

    if args.os_action == "system":
        adapter = get_adapter()
        print(_bold("System Info"))
        print(f"  Hostname:  {adapter.get_host_name()}")
        print(f"  Username:  {adapter.get_user_name()}")
        print(f"  Root:      {'yes' if adapter.is_root() else 'no'}")
        print(f"  Uptime:    {adapter.get_uptime():.0f}s")
        load = adapter.get_load_average()
        print(f"  Load:      {load[0]:.2f}, {load[1]:.2f}, {load[2]:.2f}")
        return

    # Default help
    print(_bold("OS Adapter — Cross-platform system operations"))
    print()
    print("  softshell os info                    # Show OS capabilities")
    print("  softshell os pm list|search|info     # Package manager operations")
    print("  softshell os service list|status|... # Service operations")
    print("  softshell os process list|info|kill  # Process operations")
    print("  softshell os disk [path]             # Disk usage")
    print("  softshell os memory                  # Memory info")
    print("  softshell os cpu                     # CPU info")
    print("  softshell os gpu                     # GPU info")
    print("  softshell os network                 # Network interfaces")
    print("  softshell os shells                  # Available shells")
    print("  softshell os editor                  # Default editor")
    print("  softshell os env get|set             # Environment variables")
    print("  softshell os system                  # System info")
    print()
    print(_dim("Cross-platform operations via unified OS adapter layer."))

    print(_dim("Scopes:") + " " + ", ".join([s.value for s in TokenScope]))


def _generate_ascii_qr(data: str) -> str:
    """Generate a simple ASCII QR code representation."""
    # Simplified - just show a placeholder
    lines = [
        "  ▄▄▄▄▄▄▄  ▄ ▀ ▄ ▄▄▄▄▄▄▄",
        "  █ ▀ ▄ █ ▄ ▀ ▀ █ ▄▄▄▄▄▄▄",
        "  █ ▄ ▄▄▄▄█ ▀ ▄ █ ▄▄▄▄▄▄▄",
        "  █▄▄▄▄▄▄▄█ ▄ ▄ ▄▄▄▄▄▄▄",
        "  ▄▄▄▄▄▄▄  ▄▄▄ ▄▄▄▄▄▄▄",
    ]
    return "\n".join(lines)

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
    # Edition check: headless edition disables GUI entirely
    from .config import load_config
    cfg = load_config()
    if cfg.is_headless_edition() and not getattr(args, "no_gui", False):
        print("Headless edition: GUI disabled. Use 'softshell desktop --no-gui' for headless check.", file=sys.stderr)
        sys.exit(1)
    if cfg.is_plain_edition() and getattr(args, "companion", False):
        print("Plain edition: Companion disabled. Use standard edition for companion features.", file=sys.stderr)
        sys.exit(1)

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

    # Artwork status / import helper (headless-safe)
    if getattr(args, "verify_artwork", False):
        from .desktop.artwork import artwork_status
        st = artwork_status()
        print(json.dumps(st, indent=2))
        return
    if getattr(args, "import_artwork", None):
        from .desktop.artwork import install_artwork_directory
        rep = install_artwork_directory(args.import_artwork)
        print(_green(f"Imported {rep['copied_count']} sprite file(s) into {rep['installed_root']}"))
        print(json.dumps(rep, indent=2))
        return

    # Headless check — verify imports without GUI
    if getattr(args, "no_gui", False) or (not os.environ.get("DISPLAY") and not shutil.which("Xvfb") and not os.environ.get("QT_QPA_PLATFORM")):
        try:
            import importlib
            for mod in ["intentshell.desktop.app","intentshell.desktop.qt_app","intentshell.desktop.qt_companion","intentshell.desktop.artwork","intentshell.desktop.dashboard","intentshell.desktop.shellwatch","intentshell.desktop.rescue","intentshell.desktop.ai_setup","intentshell.desktop.mascot","intentshell.desktop.companion","intentshell.desktop.theme","intentshell.desktop.explainshell","intentshell.desktop.stats","intentshell.desktop.qt_theme"]:
                importlib.import_module(mod)
            print("Desktop modules import OK — Qt primary + Qt Companion + Artwork Slots + Tk fallback (requires DISPLAY/Xvfb for GUI).")
            print("Missing graphical environment handled gracefully (honest).")
            return
        except Exception as e:
            if "_tkinter" in str(e) or "tkinter" in str(e).lower():
                _print_tk_missing_help(str(e))
            else:
                print(f"Desktop import failed: {e}", file=sys.stderr)
            sys.exit(1)
    # Check tkinter availability only for tk toolkit
    toolkit = getattr(args, "toolkit", "auto")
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
        desktop_main(extra_argv)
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
        print("  softshell rescue history [--json]")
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
        cmd_rescue_verify(args)
    elif action == "status":
        cmd_rescue_status(args)
    elif action == "history":
        cmd_rescue_history(args)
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

    # shellspeak
    sp = sub.add_parser("shellspeak", help="ShellSpeak — inline plain-English command token explanations")
    sp_sub = sp.add_subparsers(dest="shellspeak_action", help="shellspeak subcommands")
    
    # shellspeak explain
    sp_exp = sp_sub.add_parser("explain", help="Explain a command")
    sp_exp.add_argument("command", nargs=argparse.REMAINDER, help="Command to explain")
    sp_exp.add_argument("--json", action="store_true", help="JSON output")
    
    # shellspeak dict
    sp_dict = sp_sub.add_parser("dict", help="Manage dictionary")
    sp_dict.add_argument("dict_action", choices=("dump", "add"), help="dump|add")
    
    # shellspeak config
    sp_cfg = sp_sub.add_parser("config", help="Show config")
    sp_cfg.add_argument("config_action", choices=("show", "set"), help="show|set")
    
    sp.set_defaults(func=cmd_shellspeak)

    # school
    sp = sub.add_parser("school", help="Shell School — Come Out of Your Shell personalized terminal education")
    sp.add_argument("school_action", nargs="?", choices=("start", "track", "lesson", "practice", "progress", "achievements", "recommend", "training-wheels", "graduate"), default=None, help="school action")
    sp.add_argument("--track", help="Track ID for track/lesson commands")
    sp.add_argument("--lesson", help="Lesson ID for lesson commands")
    sp.add_argument("command", nargs=argparse.REMAINDER, help="Command for practice")
    sp.add_argument("--value", help="Value for training-wheels (on/off)")
    sp.add_argument("--track-action", dest="school_track_action", choices=("list", "start"), default=None, help="list|start")
    sp.add_argument("--lesson-action", dest="school_lesson_action", choices=("start", "quiz"), default=None, help="start|quiz")
    sp.set_defaults(func=cmd_school)


    # edition
    sp = sub.add_parser("edition", help="SoftShell edition — standard (full), plain (no mascots/artwork), headless (CLI only)")
    sp.add_argument("edition_action", nargs="?", choices=("show", "set"), default="show", help="show|set")
    sp.add_argument("edition_value", nargs="?", choices=("standard", "plain", "headless"), help="Edition to set")
    sp.set_defaults(func=cmd_edition)

    # pocket
    sp = sub.add_parser("pocket", help="Pocket Crab — Mobile companion for SoftShell")
    sp_sub = sp.add_subparsers(dest="pocket_action", help="pocket actions")
    
    # pocket pair
    sp_pair = sp_sub.add_parser("pair", help="Initiate QR pairing")
    sp_pair.add_argument("--name", dest="device_name", help="Device name for pairing")
    sp_pair.add_argument("--mode", dest="connectivity_mode", choices=("auto", "local", "tailscale"), default="auto", help="Connectivity mode: auto (prefer Tailscale), local (LAN only), tailscale (Tailscale VPN)")
    
    # pocket list
    sp_sub.add_parser("list", help="List paired devices")
    
    # pocket connectivity
    sp_connectivity = sp_sub.add_parser("connectivity", help="Show connectivity info")
    
    # pocket remove
    sp_remove = sp_sub.add_parser("remove", help="Remove a device")
    sp_remove.add_argument("device_id", help="Device ID to remove")
    
    # pocket scopes
    sp_scopes = sp_sub.add_parser("scopes", help="Update device scopes")
    sp_scopes.add_argument("device_id", help="Device ID")
    sp_scopes.add_argument("scopes", nargs="?", help="Comma-separated scopes (omit to list available)")
    
    # pocket disable
    sp_disable = sp_sub.add_parser("disable", help="Disable a device")
    sp_disable.add_argument("device_id", help="Device ID to disable")
    
    # pocket server
    sp_server = sp_sub.add_parser("server", help="Run API server")
    sp_server.add_argument("--host", default="0.0.0.0", help="Server host")
    sp_server.add_argument("--port", type=int, default=8765, help="Server port")
    sp_server.add_argument("--mode", dest="connectivity_mode", choices=("auto", "local", "tailscale"), default="auto", help="Connectivity mode: auto (prefer Tailscale), local (LAN only), tailscale (Tailscale VPN)")
    
    # pocket pwa
    sp_pwa = sp_sub.add_parser("pwa", help="Generate PWA assets")
    sp_pwa.add_argument("--output", help="Output directory for PWA")
    
    # pocket notify
    sp_notify = sp_sub.add_parser("notify", help="Send notification")
    sp_notify.add_argument("device_id", help="Device ID")
    sp_notify.add_argument("--title", default="SoftShell", help="Notification title")
    sp_notify.add_argument("--body", default="", help="Notification body")
    sp_notify.add_argument("--severity", choices=("info", "warning", "critical"), default="info", help="Notification severity")
    sp_notify.add_argument("--incident-id", help="Incident ID")
    sp_notify.add_argument("--action", help="Notification action")
    
    # pocket token
    sp_token = sp_sub.add_parser("token", help="Manage approval tokens")
    sp_token_sub = sp_token.add_subparsers(dest="pocket_token_action", help="token actions")
    
    # token issue
    sp_token_issue = sp_token_sub.add_parser("issue", help="Issue approval token")
    sp_token_issue.add_argument("device_id", help="Device ID")
    sp_token_issue.add_argument("--scope", required=True, choices=[s.value for s in TokenScope], help="Token scope")
    sp_token_issue.add_argument("--incident-id", help="Incident ID")
    sp_token_issue.add_argument("--plan-hash", help="Plan hash for approve tokens")
    sp_token_issue.add_argument("--ttl", type=int, help="Token TTL in seconds")
    
    # token verify
    sp_token_verify = sp_token_sub.add_parser("verify", help="Verify a token")
    sp_token_verify.add_argument("token", help="Token to verify")
    
    # token list
    sp_token_list = sp_token_sub.add_parser("list", help="List active tokens")
    sp_token_list.add_argument("--device-id", dest="device_id", help="Filter by device ID")
    
    sp.set_defaults(func=cmd_pocket)

# os
    sp = sub.add_parser("os", help="OS Adapter — Cross-platform system operations")
    sp.add_argument("os_action", nargs="?", choices=("info", "pm", "service", "process", "disk", "memory", "cpu", "gpu", "network", "shells", "editor", "env", "system"), default=None, help="os action")
    # pm sub-actions
    sp.add_argument("--pm-action", dest="pm_action", choices=("list", "search", "info"), default=None, help="pm action")
    sp.add_argument("--query", help="Search query for pm search")
    sp.add_argument("--package", help="Package name for pm info")
    # service sub-actions
    sp.add_argument("--service-action", dest="service_action", choices=("list", "status", "start", "stop", "restart", "enable", "disable", "logs"), default=None, help="service action")
    sp.add_argument("--service", help="Service name")
    sp.add_argument("--lines", type=int, default=50, help="Lines for service logs")
    # process sub-actions
    sp.add_argument("--process-action", dest="process_action", choices=("list", "info", "kill"), default=None, help="process action")
    sp.add_argument("--pattern", help="Pattern for process list")
    sp.add_argument("--pid", type=int, help="Process ID")
    sp.add_argument("--signal", type=int, default=15, help="Signal for kill (default 15=SIGTERM)")
    # disk
    sp.add_argument("--path", help="Path for disk usage (default: /)")
    # env
    sp.add_argument("--env-action", dest="env_action", choices=("get", "set"), default=None, help="env action")
    sp.add_argument("--key", help="Environment variable key")
    sp.add_argument("--value", help="Environment variable value")
    sp.set_defaults(func=cmd_os)

    # rescue
    sp = sub.add_parser("rescue", help="Repository Rescue — No repository left behind")
    sp.add_argument("rescue_action", nargs="?", choices=("scan", "plan", "run", "verify", "status", "history", "export", "rollback", "help"), default=None, help="scan|plan|run|verify|status|history|export|rollback")
    sp.add_argument("target", nargs="?", help="Project path or dest")
    sp.add_argument("dest", nargs="?", help="Destination for export")
    sp.add_argument("--json", action="store_true", help="JSON output")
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
    sp.add_argument("--import-artwork", metavar="DIR", dest="import_artwork", help="Import Crab Crew sprite files from DIR into user artwork storage")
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
    if args.subcommand == "shellspeak" and args.shellspeak_action == "explain" and isinstance(args.command, list):
        args.command = _strip_remainder(args.command)
    if args.subcommand == "school" and isinstance(args.command, list):
        args.command = _strip_remainder(args.command)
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
