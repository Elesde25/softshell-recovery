# Job 30 — Interactive Notification Center & Desktop Delivery

## Implemented

- Qt ShellWatch has an interactive notification center with severity/time ordering, text/incident and status filters, accessible list/detail labels, keyboard-focusable controls, Inspect (read-only), Open approval workflow (existing `_repair` plan/risk/approval dialog), View repair history, Acknowledge, Dismiss notification, and Close.
- Tk ShellWatch has an equivalent Toplevel center and controls, list filters, keyboard selection/double-click inspect, read-only incident details/history, and gated repair navigation through its existing handler. Acknowledgement/dismissal update notification state only.
- Qt can deliver via `QSystemTrayIcon` where available and opens the notification center when its tray icon is activated. Qt and Tk ShellWatch poll bounded notification retries; Qt routes tray then in-app banner, Tk uses an in-app banner. Timers are tied to UI ownership; Qt child timer/tray are owned by its widget, and Tk cancels its `after` callback on frame destruction.
- Router now supports explicit backend enable/disable flags and serializes read-modify-write transactions across processes with an OS file lock; native remains first, tray second, in-app third. Native send is bounded argv/no-shell. Existing quiet hours, dedupe, severity escalation, bounded retries, and delivery/repair outcome separation are preserved.
- Added concurrent same-incident delivery test, backend-disable test, native argv/timeout/exit-status test, incident lifecycle integration, safe action tests, and failure-does-not-mutate-outcome assertion.

## Validation

Targeted notification/desktop/backend/verification/history suite:

```text
.venv/bin/python -m pytest -o addopts='' -q tests/test_notification_router_job29.py tests/test_watch.py tests/test_watch_daemon_recovery.py tests/test_verification_lifecycle_job27.py tests/test_verification_presentation_job26.py tests/test_job25_cli_dispatch.py tests/test_repair_history_job21.py tests/test_verification_matrix_job24.py tests/test_recovery_correlation_job23.py tests/test_rescue_job13b.py tests/test_rescue.py tests/test_companion_art_runtime_job28.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py
```

**115 passed in 11.28s.**

Broad runnable suite:

```text
.venv/bin/python -m pytest -o addopts='' -q --tb=no --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_m611_artwork_and_companion.py
```

Latest run: **396 passed, 10 failed, 10 skipped in 31.10s**. The ten failures are Tk/PySide6 import failures; two ignored files fail collection because PySide6 and NumPy are missing. Native tray, interactive Qt/Tk behavior and live notification server delivery cannot be exercised in this host. `compileall` and `git diff --check` pass. No native Ubuntu/ROCm validation is claimed.

## Remaining M6 work / Job 31 prompt

M6 audit: repair, assessment, verification, history, ShellWatch incident flow, companion event safeguards, approved base-art slots, state-art import provenance, and notification center functionality exist. The largest remaining actual visual feature gap remains bespoke state illustrations: **0/60 approved state-art slots**. These cannot be fabricated in code and must remain empty until valid artwork is supplied. The other remaining gates are real desktop/Ubuntu host acceptance and live provider checks, which cannot be claimed from this headless environment.

**Job 31 — State Artwork Delivery Readiness & Runtime QA Harness.** Improve the existing explicit-confirmation artwork pipeline without generating or modifying art: add a source-side artwork package validator/receipt that checks all mascot/state identities, provenance, SHA-256, alpha bounds, supported formats, and duplicates; produces an approval/import receipt suitable for an artist/vendor handoff; and integrates its per-slot state into the existing artwork panel. Keep the 60-slot manifest authoritative, preserve all files, and count only genuinely unique, provenance-approved art. Add headless tests for incomplete/mislabelled/duplicate/corrupt packages, approval receipt stability, and runtime cache refresh. Add opt-in Qt/Tk smoke markers that skip cleanly when dependencies are absent. Do not change M7, claim art completion without assets, or claim native Ubuntu acceptance. M6 remains OPEN; M7 ON HOLD.
