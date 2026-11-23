# Job 15 — Doctor health classification and M6 reliability

Date: 2026-11-21

## Doctor contract changes

- Doctor now classifies required runtime/data-store failures as ERROR (exit 1), optional GUI/shell-hook/interpreter/AI/learning capabilities as WARNING (exit 0), and checks that cannot be run as BLOCKED (exit 2). No shell configuration is edited.
- Qt and Tk are reported independently. Qt being healthy while Tk is unavailable produces a warning for the optional fallback, not a contradictory “all clear”; if Qt is absent but Tk works, the reduced capability is explicit. Missing Qt native-library guidance is derived from the observed missing library.
- `doctor --json` now emits structured status, success, exit code, severity-tagged checks, and captured messages. Its aggregate severity and exit behavior match the terminal report. Runtime ERROR and verification BLOCKED both retain nonzero process outcomes.
- Added deterministic tests for toolkit combinations, missing shell hooks, warnings, fatal runtime errors, blocked probes, JSON/terminal agreement, and non-mutating guidance.

## Additional M6 functional improvement

Rescue Python `requires-python` analysis previously used a substring/minor-version heuristic: it treated `==3.11` as satisfied by any `3.11.x`, and did not evaluate all common comparison clauses correctly. Replaced that with dependency-free evaluation of common numeric PEP 440 operators (`==`, `!=`, wildcard equality, inequalities, and compatible-release `~=`). Unsupported syntax remains explicitly unverifiable rather than being guessed satisfied. Regression tests prove that `==3.11` rejects `3.11.2`, while `==3.11.*` accepts it.

## Python-version fixture investigation

The two failures previously labeled host-sensitive were a real analyzer defect, not invalid tests: on host Python 3.11.2 the project requirement `==3.11` is not satisfied under exact PEP 440 matching. Fixed the source evaluator; retained the meaningful fixture assertions. Both tests now pass on this host, and all Rescue tests in the broad run pass.

## Validation

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' tests/test_doctor_health_job15.py tests/test_gui_deps_job14.py tests/test_m61_hardening.py tests/test_rescue_python_requirement.py tests/test_rescue.py::test_incompatible_python_version tests/test_rescue_hardening.py::test_python_incompatible_uses_real_interpreter_not_fake_venv` — **42 passed** after the final BLOCKED severity assertion.
- Broad available regression command: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts='' --tb=no --ignore=tests/test_desktop.py --ignore=tests/test_m611_artwork_and_companion.py --ignore=tests/test_caffeinated_crustacean.py` — **330 collected / 310 passed / 18 failed / 2 skipped**. All 18 failures are Qt/Tk-host-dependent: 17 fail importing/rendering PySide6 because `libGL.so.1` is missing, and one Tk companion test cannot import `tkinter`. The `test_cli_status_without_tkinter` failure from the prior run now passes. All two formerly failing Python-version tests pass.
- These omissions are limited to test files whose collection/import path requires unavailable host GUI libraries. No system packages were installed and no native Ubuntu GUI acceptance is claimed.
- `compileall`, `git diff --check`, and archive checksum/manifest verification pass after final changes.

## Milestone and next feature

M6 remains OPEN; M7 remains ON HOLD. The next high-impact incomplete user-facing behavior is M6 companion expression artwork: the procedural 12-state system is present but bespoke multi-pose state PNG coverage remains 0/60. Job 16 should improve the user-facing state/artwork gap safely (e.g., provide meaningful packaged vector-rendered state illustrations or a validated asset-generation pipeline) without pretending missing bespoke approved artwork exists; preserve honest manifest counts and add automated coverage. Native visual approval remains outstanding.

No commits, pushes, merges, tags, releases, deployments, history rewrites, privileged actions, or destructive cleanup were performed.
