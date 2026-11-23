# Job 27 — Verification Lifecycle & Desktop Delivery Audit

## Implemented

- Rescue journal `record_verification` now appends complete structured verification results: schema/version, plan/attempt/operation IDs, method, expected/actual, each check and its evidence, normalized presentation, timestamp, limitations, failure/uncertainty and final status. It retains the original result/contract and does not rewrite prior event rows.
- History projection retains each verification retry in `verification_history`, including failures followed by success; latest view remains convenient. Existing Job 25 top-level JSON keys are unchanged.
- ShellWatch incident verification is now versioned with expected/actual/evidence/limitations and checked time. Previous verification evidence is appended to `verification_history` when a subsequent verify or repair outcome updates it. Failed verification does not resolve an incident; the existing independent registered HTTP check remains the success criterion.
- Qt incident verification companion events now require both a verified incident result and a verified shared presentation backed by evidence. Qt/Tk Rescue, Qt/Tk history, and Tk ShellWatch continue using the shared headless view; views include method, expected/actual, evidence, limitations/failure and recommended next action where applicable.
- Added deterministic lifecycle tests for restart persistence, failed-then-success retry history, interrupted verification recovery without replay, atomic persistence failure preserving the prior journal file, incident verification history, companion mapping and approval/non-success semantics.

## Validation

Targeted lifecycle/presentation/history/Rescue/ShellWatch command:

```text
.venv/bin/python -m pytest -o addopts='' -q tests/test_verification_lifecycle_job27.py tests/test_verification_presentation_job26.py tests/test_job25_cli_dispatch.py tests/test_repair_history_job21.py tests/test_verification_matrix_job24.py tests/test_recovery_correlation_job23.py tests/test_rescue_job13b.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py
```

**85 passed in 1.96s.**

Broad runnable command:

```text
.venv/bin/python -m pytest -o addopts='' -q --tb=no --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_m611_artwork_and_companion.py
```

**378 passed, 10 failed, 10 skipped in 27.02s.** All 10 test failures are explained by absent GUI host libraries: two import tkinter (desktop modules), eight require PySide6 (Qt companion/artwork/shutdown tests). The two excluded files also fail collection in this host because PySide6 and NumPy are absent. One formerly compatibility-sensitive Rescue verifier test now passes after restoring `_resolve_project_python` as a non-executing compatibility hook. No unexplained reproducible source failure remained in the runnable broad suite. `compileall` and `git diff --check` pass. No native Ubuntu/ROCm validation is claimed.

## Audit: remaining M6 implementation gap

The most consequential known unimplemented M6 feature is bespoke companion artwork for all mascot/state combinations: current state handling is predominantly procedural cues/poses and the repository's inventory explicitly has **0/60 bespoke state PNGs**. The other acceptance items (visual/interactive Ubuntu host review, final art sign-off, live host inference) are host/founder validations, not functionality to fake in this environment. See Job 28 below.

## Job 28 — Approved State Artwork Coverage & Runtime Fallback Integration

Implement an artwork-completion pipeline for the 5 mascots × 12 companion states without replacing, altering, or regenerating approved base artwork. First define a documented state-art manifest contract and validation tooling for exact mascot/state coverage, dimensions, alpha, bounds, file size, stable digest, and duplicate detection. Support importing separately approved assets into the existing slot architecture; keep absent art explicitly absent and retain current safe procedural fallback. Integrate valid per-state art into Qt and Tk companion renderers without changing state semantics, approval gates, reduced-motion, quiet-hours, accessibility labels, or shutdown behavior. Add headless manifest/import/fallback tests and GUI-independent renderer selection tests, plus environment-gated Qt/Tk smoke tests. Do not fabricate or generate artwork to claim approval; do not alter original lineup/reference pixels. Report actual coverage and remaining art slots; M6 stays OPEN and M7 ON HOLD.
