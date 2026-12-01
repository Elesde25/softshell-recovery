"""Configuration management for IntentShell.

Config lives at $XDG_CONFIG_HOME/intentshell/config.toml (default
~/.config/intentshell/config.toml).  Reading uses tomllib when available
(Python 3.11+) and falls back to a small TOML-subset parser so the package
works on older interpreters with zero dependencies.  Writing always uses
our own serializer for the known schema.

Environment overrides (applied after the file):
    INTENTSHELL_DISABLE=1        disable all interception
    INTENTSHELL_AUTONOMY=MODE    observe|suggest|smart|custom
    INTENTSHELL_QUIET=1          quiet mode
    INTENTSHELL_AI_ENABLED=1     enable AI layer
    INTENTSHELL_AI_PROVIDER=NAME ollama|openai|lmstudio|llama.cpp|lemonade
    INTENTSHELL_AI_MODEL=NAME    model name
    INTENTSHELL_AI_URL=URL       endpoint base URL
    INTENTSHELL_AI_API_KEY=KEY   API key (never written to disk by us)
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "Config", "AIConfig", "load_config", "save_config", "config_path",
    "data_dir", "config_dir", "disabled_flag_path", "DEFAULT_CONFIG_TEXT",
    "AUTONOMY_MODES", "CATEGORIES",
]

AUTONOMY_MODES = ("observe", "suggest", "smart", "custom")

# Correction categories and their default policy in "smart" mode.
# Policy values: auto | ask | deny
CATEGORIES = (
    "path", "typo", "permissions", "package", "interpreter", "archive",
    "git", "node", "env", "compat", "privilege", "process", "dependency",
    "diagnostic",
)

DEFAULT_POLICIES = {
    "path": "auto",
    "typo": "auto",
    "permissions": "auto",
    "package": "ask",
    "interpreter": "auto",
    "archive": "auto",
    "git": "ask",
    "node": "auto",
    "env": "auto",
    "compat": "auto",
    "privilege": "ask",
    "process": "ask",
    "dependency": "ask",
    "diagnostic": "auto",
}


def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "intentshell"


def data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "intentshell"


def config_path() -> Path:
    legacy = config_dir() / "config.toml"
    if legacy.exists():
        return legacy
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    rebrand = Path(base) / "softshell" / "config.toml"
    if rebrand.exists():
        return rebrand
    return legacy


def disabled_flag_path() -> Path:
    return config_dir() / "disabled"


@dataclass
class AIConfig:
    enabled: bool = False
    provider: str = "ollama"          # ollama|openai|lmstudio|llama.cpp|lemonade
    base_url: str = "http://localhost:11434"
    model: str = "llama3.1:8b"
    api_key_env: str = "OPENAI_API_KEY"   # env var holding the key (never stored)
    timeout: float = 10.0
    max_tokens: int = 800
    temperature: float = 0.1

    def api_key(self) -> str | None:
        if self.api_key_env:
            return os.environ.get(self.api_key_env) or None
        return None


MASCOTS = ("sebashian", "crabigail", "shellvis", "clawrence", "shelly")
INTENSITIES = ("sweet_supportive", "professional", "crabby", "extra_salty", "unhinged_crustacean")

EDITIONS = ("standard", "plain", "headless")
MASCOT_ALIASES = {
    "seb": "sebashian", "crab": "sebashian", "sebashian": "sebashian",
    "abby": "crabigail", "crabigail": "crabigail",
    "vis": "shellvis", "shellvis": "shellvis",
    "claw": "clawrence", "clawrence": "clawrence",
    "shelly": "shelly", "shell": "shelly", "shel": "shelly",
}

@dataclass
class CompanionConfig:
    enabled: bool = False            # desktop companion disabled by default (opt-in)
    reduced_motion: bool = False
    always_on_top: bool = False
    scale: float = 1.0               # companion window scale (0.75..1.5)
    x: int | None = None             # optional persisted desktop drag x-coordinate
    y: int | None = None             # optional persisted desktop drag y-coordinate

@dataclass

@dataclass
class EditionConfig:
    edition: str = "standard"        # standard | plain | headless

class EntranceConfig:
    enabled: bool = False            # disabled by default to preserve <2ms startup
    animated: bool = True            # animated vs static
    show_mascot: bool = True         # show mascot in entrance
    duration: float = 1.5            # animation duration in seconds (~1.5s preview default)
    blooper_enabled: bool = True     # allow rare Caffeinated Crustacean blooper on eligible Sebashian runs
    blooper_probability: float = 0.001  # default 0.1% (1 in 1,000) on eligible animated Sebashian entrances


@dataclass
class PersonalityConfig:
    mascot: str = "sebashian"        # sebashian|crabigail|shellvis|clawrence|shelly
    intensity: str = "crabby"        # sweet_supportive|professional|crabby|extra_salty|unhinged_crustacean (sweet first, default crabby)
    profanity: bool = False          # independently configurable - opt-in only
    enabled: bool = True             # false = same as professional, no quips


@dataclass
class Config:
    autonomy: str = "smart"
    preexec: bool = True            # pre-execution correction (zsh widget / bash CNFH)
    posterror: bool = True          # post-error recovery
    nl_fallback: bool = False       # natural-language fallback for unknown commands
    quiet: bool = False
    colors: bool = True
    verbosity: str = "normal"       # quiet | normal | verbose
    learning_enabled: bool = True
    audit_enabled: bool = True
    smart_confidence_threshold: float = 0.85
    permissions: dict = field(default_factory=lambda: dict(DEFAULT_POLICIES))
    ai: AIConfig = field(default_factory=AIConfig)
    edition: EditionConfig = field(default_factory=EditionConfig)
    personality: PersonalityConfig = field(default_factory=PersonalityConfig)
    entrance: EntranceConfig = field(default_factory=EntranceConfig)
    companion: CompanionConfig = field(default_factory=CompanionConfig)
    # The Crab Shack — redesigned onboarding/mascot selection experience
    crab_shack: bool = True           # enable The Crab Shack onboarding
    # Unhandled errors — optional prompt
    crab_prompt: bool = False         # "Do you need a crab?" prompt for unhandled errors

    # -- derived helpers -------------------------------------------------
    def is_disabled(self) -> bool:
        if os.environ.get("INTENTSHELL_DISABLE") in ("1", "true", "yes"):
            return True
        try:
            return disabled_flag_path().exists()
        except OSError:
            return False

    def category_policy(self, category: str) -> str:
        """Effective policy for a category under the current autonomy mode."""
        if self.autonomy == "observe":
            return "deny"
        if self.autonomy == "suggest":
            return "ask"
        # smart / custom
        return self.permissions.get(category, DEFAULT_POLICIES.get(category, "ask"))


# --------------------------------------------------------------------------
# TOML subset parsing (fallback when tomllib is unavailable)

    def is_standard_edition(self) -> bool:
        """Check if running in standard edition (full features)."""
        return self.edition.edition == "standard"

    def is_plain_edition(self) -> bool:
        """Check if running in plain edition (no mascots/artwork/companion)."""
        return self.edition.edition == "plain"

    def is_headless_edition(self) -> bool:
        """Check if running in headless edition (CLI only)."""
        return self.edition.edition == "headless"

    def edition_disables_mascots(self) -> bool:
        """Check if current edition disables mascot/personality features."""
        return self.edition.edition in ("plain", "headless")

    def edition_disables_gui(self) -> bool:
        """Check if current edition disables GUI features."""
        return self.edition.edition == "headless"

# --------------------------------------------------------------------------

def _parse_toml_subset(text: str) -> dict:
    """Parse the small TOML subset used by our config files.

    Supports: [section] headers, key = "string" | 'string' | true | false |
    integer | float | [array, of, strings].  Comments with #.
    """
    root: dict = {}
    current = root
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            name = line[1:-1].strip()
            current = root
            for part in name.split("."):
                current = current.setdefault(part.strip(), {})
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip().strip('"').strip("'")
        value = value.strip()
        # strip trailing comment (not inside quotes)
        if value and value[0] not in "\"'":
            value = value.split("#", 1)[0].strip()
        current[key] = _parse_toml_value(value)
    return root


def _parse_toml_value(value: str):
    if value.startswith('"') and value.endswith('"') and len(value) >= 2:
        return value[1:-1]
    if value.startswith("'") and value.endswith("'") and len(value) >= 2:
        return value[1:-1]
    low = value.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_parse_toml_value(v.strip()) for v in inner.split(",")]
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        pass
    return value


def _load_toml(path: Path) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        import tomllib
        return tomllib.loads(text)
    except ModuleNotFoundError:
        return _parse_toml_subset(text)
    except Exception:
        # Malformed TOML: fall back to the subset parser (best effort).
        try:
            return _parse_toml_subset(text)
        except Exception:
            return {}


def _as_bool(v, default: bool) -> bool:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    if isinstance(v, (int, float)):
        return bool(v)
    return default


def _as_float(v, default: float) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _as_int(v, default: int) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _apply_env_overrides(cfg: Config) -> Config:
    env = os.environ
    if env.get("INTENTSHELL_AUTONOMY") in AUTONOMY_MODES:
        cfg.autonomy = env["INTENTSHELL_AUTONOMY"]
    if env.get("INTENTSHELL_QUIET") in ("1", "true", "yes"):
        cfg.quiet = True
    if env.get("INTENTSHELL_AI_ENABLED") in ("1", "true", "yes"):
        cfg.ai.enabled = True
    if env.get("INTENTSHELL_AI_PROVIDER"):
        cfg.ai.provider = env["INTENTSHELL_AI_PROVIDER"]
    if env.get("INTENTSHELL_AI_MODEL"):
        cfg.ai.model = env["INTENTSHELL_AI_MODEL"]
    if env.get("INTENTSHELL_AI_URL"):
        cfg.ai.base_url = env["INTENTSHELL_AI_URL"]
    # Personality env overrides
    if env.get("SOFTSHELL_MASCOT") and env["SOFTSHELL_MASCOT"].lower() in MASCOT_ALIASES:
        cfg.personality.mascot = MASCOT_ALIASES[env["SOFTSHELL_MASCOT"].lower()]
    elif env.get("INTENTSHELL_MASCOT") and env["INTENTSHELL_MASCOT"].lower() in MASCOT_ALIASES:
        cfg.personality.mascot = MASCOT_ALIASES[env["INTENTSHELL_MASCOT"].lower()]
    if env.get("SOFTSHELL_INTENSITY") in INTENSITIES:
        cfg.personality.intensity = env["SOFTSHELL_INTENSITY"]
    if env.get("SOFTSHELL_PROFANITY") in ("1", "true", "yes", "0", "false", "no"):
        cfg.personality.profanity = env["SOFTSHELL_PROFANITY"] in ("1", "true", "yes")
    # Edition env override
    if env.get("SOFTSHELL_EDITION") in EDITIONS:
        cfg.edition.edition = env["SOFTSHELL_EDITION"]
    elif env.get("SOFTSHELL_PLAIN_UI") in ("1", "true", "yes"):
        cfg.edition.edition = "plain"
    elif env.get("SOFTSHELL_HEADLESS") in ("1", "true", "yes"):
        cfg.edition.edition = "headless"
    return cfg


def load_config(path: str | Path | None = None) -> Config:
    cfg = Config()
    p = Path(path) if path else config_path()
    try:
        if p.exists():
            data = _load_toml(p)
            if isinstance(data, dict):
                _merge(cfg, data)
    except Exception:
        pass  # never let config loading break the shell
    return _apply_env_overrides(cfg)


def _merge(cfg: Config, data: dict) -> None:
    if data.get("autonomy") in AUTONOMY_MODES:
        cfg.autonomy = data["autonomy"]
    for key in ("preexec", "posterror", "nl_fallback", "quiet", "colors",
                "learning_enabled", "audit_enabled"):
        if key in data:
            setattr(cfg, key, _as_bool(data[key], getattr(cfg, key)))
    if data.get("verbosity") in ("quiet", "normal", "verbose"):
        cfg.verbosity = data["verbosity"]
    if "smart_confidence_threshold" in data:
        cfg.smart_confidence_threshold = _as_float(
            data["smart_confidence_threshold"], cfg.smart_confidence_threshold)
    perms = data.get("permissions")
    if isinstance(perms, dict):
        for k, v in perms.items():
            if isinstance(v, str) and v in ("auto", "ask", "deny"):
                cfg.permissions[k] = v
    ai = data.get("ai")
    if isinstance(ai, dict):
        a = cfg.ai
        if "enabled" in ai:
            a.enabled = _as_bool(ai["enabled"], a.enabled)
        if isinstance(ai.get("provider"), str) and ai["provider"]:
            a.provider = ai["provider"]
        if isinstance(ai.get("base_url"), str) and ai["base_url"]:
            a.base_url = ai["base_url"]
        if isinstance(ai.get("model"), str) and ai["model"]:
            a.model = ai["model"]
        if isinstance(ai.get("api_key_env"), str):
            a.api_key_env = ai["api_key_env"]
        if "timeout" in ai:
            a.timeout = _as_float(ai["timeout"], a.timeout)
        if "max_tokens" in ai:
            a.max_tokens = _as_int(ai["max_tokens"], a.max_tokens)
        if "temperature" in ai:
            a.temperature = _as_float(ai["temperature"], a.temperature)
    # Personality (SoftShell) — keep backward compat with old [personality] section
    pers = data.get("personality") or data.get("softshell") or {}
    if isinstance(pers, dict):
        # Also handle nested [personality.mascot] flat? toml [personality] is dict
        p = cfg.personality
        if isinstance(pers.get("mascot"), str):
            norm = MASCOT_ALIASES.get(pers["mascot"].lower().strip(), "")
            if norm:
                p.mascot = norm
            elif pers["mascot"].lower().strip() in MASCOTS:
                p.mascot = pers["mascot"].lower().strip()
        if isinstance(pers.get("intensity"), str) and pers["intensity"] in INTENSITIES:
            p.intensity = pers["intensity"]
        if isinstance(pers.get("sarcasm"), str) and pers["sarcasm"] in INTENSITIES:
            # alias: sarcasm == intensity
            p.intensity = pers["sarcasm"]
        if "profanity" in pers:
            p.profanity = _as_bool(pers["profanity"], p.profanity)
        if "enabled" in pers:
            p.enabled = _as_bool(pers["enabled"], p.enabled)
        # legacy flat keys
        if "mascot_profanity" in pers:
            p.profanity = _as_bool(pers["mascot_profanity"], p.profanity)
    # Companion
    comp = data.get("companion")
    if isinstance(comp, dict):
        c = cfg.companion
        if "enabled" in comp:
            c.enabled = _as_bool(comp["enabled"], c.enabled)
        if "reduced_motion" in comp:
            c.reduced_motion = _as_bool(comp["reduced_motion"], c.reduced_motion)
        if "always_on_top" in comp:
            c.always_on_top = _as_bool(comp["always_on_top"], c.always_on_top)
        if "scale" in comp:
            try:
                c.scale = max(0.5, min(2.0, float(comp["scale"])))
            except (TypeError, ValueError):
                pass
        if "x" in comp and comp["x"] is not None and comp["x"] != "":
            try:
                c.x = int(comp["x"])
            except (TypeError, ValueError):
                pass
        if "y" in comp and comp["y"] is not None and comp["y"] != "":
            try:
                c.y = int(comp["y"])
            except (TypeError, ValueError):
                pass
    # Entrance
    ent = data.get("entrance")
    if isinstance(ent, dict):
        e = cfg.entrance
        if "enabled" in ent:
            e.enabled = _as_bool(ent["enabled"], e.enabled)
        if "animated" in ent:
            e.animated = _as_bool(ent["animated"], e.animated)
        if "show_mascot" in ent:
            e.show_mascot = _as_bool(ent["show_mascot"], e.show_mascot)
        if "duration" in ent:
            try:
                e.duration = max(0.25, min(10.0, float(ent["duration"])))
            except (TypeError, ValueError):
                pass
        if "blooper_enabled" in ent:
            e.blooper_enabled = _as_bool(ent["blooper_enabled"], e.blooper_enabled)
        if "blooper_probability" in ent:
            try:
                e.blooper_probability = max(0.0, min(1.0, float(ent["blooper_probability"])))
            except (TypeError, ValueError):
                pass

    # Edition
    ed = data.get("edition")
    if isinstance(ed, dict):
        e = cfg.edition
        if isinstance(ed.get("edition"), str) and ed["edition"] in EDITIONS:
            e.edition = ed["edition"]


# --------------------------------------------------------------------------
# Writing
# --------------------------------------------------------------------------

def _toml_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _toml_val(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return _toml_str(str(v))


def _preserve_update_text(existing: str, cfg: Config) -> str:
    """Update config text preserving user comments and unknown keys where practical.
    Strategy: parse existing lines, replace known keys' values in place, keep comments/blank lines,
    and append missing sections/keys at end. User-added comment lines preceding or inline are kept.
    """
    # Build desired values map
    desired = {}
    desired["autonomy"] = _toml_str(cfg.autonomy)
    desired["preexec"] = _toml_val(cfg.preexec)
    desired["posterror"] = _toml_val(cfg.posterror)
    desired["nl_fallback"] = _toml_val(cfg.nl_fallback)
    desired["quiet"] = _toml_val(cfg.quiet)
    desired["colors"] = _toml_val(cfg.colors)
    desired["verbosity"] = _toml_str(cfg.verbosity)
    desired["learning_enabled"] = _toml_val(cfg.learning_enabled)
    desired["audit_enabled"] = _toml_val(cfg.audit_enabled)
    desired["smart_confidence_threshold"] = _toml_val(cfg.smart_confidence_threshold)
    for cat in CATEGORIES:
        desired[f"permissions.{cat}"] = _toml_str(cfg.permissions.get(cat, DEFAULT_POLICIES.get(cat, 'ask')))
    a = cfg.ai
    desired["ai.enabled"] = _toml_val(a.enabled)
    desired["ai.provider"] = _toml_str(a.provider)
    desired["ai.base_url"] = _toml_str(a.base_url)
    desired["ai.model"] = _toml_str(a.model)
    desired["ai.api_key_env"] = _toml_str(a.api_key_env)
    desired["ai.timeout"] = _toml_val(a.timeout)
    desired["ai.max_tokens"] = _toml_val(a.max_tokens)
    desired["ai.temperature"] = _toml_val(a.temperature)
    desired["personality.mascot"] = _toml_str(cfg.personality.mascot)
    desired["personality.intensity"] = _toml_str(cfg.personality.intensity)
    desired["personality.profanity"] = _toml_val(cfg.personality.profanity)
    desired["personality.enabled"] = _toml_val(cfg.personality.enabled)
    desired["companion.enabled"] = _toml_val(cfg.companion.enabled)
    desired["companion.reduced_motion"] = _toml_val(cfg.companion.reduced_motion)
    desired["companion.always_on_top"] = _toml_val(cfg.companion.always_on_top)
    desired["companion.scale"] = _toml_val(cfg.companion.scale)
    if cfg.companion.x is not None:
        desired["companion.x"] = _toml_val(int(cfg.companion.x))
    if cfg.companion.y is not None:
        desired["companion.y"] = _toml_val(int(cfg.companion.y))
    cleared_optional = set()
    if cfg.companion.x is None:
        cleared_optional.add("companion.x")
    if cfg.companion.y is None:
        cleared_optional.add("companion.y")
    desired["entrance.enabled"] = _toml_val(cfg.entrance.enabled)
    desired["entrance.animated"] = _toml_val(cfg.entrance.animated)
    desired["entrance.show_mascot"] = _toml_val(cfg.entrance.show_mascot)
    desired["entrance.duration"] = _toml_val(cfg.entrance.duration)
    desired["entrance.blooper_enabled"] = _toml_val(cfg.entrance.blooper_enabled)
    desired["entrance.blooper_probability"] = _toml_val(cfg.entrance.blooper_probability)
    desired["crab_shack"] = _toml_val(cfg.crab_shack)
    desired["crab_prompt"] = _toml_val(cfg.crab_prompt)
    desired["edition.edition"] = _toml_str(cfg.edition.edition)

    lines = existing.splitlines()
    out_lines: list[str] = []
    seen = set()
    current_section = ""
    # Regex to capture key = value with optional trailing comment
    import re as _re
    key_pat = _re.compile(r'^\s*([A-Za-z0-9_.-]+)\s*=\s*(.*)$')
    section_pat = _re.compile(r'^\s*\[(.+)\]\s*$')
    for raw in lines:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            out_lines.append(raw)
            continue
        m_sec = section_pat.match(raw)
        if m_sec:
            current_section = m_sec.group(1).strip()
            out_lines.append(raw)
            continue
        m_key = key_pat.match(raw)
        if m_key:
            key_raw = m_key.group(1).strip()
            # Determine fully qualified key
            fq = f"{current_section}.{key_raw}" if current_section else key_raw
            if fq in desired:
                # Preserve inline comment part after value's # if present
                orig_after = m_key.group(2)
                # Split value and inline comment (not inside quotes)
                # Keep inline comment from original if present
                inline_comment = ""
                if "#" in orig_after:
                    # Find # outside quotes (simplified)
                    in_single = in_double = False
                    for i, ch in enumerate(orig_after):
                        if ch == '"' and not in_single:
                            in_double = not in_double
                        elif ch == "'" and not in_double:
                            in_single = not in_single
                        elif ch == "#" and not in_single and not in_double:
                            inline_comment = orig_after[i:]  # includes #
                            break
                val = desired[fq]
                new_raw = f"{key_raw} = {val}"
                if inline_comment:
                    # keep original inline comment, but ensure spacing
                    new_raw += f"  {inline_comment}" if not inline_comment.startswith(" ") else f" {inline_comment}"
                out_lines.append(new_raw)
                seen.add(fq)
            elif fq in cleared_optional:
                # Optional coordinate cleared back to default corner — drop stale line
                seen.add(fq)
            else:
                # Unknown key — preserve as-is (user-added)
                out_lines.append(raw)
            continue
        out_lines.append(raw)

    # Append missing desired keys grouped by section
    pending_by_section: dict[str, list[str]] = {}
    for fq, val in desired.items():
        if fq not in seen:
            if "." in fq:
                sec, key = fq.split(".", 1)
                pending_by_section.setdefault(sec, []).append(f"{key} = {val}")
            else:
                pending_by_section.setdefault("", []).append(f"{fq} = {val}")

    # Insert missing keys into their correct section blocks (avoid duplicate headers for tomllib)
    # Build section boundaries
    section_starts: dict[str, int] = {}
    section_ends: dict[str, int] = {}
    # Find header line indices
    for idx, raw in enumerate(out_lines):
        stripped = raw.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            name = stripped[1:-1].strip()
            section_starts[name] = idx
    # Determine ends (next header or EOF)
    sorted_secs = sorted(section_starts.items(), key=lambda x: x[1])
    for i, (sec, start) in enumerate(sorted_secs):
        end = sorted_secs[i+1][1] if i+1 < len(sorted_secs) else len(out_lines)
        section_ends[sec] = end

    # Top-level pending — insert before first section header
    if "" in pending_by_section:
        kvs = pending_by_section.pop("")
        first_header = min(section_starts.values()) if section_starts else len(out_lines)
        for j, kv in enumerate(kvs):
            out_lines.insert(first_header + j, kv)
        # Recompute boundaries after insertion (sections shifted)
        section_starts = {}
        for idx, raw in enumerate(out_lines):
            s = raw.strip()
            if s.startswith("[") and s.endswith("]"):
                section_starts[s[1:-1].strip()] = idx
        sorted_secs = sorted(section_starts.items(), key=lambda x: x[1])
        section_ends = {}
        for i, (sec, start) in enumerate(sorted_secs):
            section_ends[sec] = sorted_secs[i+1][1] if i+1 < len(sorted_secs) else len(out_lines)

    # For each remaining section, insert before its end (or create header at EOF)
    for sec, kvs in list(pending_by_section.items()):
        if sec in section_ends:
            insert_at = section_ends[sec]
            for j, kv in enumerate(kvs):
                out_lines.insert(insert_at + j, kv)
            # update subsequent section ends positions
            for s in list(section_ends.keys()):
                if section_ends[s] > insert_at:
                    section_ends[s] += len(kvs)
        else:
            # Create new section at EOF
            out_lines.append("")
            out_lines.append(f"[{sec}]")
            for kv in kvs:
                out_lines.append(kv)
            section_starts[sec] = len(out_lines) - len(kvs) - 1
            section_ends[sec] = len(out_lines)
    # Ensure trailing newline
    return "\n".join(out_lines).rstrip() + "\n"

def save_config(cfg: Config, path: str | Path | None = None) -> Path:
    p = Path(path) if path else config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    # If file exists, preserve comments
    if p.exists():
        try:
            existing = p.read_text(encoding="utf-8")
            new_text = _preserve_update_text(existing, cfg)
            p.write_text(new_text, encoding="utf-8")
            return p
        except Exception:
            pass  # fall through to full rewrite
    lines = [
        "# SoftShell configuration — see docs/AI_SETUP.md and README.md",
        f"autonomy = {_toml_str(cfg.autonomy)}   # observe | suggest | smart | custom",
        f"preexec = {_toml_val(cfg.preexec)}",
        f"posterror = {_toml_val(cfg.posterror)}",
        f"nl_fallback = {_toml_val(cfg.nl_fallback)}",
        f"quiet = {_toml_val(cfg.quiet)}",
        f"colors = {_toml_val(cfg.colors)}",
        f"verbosity = {_toml_str(cfg.verbosity)}   # quiet | normal | verbose",
        f"learning_enabled = {_toml_val(cfg.learning_enabled)}",
        f"audit_enabled = {_toml_val(cfg.audit_enabled)}",
        f"smart_confidence_threshold = {_toml_val(cfg.smart_confidence_threshold)}",
        "",
        "# Per-category permissions: auto | ask | deny",
        "[permissions]",
    ]
    for cat in CATEGORIES:
        lines.append(f"{cat} = {_toml_str(cfg.permissions.get(cat, DEFAULT_POLICIES.get(cat, 'ask')))}")
    a = cfg.ai
    lines += [
        "",
        "# Local AI reasoning (Layer 3). Disabled by default; see docs/AI_SETUP.md.",
        "[ai]",
        f"enabled = {_toml_val(a.enabled)}",
        f"provider = {_toml_str(a.provider)}   # ollama | openai | lmstudio | llama.cpp | lemonade",
        f"base_url = {_toml_str(a.base_url)}",
        f"model = {_toml_str(a.model)}",
        f"api_key_env = {_toml_str(a.api_key_env)}   # env var holding the API key",
        f"timeout = {_toml_val(a.timeout)}",
        f"max_tokens = {_toml_val(a.max_tokens)}",
        f"temperature = {_toml_val(a.temperature)}",
        "",
        "# SoftShell personality — mascot & sarcasm (see docs/PRODUCT_BIBLE.md)",
        "# Competence is mandatory. Sarcasm is configurable. Guardrails: never targets protected characteristics/genuine hardship.",
        "[personality]",
        f"mascot = {_toml_str(cfg.personality.mascot)}   # sebashian | crabigail | shellvis | clawrence | shelly",
        f"intensity = {_toml_str(cfg.personality.intensity)}   # sweet_supportive | professional | crabby (default) | extra_salty | unhinged_crustacean",
        f"profanity = {_toml_val(cfg.personality.profanity)}   # opt-in only, independent of intensity",
        f"enabled = {_toml_val(cfg.personality.enabled)}",
        "",
        "# Desktop companion (opt-in, independent)",
        "[companion]",
        f"enabled = {_toml_val(cfg.companion.enabled)}",
        f"reduced_motion = {_toml_val(cfg.companion.reduced_motion)}",
        f"always_on_top = {_toml_val(cfg.companion.always_on_top)}",
        f"scale = {_toml_val(cfg.companion.scale)}",
        *([f"x = {_toml_val(int(cfg.companion.x))}"] if cfg.companion.x is not None else []),
        *([f"y = {_toml_val(int(cfg.companion.y))}"] if cfg.companion.y is not None else []),
        "",
        "# Terminal entrance (Scuttle in Style — opt-in animated)",
        "[entrance]",
        f"enabled = {_toml_val(cfg.entrance.enabled)}",
        f"animated = {_toml_val(cfg.entrance.animated)}",
        f"show_mascot = {_toml_val(cfg.entrance.show_mascot)}",
        f"duration = {_toml_val(cfg.entrance.duration)}",
        f"blooper_enabled = {_toml_val(cfg.entrance.blooper_enabled)}",
        f"blooper_probability = {_toml_val(cfg.entrance.blooper_probability)}",
        "",
        "",
        "# Edition — standard (full), plain (no mascots/artwork), headless (CLI only)",
        "[edition]",
        f"edition = {_toml_str(cfg.edition.edition)}   # standard | plain | headless",
        "",
    ]
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


DEFAULT_CONFIG_TEXT = """\
# SoftShell configuration — see docs/AI_SETUP.md and README.md
autonomy = "smart"   # observe | suggest | smart | custom
preexec = true
posterror = true
nl_fallback = false
quiet = false
colors = true
verbosity = "normal"   # quiet | normal | verbose
learning_enabled = true
audit_enabled = true
smart_confidence_threshold = 0.85

# Per-category permissions: auto | ask | deny
[permissions]
path = "auto"
typo = "auto"
permissions = "auto"
package = "ask"
interpreter = "auto"
archive = "auto"
git = "ask"
node = "auto"
env = "auto"
compat = "auto"
privilege = "ask"
process = "ask"
dependency = "ask"
diagnostic = "auto"

# Local AI reasoning (Layer 3). Disabled by default; see docs/AI_SETUP.md.
[ai]
enabled = false
provider = "ollama"   # ollama | openai | lmstudio | llama.cpp | lemonade
base_url = "http://localhost:11434"
model = "llama3.1:8b"
api_key_env = "OPENAI_API_KEY"   # env var holding the API key
timeout = 10.0
max_tokens = 800
temperature = 0.1

# SoftShell personality — mascot & sarcasm (Competence mandatory. Sarcasm configurable. Guardrails: never targets protected characteristics)
[personality]
mascot = "sebashian"   # sebashian|crabigail|shellvis|clawrence|shelly — default sebashian
intensity = "crabby"   # sweet_supportive|professional|crabby(default)|extra_salty|unhinged_crustacean — profanity independent opt-in
profanity = false   # opt-in only, independent of intensity — default off
enabled = true

# Edition — standard (full), plain (no mascots/artwork), headless (CLI only)
[edition]
edition = "standard"   # standard | plain | headless
"""

# keep linters quiet about the unused import in some builds
_ = re
