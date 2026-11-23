# Job 39 — Evidence Intake Security & Handoff Hardening

## Security audit and changes

Reviewed the Job 38 offline collector, manifest parsing, reconciler, prior archive handling and regression tests. Concrete defects addressed:

- JSON and manifest readers previously called `Path.read_bytes()` before enforcing limits, so oversized files were allocated before rejection. Reads now go through a bounded `O_NOFOLLOW` descriptor, require a regular file, and compare device/inode/size/mtime before and after reading. JSON/manifest limits are 10 MiB each, total manifest inputs 256 MiB, and referenced/manifested attachments 50 MiB each.
- Manifest paths now reject non-NFC spellings, control characters, traversal, absolute/Windows-style paths and symlinks; case-fold collision detection prevents ambiguous duplicate names within a package root. Repeated entries and content conflicts remain explicit errors. Malformed/oversized manifests do not grant integrity status.
- Approval objects for PASS rows now require only the exact supported `decision` and `references` schema; arbitrary metadata cannot imply authentication or authorization. No digest is treated as proof of reviewer identity. Reported identity, independently authenticated identity, and authorized approval remain distinct; the latter two are not implemented.
- There is no archive extraction path in the collector or reconciler. ZIP/tar archives are deliberately not accepted/extracted, which avoids path traversal, symlink, ZIP-bomb and decompression resource hazards in this workflow. Explicit files only; no imported content is executed.
- Output packages are created only at a new path under umask 077; an existing output directory is refused. Failed validation never edits source evidence. Incomplete newly-created output may remain for diagnosis and must not be treated as a complete package; no destructive cleanup is attempted.

Authentication/authorization requires an externally managed trust root, e.g. independently configured signing-key allowlist, identity provider/certificate validation and role policy. This workflow has no such configuration or enrollment mechanism and never auto-enrolls a reviewer. Human provenance review remains necessary.

## Security regression tests

`tests/test_evidence_intake_security_job39.py` adds deterministic temporary fixtures for oversized JSON, malformed/duplicate/conflicting manifests, case/Unicode normalization collisions, symlink references, oversized attachment references, hostile ZIP path traversal (asserting there is no extraction), untrusted approval provenance, interrupted/duplicate intake refusal and source preservation. Existing Job 37/38 test suites continue to exercise corrupt JSON, manifest mismatch, traversal, symlink escapes, duplicate sidecars, staleness, wrong host, manual review and report preservation.

## Validation

- `.venv/bin/python -m compileall -q src/intentshell` — passed.
- Targeted security and compatibility command:

```bash
.venv/bin/pytest -o addopts= -q \
  tests/test_acceptance_reconcile_job37.py \
  tests/test_evidence_collection_job38.py \
  tests/test_evidence_intake_security_job39.py
```

Result: **30 passed**.
- Broadest strictly read-only regression command retained from Job 38:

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

Result: **396 passed**, no failures or skips, in 19.94 seconds. The 11 safety exclusions (six GUI/NumPy-dependent modules and five setup/teardown or Rescue execution/rollback modules) are not passes; excluded modules and rationale are listed in the Job 38 report. No native host test was run.

## Handoff and remaining work

Job 8–37 and Job 8–38 archives are preserved. No Job 8–39 archive has yet been created in this report. M6 remains OPEN; M7 remains ON HOLD. No native Ubuntu/ROCm/RX 7900 XTX/GUI/founder evidence is asserted. Next executable step is rerun the same broad strictly read-only test command, fix any regression, then build and verify the cumulative Jobs 8–39 archive. No new M6 feature is proposed; the remaining acceptance work is actual native evidence intake plus independent provenance/approval outside this unauthenticated tool.
