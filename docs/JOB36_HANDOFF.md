# Job 36 — M6 Native Acceptance & Handoff Package

## Purpose and current truth

This is a reproducible, preflight-only acceptance handoff, not an approval or release. The recorded Arena host is Debian 12, Python 3.11.2. `dist/checkpoints/job36-sandbox-preflight.json` was generated with the existing read-only harness. Its `ubuntu_target` is **BLOCKED**; Qt, Tk, session, notification and GPU prerequisites are blocked/unavailable; companion, tray, ShellWatch, Rescue and shutdown are **NOT TESTED**. `systemctl`/`journalctl` PASS means only executable availability. No native Ubuntu, GPU, interactive GUI or founder acceptance is claimed. M6 remains OPEN; M7 ON HOLD.

## Package contents and completeness audit

- `dist/checkpoints/softshell-jobs8-36-handoff.zip` — complete current source snapshot and acceptance package.
- `dist/checkpoints/softshell-jobs8-36-handoff.zip.sha256` — archive checksum.
- `dist/checkpoints/softshell-jobs8-36-handoff.MANIFEST.sha256` — per-file SHA-256 manifest for all archive payload files except the manifest itself.
- The audited Jobs 8–35 archive passed `sha256sum -c` and `unzip -t`. Comparing its payload against workspace source/docs/tests/scripts/shell found **zero missing existing files**, included **35 PNG files** (the 20 mascot base images plus existing reference/screenshot images), and included the read-only acceptance harness and test suite.
- The historical standalone `docs/JOB9_REPORT.md` is absent from the workspace and from Jobs 8–35 bundle. Job 9 history is summarized in `docs/M6_CHECKPOINT_v0.6.11.md` and `docs/CHANGELOG.md`; no retrospective report is fabricated. Job reports available for 8 and 10–35 are included. The package preserves existing assets and prior archive files in the workspace; it does not embed redundant older ZIPs.
- Approved 20 mascot base PNGs are included, along with references and screenshots. This is not a declaration that new artwork is approved. Bespoke companion state sheets remain 0/60; whether they are required for closure remains the existing founder acceptance decision.

## Development history summary (Jobs 8–35)

- Jobs 8–13: readability, GUI dependency/shutdown, GPU parser and recovery hardening; native/visual limitations documented.
- Jobs 14–20: GUI dependency handling, doctor health, artwork import/provenance, companion visual/runtime features, durable rescue journal and outcomes.
- Jobs 21–27: recovery assessment/probes, verification matrix and presentation, CLI/history integration, lifecycle evidence.
- Jobs 28–30: artwork provenance/fallback/readiness and notification routing/history centers.
- Jobs 31–32: artwork readiness projection and read-only native acceptance harness/checklist.
- Job 33: asynchronous, provenance-aware AMD telemetry.
- Job 34: stable GPU identity and evidence-backed per-device provider mapping.
- Job 35: headless cross-component lifecycle/durability checks and acceptance remediation guidance.
- Job 36: audited cumulative archive coverage, current-status matrix, host-specific evidence capture and native reproduction package.

See each available `docs/JOB*_REPORT.md`, `docs/TRACKER.md`, `docs/CHANGELOG.md`, and `docs/M6_CHECKPOINT_v0.6.11.md` for details and historic results. Do not combine old test counts with the current safe run.

## Dependency/installation requirements

`pyproject.toml` declares Python `>=3.9` and no mandatory runtime dependencies. Qt/PySide6 and Tk are optional desktop capabilities and are not installed or configured by this handoff. `requirements-test.lock` is a pinned test-environment record, not an installation instruction. OS runtime library and package candidates must be inspected on Ubuntu 26.10 as below; no dependency installation is authorized or performed here.

## Reproduction sequence (read-only; do not install, configure, repair, or send test notifications)

On the existing Ubuntu 26.10 target:

```bash
cat /etc/os-release
uname -a
python3 --version
command -v softshell || true
apt-cache policy python3-pyside6.qtwidgets python3-pyside6.qtgui python3-pyside6.qtcore python3-tk libgl1 libegl1 libxkbcommon0 libdbus-1-3
ldconfig -p | grep -E 'lib(GL|EGL|xkbcommon|dbus-1)' || true
command -v notify-send dbus-send systemctl journalctl docker lspci rocminfo rocm-smi sensors || true
bash scripts/m6-native-acceptance.sh --skip-tests --output "$HOME/softshell-m6-acceptance-preflight.json"
bash scripts/m6-native-acceptance.sh --output "$HOME/softshell-m6-acceptance-full.json"
```

`apt-cache policy` and `ldconfig -p` are inspection only. Do not run `apt install`, `pip install`, project setup/uninstall scripts, `softshell rescue execute/rollback`, `sudo`, or commands that create incidents/notifications. Review the report's exact test exclusions. Complete `docs/M6_NATIVE_ACCEPTANCE_CHECKLIST.md` manually only through existing safe, read-only routes; capture privacy-minimized evidence references and update `docs/M6_ACCEPTANCE_MATRIX.md`. For GPU, record BDF/model/provider/version/raw value/unit/timestamp and independently compare readings. Lack of identity evidence remains UNMAPPED/AMBIGUOUS.

## Acceptance status and release blockers

The authoritative requirement-level matrix is `docs/M6_ACCEPTANCE_MATRIX.md`. The key blockers are native Ubuntu 26.10 execution, PySide6/Tk/runtime availability, GUI display/session and tray/session-bus behavior, interactive companion and shutdown evidence, safe ShellWatch/Rescue review, actual AMD GPU/provider accuracy, and founder visual/approval evidence. These are environment/hardware/manual acceptance gates, not demonstrated source defects. Approved-art review is still outstanding; custom state-sheet work is conditional on the existing approval decision. No optional feature work is proposed.

## Current automated evidence (Job 36)

- Compile check: `.venv/bin/python -m compileall -q src/intentshell` — pass.
- Strictly read-only targeted tests: `tests/test_job35_integration.py tests/test_gpu_identity_job34.py tests/test_gpu_telemetry_job33.py tests/test_m6_acceptance.py tests/test_notification_router_job29.py tests/test_verification_lifecycle_job27.py` — 50 passed.
- Strictly read-only broad regression: 366 passed; six GUI/NumPy-dependent modules and five test modules that invoke shell setup/teardown or Rescue execution/rollback fixtures were excluded. Exact full command is preserved in `docs/JOB36_REPORT.md`.
- Tests involving isolated project setup/repair fixture actions are not counted as read-only acceptance evidence and must not be repeated under this verification constraint.

No implementation repair job is currently justified by reproducible evidence. Next task is external native evidence collection and acceptance reconciliation, not a new feature job. Keep M6 OPEN and M7 ON HOLD until evidence and explicit approval are recorded.
