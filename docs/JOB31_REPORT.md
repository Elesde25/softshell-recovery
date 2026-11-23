# Job 31 — Artwork Delivery Readiness & Runtime QA

## Implemented

Added a GUI-independent 60-slot state-art readiness projection with per-slot source/installed hashes, validation details, explicit approval status, integrity classification, manifest consistency errors, and generated-fallback flag/count. Missing and untrusted assets remain fallback; overlays are not counted. Legacy provenance without an explicit approval record is reported as installed-awaiting-approval, not approved. Import provenance now records source identity/hash, validation facts, explicit confirmation, and UTC install/approval timestamps. Tk artwork controls reuse the existing preview and confirmed importer; Qt exposes readiness summary/details alongside its existing importer.

The importer remains confirm-gated, staged, create-if-absent, source-preserving, rollback-capable, and refuses replacement. No uncertain repair or automatic approval was added.

## Verification

- `.venv/bin/python -m compileall -q src/intentshell` — passed.
- `.venv/bin/pytest -q tests/test_artwork_readiness_job31.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py tests/test_companion_art_runtime_job28.py` — 19 passed.
- `.venv/bin/pytest -q` — collection stopped with three environment import errors: missing `PySide6` in two Qt-focused modules and missing `numpy` in the artwork/companion module. No Job 31 implementation failure was identified by this collection attempt; the suite did not execute broadly.
- `git diff --check` — passed. Native Qt/Tk interaction was not run; host GUI dependencies are not established here. No native Ubuntu acceptance is claimed.

## M6/M7 status and next work

M6 remains OPEN; M7 remains ON HOLD. Job 32 should prioritize executable native Ubuntu acceptance and close the remaining Qt/Tk desktop integration gaps, with a documented dependency preflight, launch/interaction checklist, evidence capture, and no privileged/destructive action. If native dependencies are unavailable, report blockers rather than infer success.
