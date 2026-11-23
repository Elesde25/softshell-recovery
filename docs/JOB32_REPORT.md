# Job 32 — Native Ubuntu Acceptance Harness

## Runtime requirements audit

- **Core CLI:** Python 3.9+ and the Python standard library; project metadata declares no mandatory runtime package dependencies. CLI routes remain usable without desktop/GPU integrations.
- **Qt desktop:** PySide6 must import `QtWidgets` plus compatible Qt platform/system libraries. Existing GUI diagnostics distinguish missing PySide6 from broken Qt shared libraries. Qt is a primary desktop capability, not required for CLI operation.
- **Tk fallback:** Tkinter must import; it is optional/reduced UI, not equivalent to Qt. Availability depends on the interpreter's Tk package and graphical display/session.
- **NumPy:** not declared as a core runtime dependency; optional image/visual features and existing M6 test collection require it.
- **AMD GPU:** RX 7900 XTX/ROCm are hardware-specific optional telemetry capabilities. Runtime telemetry probes `rocm-smi` and can identify AMD adapters through PCI/DRM interfaces; accuracy and sensor availability require the actual card and cross-check. `rocminfo` is an optional capability probe, not proof of application telemetry accuracy.
- **Notifications/tray:** `notify-send` and a live D-Bus/session are optional native notification prerequisites. Qt system tray requires an interactive desktop shell/tray host and is reported as manual, not passed by binary presence.
- **ShellWatch/system integration:** `systemctl`, `journalctl`, and Docker CLI/daemon are optional adapters. Their executable presence does not prove permissions, active services, daemon availability, or a functioning incident lifecycle. The harness does not start services or induce incidents.
- **Ubuntu target:** Ubuntu 26.10 is the acceptance target; other distributions/sandbox environments are preflight-only and BLOCKED for native target acceptance.

## Implemented

Added `scripts/m6-native-acceptance.sh` (wrapper) and `intentshell.acceptance`, which emit a timestamped JSON report and concise readable summary. It reports OS/Python, toolkit and NumPy presence, selected Qt shared-library lookup, X11/Wayland session-address presence (without recording values), CLI help routes, test execution, optional telemetry tools, notification/session-bus prerequisites, systemd/journal/Docker executable availability, and blockers. Manual items are always emitted as NOT TESTED. It performs no package installation, configuration, repair, synthetic notification, or service mutation. Collection is bounded and avoids environment-variable contents. A manual evidence checklist with explicit PASS/FAIL/BLOCKED/NOT TESTED semantics is at `docs/M6_NATIVE_ACCEPTANCE_CHECKLIST.md`.

## Verification

- Deterministic `.venv/bin/pytest -q tests/test_m6_acceptance.py`: **4 passed** (mocked absent/partial GUI, missing services, unavailable hardware tools, JSON file output/classification and non-mutating behavior).
- `bash scripts/m6-native-acceptance.sh --skip-tests --output dist/checkpoints/job32-sandbox-preflight.json` — passed; report classified as `preflight_only_not_native_acceptance`. The JSON is stored in the workspace as an evidence artifact and contains only bounded capability observations, never environment variable values.
- `.venv/bin/python -m compileall -q src/intentshell` — passed.
- `.venv/bin/pytest -q tests/test_m6_acceptance.py tests/test_artwork_readiness_job31.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py tests/test_companion_art_runtime_job28.py` — 22 passed.
- Harness regression command ran all runnable tests: `/home/user/softshell-recovery/.venv/bin/python -m pytest -q --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_desktop.py --ignore=tests/test_m612_job4_companion.py --ignore=tests/test_m613_readability_gpu_deps_shutdown.py --ignore=tests/test_m611_artwork_and_companion.py` — 366 passed, 2 skipped, exit 0. Those six ignored modules directly require missing PySide6 and/or NumPy; this avoids repeating known collection/runtime import failures. Earlier full collection attempt failed on PySide6/NumPy.
- CLI routes `/home/user/softshell-recovery/.venv/bin/python -m intentshell --help` and `... -m intentshell doctor --help` — both exit 0.
- Current sandbox evidence JSON: `dist/checkpoints/job32-sandbox-preflight.json`. Cumulative source bundle: `dist/checkpoints/softshell-jobs8-32-source-final.zip` with adjacent `.sha256` file. It identifies Debian 12/Python 3.11.2, not the Ubuntu target; Qt, Tkinter, NumPy and notification session prerequisites are blocked; hardware/manual checks are not tested. It is explicitly not native acceptance.
- Native Ubuntu/RX 7900 XTX/visual acceptance is NOT performed or claimed.

## Deferred native review queue

Interactive Qt/Tk visuals/focus, tray/native notification delivery, runtime GPU telemetry accuracy, actual systemd/journal/Docker access and incident lifecycle, and shutdown/resource behavior require the founder's Ubuntu workstation. Use the checklist; never change a NOT TESTED item to PASS without cited human-observed evidence.

## Job 33 implementation prompt

**SoftShell — Job 33: GPU Telemetry Provenance & Freshness Contract**

Audit `desktop/stats.py`, ShellWatch GPU adapter, Qt/Tk telemetry views, and existing ROCm/NVIDIA parser tests. Implement a shared read-only telemetry result contract that distinguishes detected adapter from sampled metrics, provider/tool/version, sample timestamp and age, units, stale/unavailable/error states, and per-field validity. Keep RX 7900 XTX/ROCm optional; never infer utilization, VRAM, temperature, or power from adapter name alone. Add deterministic fixtures for ROCm output variants, missing tool, permission/timeout/nonzero exit, malformed and partial metrics, unit conversions, stale samples, and multi-GPU identity. Wire only where it reduces contradictory status; preserve bounded polling, no automatic remediation, and no host mutation. Run relevant headless stats/ShellWatch tests and the runnable suite without retrying known missing-GUI modules. Native hardware comparison remains deferred to the Ubuntu checklist; do not claim telemetry accuracy from fixtures.

M6 remains OPEN; M7 remains ON HOLD.
