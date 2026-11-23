# Job 35 — M6 Integration Hardening & Acceptance Readiness

## Audit and changes

- Re-reviewed Job 34 identity mapping and exercised provider identity changes, provider/sysfs BDF mismatch, device disappearance and return. Added a cross-component fixture proving stale provider data is not attributed to a new PCI identity and that the reappearing prior identity can be matched anew.
- Added headless integration regressions for durable notification deduplication, Rescue verification outcome persistence/reload, and GPU lifecycle/mapping. Existing async GPU sampler and Qt/Tk shutdown behavior were reviewed; no reproducible shutdown defect was found in available headless evidence. Native window/thread/process teardown remains a host acceptance gate.
- Improved acceptance report remediation guidance. It now classifies the non-Ubuntu host as blocked and provides Ubuntu 26.10 read-only dependency inspection guidance for missing Qt/Tk/runtime libraries. The harness itself still makes no package/configuration changes.
- No broad feature additions. Existing approval requirements and safety gates were preserved.

## Validation

- `.venv/bin/python -m compileall -q src/intentshell` — passed.
- Strictly read-only targeted integration command `.venv/bin/pytest -o addopts= -q tests/test_job35_integration.py tests/test_gpu_identity_job34.py tests/test_gpu_telemetry_job33.py tests/test_m6_acceptance.py tests/test_notification_router_job29.py tests/test_verification_lifecycle_job27.py` — **50 passed**. A previous broader targeted command returned 59 passed but included legacy Rescue executor fixtures; this is disclosed and is not counted as read-only evidence.
- Broadest strictly read-only regression run: `PYTHONPATH=src .venv/bin/python -m pytest -o addopts= -q --ignore=tests/test_caffeinated_crustacean.py --ignore=tests/test_m610_hardening.py --ignore=tests/test_desktop.py --ignore=tests/test_m612_job4_companion.py --ignore=tests/test_m613_readability_gpu_deps_shutdown.py --ignore=tests/test_m611_artwork_and_companion.py --ignore=tests/test_integration.py --ignore=tests/test_interpreter_resolution.py --ignore=tests/test_repair_outcome_job19.py --ignore=tests/test_rescue_job13b.py --ignore=tests/test_rescue_success_contract.py` — **366 passed**. This excludes six GUI/NumPy-dependent modules plus five modules whose tests invoke shell setup/teardown or Rescue execution/rollback against fixtures.
- A broader earlier run returned 394 passed, 2 skipped, but included those fixture-only setup/teardown and Rescue execution tests. They used temp fixtures, not host installs or recovery targets; this run is reported transparently but is not counted as strictly read-only evidence. Do not repeat them under the current verification constraint.
- `git diff --check` — passed.
- No GPU hardware, native Ubuntu 26.10, GUI toolkit/display, or founder visual acceptance is available here; none is claimed. The read-only acceptance harness was not treated as native acceptance.

## Remaining defects and gates

No additional actionable product defect was reproduced safely in Job 35. Actionable code changes are complete for currently demonstrated issues; remaining work depends on target host observations rather than speculative changes. M6 gates still include real Ubuntu 26.10 launch/integration and dependency verification, GUI visual/lifecycle and tray/session-bus behavior, physical GPU telemetry/provider accuracy, founder review of artwork, and host notification/Rescue integration. Preserve M6 OPEN and M7 ON HOLD.

## Complete Job 36 prompt — Native acceptance evidence and handoff

**SoftShell Job 36 — Ubuntu 26.10 Native Acceptance, Evidence Reconciliation & M6 Handoff**

Continue on the active Arena branch and inspect `docs/JOB35_REPORT.md`, the current tracker, acceptance checklist, and cumulative archive/checksum. This is a host acceptance and evidence-reconciliation job, not a feature-building invitation.

1. Use the existing read-only `scripts/m6-native-acceptance.sh` on the actual Ubuntu 26.10 target. Capture its JSON report and exact host/runtime versions. Never run package installation/configuration, privileged commands, project installers, repair/rollback, service mutation, or notifications as part of preflight. If dependencies are missing, report BLOCKED and use the report's package inspection guidance; only an explicitly authorized administrator may decide later changes.
2. Request/record direct founder evidence for visual artwork approval, Qt/Tk startup and shutdown, keyboard/focus/readability, tray/session bus and notification delivery, companion state transitions, ShellWatch incident lifecycle, Rescue approval/execution/verification/history, and GPU device inventory/measurements. Keep manual checks NOT TESTED until evidence is attached; do not infer success from dependency probes or automated tests.
3. Compare physical GPU measurements against the host's identified AMD SMI/ROCm and DRM interfaces. Record device identity, provider/version, timestamps, units and mismatches. Never map on enumeration order; preserve AMBIGUOUS/UNMAPPED states. No unverified reading may be presented as a pass.
4. Run the targeted integration suite and broadest available regression suite without weakening assertions. Record exact commands, totals, exclusions, environmental failures and actual product defects. Fix only directly reproducible, safe code defects; keep recovery approval and rollback gates intact.
5. Reconcile `docs/TRACKER.md`, `docs/CHANGELOG.md`, `docs/M6_CHECKPOINT_v0.6.11.md`, the acceptance checklist/report and a cumulative Jobs 8–36 source archive. Preserve prior checkpoints, artwork, user data and archives; verify archive integrity and checksum.
6. Close M6 only if every required founder/native gate is supported by direct evidence and explicit approval. Otherwise leave M6 OPEN, enumerate blocked/not-tested evidence precisely, and keep M7 ON HOLD. Do not commit, push, merge, tag, release, deploy, rewrite history, or perform destructive/privileged operations.
