# Job 13 — Rescue verification and rollback reliability

Date: 2026-11-21

## Delivered

- Execution remains distinct from verification: successful commands do not assert health. Verification returns explicit per-check outcomes (`verified`, `failed`, `unavailable`, `skipped`, or `not_applicable`); overall success requires positive application-health evidence and no failed checks. A clean process exit alone is insufficient.
- Verification no longer probes external network connectivity. Its health proof is limited to a newly observed loopback listener plus a successful HTTP response. The verifier records a structured `success` and `status`; CLI terminal/JSON exit outcomes reflect that result and the per-project journal retains the same result.
- The run CLI now returns nonzero for incomplete execution in text and JSON modes. Risk classes and approval gates remain unchanged.
- Execution plans use a stable SHA-256 identity. Rollback requires a matching successful step record and matching artifact marker. Only supported project-local artifacts are eligible; pre-existing/unproven resources are preserved.
- Rollback records outcomes per step and attempt. Partial rollback cannot report full success; errors include the affected operation/step record. Already absent targets are repeat-safe. Failed attempt evidence remains in journal when a later retry succeeds.
- Rollback CLI uses the persisted plan rather than generating a changed plan.
- Added deterministic tests for health success, clean-exit-without-health, partial rollback and preservation, rollback operation failure, successful retry, repeat attempt, and journal history preservation.

## Validation (exact)

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' tests/test_rescue.py tests/test_rescue_hardening.py tests/test_rescue_success_contract.py tests/test_rescue_job13b.py` — **38 collected, 36 passed, 2 failed**. Both failures are the known Python 3.11.2-sensitive `==3.11` fixture assertions: `test_incompatible_python_version` and `test_python_incompatible_uses_real_interpreter_not_fake_venv`.
- Targeted non-version-contract subset (Job 13B four tests + three success contract tests + the two rollback tests): **9 passed** before final small removal of the external ping probe; the full Rescue run above was rerun after that change and confirms the same 36 pass / 2 known failures.
- Broad available run: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' --ignore=tests/test_desktop.py --ignore=tests/test_m611_artwork_and_companion.py --ignore=tests/test_caffeinated_crustacean.py -k 'not incompatible_python_version and not python_incompatible_uses_real_interpreter_not_fake_venv'` — **298 collected, 296 selected, 273 passed, 21 failed, 2 skipped, 2 deselected**. Failures are host dependency/collection limitations in Qt/Tk-facing tests (`libGL.so.1` or missing `tkinter`) and existing desktop dependency-diagnostic expectations under this host's missing libraries; no Rescue failure occurred in this run. This is not a clean suite result.
- Earlier broad collection attempt was blocked by `libGL.so.1` in `test_caffeinated_crustacean.py`; no native libraries were installed. No native Ubuntu validation is claimed.
- `compileall`, `git diff --check`, and SHA-256 sidecar verification passed.

## State and next work

M6 remains OPEN; M7 remains ON HOLD. The next highest-impact M6 task is robust first-run GUI dependency handling that independently diagnoses Qt shared-library and Tk availability, gives actionable guidance without masking the missing-toolkit case, and has deterministic subprocess tests. Native Ubuntu/Qt/Tk lifecycle and visual acceptance remain necessary after implementation.

No commits, pushes, merges, tags, releases, deployments, history rewrites, privileged installs, or destructive cleanup were performed.
