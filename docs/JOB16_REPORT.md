# Job 16 — Companion expressions and rendering

Date: 2026-11-21

## Audit and implementation

The Qt `CompanionStageWidget` already had 12 state-specific vector badge/aura treatments, bounded kinetic poses, reduced-motion static cues, approved base-art fallback, and event-driven transitions. The weaker supported path was Tk: it reused a mascot sprite but displayed only a generic name/state text label, did not redraw state-specific indicators on transition, and its Settings path called a missing `set_enabled` method. Thus distinct Qt states were already present; the Tk fallback was the principal visual and lifecycle gap.

Implemented a deterministic Tk expression renderer using the existing resolver and approved mascot sprite unchanged, with 12 unique generated Canvas state cues (distinct shape, label, color, accessibility description) for idle, noticing, investigating, waiting approval, repairing, repair success, repair failure, irritated, sleeping, celebrating, handoff, and overheating. These are UI overlays, not bespoke character artwork. `artwork_status()` remains **0/60** bespoke state PNGs.

The renderer tries state-specific art then the approved neutral full pose. Decode failures fall through to the base pose; missing/corrupt art yields a labelled non-mascot fallback plus state cue. Provenance distinguishes a true `state:<state>` pose from approved base art with generated overlay. State transitions use a bounded four-frame one-shot settle only when reduced motion is off; no idle animation timer runs. Hiding cancels scheduled transitions and overheat-reset callbacks, and newer states cancel stale overheat resets. Reduced motion is static.

Tk Rescue and ShellWatch actions now dispatch actual event states: analysis/diagnosis, plan/approval, approved repair, independent verification success/failure, and rollback result. Verification success is emitted only when the verifier supplies positive evidence. The Tk companion now implements enable/disable and mascot updates, and mascot selection updates the live companion.

## Tests and evidence

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' tests/test_companion_visuals_job16.py` — **7 passed**. Covers 12 unique cues, event routing, bounded/reduced-motion pose behavior, corrupt state-art fallback to approved base art, truthful asset provenance and 0/60 inventory, timer cancellation, mascot/enable controls.
- Broader targeted suite: **39 passed** across companion, Doctor, GUI diagnostics, and Python constraint tests; companion-specific tests rerun after final timer-cancellation adjustment: **7 passed**.
- Broad available suite: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' --tb=no --ignore=tests/test_desktop.py --ignore=tests/test_m611_artwork_and_companion.py --ignore=tests/test_caffeinated_crustacean.py` — **337 collected / 317 passed / 18 failed / 2 skipped**. 17 failures are PySide6-dependent tests blocked by missing `libGL.so.1`; one Tk companion-engine test is blocked by missing host `tkinter`. These do not validate or refute visible native rendering. No native Ubuntu acceptance is claimed.
- `compileall` and `git diff --check` passed. No generated art is represented as bespoke or approved; no approved reference or original artwork was edited.

## Remaining M6 gap and next work

M6 remains OPEN; M7 remains ON HOLD. The highest-impact remaining M6 user-facing gap is the 0/60 bespoke expression art inventory and native Ubuntu visual/lifecycle acceptance. Job 17 should improve packaged artwork completeness through a safe, documented state-asset production/validation workflow or approved asset acquisition, without fabricating founder-approved character poses or changing the honest manifest count. Keep fallback functionality usable while that work is pending.

No commits, pushes, merges, tags, releases, deployments, history rewrites, privileged operations, or destructive cleanup were performed.
