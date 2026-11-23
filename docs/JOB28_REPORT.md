# Job 28 — Companion Artwork Runtime Integration

## Audit and implementation

Qt and Tk runtime selection, state-specific fallbacks, reduced motion, mascot switching, scaling, and animation cancellation were already implemented. Job 17 already supplied a confirm-gated importer that preserves source files, avoids overwrites, validates candidates, and writes `provenance.json`; Job 16 already has generated state cues and neutral-art fallback. Job 28 did not duplicate these systems.

The actual missing integrity check was that `resolve_mascot_state_artwork` trusted any unique-looking state image found in a search root, even if it had never been installed through the explicit-confirmation importer. Runtime inventory now requires a matching schema-v2 `provenance.json` entry (`kind`, mascot, state slot, installed path and exact SHA-256) for a state image to be eligible. It rejects unapproved/mismatched/corrupt/symlink/out-of-root/oversized entries, and includes provenance metadata in the inventory cache invalidation signature. The existing 60-slot count remains unique, approved state artwork only; generated overlays do not increase it. If state art is absent/untrusted/corrupt, Qt attempts the approved neutral portrait and Tk draws generated state cues over the approved base. If both are unavailable, the existing explicit unavailable fallback remains.

The Job 17 importer remains the only supported path to approved installation and still requires `confirm=True`, validates before installation, atomically creates files without overwrite, and preserves source bytes. Tests now exercise all 12 Tk selection mappings headlessly, corrupt state fallback, provenance approval/mismatch/tampering, cache refresh, generated overlays, and reduced-motion offsets. Existing Qt test fixture now supplies importer-style provenance for its one valid state illustration.

## Validation

Targeted Job 16–28 and relevant Rescue/ShellWatch regressions:

```text
.venv/bin/python -m pytest -o addopts='' -q tests/test_companion_art_runtime_job28.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py tests/test_verification_lifecycle_job27.py tests/test_verification_presentation_job26.py tests/test_job25_cli_dispatch.py tests/test_repair_history_job21.py tests/test_verification_matrix_job24.py tests/test_recovery_correlation_job23.py tests/test_rescue_job13b.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py
```

**101 passed in 7.79s.**

Broadest runnable suite:

```text
.venv/bin/python -m pytest -o addopts='' -q --tb=no --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_m611_artwork_and_companion.py
```

**382 passed, 10 failed, 10 skipped in 27.29s.** All 10 remaining failures are environment dependency failures: two Tkinter imports and eight PySide6 imports. The two ignored modules cannot collect without PySide6 and NumPy. Native GUI rendering, scaling, and shutdown remain unvalidated on this host; no native Ubuntu or ROCm claim is made. `compileall` and `git diff --check` pass.

## Current M6 gap / Job 29 prompt

The state-art runtime selection path is now complete for importer-approved art and honest fallback. Actual remaining illustration inventory remains **0/60**; creating drawings without a genuine approved supply would be misleading. The highest-impact functional gap identified in the M6 code inventory is that native desktop notification/tray delivery is still an optional/degraded path and has not been shown to provide a consistent actionable notification experience across supported Linux desktops.

**Job 29 — Reliable Desktop Notification Delivery & Actionable Fallback.** Audit the current notify-send/dbus/tray/in-app fallback code. Implement a headless notification policy/router that preserves the evidence-backed success rule, deduplicates repeated incidents, respects quiet hours/disabled companion, and carries safe actions (inspect/approve/dismiss) without executing repairs from notification clicks. Connect Qt and Tk renderers; degrade cleanly when desktop bus or tray libraries are absent. Keep status accessible and keyboard operable. Add deterministic fake-backend tests for deduplication, unavailable backends, event state mapping, quiet hours, approval gates, no false verified success, restart behavior, and subprocess non-execution. Run GUI smoke tests only where dependencies are present; do not claim Ubuntu acceptance from headless fixtures. M6 OPEN, M7 ON HOLD.
