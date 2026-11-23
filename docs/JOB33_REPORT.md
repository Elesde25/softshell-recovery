# Job 33 — GPU Telemetry Accuracy & Reliability

## Implementation

- Added `desktop/gpu_telemetry.py`: read-only AMD DRM/sysfs measurements and optional AMD SMI JSON / ROCm SMI providers. AMD discovery checks PCI vendor IDs before probing optional command tools; no tools are installed or assumed.
- Measurements retain source, collection timestamp, raw observation, normalized value, unit, status and error. Available fields remain available when other fields are unsupported. Sysfs covers model/PCI ID (including RX 7900 XTX ID), `gpu_busy_percent`, VRAM bytes, hwmon temperatures/power/clocks, and driver symlink. Numeric clocks/memory use explicit conversions; decimal GB/MB are distinguished from binary GiB/MiB. Unknown memory units and unitless clock strings stay unavailable rather than guessed.
- Provider order is deterministic: AMD SMI, ROCm SMI, then sysfs per metric. Contradictory values are explicitly flagged and are not selected as current. Missing, malformed, timeout, permission and nonzero-exit cases retain diagnostics. Multi-GPU sysfs identities are listed; optional providers are deliberately not queried when their index cannot be mapped safely.
- Existing `get_gpu()` contract remains compatible and exposes telemetry metadata. Qt refresh and Tk dashboard use a single-worker async snapshot/cache (3-second refresh, 15-second staleness) so subprocesses do not block UI updates. Shutdown cancels queued work; the sampler can be lazily recreated for a later app lifecycle. CLI adds read-only `stats --system` output with JSON/text per-field source and status.
- During harness use, found and fixed a reproducible Job 32 wrapper issue: default `python3` could select a Python without pytest despite a project `.venv`. The wrapper now honors `PYTHON`, then active `VIRTUAL_ENV`, then existing repo `.venv`, and only then system `python3`. It still installs/configures nothing.

## Validation

- `.venv/bin/pytest -q tests/test_gpu_telemetry_job33.py tests/test_m6_acceptance.py tests/test_m613_readability_gpu_deps_shutdown.py -k 'not test_close_event_runs_shutdown'` — **38 passed, 8 skipped**, exit 0. The one Qt close-event test was excluded explicitly because PySide6 is unavailable; the other GUI-dependent tests skip via `importorskip`.
- `.venv/bin/python -m compileall -q src/intentshell` — passed.
- `bash scripts/m6-native-acceptance.sh --output /tmp/job33-broad-final-verified.json` — regression invocation exit 0: **379 passed, 2 skipped**. Six modules with direct PySide6/NumPy collection/runtime imports were excluded; exact command and outcomes are in the JSON report used by the harness. Output stayed in `/tmp`, not project data.
- `.venv/bin/python -m intentshell stats --help` — exit 0; confirms the new read-only `--system` route without opening the learning database.
- `git diff --check` — passed.
- CLI-vs-dashboard contract and async sampler cleanup are tested with fixtures/mocks; no Qt display is needed. The sandbox has no RX 7900 XTX and no native Qt/Tk desktop, so actual driver/provider metrics, AMD SMI CLI compatibility and visual UI behavior are not hardware-validated.

## Remaining verified limitations

Native RX 7900 XTX sample accuracy and AMD SMI/ROCm CLI version-specific arguments need a real Ubuntu host. When multiple AMD devices are present, sysfs lists each identity but refuses ambiguous CLI index mapping and uses the first card's sysfs metrics for the compact legacy card. Qt/Tk visual review remains blocked by missing sandbox GUI dependencies. These are deferred acceptance items, not passes.

## Job 34 implementation prompt

**SoftShell — Job 34: Multi-GPU Telemetry Identity & Provider Mapping**

Audit Job 33's AMD provider index limitations and system-wide GPU reporting. Implement robust PCI-bus identity correlation across DRM sysfs, `amd-smi`, and `rocm-smi` only where their documented outputs allow a deterministic match. Preserve per-device telemetry, provider provenance, freshness and mismatch/ambiguous states; never merge metrics from different adapters. Add captured fixtures for mixed Intel/AMD, two AMD cards, reordered indices, partial PCI identifiers, disconnect/reconnect, and CLI JSON/text rendering. Gate external process calls behind bounded polling/cache and maintain teardown. Run fixture, CLI, ShellWatch and available regression tests. Do not infer a device mapping from enumeration order, require AMD hardware for unit tests, or claim RX 7900 XTX hardware validation without direct evidence.

Cumulative Jobs 8–33 source archive: `dist/checkpoints/softshell-jobs8-33-source.zip` with adjacent SHA-256 file.

M6 remains OPEN; M7 remains ON HOLD.
