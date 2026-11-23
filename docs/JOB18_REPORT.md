# Job 18 — End-to-End Repair & Independent Verification

## Audit and implementation

Audited Repository Rescue execution, plan risk/approval gates, journal persistence, rollback evidence, Rescue verification, ShellWatch plan-bound approval and independent verification, and Qt/Tk handlers. Existing policy safeguards were retained: generic approval does not authorize HIGH/privileged operations; DESTRUCTIVE remains blocked; Rescue aggregate success already required every step to complete; ShellWatch separately records verification rather than equating command success with repair health.

Implemented a durability gap in `src/intentshell/rescue/journal.py`: history writes previously overwrote the journal directly and swallowed every save failure; invalid persisted data was silently treated as an empty history. Journal updates now serialize to a same-directory temporary file, flush/fsync and atomically replace the destination. Write errors propagate (temporary files are cleaned), and malformed/non-list history raises a clear error without altering the original evidence. This prevents silent history loss and allows the executor/caller to report persistence failure instead of success. Restart recovery remains through journal reload and was tested.

Job 18 audit found the existing Rescue verifier already returns per-check `verified`, `failed`, `unavailable`, `skipped` and `not_applicable` values plus overall status and evidence details. Existing execution aggregation and rollback protections are retained; the new work does not loosen approval or add unsafe rollback. The broad repair tests exercise approval denial, dry-run, incomplete/partial execution, verification and rollback contracts from prior Jobs.

## Tests and exact results

- Focused durability, existing Rescue/verification/rollback, ShellWatch, Job 16 companion and Job 17 artwork set: **53 passed** (`tests/test_rescue.py`, `test_watch.py`, `test_watch_daemon_recovery.py`, `test_rescue_job13b.py`, `test_rescue_success_contract.py`, `test_rescue_python_requirement.py`, `test_artwork_import_job17.py`, `test_companion_visuals_job16.py`, `test_rescue_journal_job18.py`). The overlapping subrun of journal/targeted suites passed **26/26**.
- Broadest runnable suite: **360 collected; 335 passed; 23 failed; 2 skipped**, excluding `tests/test_caffeinated_crustacean.py`, which cannot be collected due to Qt `libGL.so.1` absence. Failures: 20 Qt/native-GUI failures caused by missing `libGL.so.1`, two Tk imports caused by missing `tkinter`, and one historical checkpoint test requiring unavailable Git tags. No repair, journal, ShellWatch, or artwork regression appeared in the focused suites. No dependency was installed and native Ubuntu acceptance is not claimed.
- Full invocation without exclusion stopped during collection on `tests/test_caffeinated_crustacean.py` because PySide6 cannot load `libGL.so.1`.
- `compileall` and `git diff --check` passed.

## Scope and next feature

M6 remains OPEN; M7 remains ON HOLD. Job 17 artwork, original assets, and Job 16 overlays remain preserved. No commit, push, merge, tag, release, deployment, privileged operation, destructive cleanup, or history rewrite was performed.

Highest-impact unfinished M6 feature: harmonize actionable verification evidence and rollback outcome across all interfaces, especially ShellWatch’s GUI/CLI/journal records and Rescue’s per-resource verification evidence, so every user sees the same final state and reason.

### Complete Job 19 prompt

**Job 19 — Unified Repair Outcome & Evidence Contract:** Audit Repository Rescue and ShellWatch end-to-end paths (CLI, Qt, Tk, journal, incident state, rollback) and identify any remaining outcome mismatch. Implement one explicit result contract covering execution status, independent verification status (`verified`, `failed`, `unavailable`, `skipped`, `not_applicable`), timestamp, affected resources, evidence, per-step errors, and rollback status. Command exit status alone must never establish health. Ensure GUI, CLI, JSON output, journal and persisted incident state expose consistent semantics; dry-run, approval denial, blocked operations, partial execution, interruption and failed verification remain incomplete/non-success. Preserve plan-bound approvals and risk classifications. Rollback must remain confined and creation-evidence-backed, preserve pre-existing/unrelated data, and require authorization for destructive or privileged actions. Add deterministic GUI-independent tests for success, each verification outcome, restart recovery, partial execution, approval denial, interruption, rollback failure and repeated rollback. Exercise actual app paths where feasible; no external services or privileged operations. Run targeted and broadest available suites, report exact counts, distinguish environment failures, update tracker/changelog/M6 checkpoint and Job 19 report, and create a checksum-verified cumulative Jobs 8–19 source bundle while retaining earlier checkpoints. M6 OPEN, M7 ON HOLD. Proceed autonomously; no commits, pushes, merges, tags, releases, deployments, privileged operations, destructive cleanup or history rewrites.
