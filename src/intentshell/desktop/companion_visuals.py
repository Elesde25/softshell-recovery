"""Deterministic procedural state cues for the lightweight Tk companion.

These overlays are generated UI graphics, not mascot illustrations. Approved
mascot pixels are always loaded unchanged beneath the small state indicator.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class StateCue:
    label: str
    shape: str
    color: str
    accessibility: str


STATE_CUES = {
    "idle": StateCue("Standing by", "dot", "#10B981", "calm, ready"),
    "noticing": StateCue("Alert", "alert", "#D97706", "new issue detected"),
    "investigating": StateCue("Inspecting", "search", "#0284C7", "investigating diagnostics"),
    "waiting_approval": StateCue("Approval", "lock", "#B45309", "waiting for your approval"),
    "repairing": StateCue("Repairing", "gear", "#2563EB", "applying an approved repair"),
    "repair_success": StateCue("Verified", "check", "#059669", "repair verified successfully"),
    "repair_fail": StateCue("Blocked", "cross", "#DC2626", "repair failed"),
    "irritated": StateCue("Repeated issue", "stress", "#E11D48", "repeated errors need attention"),
    "sleeping": StateCue("Resting", "sleep", "#6366F1", "quiet idle rest"),
    "celebrating": StateCue("Celebrating", "sparkle", "#10B981", "verified milestone"),
    "handoff": StateCue("Handoff", "arrows", "#7C3AED", "mascot handoff"),
    "overheating": StateCue("Hot", "thermometer", "#EA580C", "high load or thermal alert"),
}

# These named signals are emitted by actual Rescue/ShellWatch actions in the Tk UI.
EVENT_STATES = {
    "rescue_analysis": "investigating",
    "rescue_plan": "waiting_approval",
    "rescue_execution": "repairing",
    "rescue_verification_passed": "repair_success",
    "rescue_verification_failed": "repair_fail",
    "rescue_rollback_complete": "idle",
    "rescue_rollback_failed": "repair_fail",
    "watch_diagnosis": "investigating",
    "watch_approval": "waiting_approval",
    "watch_repair": "repairing",
    "watch_verified": "repair_success",
    "watch_unverified": "repair_fail",
}


def dispatch_event(companion, state: str, detail: str = "") -> bool:
    """Apply a supported event state to a live companion without fabricating outcomes."""
    resolved = EVENT_STATES.get(state, state)
    if companion is None or resolved not in STATE_CUES:
        return False
    companion.set_state(resolved)
    return True


def pose_offset(state: str, frame: int, reduced_motion: bool = False) -> tuple[int, int]:
    """Small bounded canvas offset used only during a short state transition."""
    if reduced_motion:
        return (0, 0)
    offsets = {
        "noticing": ((0, -4), (0, -2), (0, -1), (0, 0)),
        "repair_success": ((0, -4), (0, -2), (0, -1), (0, 0)),
        "celebrating": ((0, -6), (0, -3), (0, -1), (0, 0)),
        "repair_fail": ((0, 3), (0, 2), (0, 1), (0, 0)),
        "handoff": ((-3, -1), (2, 0), (-1, 0), (0, 0)),
        "overheating": ((0, -3), (0, -2), (0, -1), (0, 0)),
    }
    frames = offsets.get(state, ((0, 0),) * 4)
    return frames[max(0, min(int(frame), len(frames) - 1))]


def load_approved_tk_artwork(mascot: str, state: str, resolver, photo_factory):
    """Decode state pose first, then approved neutral art; skip corrupt candidates.

    `photo_factory(path)` is injected so this path is testable without Tk/display.
    Returns `(display_photo, keepalive, provenance)` or `(None, None, 'unavailable')`.
    """
    try:
        preferred = resolver(mascot, slot="full", state=state)
    except Exception:
        preferred = None
    try:
        neutral = resolver(mascot, slot="full", state=None, strict_slot=True)
    except Exception:
        neutral = None
    candidates = []
    if preferred:
        candidates.append(preferred)
    if neutral and all(neutral.path != asset.path for asset in candidates):
        candidates.append(neutral)
    for asset in candidates:
        try:
            raw = photo_factory(str(asset.path))
            return raw, raw, artwork_provenance(asset.resolved_slot, state)
        except Exception:
            continue
    return None, None, "unavailable"


def artwork_provenance(resolved_slot: str | None, state: str) -> str:
    """Report state art only for an explicitly resolved state-specific slot."""
    return "bespoke_state_art" if resolved_slot == f"state:{state}" else "approved_base_art_with_generated_overlay"
