# Job 26 — Headless Verification Presentation & GUI Parity

## Implemented

- Added `src/intentshell/rescue/presentation.py`, a GUI/native-library-independent immutable `VerificationView` with stable dataclass serialization and compact summary formatting. It projects operation/attempt/plan IDs, repair category, execution and verification states, method, expected/actual, evidence, limitations, uncertainty, safe next action, and approval requirement.
- Presentation fails closed: execution completion cannot establish verified success; a verified signal without evidence becomes unavailable; contradictory failed evidence prevents a verified-success state. It represents pending approval, interruption, partial work, rollback, verification failed/unavailable/skipped/not-applicable separately.
- Rescue history projection now includes a non-breaking per-attempt `presentation` property while retaining the Job 25 top-level history schema. CLI history terminal view and Tk/Qt Rescue history consume the same projection.
- CLI verify JSON includes per-check presentations; Qt Rescue verification uses the shared view for companion notifications and visible evidence/next step. Tk Rescue presents the same details; ShellWatch verification dialogs and notifications use shared truthful summaries.
- Kept Qt/Tk imports out of the view model. Preserved legacy verifier test compatibility with a non-executing `_resolve_project_python` hook.
- Added deterministic headless tests for evidence-backed success, execution-only uncertainty, failures/unavailable/skipped/not-applicable, interruption/approval/partial/rollback, contradictory and legacy evidence, Rescue/ShellWatch shape parity, stable JSON, and safe next actions.

## Validation

Targeted command:

```text
.venv/bin/python -m pytest -o addopts='' -q tests/test_verification_presentation_job26.py tests/test_job25_cli_dispatch.py tests/test_repair_history_job21.py tests/test_verification_matrix_job24.py tests/test_recovery_correlation_job23.py tests/test_rescue_job13b.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py
```

**80 passed in 1.69s.**

Broadest runnable command:

```text
.venv/bin/python -m pytest -o addopts='' -q --tb=no --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_m611_artwork_and_companion.py
```

**373 passed, 10 failed, 10 skipped in 26.05s.** All 10 reported failures are GUI-host dependency failures: 2 require tkinter; 8 require PySide6. The two excluded modules cannot collect without PySide6 (`test_m610_hardening.py`) and NumPy (`test_m611_artwork_and_companion.py`). The full suite cannot be run in this host. The previous Job 25 list of 10 GUI failures remains the same after fixing its sole non-GUI compatibility test. No native GUI, Ubuntu, or ROCm validation is claimed. `python -m compileall -q src/intentshell` and `git diff --check` pass.

Qt/Tk implementation was connected to the shared view model, but live visual/accessibility behavior cannot be exercised without these unavailable host libraries. M6 remains OPEN; M7 remains ON HOLD.

Cumulative source bundle: `dist/checkpoints/softshell-jobs8-26-source.zip` (247 entries), integrity-checked with `ZipFile.testzip()` and checksum verified using the adjacent `.sha256` file. See that checksum sidecar for the final bundle digest. The bundle contains the current source, tests, documentation, configs, and preserved repository artwork/checkpoints available in this workspace.

## Next highest-impact gap

**Job 27 — Verification Lifecycle & Desktop Delivery Audit.** Audit and complete the attempt lifecycle so every verification result (including per-check evidence and stable presentation) is persisted across Rescue and ShellWatch restart/history; ensure companion state and notifications never signal success without positive evidence; finish Qt/Tk dialogs with accessible expandable evidence and reduced-motion-safe status transitions; test fake views headlessly and run a native GUI smoke suite on an environment with PySide6/Tk/native graphics. Preserve approval gates and read-only verification, then rerun all validation and document host limitations. M6 OPEN; M7 ON HOLD.
