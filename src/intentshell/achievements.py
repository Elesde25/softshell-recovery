"""Local Easter-egg achievement registry for SoftShell (M6).

Stores lightweight, local-only Easter-egg unlocks in ~/.local/share/intentshell/achievements.json.
Preview invocations (`persist=False`) never write to or mutate user achievement state.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Dict, List, Tuple

from .config import data_dir

ACHIEVEMENTS: Dict[str, Dict[str, str]] = {
    "grounds_for_concern": {
        "id": "grounds_for_concern",
        "title": "Grounds for Concern",
        "description": "Witness Sebashian experience a Java runtime error.",
        "lore": "JRE = Java: Excessive. Running: Erratic. Environment: Hostile.",
        "mascot": "sebashian",
        "rarity": "legendary",
    },
}


def achievements_path() -> Path:
    return data_dir() / "achievements.json"


def load_achievements() -> Dict[str, dict]:
    p = achievements_path()
    if not p.exists():
        return {}
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            unlocked = raw.get("unlocked", raw)
            if isinstance(unlocked, dict):
                return unlocked
    except Exception:
        pass
    return {}


def is_unlocked(achievement_id: str) -> bool:
    return achievement_id in load_achievements()


def unlock_achievement(
    achievement_id: str,
    *,
    persist: bool = True,
    source: str = "runtime",
) -> Tuple[bool, Dict[str, str]]:
    """Unlock an Easter-egg achievement.

    Returns `(newly_unlocked, definition)`.
    When `persist=False` (preview mode), never writes to disk.
    """
    defn = dict(ACHIEVEMENTS.get(achievement_id, {"id": achievement_id, "title": achievement_id}))
    if not persist:
        return (False, defn)

    unlocked = load_achievements()
    if achievement_id in unlocked:
        return (False, defn)

    unlocked[achievement_id] = {
        "unlocked_at": datetime.now(timezone.utc).isoformat(),
        "source": source,
    }
    p = achievements_path()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps({"unlocked": unlocked}, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except OSError:
        return (False, defn)
    return (True, defn)


def list_achievements_status() -> List[Dict[str, object]]:
    unlocked = load_achievements()
    out: List[Dict[str, object]] = []
    for aid, defn in ACHIEVEMENTS.items():
        meta = unlocked.get(aid)
        out.append(
            {
                **defn,
                "unlocked": meta is not None,
                "unlocked_at": meta.get("unlocked_at") if isinstance(meta, dict) else None,
            }
        )
    return out
