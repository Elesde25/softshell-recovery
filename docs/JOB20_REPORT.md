# Job 20 — Durable Attempt History & Crash Recovery

## Implementation

- Added append-only Rescue journal lifecycle events with unique attempt IDs and operation IDs, plan IDs, original plan, resource path, start/completion timestamps, status and error details.
- Execution persists an operation-start event before subprocess launch and completion after the result journal entry. A process crash between those writes is detectable. Journal load/startup classifies unfinished attempts/operations as `interrupted` and persists that classification; it never replays work. A caller-initiated new attempt still traverses the unchanged plan/risk/approval gates.
- Recovery recognizes pending plan entries, in-flight execution, verification, and rollback attempts. Repeated recovery is idempotent. A terminal operation journal row protects against misclassifying a crash between its durable result entry and lifecycle completion event.
- Independent verification now has durable start and completion events with the structured Job 19 evidence contract. CLI, Qt, and Tk verification entry points write to the same Rescue journal; a crash during verification remains incomplete/interrupted, not healthy.
- Rollback creates a separate durable attempt, stores per-step resource/results and an aggregate outcome, and remains limited to existing same-plan creation-marker allowlisted resources. Interrupted rollback is marked, never automatically repeated.
- Legacy journal arrays and incident records remain readable. The journal’s atomic fsynced replace and fail-closed malformed-data handling from Job 18 are retained. Prior retry/incident failures remain append-only.

## Validation

- Targeted command: `.venv/bin/python -m pytest -q tests/test_repair_outcome_job19.py tests/test_rescue_journal_job18.py tests/test_rescue_success_contract.py tests/test_rescue_job13b.py tests/test_rescue_python_requirement.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py` — **86 passed**.
- Additional focused restart/crash recovery subset: `.venv/bin/python -m pytest -q tests/test_rescue_journal_job18.py tests/test_repair_outcome_job19.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py` — **70 passed**.
- Broad command: `.venv/bin/python -m pytest -q --tb=no --ignore=tests/test_caffeinated_crustacean.py` — **366 collected, 341 passed, 23 failed, 2 skipped**. The 23 failures are 20 Qt/native GUI (`libGL.so.1` unavailable), two Tk (`tkinter` unavailable), and one test expecting historical Git tags missing from this checkout. The excluded Qt-dependent file fails collection on `libGL.so.1`. No new repair/journal/watch/artwork regression occurred in targeted tests. Native Ubuntu acceptance is not claimed.
- `compileall` and `git diff --check` passed.

## Next highest-impact M6 gap and Job 21 prompt

The next high-impact gap is reviewable user-facing repair history: the durable timeline exists at journal level, but there is not yet a unified CLI/Qt/Tk/ShellWatch attempt-history view with event ordering, evidence drill-down, and clear current-vs-historical result semantics.

**Job 21 — Repair History & Recovery UX:** Implement a read-only user-facing attempt-history view across CLI, JSON and available desktop surfaces that consumes the durable timeline and Job 19 outcome contract. Show chronological plan/attempt/operation IDs; approval state; execution/verification/rollback events; interruption and error details; resources; evidence; legacy status; and current verified status without converting historical command success into current health. Add safe filtering by project/incident and bounded output; never execute/resume from history. Reconcile ShellWatch incident attempts with Rescue events using stable IDs while preserving old persisted records. Add deterministic tests for event ordering, multiple retries, interrupted work, legacy data, JSON/interface consistency, and unavailable GUI dependencies. Run targeted and broadest available tests, report counts and host constraints, update tracker/changelog/M6 checkpoint/report, and create a checksum-verified cumulative Jobs 8–21 bundle retaining prior archives. Preserve risk/approval gates and Job 18 atomic persistence. M6 OPEN; M7 ON HOLD. No commits, pushes, merges, tags, releases, deployments, privileged operations, destructive cleanup, or history rewrites. Continue autonomously.
