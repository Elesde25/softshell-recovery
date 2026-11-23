# Job 17 — Companion Artwork Preview & Safe Import

## Delivered

- Added a headless, machine-readable validator and read-only preview for the complete 5 × 12 = 60 state-art slots. Each slot identifies mascot/state, supplied candidate, dimensions/media type/hash, status, existing artwork, generated-overlay provenance, and whether an existing slot prevents installation. Results distinguish missing, unsupported formats, malformed/corrupt content, duplicates (including approved/current art), multiple candidates, and existing-slot conflicts.
- PNG validation checks signature, chunk CRCs, decompression, filters and dimensions using the standard-library decoder. SVG validation checks XML structure, dimensions, active/external-content hazards and size. WebP checks RIFF structure, dimensions and decoder availability. All raster assets are size-bounded; minimum dimensions are 64×64 and maximum 4096px/16MP.
- Replaced implicit copy-on-call with preview-by-default `install_artwork_directory`; installation requires `confirm=True`. Unique state assets are staged and installed create-if-absent, with rollback on failure and atomic provenance-manifest replacement. Sources remain untouched. Existing base art is never overwritten; optional base art requires a separate explicit flag.
- CLI `desktop --import-artwork DIR` now emits the JSON preview; `--confirm-artwork` explicitly installs eligible state artwork and `--allow-base-artwork` separately opts into base assets. Qt folder loading presents preview details and requires a default-No confirmation. Existing preview/validation functions are GUI independent and available to the Tk/Qt/CLI layers.
- Generated overlays are explicitly represented as overlays, not supplied bespoke assets. No illustrations were fabricated. Existing approved art and Job 16 rendering changes are preserved.

## Validation

- Job 17 + Job 16 companion targeted run: **12 passed** (`.venv/bin/python -m pytest -q tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py`). Covers all-60 inventory/read-only preview, valid/missing/corrupt/unsupported/duplicate content, confirmation, staged import/source preservation, interruption rollback/manifest preservation, and duplicate approved art. `compileall` and `git diff --check` also passed.
- Additional broad targeted run including `tests/test_m612_job4_companion.py`: **16 passed, 7 failed**. All seven failures are host GUI dependency failures: six cannot load Qt because `libGL.so.1` is absent; one cannot import Tk because `tkinter` is absent. No code assertion failure was reported in that run.
- System `python` has no pytest; repository `.venv` was used. Full broad suite not run in this turn. Native Ubuntu acceptance is not claimed.

## Limitations / follow-up

- WebP pixel verification needs an available image decoder (Pillow or Qt); otherwise it fails closed as invalid/unverifiable. SVG uniqueness uses canonicalized XML rather than rasterized visual equivalence when QtSvg is unavailable.
- Base-slot preview reports possible shadowing; base imports are opt-in and never replace same-path files. State assets that collide with existing state art are rejected rather than overwritten.
- M6 remains OPEN; M7 remains ON HOLD. No commit, push, release, deployment, privileged operation, or destructive cleanup was performed.

## Next highest-impact M6 feature and Job 18 prompt

The highest-impact unfinished M6 feature is reliable, GUI-independent end-to-end repair execution and verification: users must be able to understand a proposed change, explicitly approve risk, observe a real bounded repair, and receive independently evidenced success or honest partial/failure status, regardless of GUI availability.

**Job 18 — M6 Repair Workflow Completion:** Audit the current plan → risk classification → approval → execution → independent verification → rollback workflow across CLI, Rescue, ShellWatch, Qt and Tk. Identify the most consequential functional gap from actual code and tests, then implement it end-to-end without broadening risk or weakening approval. Preserve exact plan/step scope, idempotency, timeouts, output redaction, persistent attempt history, and fail-closed behavior. Add deterministic GUI-independent fixtures covering success, rejection, timeout/interruption, partial execution, verification failure, retry, and rollback/preservation. Run targeted and broadest available suites, report exact counts and separate host GUI dependency failures from regressions. Update tracker/changelog/M6 checkpoint and a Job 18 report; retain all prior work and archives. M6 stays OPEN; M7 stays ON HOLD. No commit/push/merge/tag/release/deployment/privileged operation/destructive cleanup/history rewrite; proceed autonomously without waiting for routine founder review.
