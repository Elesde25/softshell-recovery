# Job 25 — Verification Completion & Regression Repair

## Implemented

- Restored Rescue history CLI to use the shared read-only `query_history` schema, including filters, incident links, legacy projection, ordering, and bounded results.
- Replaced silent journal parse exception swallowing with stderr reporting and exit status 2.
- Restored read-only `rescue recover` dispatch directly to `assess_recovery`; added `--attempt-id` parser support.
- Added deterministic tests for history schema/filters/legacy records/corruption errors, recovery dispatch, and script non-execution.
- Job 24 typed matrix and CLI verification journaling remain in place. Verification never starts project scripts, installers, package managers, or repair commands.

## Validation

Targeted:

```text
.venv/bin/python -m pytest -q tests/test_job25_cli_dispatch.py tests/test_repair_history_job21.py tests/test_verification_matrix_job24.py tests/test_recovery_correlation_job23.py tests/test_rescue_job13b.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py
```

**74 passed.** Additional CLI: `.venv/bin/python -m pytest -q tests/test_cli.py` — **6 passed**.

Broad runnable tree:

```text
.venv/bin/python -m pytest -q --tb=no --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_m611_artwork_and_companion.py
```

**349 passed, 11 failed, 6 skipped.** All 11 remaining failures are GUI-host-dependent (Tkinter/PySide6/native `libGL.so.1`); full collection also requires missing PySide6 and numpy. See `docs/JOB24_REPORT.md` for detailed classification and exact environment setup. `compileall` and `git diff --check` pass.

Cumulative source snapshot: `dist/checkpoints/softshell-jobs8-25-source.zip` (244 files), validated with `ZipFile.testzip()` and SHA-256 `cfaca666ab8a5f6efb96e994752eddc30f2b3c4480dba9fa0b43cf02105770bb`. Existing repository artwork/checkpoint files present in the checkout are included; no previous archive was available in this fresh workspace snapshot, so this bundle is rebuilt from the current repository tree rather than chained from the absent Job 24 zip.

## Status

CLI history regression fixed and targeted. GUI integration parity and native GUI validation remain outstanding. No native Ubuntu/ROCm acceptance is claimed. M6 OPEN; M7 ON HOLD.

## Next job

**Job 26 — Headless Verification Presentation Contract & GUI Parity**

Implement a GUI-independent typed view model/presenter for verification results with method, expected state, actual observation, evidence, failure/uncertainty, and safe next action. Integrate the same presenter into Qt and Tk Rescue/ShellWatch surfaces, preserving outcome statuses and incident/attempt IDs. Ensure imports and contract tests run without PySide6/Tk; provide clear optional-dependency behavior and avoid rendering secrets. Add fake-view integration tests for verified/failed/unavailable/skipped/not-applicable outcomes, restart/history consistency, notification suppression unless independently verified, and accessible status text. Do not execute project scripts or perform automatic recovery. Run all available headless tests; report Qt/Tk/native desktop checks separately when host dependencies are absent. M6 stays OPEN until GUI-host acceptance criteria are evidenced; M7 stays ON HOLD.
