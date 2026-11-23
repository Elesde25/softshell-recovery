# Job 34 — Stable GPU Identity & Evidence-Backed Provider Mapping

## Implementation

- Added typed GPU identities carrying normalized PCI BDF, vendor/device IDs, DRM render node, resolved sysfs path, provider/provider ID, model/description, and driver identity where available. Identity records are serialized with stable keys; PCI BDF is preferred, with a sysfs-path fallback only when vendor/device identity is available.
- AMD SMI JSON is retained per device record; ROCm SMI text is partitioned by explicit `GPU[n]` records. Metrics are assigned only after evidence-based identity matching. Exact PCI BDF is preferred, then unique render-node/hardware-ID/model evidence; ambiguous, duplicate, contradictory or absent identity evidence stays explicitly unmapped/ambiguous. Enumeration index is never a physical mapping.
- Multi-adapter collection retains per-device measurements, provider mappings, diagnostics, provenance, freshness and conflicts. Device cache identity lists invalidate sampler cache when topology changes. Integrated graphics remains in the inventory without being mistaken for AMD telemetry. Acceptance preflight now includes a read-only GPU inventory; accuracy remains NOT TESTED.
- Qt dashboard keeps long diagnostic details by truncating rather than replacing them; tooltip, CLI and acceptance JSON expose identity/mapping/source details. Legacy compact `get_gpu()` remains compatible.

## Validation

- `.venv/bin/python -m compileall -q src/intentshell` — passed. Targeted Job 34/33, M6 acceptance, and readability/shutdown suite with explicit PySide6 close-event exclusion: **49 passed, 8 skipped, 1 deselected**. Identity/telemetry-specific suite: **23 passed**.
- Broad read-only regression: **390 passed, 2 skipped**; six GUI/NumPy-dependent modules excluded by the acceptance wrapper. Direct command reproduced with `PYTHONPATH=src .venv/bin/python -m pytest -o addopts= -q --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_desktop.py --ignore=tests/test_m612_job4_companion.py --ignore=tests/test_m613_readability_gpu_deps_shutdown.py --ignore=tests/test_m611_artwork_and_companion.py`.
- Tests use temporary sysfs fixtures and stubbed provider subprocesses; no external tools are installed or invoked on this host. Provider order/reordering, duplicate models, partial identities, contradictory readings, timeout/permission/nonzero exit, freshness and topology changes are exercised.
- No native Ubuntu/ROCm, physical GPU, RX 7900 XTX, Qt/Tk visual, or hardware accuracy validation is claimed.

## Remaining limitations / actionable M6 defects

- Provider-format support is fixture-based and may need adaptation to actual AMD SMI/ROCm releases. ROCm text parsing relies on explicit per-GPU prefixes and recognizable PCI labels; unfamiliar output remains unmapped.
- The compact legacy card displays the first enumerated AMD card, while the complete telemetry document preserves per-device records. Multi-device cache invalidation is identity-list based, but the legacy single-card UI remains a compact presentation.
- Native Ubuntu 26.10 startup/integration, Qt/Tk visual readability, approved artwork review, tray/session bus, shell hook behavior, host inference, notification delivery, rescue lifecycle and actual GPU accuracy remain M6 acceptance gates. No safe autonomous fix is justified without the target host and founder review. M6 OPEN; M7 ON HOLD.

## Complete Job 35 prompt

**SoftShell Job 35 — Native M6 Acceptance Evidence, Multi-GPU UI Review, and Safe Closure Readiness**

Continue on the current Arena branch. First inspect Job 34 code, reports, and cumulative checkpoint hashes. Do not commit, push, merge, tag, release, deploy, install/configure packages, use privileged commands, rewrite Git history, delete/move user data, or run destructive/uncertain recovery. Do not change founder approval gates or claim evidence that is not present. M6 must remain OPEN until all required founder-host evidence is supplied; M7 remains ON HOLD.

1. Audit telemetry against captured, version-identified AMD SMI and ROCm SMI output formats. Add privacy-safe fixtures for single/multiple AMD devices, integrated GPU coexistence, reordered provider records, missing PCI/render-node identifiers, duplicate models, duplicate/mismatched BDFs, hot-unplug/reappearance, malformed/partial provider records and conflicting measurements. Preserve provenance, units, raw values, timestamps/freshness and bounded subprocess behavior. Never infer mapping from provider enumeration order; return UNMAPPED/AMBIGUOUS when evidence is insufficient.
2. Improve Qt/Tk/CLI inventory views so multiple physical GPUs and their mapping state, provider identity, source/unit/value/freshness and diagnostics are discoverable without blocking UI. Preserve legacy interfaces; async work must be bounded and shut down cleanly. Use deterministic no-hardware tests.
3. Extend the read-only acceptance report with GPU inventory and a clear distinction between observed hardware, missing interfaces and NOT TESTED physical accuracy. Do not probe with commands that mutate state or emit notifications.
4. Run compile checks, targeted telemetry/identity tests, and the broadest available read-only regression suite. Record exact commands, counts, exclusions, dependency failures and known broken tests; never weaken tests to obtain a pass. Do not execute project installers or repair scripts.
5. Update tracker, changelog, checkpoint and a Job 35 report. Produce a cumulative source bundle through Job 35, preserving all prior checkpoint artifacts, user data and approved artwork; verify archive integrity and SHA-256.
6. Reassess actionable M6 defects. Separate code defects from host-only/manual founder gates and propose only safe code corrections supported by evidence. M6 stays OPEN and M7 ON HOLD absent explicit acceptance evidence. Never claim native Ubuntu/ROCm, RX 7900 XTX, GUI visual, or founder sign-off without direct evidence.
