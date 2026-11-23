# Job 37 — Automated M6 Acceptance Evidence Reconciliation

## Implementation

- Added `intentshell.acceptance_reconcile`, a standard-library offline tool that reads existing acceptance harness JSON plus optional versioned sidecars and maps evidence to the matrix's exact 17 requirement IDs. It validates report structure, timezone-aware timestamps, age, sanitized environment identity, sidecar kind/status, relative evidence references, file SHA-256, status conflicts and explicit approval records.
- Harness prerequisites such as Qt import success never become feature PASS. Wrong-host sidecar evidence is rejected; wrong-host harness reports cannot establish Ubuntu PASS. Same-timestamp contradictory evidence becomes NOT TESTED; history with differing timestamps remains represented and diagnosed. Missing evidence stays NOT TESTED. Reports and evidence are never modified; optional summaries use hash-addressed no-overwrite writes.
- GPU PASS requires physical-observation kind/origin, normalized PCI BDF, model/provider/version/time, a hashed comparison reference, and a fresh Ubuntu harness report showing nonzero AMD inventory. Automated/fixture evidence kind cannot satisfy the requirement. This is not cryptographic hardware attestation.
- M6-05/M6-17 PASS requires explicit approval decision and an integrity-checked approval reference. Signatures and approver identity are not authenticated; human provenance review remains necessary. Summary output contains report hashes and minimal OS/version/machine/Python identity only, not environment variables, raw command output, file paths or evidence contents.
- Extended the read-only harness to inventory only packaged artwork counts (20 expected base PNGs; 0/60 bespoke state sheets) without scanning user artwork or inferring visual approval. Added static integration inventory for companion, tray prerequisites, ShellWatch, Rescue and shutdown; these remain NOT TESTED absent runtime evidence.
- Added `docs/ACCEPTANCE_EVIDENCE_RECONCILER.md`, precise offline schema/usage, privacy/safety boundaries, and linked the reconciler in the 17-row acceptance matrix.

## Reproducibility and current result

The Job 36 handoff ZIP was reverified: SHA-256 `4e66e6b789ef738a544f5cf835d0ef2e1ed77977666e59b532673dca2c71630a` matches its adjacent checksum; `unzip -t` passed and all **276** embedded per-file manifest entries verified with zero mismatches. Previous checkpoints and archives remain untouched.

Current input report: `dist/checkpoints/job37-sandbox-preflight.json` (Debian 12, not Ubuntu 26.10). Reconciliation command:

```bash
PYTHONPATH=src .venv/bin/python -m intentshell.acceptance_reconcile \
  --report dist/checkpoints/job37-sandbox-preflight.json \
  --out-dir /tmp/job37-reconciler-run
```

Result: **5 BLOCKED, 12 NOT TESTED, 0 PASS, 0 FAIL**. M6-04 explicitly reports the 0/60 bespoke state-art gap; M6-05 reports base-image approval NOT TESTED. Final-code results are in `dist/checkpoints/job37-sandbox-reconciliation-final.json` and `.md`. The initial prototype emitted 17 BLOCKED because it globally blocked every requirement for a non-Ubuntu host; this reproducible reconciliation defect was fixed. The corrected behavior blocks only explicit unavailable prerequisites/target check, rejects wrong-host PASS evidence, and leaves unobserved requirements NOT TESTED. The original prototype outputs remain preserved as historical artifacts and are superseded by the final reconciliation output.

## Validation

- `.venv/bin/python -m compileall -q src/intentshell` — passed.
- Targeted: `.venv/bin/pytest -o addopts= -q tests/test_acceptance_reconcile_job37.py tests/test_m6_acceptance.py tests/test_job35_integration.py tests/test_gpu_identity_job34.py tests/test_gpu_telemetry_job33.py tests/test_notification_router_job29.py tests/test_verification_lifecycle_job27.py` — **63 passed**.
- Broad strictly read-only run:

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

Result: **379 passed**, no failures or skips. Six GUI/NumPy-dependent modules and five modules whose tests invoke setup/teardown or Rescue execution/rollback fixtures were excluded. These exclusions are intentional safety boundaries, not test passes.
- `git diff --check` — passed.

## Limitations and next task

Checksums establish byte integrity, not author identity or truth. This tool cannot authenticate signatures, founder identity, actual display interaction, physical GPU provenance, or whether an operator's evidence claim is genuine. The approval/hardware fields are structured claims with hashed supporting references and require human provenance review. No credentials/environment values are collected. No system installs/configuration or repairs were run. No native Ubuntu/GPU/visual/founder acceptance is claimed.

No unrepaired implementation defect remains from Job 37. The next safe task is native evidence intake and independent provenance review—not a feature or repair job.

## Complete Job 38 prompt — Native evidence intake and reconciliation

**SoftShell Job 38 — Offline Native M6 Evidence Intake & Provenance Review**

Continue on the active Arena branch. Do not repeat implementation work or wait for routine founder review. Use only target-generated acceptance JSON and human-collected evidence explicitly supplied for M6. Do not install/configure packages, invoke project installers, create incidents, send test notifications, approve/execute/rollback repairs, use privileged operations, modify source evidence, or rewrite Git history.

1. Verify the SHA-256 of every imported harness report, sidecar and referenced evidence artifact. Keep original files immutable and preserve all historical reports; place copies only in a new, content-addressed evidence archive if explicitly requested. Do not collect credentials or unrelated private data.
2. Run `python -m intentshell.acceptance_reconcile --report <native-report.json> [--report <prior-report.json> ...] [--evidence <sidecar.json> ...] --out-dir <new-output-directory>` offline. Verify the report identities say Ubuntu 26.10 where required, validate timestamps and evidence paths, review all diagnostics/conflicts, and compare requirement outcomes against `docs/M6_ACCEPTANCE_MATRIX.md`.
3. Independently inspect approval provenance, artwork references, visual records and physical GPU raw comparisons. A matching hash proves bytes, not authorship or truth. Reject fixture-only telemetry for physical acceptance; do not turn missing or contradictory evidence into PASS.
4. Re-run the strictly read-only targeted and broad test commands from this report only if source changes warrant them. Record exact outcomes and exclusions. Do not execute installer/repair fixture suites under read-only verification policy.
5. Update the matrix/report/checkpoint only with supported evidence. If evidence is incomplete, retain NOT TESTED/BLOCKED/FAIL accurately. Keep M6 OPEN and M7 ON HOLD unless every existing closure condition has direct evidence and explicit authorized approval. No releases, commits, pushes, tags or deployments.
