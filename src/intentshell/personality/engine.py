"""PersonalityEngine — mascot selection, rendering, anti-repetition, pack support.

Architecture:
  - Built-ins in src/intentshell/personality/data/*.json
  - Community packs in ~/.config/softshell/personalities/*.json (and intentshell legacy)
  - Config: [personality] mascot/intensity/profanity/enabled
  - State: ~/.local/share/intentshell/personality_state.json (recent lines + cooldowns + failure streak)
  - Rendering: engine.quip(category, context) -> str or "" ; engine.greeting(), handoff(), etc.
  - Separation: engine never reads Risk/Correction; caller passes category/risk as strings for contextual selection only.
  - Rarity: common/uncommon/rare/legendary with weighted random, trigger conditions.
"""
from __future__ import annotations

import json
import random
import time
from pathlib import Path
from typing import Dict, List, Optional

from ..config import Config, load_config, MASCOTS, INTENSITIES, MASCOT_ALIASES

BUILTIN_DIR = Path(__file__).parent / "data"

# Categories — must match PRODUCT_BIBLE 3.7 + 3.9 lifecycle
CATEGORIES = [
    "greeting", "first_launch",
    "success", "failure",
    "typo", "permissions", "path", "dependency", "version_mismatch",
    "port_conflict", "git_error", "package_error", "disk_space", "ai_unavailable",
    "repair_success", "repair_failure", "repeated_mistake", "declined",
    "monitoring", "learning", "lesson_complete", "skill_advancement", "graduation",
    "mascot_switch", "uninstall", "reinstall",
    # lifecycle 3.9
    "uninstall_premature", "uninstall_repeated", "uninstall_graduation", "uninstall_cancelled",
    "reinstall_soon", "reinstall_late",
    # rescue personality events
    "rescue_scan", "rescue_plan", "rescue_install", "rescue_build", "rescue_verify",
    # M6 contextual Easter-egg & legendary pools (rendering-only; never alter execution)
    "helpdesk", "cybersecurity", "rare_success", "human_dependency", "overheating",
    "caffeinated_crustacean",
    # aliases for convenience
    "general", "typo_general", "path_general",
]

INTENSITY_RANK = {k: i for i, k in enumerate(INTENSITIES)}

RARITIES = ["common", "uncommon", "rare", "legendary"]
RARITY_WEIGHT = {"common": 74.5, "uncommon": 15, "rare": 10, "legendary": 0.5}

# Cooldown: don't repeat same line within N selections per mascot/category
COOLDOWN_N = 8
RECENT_FILE = "personality_state.json"

def _config_personality_paths():
    from ..config import config_dir, data_dir
    return {
        "config_dir": config_dir(),
        "data_dir": data_dir(),
    }

def _load_json(path: Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

def _pack_dirs():
    from ..config import config_dir
    dirs = []
    for base in [config_dir(), Path.home() / ".config" / "softshell", Path.home() / ".config" / "intentshell"]:
        d = base / "personalities"
        if d not in dirs:
            dirs.append(d)
    return dirs

class PersonalityEngine:
    def __init__(self, cfg: Config | None = None, seed: int | None = None, persist: bool = True):
        self.cfg = cfg or load_config()
        self._seed = seed
        self._rng = random.Random(seed) if seed is not None else random
        self._persist = persist
        self._builtins: Dict[str, dict] = {}
        self._packs: List[dict] = []
        self._state: dict = {}
        self._state_path: Path | None = None
        self._load_builtins()
        self._load_packs()
        self._load_state()

    def _load_builtins(self):
        for mascot in MASCOTS:
            p = BUILTIN_DIR / f"{mascot}.json"
            data = _load_json(p)
            if data:
                self._builtins[mascot] = data

    def _load_packs(self):
        for d in _pack_dirs():
            if not d.exists():
                continue
            for f in d.glob("*.json"):
                data = _load_json(f)
                if not data or not isinstance(data, dict):
                    continue
                if data.get("pack_version") != 1:
                    continue
                if "id" not in data or "lines" not in data:
                    continue
                if any(k in data for k in ("risk", "exec", "approval", "command")):
                    continue
                self._packs.append(data)

    def _load_state(self):
        if not self._persist:
            self._state = {}
            self._state_path = None
            return
        paths = _config_personality_paths()
        self._state_path = paths["data_dir"] / RECENT_FILE
        try:
            if self._state_path.exists():
                self._state = json.loads(self._state_path.read_text(encoding="utf-8"))
        except Exception:
            self._state = {}

    def _save_state(self):
        if not self._persist or not self._state_path:
            return
        try:
            self._state_path.parent.mkdir(parents=True, exist_ok=True)
            self._state_path.write_text(json.dumps(self._state, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    # -- mascot resolution -------------------------------------------------

    def mascot(self) -> str:
        m = (self.cfg.personality.mascot or "sebashian").lower()
        return MASCOT_ALIASES.get(m, m) if m in MASCOT_ALIASES else ("sebashian" if m not in MASCOTS else m)

    def intensity(self) -> str:
        i = (self.cfg.personality.intensity or "crabby").lower()
        return i if i in INTENSITIES else "crabby"

    def profanity_allowed(self) -> bool:
        return bool(self.cfg.personality.profanity)

    def enabled(self) -> bool:
        return bool(self.cfg.personality.enabled)

    def quiet(self) -> bool:
        return bool(getattr(self.cfg, "quiet", False))

    # -- line pools --------------------------------------------------------

    def _pool(self, mascot: str, category: str, context: dict | None = None) -> List[dict]:
        """All line dicts for mascot+category, including packs. Legendary eligibility gated."""
        pool: List[dict] = []
        data = self._builtins.get(mascot, {})
        cats = data.get("categories", {})
        if category in cats:
            pool.extend(cats[category])
        if not pool and "general" in cats:
            pool.extend(cats["general"])
        for pack in self._packs:
            target = pack.get("mascot") or pack.get("target_mascot")
            if target and target != mascot:
                continue
            lines = pack.get("lines", {})
            if isinstance(lines, dict) and category in lines:
                pool.extend(lines[category])
        # -- trigger filtering + legendary eligibility gate --
        # Legendary lines are only eligible when their trigger context is present.
        # This keeps legendary genuinely exceptional (≤0.5% when eligible, 0% otherwise).
        if context is not None:
            triggered = context.get("trigger")
            failure_streak = context.get("failure_streak", 0)
            filtered = []
            for item in pool:
                trig = item.get("trigger")
                if trig:
                    if trig == "failure_streak" and failure_streak < 3:
                        continue
                    if trig == "graduation" and triggered != "graduation":
                        continue
                    if trig == "reinstall_late" and triggered != "reinstall_late":
                        continue
                    if trig == "port_conflict_streak" and triggered != "port_conflict_streak":
                        continue
                    if trig == "recovery_success" and triggered != "recovery_success":
                        continue
                    if trig == "caffeinated_crustacean" and triggered != "caffeinated_crustacean":
                        continue
                    if triggered and trig != triggered:
                        continue
                filtered.append(item)
            pool = filtered
        else:
            # no context => no legendary trigger eligible, drop legendary with trigger
            pool = [it for it in pool if not it.get("trigger")]
        # If pool contains legendary lines without trigger and no context, they remain but weight 0.5 ensures rarity
        return pool

    def _filter_by_intensity(self, pool: List[dict], intensity: str, profanity: bool) -> List[dict]:
        rank = INTENSITY_RANK.get(intensity, 1)
        out = []
        for item in pool:
            lvl = item.get("intensity", "crabby")
            if lvl not in INTENSITY_RANK:
                lvl = "crabby"
            if INTENSITY_RANK[lvl] > rank:
                continue
            if item.get("profanity") and not profanity:
                continue
            out.append(item)
        # Graceful fallback: if no lines for requested intensity, expand to nearest non-sarcastic tier
        if not out and pool:
            # sweet_supportive with no lines -> try professional
            if intensity == "sweet_supportive":
                for item in pool:
                    lvl = item.get("intensity", "crabby")
                    if lvl == "professional" and not (item.get("profanity") and not profanity):
                        out.append(item)
                if out:
                    return out
            # any other empty -> broaden to professional as safe neutral fallback
            for item in pool:
                if item.get("intensity") == "professional" and not (item.get("profanity") and not profanity):
                    out.append(item)
        return out

    def _weighted_choice(self, pool: List[dict]) -> dict:
        # weighted by rarity
        weights = []
        for item in pool:
            r = item.get("rarity", "common")
            if r not in RARITY_WEIGHT:
                r = "common"
            weights.append(RARITY_WEIGHT[r])
        # use rng
        return self._rng.choices(pool, weights=weights, k=1)[0]

    def _recent_key(self, mascot: str, category: str) -> str:
        return f"{mascot}:{category}"

    def _pick(self, pool: List[dict], mascot: str, category: str) -> Optional[str]:
        if not pool:
            return None
        key = self._recent_key(mascot, category)
        recent = self._state.get(key, [])
        if not isinstance(recent, list):
            recent = []
        candidates = [p for p in pool if p.get("text") not in recent]
        if not candidates:
            candidates = pool
            recent = []
        chosen = self._weighted_choice(candidates)
        text = chosen.get("text", "")
        recent.append(text)
        if len(recent) > COOLDOWN_N:
            recent = recent[-COOLDOWN_N:]
        self._state[key] = recent
        self._save_state()
        return text

    # -- public API --------------------------------------------------------

    def quip(self, category: str, context: dict | None = None) -> str:
        """Contextual quip for category. Returns "" if disabled, quiet, or professional with no neutral line."""
        if not self.enabled():
            return ""
        if self.quiet():
            return ""
        # Edition check: plain/headless editions disable mascot quips
        if self.cfg.edition_disables_mascots():
            return ""
        mascot = self.mascot()
        intensity = self.intensity()
        cat = category.lower().strip()
        if cat not in CATEGORIES:
            mapping = {
                "typo": "typo", "path": "path", "permissions": "permissions",
                "package": "package_error", "interpreter": "dependency",
                "archive": "path", "git": "git_error", "node": "dependency",
                "env": "dependency", "compat": "general", "privilege": "permissions",
                "process": "port_conflict", "dependency": "dependency",
                "diagnostic": "general",
            }
            cat = mapping.get(cat, "general")
            if cat not in CATEGORIES:
                cat = "general"
        pool = self._pool(mascot, cat, context=context)
        pool = self._filter_by_intensity(pool, intensity, self.profanity_allowed())
        if not pool:
            return ""
        return self._pick(pool, mascot, cat) or ""

    def greeting(self) -> str:
        q = self.quip("greeting")
        if q:
            return q
        return self.quip("first_launch")

    def handoff(self, from_mascot: str, to_mascot: str) -> tuple[str, str]:
        orig = self.cfg.personality.mascot
        self.cfg.personality.mascot = from_mascot
        a = self.quip("mascot_switch")
        self.cfg.personality.mascot = to_mascot
        b = self.quip("mascot_switch")
        self.cfg.personality.mascot = orig
        if not a:
            a = f"Fine. Good luck with {to_mascot}."
        if not b:
            b = "Oh, thank goodness. I'll take it from here."
        return a, b

    def success_line(self, category: str = "success") -> str:
        return self.quip(category or "success")

    def failure_line(self, category: str = "failure") -> str:
        return self.quip(category or "failure")

    def contextual_quip(self, base_category: str, command_line: str = "", mode: str = "pre") -> str:
        """Select a rendering-only quip, routing eligible commands to M6 Easter-egg pools.

        Safety guarantee: returns display text only; callers must never copy this text into
        `corrected`, shell buffers, or execution plans.
        """
        if not self.enabled() or self.quiet():
            return ""

        cmd_l = (command_line or "").strip().lower()
        streak = int(self._state.get("failure_streak", 0) or 0) if isinstance(self._state, dict) else 0
        rank = INTENSITY_RANK.get(self.intensity(), 1)

        if base_category in ("success", "repair_success"):
            was_recovering = streak >= 2
            if isinstance(self._state, dict) and streak != 0:
                self._state["failure_streak"] = 0
                self._save_state()
            if was_recovering and rank >= INTENSITY_RANK["crabby"]:
                q = self.quip("rare_success", context={"trigger": "recovery_success"})
                if q:
                    return q
            return self.quip(base_category)

        # Error / correction path: update streak for persisted runtime sessions
        streak += 1
        if isinstance(self._state, dict):
            self._state["failure_streak"] = streak
            self._save_state()

        # 1. Cybersecurity context (777 permissions, SSH keys, firewall, certs, CVEs)
        cyber_markers = (
            "chmod 777", "chmod -r 777", "chmod 666", "authorized_keys", "id_rsa",
            "ssh-keygen", "ufw ", "iptables", "nft ", "openssl ", "certbot", "cve-",
        )
        if rank >= INTENSITY_RANK["crabby"] and any(tok in cmd_l for tok in cyber_markers):
            q = self.quip("cybersecurity")
            if q:
                return q

        # 2. Helpdesk / DNS / sysadmin networking context
        helpdesk_markers = (
            "resolvectl", "nslookup", "dig ", "nmcli", "traceroute", "tracepath",
            "netplan", "/etc/hosts", "resolv.conf", "ip route", "networkmanager",
        )
        if rank >= INTENSITY_RANK["crabby"] and any(tok in cmd_l for tok in helpdesk_markers):
            q = self.quip("helpdesk")
            if q:
                return q

        # 3. Repeated-mistake streak Easter eggs (rendering-only; never executable)
        if streak >= 5 and rank >= INTENSITY_RANK["extra_salty"] and self._rng.random() < 0.4:
            q = self.quip("human_dependency", context={"failure_streak": streak})
            if q:
                return q
        if streak >= 3 and rank >= INTENSITY_RANK["crabby"] and self._rng.random() < 0.5:
            q = self.quip("overheating", context={"failure_streak": streak})
            if q:
                return q

        return self.quip(base_category, context={"failure_streak": streak})

    # lifecycle helpers
    def lifecycle_quip(self, event: str) -> str:
        """event: uninstall_premature, uninstall_repeated, uninstall_graduation, uninstall_cancelled, reinstall_soon, reinstall_late"""
        return self.quip(event)

    # -- introspection -----------------------------------------------------

    def list_mascots(self) -> List[dict]:
        out = []
        for mid in MASCOTS:
            data = self._builtins.get(mid, {})
            out.append({
                "id": mid,
                "name": data.get("name", mid.title()),
                "title": data.get("title", ""),
                "appearance": data.get("appearance", ""),
                "count": sum(len(v) for v in data.get("categories", {}).values()),
            })
        for pack in self._packs:
            if pack.get("id") not in [m["id"] for m in out]:
                if "name" in pack and "categories" in pack:
                    out.append({
                        "id": pack["id"],
                        "name": pack.get("name", pack["id"]),
                        "title": pack.get("title", "Community pack"),
                        "appearance": pack.get("appearance", ""),
                        "count": sum(len(v) for v in pack.get("lines", {}).values()) if isinstance(pack.get("lines"), dict) else 0,
                    })
        return out

    def preview(self, mascot: str, intensity: str = "crabby", profanity: bool = False) -> dict:
        mascot = MASCOT_ALIASES.get(mascot.lower(), mascot.lower())
        orig_m = self.cfg.personality.mascot
        orig_i = self.cfg.personality.intensity
        orig_p = self.cfg.personality.profanity
        self.cfg.personality.mascot = mascot
        self.cfg.personality.intensity = intensity
        self.cfg.personality.profanity = profanity
        samples = {}
        for cat in ["greeting", "typo", "permissions", "port_conflict", "git_error", "repair_success", "graduation", "uninstall"]:
            samples[cat] = self.quip(cat)
        self.cfg.personality.mascot = orig_m
        self.cfg.personality.intensity = orig_i
        self.cfg.personality.profanity = orig_p
        return samples

    def line_counts(self) -> Dict[str, int]:
        return {mid: sum(len(v) for v in d.get("categories", {}).values()) for mid, d in self._builtins.items()}

_engine: PersonalityEngine | None = None

def get_engine(cfg: Config | None = None, seed: int | None = None) -> PersonalityEngine:
    global _engine
    if cfg is not None or seed is not None:
        return PersonalityEngine(cfg, seed=seed)
    if _engine is None:
        _engine = PersonalityEngine()
    return _engine

def reset_engine():
    global _engine
    _engine = None
