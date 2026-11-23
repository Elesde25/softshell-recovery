# Job 42 — One-Command Native Acceptance Handoff

## Implementation and reuse

Inspected the Job 32 acceptance harness, Job 38 evidence collector, Job 37 reconciler, and Job 41 native request. They were individually safe but required a manual multi-command sequence and did not check a trusted outer source archive digest or package the existing reconciler's conservative 17-row result. Added one orchestration launcher, `scripts/m6-native-handoff.sh`, which reuses the existing components instead of creating another acceptance framework.

Invocation:

```bash
scripts/m6-native-handoff.sh \
  --source-archive /path/to/softshell-jobs8-42-handoff.zip \
  --source-sha256 <independently-delivered-64-hex-digest> \
  --output /path/to/new-evidence-package
```

The digest must come from an independent authorized handoff channel, not only the archive's adjacent checksum file. Launcher verifies the outer hash, bounded ZIP entries and path/collision/symlink limits, full embedded SHA256SUMS membership/content, and byte equality for the launcher, harness, collector, acceptance module and reconciler in the extracted tree. It never extracts or executes imported archive members. It then runs only the existing `m6-native-acceptance.sh --skip-tests`, invokes existing Job 37 reconciliation for all 17 rows, generates a sanitized host/dependency summary, and uses the Job 38 collector to create a checksummed evidence package. It refuses an existing output path; callers use a new directory for each run. Incomplete blocked reports are checksummed; no automatic cleanup is done.

`attachments/result.json` contains classifications and the 17 reconciled statuses. The overall result remains `BLOCKED` on non-target OS or `NOT TESTED` on the target until requirement-specific evidence exists. GUI/visual/hardware/authority remain unverified; automated toolkit presence does not prove runtime behavior. No GUI is launched automatically to avoid settings/notification side effects. No installation, config mutation, repair, privilege escalation, setup, or test suite is performed.

## Portability and security regression coverage

`tests/test_native_handoff_job42.py` constructs a temporary extracted source bundle by extending the previously verified Jobs 8–41 package with the launcher and a regenerated fixture manifest. It runs the launcher twice with isolated HOME/XDG directories, verifies packages and all manifest checksums, confirms outputs are distinct and previous bytes unchanged, checks missing GUI dependencies remain BLOCKED in their check statuses, confirms manual acceptance stays NOT TESTED and verifies no config files appear. It also creates a tampered archive fixture and confirms fail-closed BLOCKED output with checksums, preserving the original archive. No live user resource or repair is exercised.

- Targeted command:

```bash
bash -n scripts/m6-native-handoff.sh
.venv/bin/pytest -o addopts= -q \
  tests/test_native_handoff_job42.py \
  tests/test_acceptance_reconcile_job37.py \
  tests/test_evidence_collection_job38.py \
  tests/test_evidence_intake_security_job39.py
```

Result: **32 passed**, 2.35 s; syntax and `git diff --check` passed.
- Also extracted the actual Jobs 8–42 archive into a fresh `/tmp` source tree and invoked its bundled launcher against that exact archive SHA. It verified the source manifest, produced a checksummed evidence package with **17 requirement rows**, `BLOCKED` target status (sandbox is not Ubuntu 26.10), and manual acceptance `NOT TESTED`. All 9 package payload files passed `sha256sum -c`. This is extracted-bundle portability testing on the sandbox, not native acceptance.
- Broad safe suite (same 11 explicit GUI/fixture-action exclusions as Jobs 39–40): **398 passed**, no failures/skips, 22.02 s. Exact command:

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

This broad set includes two isolated temporary-fixture Job 42 tests; no tests were represented as native acceptance.
- Native Ubuntu/GPU/visual tests: **0 run**. Arena has no authorized remote-host channel; the OpenClaw connector is unsupported here.

## Remote execution instructions

Updated `docs/JOB41_NATIVE_ACCEPTANCE_REQUEST.md` to the one-command flow. An authorized remote operator verifies the handoff SHA-256 supplied independently, extracts only that trusted archive into a new mode-0700 directory, and invokes the launcher with the same source archive/digest and a fresh output directory. The launcher verifies extracted files against archive members. Instructions prohibit transmitting the package without explicit authorization and include failure recovery and local reconciliation steps.

## Acceptance state and remaining work

No native report/evidence has been received, so the M6 matrix's existing results remain unchanged. There is no confirmed implementation defect from this job. External blocker: unavailable authorized Ubuntu workstation access in this session. Actual 26.10 dependency/readiness, Qt/Tk/Crab Shack lifecycle, manual visual companion/artwork, notification/tray, ShellWatch/Rescue read-only flows, RX 7900 XTX telemetry provenance, shutdown and founder approval remain unverified. `docs/JOB41_NATIVE_ACCEPTANCE_REQUEST.md` is the single ready-to-run native request. No further development job is warranted absent returned evidence identifying a reproducible defect. M6 OPEN; M7 ON HOLD.
