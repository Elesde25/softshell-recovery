# Job 11 — Test Environment Recovery & M6 Functional Hardening

**Date:** 2026-11-21
**Branch:** `arena/d5bd2294-softshell-recovery` (kept unchanged)
**Milestone state:** M6 OPEN; M7 ON HOLD.

## Initial inspection

At start, the branch was `arena/d5bd2294-softshell-recovery`, the worktree contained the Job 8–10 edits, HEAD was `6b189b9`, and no Job 10+ report or implementation existed. The repository contains no runtime Python dependencies in `pyproject.toml`; tests additionally need pytest, PySide6, NumPy, Pillow, and SciPy. System Python is Python 3.11.2. Tkinter and Linux Qt runtime libraries (`libGL.so.1`, `libEGL.so.1`, `libxkbcommon.so.0`, `libdbus-1.so.3`) are absent.

Reviewed `PRODUCT_BIBLE.md`, `ROADMAP.md`, and `TRACKER.md`. The remaining M6 acceptance items are native Ubuntu/Wave display and host-system verification, plus founder review of any optional artwork expectations. The roadmap explicitly gates M7 and later on M6 approval; no later milestone was started. The recovery checkout still has one commit and zero tags; historical recovery claims are false in this checkout.

## Implemented

### Repeatable test setup

- Added `requirements-test.lock` with the exact Python 3.11 dependency set used for this recovery checkout.
- Added executable `scripts/setup-test-env.sh`. It creates/reuses `.venv`, installs the lock and editable project into that venv, optionally runs pytest, and only prints—not executes—Ubuntu system-package guidance. It does not modify system Python or invoke sudo.
- Added `*.egg-info/` to `.gitignore` so editable installation does not pollute the tracked workspace.

### GUI dependency handling / headless diagnostics

- Fixed `softshell desktop --no-gui` and implicit headless checks: the CLI previously attempted to import every Qt/Tk screen, and in a PySide6-present-but-missing-`libGL` environment it emitted the wrong error before reaching the dependency diagnostic. It now delegates to the lightweight toolkit probe and exits nonzero, with actionable instructions, when neither GUI toolkit is usable.
- Expanded the no-toolkit guidance to include the exact Ubuntu/Debian `python3-tk` package and the requirement that it match the active interpreter.
- Updated regression expectations to verify honest toolkit diagnostics and no traceback.

### Keyboard focus accessibility

- Added explicit two-pixel focus borders for push/tool buttons, checkboxes, radio buttons, combo boxes, line edits, and spin boxes. Primary buttons use a white ring; sidebar navigation uses `#CBD5E1`; other controls use the high-contrast badge blue. Added an automated selector regression test.

### ShellWatch error recovery observability

- The poll loop previously swallowed an unexpected outer-cycle exception without recording it. Added atomic, bounded `_last_error` / timestamp persistence, exposed by `health_status()`, and clears the error after the next successful tick. Error persistence is best-effort and cannot terminate the monitor.
- Added tests for error recording, successful recovery clearing, and health output.

## Validation evidence

**Environment rebuild:** `scripts/setup-test-env.sh --test` installed/reused the locked pytest 9.2.0, PySide6 6.12.0, NumPy, Pillow, SciPy, and editable `softshell` into `.venv`. No system Python changes or paid services. It reports the absent Tk and system Qt libraries.

**Full suite attempt (current tree):** `pytest` stops during collection at `tests/test_caffeinated_crustacean.py` because PySide6 cannot load `libGL.so.1`. Latest attempt reports **306 collected items / 1 collection error**; no valid full-suite pass/fail total is available from this run. We did not substitute fake Tk or synthetic GL libraries.

**Runnable regression subset:**

- Broad non-native selection: **249 selected, 245 passed, 2 failed, 2 skipped, 10 deselected**. The two failures are the existing `requires-python == "3.11"` expectation tests running on Python 3.11.2. The two skips are pre-existing integration skips. No other failure in that selection.
- Job 11-targeted GPU/readability/focus/dependency checks: **16 passed, 15 deselected** (`tests/test_m613_readability_gpu_deps_shutdown.py`).
- AI and ShellWatch subset including all existing `tests/test_watch.py` and new recovery tests: passed in the broad run; all six `tests/test_ai.py` and 27 existing watch tests plus the two new tests passed.
- CLI headless, desktop no-GUI diagnostic, and the existing no-Tk interpreter regression: **4 passed** after the fix.
- `compileall` for edited Python files and `bash -n scripts/setup-test-env.sh`: passed. `git diff --check`: passed.

The broad selected run excluded 10 tests that require PySide6 native libraries or real Qt shutdown rendering. No offscreen display could be initialized with the actual Qt runtime libraries missing. Historical Job 8 shimmed Qt results are not evidence for this Job 11 run.

## Remaining defects / blockers

- Full Qt suite and shutdown rendering remain blocked by missing system shared libraries. Install the Ubuntu packages from the script's diagnostic on an actual Ubuntu machine; no apt operation was attempted here.
- Tk fallback tests requiring real `tkinter` are blocked by absent `python3-tk` in this image.
- GPU parsing remains fixture-tested, not hardware-tested; this host has no ROCm GPU.
- Native keyboard navigation, focus traversal, animation behavior, companion lifecycle, and visible contrast remain founder-host verification items.
- Two Python-version fixture tests remain environmental on Python 3.11.2; the missing-history tag test remains a recovery-integrity blocker in the full tree.
- No change to AI provider implementation was warranted by reviewed `test_ai.py` results; deterministic failure path tests passed. No replacement/mock providers were introduced.

## Changed files in Job 11

`.gitignore`; `requirements-test.lock`; `scripts/setup-test-env.sh`; `src/intentshell/cli.py`; `src/intentshell/desktop/app.py`; `src/intentshell/desktop/gui_deps.py`; `src/intentshell/desktop/qt_theme.py`; `src/intentshell/watch/daemon.py`; `tests/test_desktop.py`; `tests/test_m613_readability_gpu_deps_shutdown.py`; `tests/test_watch_daemon_recovery.py`; `docs/CHANGELOG.md`; `docs/DEVELOPER.md`; `docs/JOB8_REPORT.md`; `docs/JOB11_REPORT.md`; `docs/M6_CHECKPOINT_v0.6.11.md`; `docs/TRACKER.md`.

A source handoff bundle and SHA-256 sidecar are stored in `dist/checkpoints/softshell-job11-source.zip` and `dist/checkpoints/softshell-job11-source.sha256`; the archive has its own `MANIFEST.sha256`. Outer and internal hashes were verified. Arena workspace artifacts can be ephemeral; keep a downloaded copy for durable storage.

No commit, merge, push, tag, release, deploy, destructive cleanup, privileged installation, or Git history operation was performed. M6 remains OPEN; M7 remains ON HOLD.

**Next actionable task:** have a native Ubuntu 26.10 host install the listed runtime packages and matching `python3-tk`, then run `scripts/setup-test-env.sh --test` and complete live GUI/keyboard/companion, ROCm, and ShellWatch health acceptance.
