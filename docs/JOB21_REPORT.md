# Job 21 — Repair History & Recovery Dashboard

## Delivered

- Added `intentshell.rescue.history.query_history`, a common bounded, read-only normalized attempt query for Rescue and ShellWatch. It handles modern append-only lifecycle events and legacy journal rows, preserves chronological ordering, supports operation/outcome/date filters, and projects in-flight starts as `interrupted` without modifying their source records. Missing positive verification evidence never becomes verified success. Malformed source files raise visible preserved-data errors.
- Rescue CLI history now supports human and JSON output with operation/outcome/date filters and a configurable 1–1000 result limit; `rescue history [project]` consumes persisted records only. ShellWatch history uses the same query and merges incident outcomes.
- Added a Qt Rescue “Repair history” action and Tk Rescue History button. Both are read-only, show attempt/status/operation details, call out interruption and recommend inspecting actual resources rather than replaying work. They do not trigger recovery or repair execution.
- History reads no longer invoke Journal’s mutating path helper; query computes the expected path without creating directories or touching journal data. This is important because Job 20 recovery writes are explicit executor/recovery actions, not display side effects.
- Preserved Job 20 append-only records, Job 19 contract semantics, Job 18 atomic persistence, legacy compatibility, approval/risk policy and all previous artwork.

## Validation

- Exact targeted command: `.venv/bin/python -m pytest -q tests/test_repair_history_job21.py tests/test_repair_outcome_job19.py tests/test_rescue_journal_job18.py tests/test_rescue_success_contract.py tests/test_rescue_job13b.py tests/test_rescue_python_requirement.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py` — **90 passed**.
- Exact broad command: `.venv/bin/python -m pytest -q --tb=no --ignore=tests/test_caffeinated_crustacean.py` — **370 collected, 345 passed, 23 failed, 2 skipped**. Failures: 20 Qt/native GUI require unavailable `libGL.so.1`; two require unavailable `tkinter`; one asserts historical Git tags absent in this checkout. The excluded test file cannot collect because PySide6 cannot load `libGL.so.1`. No native Ubuntu acceptance is claimed.
- `compileall` and `git diff --check` passed.

## Next highest-impact M6 gap and Job 22 prompt

Highest remaining impact: current history is readable, but the desktop surface is primarily textual and is not yet an integrated user journey for reviewing incident-linked evidence and making a safe, explicitly approved recovery decision.

**Job 22 — Evidence-First Recovery Review:** Build an integrated review flow that selects a Rescue project or ShellWatch incident and presents the shared attempt timeline with operation/resource, approval, verification evidence, failure/interruption, retry and rollback detail. Clearly identify stale/unavailable evidence and current-vs-historical status. Add deliberate user-initiated next actions (re-scan/re-diagnose, verify read-only, prepare a fresh plan) without ever resuming an interrupted operation or reusing expired approval. Every new execution must pass current risk and approval checks. Keep the review view read-only; do not mutate history just to render it. Provide accessible Qt/Tk layouts and equivalent CLI JSON output. Add GUI-independent tests for event order, filtering, incident linkage, interrupted/retry presentation, malformed records and no-write viewing; add toolkit-independent controller tests and run available GUI tests where dependencies permit. Run targeted and broadest available suites with exact counts and environment failure classification. Update tracker/changelog/M6 checkpoint/report and create checksum-verified cumulative Jobs 8–22 archive preserving all checkpoints and artwork. M6 OPEN; M7 ON HOLD. No commit/push/merge/tag/release/deployment/privileged operation/destructive cleanup/history rewrite; work autonomously.
