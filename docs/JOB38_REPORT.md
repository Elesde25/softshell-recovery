# Job 38 — Native Evidence Intake & Provenance Review

## Implementation

- Extended the offline reconciler to ingest GNU `sha256sum`-style manifests, multiple harness reports, and requirement-specific evidence sidecars. It validates input JSON schemas, timezone-aware/fresh timestamps, minimized host tokens, relative paths, path traversal, symlink components, file bounds, duplicate entries, manifest/reference hashes, conflicting manifests, duplicate sidecars, requirement IDs and status/kind compatibility.
- Evidence sidecars cannot affect a result without a matching complete package manifest and verified file references. A sidecar status is not actionable until its exact SHA-256 is explicitly passed via `--review-sidecar-sha256`; the tool labels this manual review as RECORDED_NOT_AUTHENTICATED. Founder approval still requires an explicit approval decision and hashed approval reference. Neither reviewer identity nor signatures are authenticated.
- Reconciler output separates file integrity, host identity reported, host identity independently verified (always `false`), source trust, manual-review state, and conflict/incomplete state. Integrity hashes do not establish authorship or truth. Debian reports cannot produce Ubuntu PASS; fixture/automated GPU claims cannot pass the physical-evidence kind/shape gates; missing evidence stays NOT TESTED. Later-session results preserve report hashes/history and only clear an earlier harness blocker when a newer probe is present; that does not create acceptance PASS.
- Added `scripts/collect-m6-evidence.sh`, an offline portable package builder. It either packages a supplied report or runs the existing harness with `--skip-tests`, copies only explicit regular non-symlink attachments, bundles the standalone reconciler/checklist/matrix and template, and creates a deterministic SHA256SUMS. Existing output directories are refused; no imported file is executed. The generated package works without Arena using Python standard library and coreutils. It performs no installation/configuration/repair/notification.
- Expanded `docs/ACCEPTANCE_EVIDENCE_RECONCILER.md` and matrix with package verification, manual sidecar review and provenance limitations. `tests/test_evidence_collection_job38.py` exercises package creation with an isolated fixture report; it is **not** native Ubuntu execution.

## Job 37 preservation and baseline

- Verified Job 37 handoff archive SHA-256 `26e6dd61848fe3cbeb796975e9476b4afe66fa25b9ed178db5ee0262db055851`; ZIP integrity passed and all **291** per-file manifest entries verified with zero mismatches.
- Existing Job 37 Debian report remains compatible when imported without a manifest: it supplies only reported prerequisite blockers and NOT TESTED rows. Reconciled baseline: **5 BLOCKED, 12 NOT TESTED, 0 PASS, 0 FAIL**; report file integrity is explicitly `HASH_COMPUTED_NO_EXTERNAL_MANIFEST`, and host identity independently verified is `false`. Baseline files: `dist/checkpoints/job38-sandbox-reconciliation.json` and `.md`.
- No native Ubuntu report or physical acceptance evidence was supplied or fabricated.
- Cumulative handoff `dist/checkpoints/softshell-jobs8-38-handoff.zip` and adjacent `.sha256`: ZIP integrity passed; embedded manifest verified **297 entries, zero mismatches**. The earlier Job 8–37 archive and checksum remain preserved.

## Validation

- `.venv/bin/python -m compileall -q src/intentshell` — passed.
- Targeted command:

```bash
.venv/bin/pytest -o addopts= -q \
  tests/test_acceptance_reconcile_job37.py \
  tests/test_evidence_collection_job38.py \
  tests/test_m6_acceptance.py \
  tests/test_job35_integration.py \
  tests/test_gpu_identity_job34.py \
  tests/test_gpu_telemetry_job33.py \
  tests/test_notification_router_job29.py \
  tests/test_verification_lifecycle_job27.py
```

Result: **73 passed**.
- Broad strictly read-only command:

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

Result: **389 passed**, no failures/skips. Excluded six GUI/NumPy-dependent modules and five modules containing project setup/teardown or Rescue execution/rollback fixture actions. These are safety exclusions, not passes.
- Collector tests use a temporary supplied JSON report and attachment; they do not run target-host probes. `git diff --check` passed.

## Outstanding provenance limits and next task

The reconciler validates bytes and explicit operator actions but has no trust anchor: it cannot independently authenticate host identity, author identity, founder authority, visual observation or physical hardware. A claimed physical observation remains SELF_REPORTED_UNAUTHENTICATED even if all formatting/hashes validate. Human provenance review and actual Ubuntu 26.10 evidence are still required. 20 mascot base PNGs are packaged; bespoke state sheets remain 0/60 and existing conditional approval requirements are unchanged.

No unrepaired implementation defect remains. No Job 39 repair prompt is warranted. Next work is only intake/reconciliation of an actual native collection package and independent provenance review when such evidence becomes available. Until then M6 remains OPEN and M7 remains ON HOLD.
