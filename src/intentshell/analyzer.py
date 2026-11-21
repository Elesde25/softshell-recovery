"""Analyzer — orchestrates deterministic rules, learned rules, and AI.

Single entry point for both pre-execution (command-not-found) and
post-error (failed command) analysis.  All shell helpers call this
through `python3 -m intentshell analyze ...` or the library function
:func:`analyze`.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

from .config import Config, load_config
from .context import Context
from .parser import parse
from .risk import Risk, assess_command
from .rules.base import AnalysisContext, Correction, iter_rules

# Lazy imports to avoid circular dependencies
# rules are imported for side-effect (registration)
import importlib as _importlib  # noqa: F401

__all__ = ["AnalyzeResult", "analyze", "decide_action", "Action"]


class Action:
    """What the shell integration should do with a correction."""
    IGNORE = "ignore"       # no correction / not confident
    SUGGEST = "suggest"     # show one-key approval UI
    AUTO = "auto"           # safe to apply immediately (smart mode)
    EXPLAIN = "explain"     # observe mode: explain only, no proposal
    CRAB_PROMPT = "crab_prompt"  # optional: "Do you need a crab?" for unhandled errors


@dataclass
class AnalyzeResult:
    original: str
    mode: str
    rc: int | None
    correction: Correction | None = None
    learned_match: tuple[str, dict] | None = None
    ai_used: bool = False
    ai_diagnosis: str | None = None
    action: str = Action.IGNORE
    reason: str = ""


def _load_rules():
    """Ensure all rule modules are imported (they register on import)."""
    # Already imported via intentshell.rules.__init__ if present,
    # otherwise import explicitly.
    try:
        import intentshell.rules  # noqa: F401
    except Exception:
        pass
    for mod in ("paths", "executables", "typos", "archives", "packages",
                "git_rules", "compat", "posterror"):
        try:
            _importlib.import_module(f"intentshell.rules.{mod}")
        except Exception:
            pass


_load_rules()


def _best_correction(corrections: list[Correction]) -> Correction | None:
    if not corrections:
        return None
    # Highest confidence wins; tie-break by registry order (earlier = higher priority)
    # iter_rules already is in registry order, so max by confidence then -index
    # We preserve registry order as tie-break: first registered wins.
    from .rules.base import RULES
    order = {r.id: i for i, r in enumerate(RULES)}
    def key(c: Correction):
        return (c.confidence, -order.get(c.rule_id, 999))
    return max(corrections, key=key)


def _collect_deterministic(ac: AnalysisContext) -> list[Correction]:
    out: list[Correction] = []
    for rule in iter_rules(ac.mode):
        try:
            c = rule.find(ac)
        except Exception:
            continue
        if c is not None:
            # never propose destructive at post-error without explicit confirmation;
            # filter here only for pre-mode destructive proposals
            if ac.mode == "pre" and c.risk == Risk.DESTRUCTIVE:
                continue
            # sanity: corrected must differ
            if c.corrected.strip() == ac.parsed.original.strip():
                continue
            # sanity: corrected must not be empty
            if not c.corrected.strip():
                continue
            out.append(c)
    return out


def decide_action(correction: Correction | None, cfg: Config) -> tuple[str, str]:
    """Map a correction + config to an (Action, reason)."""
    if correction is None:
        return Action.IGNORE, "no correction"
    if cfg.is_disabled():
        return Action.IGNORE, "disabled"
    if cfg.autonomy == "observe":
        return Action.EXPLAIN, "observe mode"

    policy = cfg.category_policy(correction.category)
    if policy == "deny":
        return Action.EXPLAIN, f"category {correction.category} is denied"
    if policy == "ask":
        return Action.SUGGEST, f"category {correction.category} requires confirmation"

    # policy == "auto"
    # never auto-apply medium+ without high confidence
    if correction.risk in (Risk.HIGH, Risk.DESTRUCTIVE):
        return Action.SUGGEST, f"risk is {correction.risk.name.lower()}"
    if correction.risk == Risk.MEDIUM and correction.confidence < cfg.smart_confidence_threshold:
        return Action.SUGGEST, f"confidence {correction.confidence:.2f} below threshold"
    if correction.confidence < 0.6:
        return Action.SUGGEST, f"low confidence {correction.confidence:.2f}"
    return Action.AUTO, "auto-applied"


def _try_learned(line: str, cfg: Config, ctx: Context) -> tuple[str | None, dict | None]:
    if not cfg.learning_enabled:
        return None, None
    try:
        from .learning import LearningStore
        store = LearningStore()
        result = store.match_learned(line)
        store.close()
        if result:
            corrected, rule = result
            return corrected, rule
    except Exception:
        pass
    return None, None


def _try_ai(line: str, ac: AnalysisContext, cfg: Config, ctx: Context) -> Correction | None:
    if not cfg.ai.enabled:
        return None
    try:
        from .ai.providers import get_provider, redact
        provider = get_provider(cfg.ai)
        if provider is None:
            return None
        # Build redacted payload
        home = os.path.expanduser("~")
        payload = {
            "command": redact(line, home),
            "exit_code": ac.rc,
            "mode": ac.mode,
            "cwd": redact(ctx.cwd, home),
            "cwd_files": ctx.cwd_files()[:30],
            "os": ctx.os_release().get("PRETTY_NAME", ""),
            "package_manager": ctx.package_manager(),
            "project_type": ctx.project_type(),
            "git": ctx.git_info() if ctx.git_info().get("is_repo") else None,
            "shell": ac.shell,
        }
        # add port owner if relevant
        m = re.search(r":(\d{3,5})\b", line)
        if m:
            try:
                port = int(m.group(1))
                owner = ctx.port_owner(port)
                if owner:
                    payload["port_owner"] = owner
            except (ValueError, AttributeError):
                pass
        resp = provider.diagnose(payload)
        if resp is None or not resp.corrected_command:
            return None
        # validate: corrected must differ
        if resp.corrected_command.strip() == line.strip():
            return None
        # risk already re-assessed inside provider; reject destructive
        if resp.risk == Risk.DESTRUCTIVE:
            return None
        return Correction(
            corrected=resp.corrected_command,
            explanation=resp.explanation or resp.diagnosis or "AI suggestion.",
            confidence=max(0.0, min(1.0, resp.confidence * 0.9)),  # discount AI vs deterministic
            risk=resp.risk,
            category="ai",
            rule_id="ai",
        )
    except Exception:
        return None


def analyze(line: str, mode: str = "pre", rc: int | None = None,
            ctx: Context | None = None, cfg: Config | None = None,
            shell: str = "bash") -> AnalyzeResult:
    """Analyze a command line and return the best correction (if any)."""
    if ctx is None:
        ctx = Context()
    if cfg is None:
        cfg = load_config()

    parsed = parse(line)
    ac = AnalysisContext(parsed=parsed, ctx=ctx, mode=mode, rc=rc, shell=shell)
    result = AnalyzeResult(original=line, mode=mode, rc=rc)

    # 1. Learned rules (highest priority when they match)
    learned_corrected, learned_rule = _try_learned(line, cfg, ctx)
    if learned_corrected is not None:
        # Check category policy even for learned rules
        cat = learned_rule.get("category", "path") if learned_rule else "path"
        # synthesize a correction for decision purposes
        result.learned_match = (learned_corrected, learned_rule)
        # Map learned rule to risk via assess_command
        risk = assess_command(learned_corrected)
        corr = Correction(
            corrected=learned_corrected,
            explanation=f"Learned: {learned_rule.get('note', '')}" if learned_rule else "Learned correction.",
            confidence=0.9,
            risk=risk,
            category=cat,
            rule_id=f"learned:{learned_rule.get('id', '')}" if learned_rule else "learned",
        )
        result.correction = corr
        result.action, result.reason = decide_action(corr, cfg)
        return result

    # 2. Deterministic rules
    candidates = _collect_deterministic(ac)
    best = _best_correction(candidates)

    # 3. AI fallback (only when no high-confidence deterministic hit, or in post mode)
    if best is None or (cfg.ai.enabled and best.confidence < 0.75 and mode in ("post", "nl")):
        ai_corr = _try_ai(line, ac, cfg, ctx)
        if ai_corr is not None:
            # prefer deterministic if it's higher confidence and same risk tier
            if best is None or ai_corr.confidence > best.confidence:
                best = ai_corr
                result.ai_used = True
                if best.explanation:
                    result.ai_diagnosis = best.explanation

    if best is None:
        # Optional contextual prompt for unhandled errors: "Do you need a crab?"
        if cfg.crab_prompt and mode == "post" and rc is not None and rc != 0:
            result.action = Action.CRAB_PROMPT
            result.reason = "unhandled error — crab prompt enabled"
            # Offer help rather than command correction
            result.correction = Correction(
                corrected=f"softshell explain \"{line}\"",
                explanation="Do you need a crab? 🦀 — I can help explain that error",
                confidence=0.5,
                risk=Risk.SAFE,
                category="diagnostic",
                rule_id="crab_prompt",
            )
        return result

    result.correction = best
    result.action, result.reason = decide_action(best, cfg)
    # Destructive corrections are always suggest, never auto
    if best.risk == Risk.DESTRUCTIVE:
        result.action = Action.SUGGEST
    return result


# Backwards compat alias
analyze_command = analyze
