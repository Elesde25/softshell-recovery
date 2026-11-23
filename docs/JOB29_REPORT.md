# Job 29 — Reliable Desktop Notifications & Actionable Fallback

## Implemented

- Added GUI-independent `desktop/notification_router.py`: stable incident/attempt-linked records; severity priority; duplicate suppression keyed by incident, severity, state, kind, evidence and attempt; severity/evidence/attempt changes re-alert; native → tray → in-app fallback ordering; persistent append-only-ish history with atomic replacement; quiet-hour queue; disabled companion skips tray; bounded retry schedule (3 attempts with backoff); corruption is surfaced without overwrite.
- Native backend uses an argv list, no shell, bounded two-second timeout and only reports sent on confirmed exit code zero. Tray/in-app senders are injected callbacks to keep the router GUI-independent. Every attempted delivery is persisted separately from repair outcomes; all-backend failure remains `delivered=False`.
- `inspect`, `approve`, `dismiss`, and `view_history` action API only calls navigation callbacks or acknowledges/dismisses the notification record; action results explicitly say `repair_executed=False`. No notification click executes repair, retry, or rollback.
- ShellWatch incident creation/meaningful updates, daemon event sources, execution outcomes, and verification outcomes route through the notification policy. Incident creation/update integration catches notification errors so delivery failures cannot alter repair state. Quiet-hour notifications are queued and retried on later daemon ticks within the retry cap.
- Existing desktop compatibility `notify_incident` delegates to the router. Tk ShellWatch and Qt ShellWatch show persisted delivery history. Notification text distinguishes incident detection, proposed repair/approval, execution pending verification, and evidence-backed verified success; model remains fail-closed for missing evidence.
- Added headless tests for native delivery, duplicate suppression, severity escalation, tray/in-app fallback, total failure, quiet-hour persistence/retry, disabled companion, safe actions, verified/unverified text, corrupt state preservation, evidence/attempt changes, bounded retries, and incident create/update routing.

## Validation

Targeted notification/verification/history/artwork regression suite:

```text
.venv/bin/python -m pytest -o addopts='' -q tests/test_notification_router_job29.py tests/test_watch.py tests/test_watch_daemon_recovery.py tests/test_verification_lifecycle_job27.py tests/test_verification_presentation_job26.py tests/test_job25_cli_dispatch.py tests/test_repair_history_job21.py tests/test_verification_matrix_job24.py tests/test_recovery_correlation_job23.py tests/test_rescue_job13b.py tests/test_rescue.py tests/test_companion_art_runtime_job28.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py
```

**112 passed in 11.08s.**

Broad runnable suite:

```text
.venv/bin/python -m pytest -o addopts='' -q --tb=no --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_m611_artwork_and_companion.py
```

**393 passed, 10 failed, 10 skipped in 30.52s.** Remaining failures: two Tk imports and eight PySide6 imports; the two ignored collection-blocked modules require PySide6 and NumPy. There were no new notification-source failures in this suite. `compileall` and `git diff --check` pass. No native Ubuntu acceptance is claimed.

## Remaining limitations / Job 30

Tray and in-app delivery are pluggable backends and the persisted notification history is visible in Qt/Tk; this environment cannot validate a live tray, action-capable native notification daemon, or desktop notification activation. GUI history is currently primarily an attempt list, not a full interactive action center, and the existing approve action callback must be bound to each interface's normal gated approval workflow.

**Job 30 — Interactive Notification Center & Real Desktop Backend Wiring.** Implement an accessible Qt/Tk notification center that displays router records with severity, delivery status, evidence-backed outcome text, and keyboard-accessible Inspect, Approve, Dismiss/Acknowledge, and View History actions. Bind Inspect/History to existing views and Approve only to the existing risk/approval dialog; never call executor/rollback from notification action code. Wire tray/in-app callbacks to live desktop UI through a safe, bounded queue or local IPC, avoid GUI imports in the router, and keep native notify-send as the first backend. Add fake event-loop tests for queueing during app closure/restart, bounded shutdown cleanup, companion disabled, quiet hours, dedupe, and no auto-repair. Run environment-gated native Qt/Tk notification smoke tests when dependencies exist. M6 remains OPEN; M7 ON HOLD.
