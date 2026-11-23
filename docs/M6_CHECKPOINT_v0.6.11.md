# v0.6.11 M6 Acceptance Checkpoint — Jobs 38–39 Addendum

**Checkpoint version remains v0.6.11; no release/tag or acceptance status change.** This addendum records Job 38 native evidence intake and provenance work; it does not certify M6.

## Deliverables

- Offline SHA-256 manifest and evidence-sidecar validation, explicit manual sidecar review digest, multi-session history, conflict/staleness/path/symlink/host checks, and separate integrity versus source/authority fields in `src/intentshell/acceptance_reconcile.py`.
- Portable offline package builder: `scripts/collect-m6-evidence.sh`; documentation: `docs/ACCEPTANCE_EVIDENCE_RECONCILER.md` and updated `docs/M6_ACCEPTANCE_MATRIX.md`.
- Job report and validation ledger: `docs/JOB38_REPORT.md`; Job 38 isolated collector tests: `tests/test_evidence_collection_job38.py`.

## Results and limitations

- Baseline Debian 12 preflight remains **5 BLOCKED, 12 NOT TESTED, 0 PASS, 0 FAIL** across 17 M6 requirements. This is not Ubuntu native acceptance. Host identity is reported and independently verified = **false**; the old report has no external manifest and therefore file integrity is labeled `HASH_COMPUTED_NO_EXTERNAL_MANIFEST`.
- SHA-256 validates bytes only, not who collected evidence, what host created it, whether reported hardware/GUI observations occurred, or founder/reviewer identity/authority. Manual approval is never inferred or auto-issued. Human provenance review remains required.
- Targeted suite: **73 passed**. Broad strictly read-only suite: **389 passed**, no failures/skips, with 11 explicit safety exclusions documented in `docs/JOB38_REPORT.md`. The Job 37 archive was preserved and verified before work (SHA-256 `26e6dd61848fe3cbeb796975e9476b4afe66fa25b9ed178db5ee0262db055851`, ZIP integrity passed, 291 manifest entries verified).
- No actual native Ubuntu/ROCm/RX 7900 XTX/GUI/founder evidence was supplied. Do not interpret fixture tests as native collection. M6 remains **OPEN**; M7 remains **ON HOLD**.

## Job 39 security addendum

Bounded stable no-follow reads now limit JSON/manifests/attachments; canonical manifest validation rejects traversal, symlinks, repeated and normalization-colliding names. Approval metadata remains untrusted and cannot authenticate identity/authority. ZIP/tar extraction is intentionally unsupported; no archive payload is executed. Targeted security tests: 30 passed. Broad strictly read-only regression suite: 396 passed; 11 safety exclusions documented in `docs/JOB38_REPORT.md`. See `docs/JOB39_REPORT.md`. M6 OPEN; M7 ON HOLD.

## Job 40 regression/handoff addendum

The broad strict-read-only suite reports 396 passed. The separately attempted excluded-module batch reports 64 passed, 10 skipped, and 10 GUI-dependency failures; three more modules could not collect due missing PySide6/NumPy. These are not passes and do not indicate native GUI acceptance. No actionable software defect reproduced. M6 remains OPEN pending the native execution plan in `docs/JOB40_REPORT.md`; M7 remains ON HOLD.

## Job 41 native access update

Jobs 8–40 archive checksum matched the expected value and all 300 embedded manifest entries verified. No authorized Ubuntu host connection is exposed in this session (OpenClaw connector unsupported), so no native test was run and no M6 row is advanced. Ready-to-run request: `docs/JOB41_NATIVE_ACCEPTANCE_REQUEST.md`; report: `docs/JOB41_REPORT.md`. M6 OPEN; M7 ON HOLD.

## Job 42 one-command handoff addendum

Added `scripts/m6-native-handoff.sh`, reusing Job 32 harness (`--skip-tests`), Job 37 reconciler, and Job 38 collector. The outer source SHA must be supplied from an independent channel; internal archive entries and extracted source are verified. Results preserve 17 row statuses, do not infer GUI/hardware/authority acceptance, and are packaged without overwriting prior runs. Targeted: 32 passed. Broad safely selected: 398 passed, 11 explicit exclusions. No native Ubuntu execution or evidence is claimed; M6 OPEN, M7 ON HOLD. See `docs/JOB42_REPORT.md`.
