# Job 14 — GUI dependency diagnostics and startup reliability

Date: 2026-11-21

## Changes

- Toolkit probing remains independent: PySide6 QtWidgets import and tkinter import are separately attempted, and result states now identify available, missing Python module, missing native library, or other unavailable import. A working toolkit is never summarized as “none”.
- Headless startup reports each toolkit separately and returns success when at least one is available. An explicitly requested `--toolkit qt` or `--toolkit tk` is validated as requested even in headless mode; it cannot be silently satisfied by the other toolkit.
- For broken Qt native libraries, help distinguishes system-library failure from an absent PySide6 module, provides Ubuntu apt remediation guidance, and explains an explicit Tk option when Tk works. No privileged command is executed.
- Fixed `cmd_desktop` to propagate the launcher’s nonzero result instead of discarding it. Auto fallback remains visible and explained; explicit toolkit requests remain explicit.
- Non-GUI commands retain lazy toolkit imports. `softshell status` works without either toolkit.
- Added deterministic mocked import/startup tests covering all requested availability combinations, explicit and auto selection, headless behavior, diagnostics, and launcher exit propagation.

## Investigation of prior GUI-related failures

The prior broad selection reported 21 failures. Reproduction with the current source and expanded selection reports 19 failures, 2 skipped, and 288 passed. Two former startup/diagnostic failures now pass (`test_desktop_friendly_error_when_tk_missing`, `test_homebrew_python_shadowing_simulation`). The remaining 19 are classified as:

- 17 Qt-facing failures blocked by the host's missing `libGL.so.1` during PySide6 imports (Qt widget rendering, companion UI/lifecycle, and importability tests). These do not establish source defects; native GUI behavior remains unvalidated.
- 1 companion-engine test blocked because host Python lacks `tkinter`.
- 1 `test_cli_status_without_tkinter` failure: its `doctor` subprocess returns nonzero because the actual host reports GUI native-library and shell-hook issues; the test expects doctor success despite these environment diagnostics. The non-GUI `status` command itself passes. This expectation was not weakened and no host configuration was altered.

## Validation

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' tests/test_gui_deps_job14.py tests/test_m61_hardening.py::test_desktop_friendly_error_when_tk_missing tests/test_m61_hardening.py::test_homebrew_python_shadowing_simulation` — **15 passed**.
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' tests/test_m61_hardening.py` — **8 collected, 7 passed, 1 failed** (`test_cli_status_without_tkinter`, host doctor issues described above).
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' --tb=no --ignore=tests/test_desktop.py --ignore=tests/test_m611_artwork_and_companion.py --ignore=tests/test_caffeinated_crustacean.py -k 'not incompatible_python_version and not python_incompatible_uses_real_interpreter_not_fake_venv'` — **311 collected / 309 selected / 288 passed / 19 failed / 2 skipped / 2 deselected**. The 19 are the host dependency/diagnostic cases classified above; the two known Python-version fixture failures were deliberately deselected and are reported separately from this run.
- Existing full collection limitation remains: PySide6 collection can fail on missing `libGL.so.1`. No native Ubuntu test, system install, or display acceptance is claimed.
- `compileall`, `git diff --check`, and cumulative bundle checksum verification passed.

## Milestone state and next work

M6 remains OPEN; M7 remains ON HOLD. Next highest-impact defect: startup/doctor health semantics conflate optional GUI availability with overall non-GUI CLI health, while `doctor` can fail due to absent user shell integration. Job 15 should define and test an explicit severity/exit-code policy (fatal runtime defects versus optional capability warnings), retaining honest diagnostics and not suppressing real setup issues. Native Ubuntu Qt/Tk validation remains required.

No commits, pushes, merges, tags, releases, deployments, history rewrites, privileged operations, or destructive cleanup were performed.
