# Job 10 — Inline Qt Contrast Audit & Approved Palette

**Date:** 2026-11-21
**Branch:** `arena/d5bd2294-softshell-recovery` at recovery snapshot `6b189b9`
**Scope:** Continue verified Job 8/9 fixes; no Git history or release operations.

## Completed changes

Founder directive in this job explicitly approves `#D63535` for text-bearing red surfaces, `#FF7A7A` for the logo mark on navy, and an 8pt minimum. Those choices are already represented by `BRAND_ON`, `BRAND_LOGO`, and the typography floor in `qt_theme.py`; retained and expanded use in inline screen styling.

An additional source audit found inline styles bypassing the shared stylesheet. Fixed:

- Replaced low-opacity white sidebar labels with `#CBD5E1` so copy meets contrast on navy.
- Raised inline PySide6 labels below 8pt to 8pt across Command Center, Crab Shack, and companion text styles.
- Replaced inline `#64748B` copy on light backgrounds with approved `#475569` secondary text.
- Changed the Crab Shack checked profanity control from white on `#EF4444` (fails AA) to white on `#D63535` (passes AA); changed the success-toggle checked surface from white on `#10B981` (fails) to white on `#047857` (passes).
- Added a regression test that scans inline style font sizes and checks both text-bearing surfaces against AA.

Files changed in this follow-up: `src/intentshell/desktop/qt_app.py`, `qt_crabshack.py`, `qt_companion.py`, and `tests/test_m613_readability_gpu_deps_shutdown.py`, in addition to the existing Job 8 modified/untracked files. `docs/TRACKER.md`, this report, `docs/JOB8_REPORT.md`, and the M6 checkpoint record the follow-up.

## Validation and limits

- `python3 -m compileall -q` on the three edited Qt modules and the regression test: **passed**.
- `git diff --check`: **passed**.
- Static search for inline text styles below 8pt and low-opacity sidebar text: no remaining matches except a 65%-white **decorative accent bar** in `qt_components.py` (not text).
- Full pytest could **not be rerun** after this follow-up: at test time `.venv/` had disappeared and `/usr/bin/python3` has no pytest. No apt/network install attempted. The last full-suite evidence before the inline audit remains 309 collected / 304 passed / 3 failed / 2 skipped; that count does not include the newly added regression test.
- No Qt rendering, live GPU, or native Ubuntu test performed. Native accessibility/visual acceptance remains pending.

No Job 10-or-later report existed at inspection start; this is the first such record. There is no existing changelog file; `docs/TRACKER.md` and this report serve as the project's current engineering change record. Git state independently remains one commit and zero tags, so the claim that history was recovered is false for this checkout. No history reconstruction, destructive cleanup, commit, push, merge, tag, release, or M7 work was performed. M6 remains OPEN; M7 remains ON HOLD.

**Next actionable task:** restore the test environment non-destructively, run the full suite and new inline-style test, then hand off to native Ubuntu visual and ROCm validation.
