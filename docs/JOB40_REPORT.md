# Job 40 — Regression Coverage Completion & Native Handoff

## Audit of the eleven historically excluded test modules

“Temp-fixture suite” means tests may create files, isolated XDG state, shell layouts or subprocesses under pytest temporary directories. They do not indicate read-only behavior in the literal filesystem sense, but the audited paths do not target real user data or host configuration. No repairs or privileged operations were run. The attempted module batch below did not reach all eleven because 3 modules failed collection first.

| Module | Functionality / equivalent coverage | Why excluded / necessary now? | Result / remaining risk |
|---|---|---|---|
| `test_caffeinated_crustacean.py` | Blooper probability, intensity text, preview isolation, PTY behavior; overlaps companion/state tests | Qt import at module scope; exclusion necessary in this Python env (PySide6 unavailable), not all assertions are GUI-bound | Not collected: missing PySide6. No equivalent coverage of Qt badge/PTY integration beyond relevant existing companion tests. |
| `test_m610_hardening.py` | Shell-hook migration/reversal, sprite/theme behavior, M6 hardening | Module-level PySide6 import; mixed pure logic and GUI tests | Not collected: missing PySide6. Hook behavior has separate Job 15/16 and interpreter fixture tests; GUI sprite route remains uncovered here. |
| `test_desktop.py` | CLI/headless desktop, isolated XDG monitoring/config, imports/themes | No module-level Qt import, but dashboard imports Tk; exclusions unnecessary for every test, necessary for full module in this env | Attempt: 2 failures (missing tkinter); other collected tests contributed to the aggregate 64 passed. Tests redirect XDG for stateful cases; no host state mutation observed. |
| `test_m612_job4_companion.py` | Companion engine, approved art, Qt rendering, lifecycle and success predicate | Test helpers import PySide6/Tk in tests; mixed GUI and potentially pure contracts | Attempt: GUI-related failures from missing PySide6/Tk; contained GUI cases unrun. Some engine assertions lack dependency-independent equivalent coverage. |
| `test_m613_readability_gpu_deps_shutdown.py` | Readability/theme, GPU cards, GUI deps and shutdown | Qt imports for GUI paths; exclusion reasonable for module, not all pure probes | Attempt: 1 failure from missing PySide6; other collected tests contributed to aggregate counts. The batch had 10 skips total, not all attributable to this module. GPU provenance has independent Job33/34 fixture tests; Qt shutdown native remains unverified. |
| `test_m611_artwork_and_companion.py` | Artwork inventory/integrity, approval and sprite behavior | NumPy import at collection; module combines pure artifact tests with GUI | Not collected: NumPy missing. Equivalent partial coverage in artwork import/readiness/runtime tests; legacy module's unique assertions remain unavailable. |
| `test_integration.py` | Interactive shell hooks and setup/teardown roundtrip | Executes hooks/setup/teardown, though against temporary HOME; not strictly read-only | Not in individual run after earlier collection abort. Run only in isolated temp fixture category after review; hook contract has non-mutating alternatives. Some host-shell compatibility remains unobserved. |
| `test_interpreter_resolution.py` | Bash/Zsh/Python resolution and fake Homebrew/Conda layouts | Subprocess/shell simulation writes temporary trees; not strictly read-only but isolated | Not in individual run after collection abort. Other resolver tests overlap; fake executable edge paths remain useful coverage. |
| `test_repair_outcome_job19.py` | Typed execution/verification/rollback outcomes and incident mapping | Fixture mutation/mock adapters rather than live repair; exclusion was over-conservative for isolated fixture run | In batch: passed within 64 passing test count (8-module run); real operation safety is not implied. Separate verifier/journal tests cover evidence contracts. |
| `test_rescue_job13b.py` | Positive verification, no project-script execution, journal fixture | Uses temporary fixture and mocks; not host-read-only literally, but safe isolated | In batch: covered among 64 passes. Real recovery path remains disallowed and untested. |
| `test_rescue_success_contract.py` | Approval, dry-run and all-step success invariants | Temporary plans/mock execution; not real resource repair | In batch: covered among 64 passes. No live repair was invoked. |

## Coverage runs and categories

### Strictly read-only broad regression

Exact command (same stable safety selection as Job 39):

```bash
PYTHONPATH=src .venv/bin/python -m pytest -o addopts= -q \
  --ignore=tests/test_caffeinated_crustacean.py \
  --ignore=tests/test_m610_hardening.py \
  --ignore=tests/test_desktop.py \
  --ignore=tests/test_m612_job4_companion.py \
  --ignore=tests/test_m613_readability_gpu_deps_shutdown.py \
  --ignore=tests/test_m611_artwork_and_companion.py \
  --ignore=tests/test_integration.py \
  --ignore=tests/test_interpreter_resolution.py \
  --ignore=tests/test_repair_outcome_job19.py \
  --ignore=tests/test_rescue_job13b.py \
  --ignore=tests/test_rescue_success_contract.py
```

Result: **396 passed**, no failures or skips, 19.92 s. This intentionally excludes 11 modules and does not count them as passed.

### Isolated temporary-fixture / GUI-sensitive modules

First attempted all eleven together; collection stopped with 3 import errors: PySide6 missing in `test_caffeinated_crustacean.py` and `test_m610_hardening.py`, NumPy missing in `test_m611_artwork_and_companion.py`.

Then ran the other eight modules:

```bash
PYTHONPATH=src .venv/bin/python -m pytest -o addopts= -q \
  tests/test_desktop.py tests/test_m612_job4_companion.py \
  tests/test_m613_readability_gpu_deps_shutdown.py tests/test_integration.py \
  tests/test_interpreter_resolution.py tests/test_repair_outcome_job19.py \
  tests/test_rescue_job13b.py tests/test_rescue_success_contract.py
```

Result: **64 passed, 10 skipped, 10 failed**, 12.50 s. All ten failures were collection/runtime imports for unavailable `tkinter` or `PySide6` in GUI-sensitive assertions, not observed behavioral regressions. Ten skips were explicit environment/conditional skips (not passing evidence). Tests that did run use temporary directories/config roots or mocks; no live repair or host configuration modification was observed. It is inappropriate to call this batch green.

The current module totals are not “all tests in the eleven modules”: 3 modules never collected due missing dependency; eight-module run had 10 dependency failures and 10 skips. Existing broad 396-pass result remains distinct.

### Other validation classes

- Acceptance/security-focused current set: **30 passed** in Job 39; no code change to these components in Job 40.
- GUI-dependent tests: no complete GUI suite result; PySide6 and tkinter unavailable in the sandbox. Any imported GUI test that failed is reported above, not passed.
- Native hardware tests: **0 run**. No AMD GPU, ROCm, native Ubuntu 26.10 or physical telemetry claim.
- Fixture-mutating tests: results explicitly separated above. No tests ran against real user resources; no automatic repair was invoked.

## Critical integration contracts reviewed

Approvals/rollback remain authorization-gated; dry-run and partial step outcomes cannot report complete success. Verification requires positive, independent evidence. ShellWatch recovery does not convert execution success into verification; notification routing/deduplication and GPU BDF/provenance have independent Jobs 29/33/34 tests in broad suite. Artwork digest/provenance gates have Jobs 28/31 tests. Acceptance intake security has Job 39 tests. Journal restart/interruption contracts have Job 18/20/27 tests. No reproducible source defect was found in this review; no product code changes were warranted. Remaining meaningful automated gap: GUI-bound assertions in three collection-blocked modules and the GUI portions of two partially run modules need execution in an environment with declared project test dependencies; this is an environment limitation, not authorization to install them here.

## Native acceptance handoff

Harness entry point is `bash scripts/m6-native-acceptance.sh --skip-tests --output <new-report.json>`; it selects explicit `$PYTHON`, active `$VIRTUAL_ENV/bin/python`, repository `.venv/bin/python`, then `python3`, and adds checkout `src/` to `PYTHONPATH`. It runs the acceptance module, not an installer. The native 26.10 host must have a working Python runtime and an existing checkout/package with source files; the `--skip-tests` preflight avoids running test suite. Use a fresh, user-owned output file path. Verify host release and interpreter before invocation. Do not run the full `--output` suite on the native machine unless its tests have been reviewed for side effects; Job 40 does not authorize that.

Current external evidence still required:

- **M6-01, M6-02:** Qt and Tk startup on Ubuntu 26.10 interactive desktop.
- **M6-03:** human review of scaling, focus, contrast and controls.
- **M6-04, M6-06:** companion state/mask switching, fallback and reduced motion visually reviewed.
- **M6-05:** artwork rendering/readiness and existing founder-approved art provenance; no new art or overwrite.
- **M6-07, M6-08:** notification/history/actions and real session notification/tray fallback without inducing an event.
- **M6-09, M6-10:** existing safe ShellWatch incident and Rescue history/assessment viewed read-only.
- **M6-11:** preserve approval/verification/rollback gates; do not execute repairs as acceptance.
- **M6-12:** RX 7900 XTX identity and telemetry compared against read-only independent provider output with BDF, units, version and timestamp; no enumeration-based mapping.
- **M6-13:** clean shutdown and worker/timer observation.
- **M6-14:** GUI/CLI result cross-check.
- **M6-15:** Ubuntu 26.10 runtime/dependency preflight.
- **M6-16:** approved non-mutating shell-hook/host integration inspection.
- **M6-17:** explicit founder acceptance and release-readiness approval.

The exact checklist is `docs/M6_NATIVE_ACCEPTANCE_CHECKLIST.md`; provenance procedure is `docs/ACCEPTANCE_EVIDENCE_RECONCILER.md`. Hash integrity does not authenticate host/operator identity. M6 remains OPEN and M7 ON HOLD. No external blocker can be resolved safely in this sandbox: GUI dependencies/native host/hardware and independent authorization require access to the target environment and authorized human review.

## Confirmed defects, exclusions, next action

- Confirmed source defects found in Job 40 review: **none**.
- Confirmed environment blockers: unavailable PySide6, tkinter, NumPy for full excluded-module collection; no target Ubuntu 26.10 GUI or GPU access.
- Cumulative handoff: `dist/checkpoints/softshell-jobs8-40-handoff.zip` and adjacent checksum; ZIP integrity and outer SHA-256 passed, embedded manifest **300 entries, zero mismatches**. Previous Jobs 8–37/38/39 archives remain preserved.
- Next actionable task: execute the exact read-only preflight and requirement checklist on the actual Ubuntu 26.10 target, package evidence with the verified offline intake, and obtain independent provenance plus explicit approval. No further software feature task is justified absent a reproducible defect.
