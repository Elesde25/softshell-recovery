"""Desktop companion state engine, personality reactions, and Tk fallback widget.

Implements the complete 12-state event-driven expression state machine across all
5 Crab Crew mascots (`sebashian`, `crabigail`, `shellvis`, `clawrence`, `shelly`):
  idle, noticing, investigating, waiting_approval, repairing, repair_success,
  repair_fail, irritated, sleeping, celebrating, handoff, overheating.

Strict architectural guarantees:
- Personality reactions are rendering-only and never alter risk, approvals, or execution.
- Respects disabled companion mode, quiet hours, and reduced-motion accessibility.
- Zero supplementary-plane emoji and zero fake letter-initial avatars.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import time
import tkinter as tk
from tkinter import Canvas, ttk
from typing import Callable, Dict, List, Optional, Tuple

STATES: List[str] = [
    "idle",
    "noticing",
    "investigating",
    "waiting_approval",
    "repairing",
    "repair_success",
    "repair_fail",
    "irritated",
    "sleeping",
    "celebrating",
    "handoff",
    "overheating",
]

# Crab overheating — rare theatrical reaction, never interrupts technical assistance
OVERHEAT_MSG = "You may resume using your crab when it returns to a safe operating temperature."
OVERHEAT_STEAM_MSG = (
    "I'm getting a little... steamed. You may resume using your crab when it returns "
    "to a safe operating temperature. (Still fixing your stuff, though.)"
)

MASCOTS: Dict[str, Dict[str, str]] = {
    "sebashian": {
        "name": "Sebashian",
        "color": "#DB7741",
        "desc": "Scowling red crab, black hoodie, coffee mug, exhausted",
    },
    "crabigail": {
        "name": "Crabigail",
        "color": "#A56CC1",
        "desc": "Immaculate purple, cat-eye glasses, raised eyebrow",
    },
    "shellvis": {
        "name": "Shellvis",
        "color": "#D9AA48",
        "desc": "Pompadour, sunglasses, extravagant, arrogant smirk",
    },
    "clawrence": {
        "name": "Clawrence",
        "color": "#5D9A96",
        "desc": "Gray mustache, reading glasses, cardigan, skeptic",
    },
    "shelly": {
        "name": "Shelly",
        "color": "#E88A9A",
        "desc": "Warm coral-pink, cardigan, gentle smile — nurturing, patient, encouraging",
    },
}

# Character-authentic voice lines per mascot and expression state (used alongside PersonalityEngine)
MASCOT_STATE_REACTIONS: Dict[str, Dict[str, str]] = {
    "sebashian": {
        "idle": "Coffee is still warm. All quiet on the shell front.",
        "noticing": "Hold my mug. Something just tripped an alert.",
        "investigating": "Reading the logs so you don't have to. Give me a second.",
        "waiting_approval": "Scoped repair plan is ready. Nothing runs until you sign off.",
        "repairing": "Applying your approved fix. Nobody touch the cables.",
        "repair_success": "Read-only verification passed. The repaired service is healthy.",
        "repair_fail": "That step hit a wall. Check the diagnostic details before retrying.",
        "irritated": "That's multiple failures in a row. Deep breaths. Fresh coffee.",
        "sleeping": "Quiet terminal... resting my eyes next to the mug.",
        "celebrating": "Verified healthy. I'm taking a celebratory sip before something else breaks.",
        "handoff": "Sebashian clocking in. Hand over the incident clipboard.",
        "overheating": OVERHEAT_STEAM_MSG,
    },
    "crabigail": {
        "idle": "Everything is tidy and accounted for, darling.",
        "noticing": "Excuse me — a rather untidy anomaly just appeared.",
        "investigating": "Inspecting the evidence with proper standards. One moment.",
        "waiting_approval": "I've prepared a civilized repair plan for your explicit approval.",
        "repairing": "Restoring order with surgical precision.",
        "repair_success": "Read-only verification passed — the service is healthy and immaculate.",
        "repair_fail": "How unfortunate. That operation refused to cooperate; see the report.",
        "irritated": "Repeated disorder is testing even my composure, darling.",
        "sleeping": "All duties complete. Taking a brief beauty rest.",
        "celebrating": "Verified and spotless. Honestly, look how lovely a clean system is.",
        "handoff": "Crabigail on duty. Let us elevate the standards in here.",
        "overheating": "Good heavens, this workload is positively stifling — cooling down while assisting.",
    },
    "shellvis": {
        "idle": "Stage lights warm, crowd quiet — ready for the next encore.",
        "noticing": "Whoa-ho! Feedback on the amp — spotted a live issue!",
        "investigating": "Checking the soundboard and reading the diagnostics, baby.",
        "waiting_approval": "Got the setlist for this repair ready — give the cue to rock!",
        "repairing": "Tuning the rig live on stage — stand back!",
        "repair_success": "Verified healthy — now that's a clean, platinum solo.",
        "repair_fail": "Broke a string mid-riff. Check the logs and we'll take it from the top.",
        "irritated": "Tough crowd tonight — these errors keep rushing the stage!",
        "sleeping": "Green room nap between sets... wake me for the encore.",
        "celebrating": "Thank you, thank you very much! System verified — pure platinum!",
        "handoff": "Shellvis has entered the building! Let's make this terminal shine.",
        "overheating": "Pyrotechnics ran a little hot! Cooling the pompadour — still on the mic.",
    },
    "clawrence": {
        "idle": "Load average steady. Reminds me of a quiet PDP-11 room in '86.",
        "noticing": "Hmm. Something irregular just crossed stderr.",
        "investigating": "Consulting the logs properly — measure twice, cut once.",
        "waiting_approval": "Scoped plan drafted. Review every step and privilege before approving.",
        "repairing": "Executing the approved procedure. Steady as she goes.",
        "repair_success": "Read-only verification passed. The service state is healthy.",
        "repair_fail": "Non-zero exit. Let's inspect the failure mode like professionals.",
        "irritated": "Forty years of Unix and people still ignore exit codes.",
        "sleeping": "Resting my eyes behind the reading glasses. Terminal's quiet.",
        "celebrating": "Verified green across the board. Good, honest engineering.",
        "handoff": "Clawrence stepping in. Let's keep things calm, clean, and POSIX-sound.",
        "overheating": "Running hotter than a tape drive in July — venting steam, still on watch.",
    },
    "shelly": {
        "idle": "Hi friend! Everything looks calm and cozy right now.",
        "noticing": "Oh! I spotted a small hiccup — don't worry, we'll check it together.",
        "investigating": "Looking closely at the clues so we know the safest next step!",
        "waiting_approval": "Here's a gentle, scoped repair plan — take your time reviewing it!",
        "repairing": "Working through your approved fix carefully, one step at a time.",
        "repair_success": "Yay, the read-only verification passed and the service is healthy!",
        "repair_fail": "That step didn't go through yet — and that's okay! Let's check why.",
        "irritated": "Whew, a few tricky bumps in a row — let's pause, breathe, and regroup!",
        "sleeping": "Tucked into my shell for a quiet little nap while everything's calm.",
        "celebrating": "Woohoo! Everything is verified and healthy — proud of us!",
        "handoff": "Hi there! Shelly reporting in — we've totally got this together!",
        "overheating": "Whew, my shell got super toasty! Fanning off a little steam while helping out.",
    },
}

PROFESSIONAL_STATE_REACTIONS: Dict[str, str] = {
    "idle": "System monitor standing by.",
    "noticing": "New issue detected — review diagnostics.",
    "investigating": "Collecting diagnostic evidence.",
    "waiting_approval": "Scoped plan ready — explicit approval required.",
    "repairing": "Executing approved repair plan.",
    "repair_success": "Read-only verification passed — the repaired service is healthy.",
    "repair_fail": "Operation did not complete — inspect diagnostic output.",
    "irritated": "Multiple consecutive failures recorded — review root cause.",
    "sleeping": "Idle standby active.",
    "celebrating": "Verification passed — issue resolved.",
    "handoff": "Active mascot updated.",
    "overheating": "Critical condition or measured thermal/load alert — assistance remains active.",
}

EVENT_TO_ENGINE_CATEGORY: Dict[str, str] = {
    "idle": "greeting",
    "noticing": "monitoring",
    "investigating": "rescue_scan",
    "waiting_approval": "rescue_plan",
    "repairing": "rescue_install",
    "repair_success": "repair_success",
    "repair_fail": "repair_failure",
    "irritated": "repeated_mistake",
    "celebrating": "rare_success",
    "overheating": "overheating",
}

# States that must not be interrupted by automatic idle sleep
ACTIVE_WORK_STATES = frozenset({"waiting_approval", "repairing", "investigating"})


@dataclass
class CompanionTransition:
    event: str
    previous_state: str
    state: str
    mascot: str
    previous_mascot: Optional[str]
    speech: str
    failure_streak: int
    ignored: bool = False
    preview_only: bool = False
    alert_state: Optional[str] = None
    timestamp: float = field(default_factory=time.time)


class CompanionStateEngine:
    """Deterministic, event-driven 12-state engine for all 5 Crab Crew mascots."""

    def __init__(
        self,
        mascot: str = "sebashian",
        *,
        enabled: bool = True,
        idle_sleep_seconds: float = 180.0,
    ):
        self.mascot: str = mascot if mascot in MASCOTS else "sebashian"
        self.previous_mascot: Optional[str] = None
        self.state: str = "idle"
        self.enabled: bool = bool(enabled)
        self.idle_sleep_seconds: float = max(5.0, float(idle_sleep_seconds))
        self.failure_streak: int = 0
        self.last_activity_at: float = time.monotonic()
        self.history: List[CompanionTransition] = []
        self._listeners: List[Callable[[CompanionTransition], None]] = []

    def subscribe(self, callback: Callable[[CompanionTransition], None]) -> Callable[[], None]:
        if callback not in self._listeners:
            self._listeners.append(callback)

        def _unsubscribe() -> None:
            if callback in self._listeners:
                self._listeners.remove(callback)

        return _unsubscribe

    def clear_listeners(self) -> None:
        self._listeners.clear()

    def reaction_for(
        self,
        state: str,
        *,
        detail: Optional[str] = None,
        previous_mascot: Optional[str] = None,
    ) -> str:
        """Build a personality-appropriate reaction line without side effects."""
        try:
            from ..config import load_config
            from ..personality.engine import PersonalityEngine

            cfg = load_config()
            cfg.personality.mascot = self.mascot
            if not cfg.personality.enabled or cfg.personality.intensity == "professional":
                base = PROFESSIONAL_STATE_REACTIONS.get(state, "Status updated.")
                return f"{base} ({detail})" if detail else base

            if state == "handoff" and previous_mascot and previous_mascot != self.mascot:
                eng = PersonalityEngine(cfg, seed=7, persist=False)
                _, line_in = eng.handoff(previous_mascot, self.mascot)
                if line_in:
                    return line_in

            if cfg.personality.intensity == "sweet_supportive" and self.mascot != "shelly":
                # Keep supportive tone warm across all mascots when user selects sweet_supportive
                char_line = MASCOT_STATE_REACTIONS.get("shelly", {}).get(state, "")
                if char_line and state in ("repair_fail", "irritated"):
                    return f"{char_line} ({detail})" if detail else char_line

            cat = EVENT_TO_ENGINE_CATEGORY.get(state)
            if cat and state in ("overheating", "irritated"):
                eng = PersonalityEngine(cfg, seed=11, persist=False)
                q = eng.quip(cat)
                if q:
                    return f"{q} ({detail})" if detail else q
        except Exception:
            pass

        base_line = MASCOT_STATE_REACTIONS.get(self.mascot, MASCOT_STATE_REACTIONS["sebashian"]).get(
            state,
            PROFESSIONAL_STATE_REACTIONS.get(state, ""),
        )
        if detail and detail not in base_line:
            return f"{base_line} — {detail}"
        return base_line

    def _advance_failure_state(self) -> str:
        self.failure_streak += 1
        if self.failure_streak >= 4:
            return "overheating"
        if self.failure_streak >= 2:
            return "irritated"
        return "repair_fail"

    def dispatch_event(
        self,
        event: str,
        detail: Optional[str] = None,
        *,
        mascot: Optional[str] = None,
        cpu_percent: Optional[float] = None,
        now_monotonic: Optional[float] = None,
        generate_speech: bool = True,
        allow_preview_state: bool = False,
    ) -> CompanionTransition:
        """Transition state from a real app/system event; unknown events never reset it.

        Executor completion is deliberately not considered success: `*_repair_ok`
        and `repair_execution_succeeded` mean the command returned cleanly but
        still require a read-only verification event. Only explicit verifier results
        (`repair_verified`, `watch_repair_verified`, `rescue_verified`, or
        `verified_repair_success`) enter `repair_success`; a bare resolved label does not.
        """
        now_m = now_monotonic if now_monotonic is not None else time.monotonic()
        ev = (event or "").strip().lower()
        prev_state = self.state
        prev_mascot = self.previous_mascot
        if not self.enabled:
            return CompanionTransition(
                event=ev,
                previous_state=prev_state,
                state=prev_state,
                mascot=self.mascot,
                previous_mascot=prev_mascot,
                speech="",
                failure_streak=self.failure_streak,
                ignored=True,
            )
        target_state = prev_state
        alert_state: Optional[str] = None
        preview_only = False
        recognized = True

        # Explicit mascot handoff. It is presentation-only and never changes repair safety.
        if ev in ("mascot_switched", "handoff") and mascot and mascot.lower() in MASCOTS:
            next_m = mascot.lower()
            if next_m != self.mascot:
                prev_mascot = self.mascot
                self.previous_mascot = prev_mascot
                self.mascot = next_m
                target_state = "handoff"
            else:
                recognized = False

        elif ev in STATES:
            if ev in ("repair_success", "celebrating") and not allow_preview_state:
                # Successful repair and celebration are outcomes, never caller-set states.
                recognized = False
            else:
                target_state = ev
                preview_only = bool(allow_preview_state)
                if not preview_only:
                    if ev == "repair_fail":
                        target_state = self._advance_failure_state()
                    elif ev == "repair_success":
                        self.failure_streak = 0
                    elif ev == "irritated":
                        self.failure_streak = max(2, self.failure_streak)
                    elif ev == "overheating":
                        self.failure_streak = max(4, self.failure_streak)
                        if prev_state in ACTIVE_WORK_STATES:
                            target_state = prev_state
                            alert_state = "overheating"

        elif ev in ("incident_detected", "incident_created", "rescue_issues_found"):
            target_state = "noticing"
        elif ev in (
            "watch_diagnose", "incident_investigating", "incident_diagnosed",
            "incident_resolution_unverified", "rescue_scan", "ai_probe",
        ):
            target_state = "investigating"
        elif ev in ("approval_required", "watch_plan_ready", "rescue_plan_ready"):
            target_state = "waiting_approval"
        elif ev in ("watch_repair_running", "rescue_repair_running", "repair_approved"):
            target_state = "repairing"
        elif ev in (
            "watch_repair_ok", "rescue_repair_ok", "repair_execution_succeeded",
            "watch_repair_execution_succeeded", "rescue_repair_execution_succeeded",
            "verification_started", "watch_verification_pending", "rescue_rollback_ok",
            "rescue_rollback_completed",
        ):
            # Commands/rollback completed; a separate verifier must confirm the result.
            target_state = "investigating"
        elif ev in (
            "repair_verified", "watch_repair_verified", "rescue_verified",
            "verified_repair_success",
        ):
            self.failure_streak = 0
            target_state = "repair_success"
        elif ev == "incident_resolved":
            # A persisted state label alone is not independent verification evidence.
            target_state = "investigating"
        elif ev in (
            "watch_repair_failed", "rescue_repair_failed", "verify_failed",
            "repair_verification_failed", "repair_execution_failed", "watch_repair_execution_failed",
            "rescue_repair_execution_failed", "rescue_rollback_failed", "diagnostic_failed",
            "watch_diagnosis_failed", "rescue_planning_failed",
        ):
            target_state = self._advance_failure_state()
        elif ev == "terminal_error":
            target_state = self._advance_failure_state()
        elif ev in ("repeated_error_streak", "repeated_errors"):
            self.failure_streak = max(2, self.failure_streak)
            target_state = "irritated"
        elif ev in ("thermal_high", "cpu_overheat", "overheating", "critical_condition", "system_critical", "high_load"):
            if prev_state in ACTIVE_WORK_STATES:
                # Announce a real alert without replacing an in-flight technical state.
                target_state = prev_state
                alert_state = "overheating"
            else:
                target_state = "overheating"
        elif ev in ("task_completed", "task_complete", "task_succeeded", "milestone_unlocked", "onboarding_complete"):
            self.failure_streak = 0
            target_state = "celebrating"
        elif ev == "approval_declined":
            target_state = "noticing"
        elif ev == "inactivity_timeout":
            target_state = prev_state if prev_state in ACTIVE_WORK_STATES else "sleeping"
        elif ev in ("watch_poll_quiet", "rescue_clean", "wake", "reset", "idle"):
            # A quiet monitor tick must not erase an in-flight investigation or repair.
            target_state = prev_state if prev_state in ACTIVE_WORK_STATES else "idle"
        else:
            recognized = False

        if cpu_percent is not None and cpu_percent >= 92.0:
            if prev_state in ACTIVE_WORK_STATES:
                target_state = prev_state
                alert_state = "overheating"
            else:
                target_state = "overheating"
            recognized = True
        if not recognized:
            tr = CompanionTransition(
                event=ev,
                previous_state=prev_state,
                state=prev_state,
                mascot=self.mascot,
                previous_mascot=prev_mascot,
                speech="",
                failure_streak=self.failure_streak,
                ignored=True,
            )
            return tr

        if ev not in ("inactivity_timeout", "sleeping"):
            self.last_activity_at = now_m
        self.state = target_state
        speech_state = alert_state or target_state
        speech = (
            self.reaction_for(speech_state, detail=detail, previous_mascot=prev_mascot)
            if generate_speech and self.enabled else ""
        )
        if speech and preview_only:
            speech = "Preview only — no repair was run or verified. " + speech
        tr = CompanionTransition(
            event=ev,
            previous_state=prev_state,
            state=target_state,
            mascot=self.mascot,
            previous_mascot=prev_mascot,
            speech=speech,
            failure_streak=self.failure_streak,
            preview_only=preview_only,
            alert_state=alert_state,
        )
        self.history.append(tr)
        if len(self.history) > 64:
            self.history = self.history[-64:]

        for cb in list(self._listeners):
            try:
                cb(tr)
            except Exception:
                pass
        return tr

    def check_idle_sleep(
        self,
        now_monotonic: Optional[float] = None,
        *,
        generate_speech: bool = True,
    ) -> Optional[CompanionTransition]:
        now_m = now_monotonic if now_monotonic is not None else time.monotonic()
        if self.state in ACTIVE_WORK_STATES or self.state == "sleeping":
            return None
        if (now_m - self.last_activity_at) >= self.idle_sleep_seconds:
            return self.dispatch_event(
                "inactivity_timeout",
                now_monotonic=now_m,
                generate_speech=generate_speech,
            )
        return None


class CompanionWindow:
    """Tk fallback companion window (used only when PySide6 is unavailable)."""

    def __init__(self, root: tk.Tk, mascot: str = "sebashian", on_open_cc=None, on_change_mascot=None):
        self.root = root
        self.mascot = mascot if mascot in MASCOTS else "sebashian"
        self.on_open_cc = on_open_cc
        self.on_change_mascot = on_change_mascot
        self.win = None
        self.state = "idle"
        self.position = (100, 100)
        self.scale = 1.0
        self.always_on_top = False
        self.reduced_motion = False
        self.quiet_hours = None
        self.enabled = True
        self._drag_start = None
        self._transition_after_id = None
        self._transition_generation = 0
        self._overheat_after_id = None
        self.artwork_source = "unavailable"
        self.engine = CompanionStateEngine(mascot=self.mascot, enabled=self.enabled)

    def show(self):
        if not self.enabled or self.win:
            return
        self.win = tk.Toplevel(self.root)
        self.win.title("SoftShell Companion")
        self.win.geometry(f"160x160+{self.position[0]}+{self.position[1]}")
        try:
            self.win.attributes("-alpha", 0.95)
        except Exception:
            pass
        if self.always_on_top:
            try:
                self.win.attributes("-topmost", True)
            except Exception:
                pass
        self.win.overrideredirect(False)
        self.win.protocol("WM_DELETE_WINDOW", self.hide)
        c = Canvas(self.win, width=150, height=120, bg=MASCOTS[self.mascot]["color"], highlightthickness=0)
        c.pack()
        self._photo = None
        self._transition_after_id = None
        self._transition_generation = 0
        c.bind("<Button-1>", self._on_click)
        c.bind("<B1-Motion>", self._on_drag)
        c.bind("<ButtonPress-1>", self._start_drag)
        self.canvas = c
        self._render_state()
        self._update_state_label()

    def hide(self):
        if self.win:
            for attr in ("_transition_after_id", "_overheat_after_id"):
                after_id = getattr(self, attr, None)
                if after_id is not None:
                    try:
                        self.win.after_cancel(after_id)
                    except Exception:
                        pass
                    setattr(self, attr, None)
            try:
                self.win.destroy()
            except Exception:
                pass
            self.win = None

    def _render_state(self, pose=(0, 0)):
        """Draw approved mascot pixels plus a generated state overlay."""
        if not self.win or not hasattr(self, "canvas"):
            return
        from .companion_visuals import STATE_CUES, load_approved_tk_artwork
        from .artwork import resolve_mascot_asset

        cue = STATE_CUES[self.state]
        c = self.canvas
        c.delete("all")
        c.configure(bg=MASCOTS[self.mascot]["color"])
        raw, _keepalive, self.artwork_source = load_approved_tk_artwork(
            self.mascot, self.state, resolve_mascot_asset,
            lambda path: tk.PhotoImage(file=path),
        )
        self._photo = None
        if raw is not None:
            try:
                factor = max(1, (max(raw.width(), raw.height()) + 83) // 84)
                self._photo = raw.subsample(factor, factor) if factor > 1 else raw
                self._photo_source = raw
            except Exception:
                self._photo = None
                self.artwork_source = "unavailable"
        dx, dy = pose
        if self._photo is not None:
            c.create_image(75 + dx, 45 + dy, image=self._photo, tags=("mascot",))
            c.create_text(75, 102, text=MASCOTS[self.mascot]["name"], fill="white",
                          font=("Lato", 9, "bold"), tags=("name",))
        else:
            c.create_text(75, 43, text=MASCOTS[self.mascot]["name"], fill="white",
                          font=("Lato", 12, "bold"), tags=("fallback",))
            c.create_text(75, 67, text="Approved artwork unavailable", fill="white",
                          font=("Lato", 7), tags=("fallback",))
            self.artwork_source = "unavailable_with_generated_overlay"
        self._draw_state_cue(c, cue.shape, cue.color)
        c.create_text(75, 116, text=cue.label, fill="white", font=("Lato", 8, "bold"), tags=("state-label",))
        try:
            c.configure(takefocus=True)
            c.bind("<FocusIn>", lambda _event: self.win.title(f"SoftShell — {MASCOTS[self.mascot]['name']} — {cue.accessibility}"))
        except Exception:
            pass

    @staticmethod
    def _draw_state_cue(canvas, shape: str, color: str):
        """Compact Canvas glyphs; no emoji, new assets, or image mutation."""
        x, y = 128, 18
        canvas.create_oval(x-11, y-11, x+11, y+11, fill="#FFFFFF", outline=color, width=2, tags=("state-cue",))
        if shape == "dot":
            canvas.create_oval(x-4, y-4, x+4, y+4, fill=color, outline=color, tags=("state-cue",))
        elif shape == "alert":
            canvas.create_line(x, y-6, x, y+2, fill=color, width=3, tags=("state-cue",))
            canvas.create_oval(x-1.5, y+5, x+1.5, y+8, fill=color, outline=color, tags=("state-cue",))
        elif shape == "search":
            canvas.create_oval(x-6, y-6, x+2, y+2, outline=color, width=2, tags=("state-cue",))
            canvas.create_line(x+1, y+1, x+7, y+7, fill=color, width=2, tags=("state-cue",))
        elif shape == "lock":
            canvas.create_arc(x-5, y-8, x+5, y+3, start=0, extent=180, style="arc", outline=color, width=2, tags=("state-cue",))
            canvas.create_rectangle(x-6, y-1, x+6, y+7, fill=color, outline=color, tags=("state-cue",))
        elif shape == "gear":
            canvas.create_oval(x-4, y-4, x+4, y+4, outline=color, width=2, tags=("state-cue",))
            for dx, dy in ((0,-8),(0,8),(-8,0),(8,0),(-6,-6),(6,6),(-6,6),(6,-6)):
                canvas.create_line(x+dx*.55, y+dy*.55, x+dx, y+dy, fill=color, width=2, tags=("state-cue",))
        elif shape == "check":
            canvas.create_line(x-7, y, x-2, y+5, x+7, y-6, fill=color, width=3, tags=("state-cue",))
        elif shape == "cross":
            canvas.create_line(x-5, y-5, x+5, y+5, fill=color, width=3, tags=("state-cue",))
            canvas.create_line(x-5, y+5, x+5, y-5, fill=color, width=3, tags=("state-cue",))
        elif shape == "stress":
            canvas.create_line(x-7,y-6,x-2,y-6,x-2,y-1,x-7,y-1, fill=color, width=2, tags=("state-cue",))
            canvas.create_line(x+7,y+6,x+2,y+6,x+2,y+1,x+7,y+1, fill=color, width=2, tags=("state-cue",))
        elif shape == "sleep":
            canvas.create_text(x, y, text="Zz", fill=color, font=("Lato", 8, "bold"), tags=("state-cue",))
        elif shape == "sparkle":
            canvas.create_line(x,y-7,x,y+7, fill=color, width=2, tags=("state-cue",))
            canvas.create_line(x-7,y,x+7,y, fill=color, width=2, tags=("state-cue",))
            canvas.create_line(x-5,y-5,x+5,y+5, fill=color, width=1, tags=("state-cue",))
            canvas.create_line(x+5,y-5,x-5,y+5, fill=color, width=1, tags=("state-cue",))
        elif shape == "arrows":
            canvas.create_line(x-7,y-3,x+6,y-3, fill=color, arrow="last", width=2, tags=("state-cue",))
            canvas.create_line(x+7,y+4,x-6,y+4, fill=color, arrow="last", width=2, tags=("state-cue",))
        elif shape == "thermometer":
            canvas.create_line(x,y-7,x,y+3, fill=color, width=3, tags=("state-cue",))
            canvas.create_oval(x-3,y+2,x+3,y+8, fill=color, outline=color, tags=("state-cue",))

    def _start_transition(self):
        self._transition_generation += 1
        generation = self._transition_generation
        if self._transition_after_id is not None and self.win:
            try:
                self.win.after_cancel(self._transition_after_id)
            except Exception:
                pass
            self._transition_after_id = None
        if self.reduced_motion or not self.win:
            self._render_state()
            return
        from .companion_visuals import pose_offset
        frames = 0
        def tick():
            if generation != self._transition_generation or not self.win:
                return
            self._render_state(pose_offset(self.state, frames, self.reduced_motion))
            if frames < 3:
                self._transition_after_id = self.win.after(45, tick_next)
            else:
                self._transition_after_id = None
        def tick_next():
            nonlocal frames
            frames += 1
            tick()
        tick()

    def set_reduced_motion(self, enabled: bool):
        self.reduced_motion = bool(enabled)
        if self.reduced_motion:
            self._transition_generation += 1
            if self._transition_after_id is not None and self.win:
                try: self.win.after_cancel(self._transition_after_id)
                except Exception: pass
                self._transition_after_id = None
        self._render_state()

    def set_enabled(self, enabled: bool):
        self.enabled = bool(enabled)
        self.engine.enabled = self.enabled
        if self.enabled:
            self.show()
        else:
            self.hide()

    def set_mascot(self, mascot: str):
        if mascot not in MASCOTS:
            return False
        self.mascot = mascot
        self.engine.mascot = mascot
        if self.win:
            self._render_state()
            self._update_state_label()
        return True

    def set_state(self, state: str):
        if self.enabled and state in STATES:
            if state != "overheating" and self._overheat_after_id is not None and self.win:
                try: self.win.after_cancel(self._overheat_after_id)
                except Exception: pass
                self._overheat_after_id = None
            self.state = state
            self.engine.state = state
            self._update_state_label()
            self._start_transition()

    def trigger_overheat(self, failure_streak: int = 3):
        """Optional theatrical reaction after repeated errors — never interrupts assistance."""
        if failure_streak >= 3 and self.mascot == "sebashian":
            self.set_state("overheating")
            if self.win and not self.reduced_motion:
                try:
                    if getattr(self, "_overheat_after_id", None) is not None:
                        self.win.after_cancel(self._overheat_after_id)
                    self._overheat_after_id = self.win.after(2500, lambda: self.set_state("idle"))
                except Exception:
                    self._overheat_after_id = None
            return OVERHEAT_MSG
        return None

    def _update_state_label(self):
        if self.win:
            try:
                self.win.title(f"SoftShell — {self.mascot} [{self.state}]")
            except Exception:
                pass

    def _on_click(self, e):
        self._show_panel()

    def _start_drag(self, e):
        self._drag_start = (e.x_root, e.y_root)

    def _on_drag(self, e):
        if self._drag_start and self.win:
            dx = e.x_root - self._drag_start[0]
            dy = e.y_root - self._drag_start[1]
            x = self.position[0] + dx
            y = self.position[1] + dy
            self.win.geometry(f"+{x}+{y}")
            self.position = (x, y)
            self._drag_start = (e.x_root, e.y_root)

    def _show_panel(self):
        panel = tk.Toplevel(self.win or self.root)
        panel.title("Companion")
        panel.geometry("320x380")
        ttk.Label(panel, text=f"{self.mascot} — {self.state}", font=("Lato", 12, "bold")).pack(pady=8)
        try:
            from ..watch.incidents import load_incidents

            incs = load_incidents()
            open_incs = [i for i in incs if i["state"] not in ("resolved", "dismissed")]
            ttk.Label(panel, text=f"Open incidents: {len(open_incs)}").pack()
            for inc in open_incs[:5]:
                ttk.Label(panel, text=f"- {inc['app']}/{inc['kind']} {inc['severity']}").pack(anchor="w", padx=12)
        except Exception as e:
            ttk.Label(panel, text=f"Status unavailable: {e}").pack()
        ttk.Button(panel, text="Open Command Center", command=self.on_open_cc or panel.destroy).pack(pady=6)
        ttk.Button(panel, text="Change mascot", command=self.on_change_mascot or panel.destroy).pack(pady=2)
