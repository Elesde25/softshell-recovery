# Job 24 — Typed Repair Verification Matrix

## Implementation status

**Partial; not ready for acceptance.** Added a typed, read-only verification matrix at `src/intentshell/rescue/verification_matrix.py` with structured outcomes, bounded reads/subprocesses, safety boundaries and probes for Python environments/dependency metadata, npm lock/install consistency, Python syntax compilation, executable modes, project-file digests, JSON/TOML/INI parsing, and Git worktree diagnostics. Integrated the generic Rescue verifier to avoid starting arbitrary application/test/build/package scripts; application health remains explicitly unavailable. Added a typed CLI verification path with journal persistence. ShellWatch no longer treats an arbitrary plan verification string with exit code zero as proof; registered HTTP health checks remain supported and failure/unavailability are recorded distinctly. Legacy journal records remain readable.

Important gaps remain: Node dependency range semantics and Python dependency declaration support are limited; GUI result surfaces are not fully integrated; interruption/history contract is partial; Qt/Tk tests cannot run in this environment; matrix coverage does not yet satisfy every requested case (including build outcomes beyond syntax, conflict/restart, and all cross-interface parity). The Job 24 work should be continued rather than considered complete. Existing working-tree Job 23 additions were not fully preserved in the earlier baseline restoration of the Rescue CLI; one Job 21 CLI history regression now fails and must be repaired before declaring completion.

## Tests

Targeted command:

```text
.venv/bin/python -m pytest -q tests/test_verification_matrix_job24.py tests/test_recovery_correlation_job23.py tests/test_rescue_job13b.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py
```

Result: **66 passed**.

Broadest command:

```text
.venv/bin/python -m pytest -q --tb=no --ignore=tests/test_caffeinated_crustacean.py
```

Result: **398 collected, 2 skipped, 373 passed, 23 failed**. Most failures are environmental GUI dependencies (`libGL.so.1`, `tkinter`); additional Qt-dependent tests cannot import. One historical Job 21 CLI history assertion fails because the current CLI returns a list instead of the prior structured read-only result; this is a code regression requiring repair. No native Ubuntu/ROCm validation is claimed.

`compileall`, `git diff --check`, archive generation/checksum, and full contract audit remain outstanding. A cumulative Jobs 8–24 archive was produced at `dist/checkpoints/softshell-job24-source.zip`, preserving the prior Job 23 archive entries and replacing source/docs entries with this working tree. `zipfile.testzip()` reported no corrupt members; SHA-256 is `cf98196ce0b6eb1c947d01d4718b701ccbcceac138551cadfb566659d0ffeaa7`. It is a source snapshot of this **partial** state, not an acceptance bundle. M6 remains OPEN; M7 ON HOLD.

## Highest-impact unfinished item / Job 25 continuation

**Job 25 — Verification Parity, History Repair, and Acceptance Closure.** First restore Job 21/23 CLI JSON history behavior (the full broad run exposes `test_cli_json_uses_same_query_result` returning a legacy list rather than the structured history result); audit the Rescue CLI for preserved Job 23 recovery/history dispatch and avoid replacing whole modules when adding commands. Then complete Job 24: full supported declaration parsing and explicit semver constraints; Python build verification that does not mislabel syntax compilation as a successful build; typed config/Git/permission/file evidence; durable bounded attempt lifecycle and restart/conflict/interruption tests; Qt/Tk and ShellWatch contract display/unknown/safe-next-step parity; ensure all success/notification paths require verification. Run targeted and broad regression suites, classify environmental vs code failures, refresh report/checkpoint/tracker/changelog and rebuild the cumulative archive only after acceptance. Keep M6 OPEN until evidence closes all gates; M7 ON HOLD.

## Job 25 follow-up

The formerly reported history-JSON regression is repaired: `cmd_rescue_history` again calls the shared `query_history` projection and emits its stable object schema (`schema_version`, `read_only`, `total`, `attempts`, `truncated`), with filters/incident joins/legacy conversion retained. Malformed journals now produce stderr and exit code 2 instead of being silently swallowed. Recovery CLI dispatch calls the read-only assessor directly and preserves attempt IDs; parser now accepts `--attempt-id`. Added deterministic Job 25 dispatch/history regression tests.

This workspace was recreated without its earlier `.venv`; initially no pytest was installed. A local `.venv` with pytest and editable no-dependency project install was provisioned. Targeted command: `.venv/bin/python -m pytest -q tests/test_job25_cli_dispatch.py tests/test_repair_history_job21.py tests/test_verification_matrix_job24.py tests/test_recovery_correlation_job23.py tests/test_rescue_job13b.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py` — **74 passed**. `python -m compileall -q src/intentshell` and `git diff --check` pass.

Broad suite with Qt/numpy collection-blocked files excluded: `.venv/bin/python -m pytest -q --tb=no --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_m611_artwork_and_companion.py` — **11 failed, 6 skipped, 349 passed**. 10 of 11 failures are GUI-dependent (`tkinter`/Qt imports or `libGL.so.1`); the remaining Qt shutdown test also cannot instantiate Qt due to absent native Qt runtime. Collection of the full tree fails before execution because PySide6 is missing in `test_m610_hardening.py` and numpy is missing in `test_m611_artwork_and_companion.py`. After editable installation, `tests/test_cli.py` passes **6/6**; the five CLI failures from the initial bare-environment broad run were due to the uninstalled console entry point, not source defects. The prior Job 24 broad result's historical Git-tag test and other Qt/Tk failures are documented in its original section; this run did not reproduce the historical tag failure. No reproducible non-GUI source regression remains in the broad runnable suite. Qt/Tk-facing parity remains unvalidated due absent libraries.
