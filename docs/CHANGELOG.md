# Engineering Change Log

## 2026-11-21 — Job 42: one-command native acceptance handoff

- Added a single safe orchestration entry point reusing existing harness/reconciler/collector. Requires an independently supplied source archive digest; bounds and verifies ZIP content and extracted source; runs `--skip-tests` only; emits checksummed results and refuses overwrite. No GUI launch, installation, configuration, repair or approval.
- Targeted 32 passed; broad suite 398 passed with 11 exclusions. Native host unavailable; M6 OPEN, M7 ON HOLD. See `docs/JOB42_REPORT.md`.

## 2026-11-21 — Job 41: native Ubuntu acceptance access check

- Verified Jobs 8–40 handoff SHA-256 and all 300 embedded file entries. No authorized native connection/OpenClaw connector is available in this Agent Mode session; no Ubuntu commands or evidence were fabricated.
- Prepared a ready-to-run remote acceptance request reusing the existing Job 32 harness and Job 38 collector, with privacy, read-only, no-repair and manual-evidence safeguards. M6 OPEN; M7 ON HOLD. See `docs/JOB41_REPORT.md`.

## 2026-11-21 — Job 40: regression coverage completion & native handoff

- Audited 11 historically excluded modules; distinguished strictly read-only suite (396 passed), isolated fixture/GUI-sensitive attempt (64 passed, 10 skipped, 10 dependency failures), and three dependency-blocked collection modules. No source defect reproduced; no native hardware tests were run.
- Documented per-module coverage/exclusions and final native acceptance plan. M6 OPEN; M7 ON HOLD. See `docs/JOB40_REPORT.md`.

## 2026-11-23 — Job 39: evidence intake security & handoff hardening

- Added bounded no-follow stable reads, manifest/attachment resource caps, strict canonical path and filename collision validation, and exact approval metadata schema. ZIP/tar intake remains unsupported rather than risking unsafe extraction; imported files are never executed.
- Documented trust-root requirements for authenticated identity/authorized approval. SHA-256 establishes content integrity only. Security suite 30 passed; broad strictly read-only suite 396 passed with 11 safety exclusions. M6 OPEN; M7 ON HOLD. See `docs/JOB39_REPORT.md`.

## 2026-11-23 — Job 38: native evidence intake & provenance review

- Added read-only SHA-256 manifest/sidecar verification, explicit human sidecar digest review, path/symlink/schema/time/reference checks, multi-session history and provenance fields that distinguish content integrity from host identity and authority. No auto-approval; native-only acceptance remains host-specific.
- Added portable offline evidence package collection script; it runs the native harness only with `--skip-tests` or packages a supplied report, copies explicit non-symlink files, and never executes attachments. Documented portable verification/reconciliation.
- Validation: targeted 73 passed; broad strictly read-only suite 389 passed, no failures/skips, 11 safety exclusions. No native Ubuntu execution/evidence; M6 OPEN; M7 ON HOLD. See `docs/JOB38_REPORT.md`.

## 2026-11-21 — Job 10: approved palette and inline Qt readability

- Applied founder-approved `#D63535` text-bearing red, `#FF7A7A` navy logo mark, and 8pt type floor.
- Audited direct PySide6 styles outside the global stylesheet; strengthened sidebar secondary text, light-background secondary copy, small labels, and checked Crab Shack control colors.
- Added inline style regression coverage. Compile/syntax checks passed; pytest unavailable after sandbox venv disappeared. Native Ubuntu visual and GPU verification remain pending.
- Details: `docs/JOB10_REPORT.md`.

## 2026-11-21 — Job 8: GUI readability, GPU telemetry, dependencies, shutdown

- Details and exact validation boundaries: `docs/JOB8_REPORT.md`.

## 2026-11-21 — Job 11: test environment and M6 hardening

- Added pinned test dependencies and local-only venv restoration helper.
- Made headless desktop diagnostics handle missing system Qt libraries without importing the full GUI, and added the missing Tk installation hint.
- Added ShellWatch loop error persistence and recovery reporting with tests.
- Validation: full suite blocked during collection by missing `libGL.so.1`; 249-test broad selection recorded 245 passed, 2 known Python-version failures, 2 skipped, and 10 intentionally deselected. Targeted Job 11 checks passed. Native Qt/ROCm remains outstanding.
- Details: `docs/JOB11_REPORT.md`.

## 2026-11-21 — Job 12: ShellWatch and Rescue reliability

- Replaced silent per-adapter exception swallowing with bounded per-tick diagnostics in result/state/health output; successful subsequent polling clears current adapter errors. Added recovery tests.
- Fixed Rescue aggregate success reporting: approval-gated, dry-run, blocked, skipped, or failed steps can no longer be masked by another successful step. Three contract tests added; approval/risk policy unchanged.
- Reviewed M6 source gaps against Product Bible/Roadmap. Core feature surfaces exist; native Ubuntu acceptance and 0/60 bespoke companion state artwork remain. M7 Shell School/ShellSpeak was not expanded.
- Validation: full suite blocked at Qt collection by missing `libGL.so.1`; broad non-native run 253 selected, 249 passed, 2 known environment failures, 2 skipped, 10 excluded. Targeted AI/ShellWatch: 36 passed; Rescue contract: 3 passed.
- Details: `docs/JOB12_REPORT.md`.

## 2026-11-21 — Job 13: Rescue evidence and rollback safety

- Bound rollback authorization to a stable plan ID, matching step execution evidence, and a plan/step artifact marker; restricted deletion to allowlisted project-local artifacts and preserve pre-existing resources.
- Added truthful per-step rollback outcomes, operation-attributed errors, partial/complete aggregate state, repeat-safe absent-target handling, and persisted-plan CLI rollback.
- Replaced legacy fabricated-provenance coverage with actual execution-path checks. Targeted tests: 5 passed; Rescue suite: 32 passed and 2 known Python-version fixture failures.
- Full/broad validation not completed; native Qt collection remains blocked by missing `libGL.so.1`. M6 remains OPEN; M7 remains ON HOLD. Details: `docs/JOB13_REPORT.md`.

## 2026-11-21 — Job 13B: Rescue reliability completion

- Verification now requires positive app health evidence for success; command exit, missing health, skipped checks, and N/A are separately represented. JSON/text CLI outcomes, exit status, and persisted verification record reflect verification state. Removed the unrelated external ping probe.
- Rollback retains plan/step provenance and per-attempt journal history; partial or failed rollback is not success, errors identify operations, retries are safe, and prior failure evidence remains.
- Added deterministic real-path Rescue verification and rollback tests. Rescue tests: 36 passed / 2 known Python-version fixtures. Broad run: 273 passed, 21 host Qt/Tk dependency failures, 2 skipped, 2 deselected. Full-suite success is not claimed. See `docs/JOB13_REPORT.md`.

## 2026-11-21 — Job 14: GUI dependency diagnostics and startup reliability

- Clarified independent PySide6/Tk probe states and headless status; report native Qt library failures accurately and preserve usable-toolkit reporting.
- Explicit Qt/Tk requests stay selected in headless checks; auto fallback is announced. Desktop CLI now propagates launcher failures. Non-GUI commands remain independent of GUI imports.
- Added deterministic mock-based toolkit/startup tests (15 targeted passed). Broad available run: 288 passed, 19 host GUI/Tk/doctor environment failures, 2 skipped, 2 known Python-version fixtures deselected. Details: `docs/JOB14_REPORT.md`.

## 2026-11-21 — Job 15: Doctor severity and Python constraint correctness

- Doctor now distinguishes PASS/WARNING/ERROR/BLOCKED, returns nonzero only for required runtime/data errors or blocked checks, provides non-mutating remediation, and emits structured `--json` aligned with terminal severity.
- Fixed Rescue `requires-python` comparison semantics with numeric PEP 440 common operators; the prior 3.11.2 failures exposed an actual exact-version bug, not invalid tests. Added regression coverage without relaxing assertions.
- Targeted suite: 42 passed. Broad selection: 310 passed / 18 host Qt/Tk failures / 2 skipped. See `docs/JOB15_REPORT.md`; M6 OPEN, M7 ON HOLD.

## 2026-11-21 — Job 16: Tk companion expression renderer

- Added a deterministic 12-state Tk Canvas expression layer using existing approved mascot artwork, unique state cues, state-specific accessibility descriptions, and honest generated-overlay/bespoke-art provenance.
- Added state-art decode fallback, short finite transitions, reduced-motion static behavior, timer cleanup, actual Rescue/ShellWatch event mapping, working enable/disable, and mascot switching.
- Preserved original art and 0/60 bespoke state inventory. Companion tests: 7 passed; broad available run: 317 passed, 18 host Qt/Tk dependency failures, 2 skipped. Details: `docs/JOB16_REPORT.md`.

## 2026-11-21 — Job 17: Artwork validation, preview, and safe import

- Added GUI-independent machine-readable preview/validation for all 60 Crab Crew expression slots; reports missing, invalid, unsupported, duplicate, existing conflicts, dimensions and overlay provenance.
- Artwork import is now preview-only unless explicitly confirmed, validates before staging, preserves source files, atomically updates provenance and rolls back partial file installation. Approved base art is never implicitly overwritten; GUI and CLI prompt/flags distinguish base art from state art.
- Preserved Job 16 generated overlays and honest bespoke-state counts. Job 17 targeted tests: 12 passed; host GUI-dependency failures are documented in `docs/JOB17_REPORT.md`.

## 2026-11-21 — Job 18: Repair journal durability

- Rescue journals now use flushed/fsynced same-directory temporary writes and atomic replacement; persistence errors propagate instead of being swallowed. Invalid persisted histories fail closed and remain preserved rather than being silently replaced with an empty journal.
- Added deterministic restart, interrupted-write and corrupt-journal tests. Existing approval, truthful aggregate success, independent verification and rollback policy retained. Focused repair/verification/artwork set: 53 passed; broad results and host limits: `docs/JOB18_REPORT.md`.

## 2026-11-21 — Job 19: Unified repair outcome and evidence contract

- Added structured outcome states/evidence across Rescue execution, independent verification, rollback and ShellWatch incidents, including legacy adaptation and append-only prior-attempt history. Execution success remains distinct from verified repair success; partial rollback cannot report success.
- Targeted suite: 85 passed. Broad results and host dependency classification: `docs/JOB19_REPORT.md`.

## 2026-11-21 — Job 20: Durable attempt history and crash recovery

- Rescue journals now append durable attempt/operation lifecycle events with identifiers, plan/resource context, timestamps, completion, verification evidence and rollback outcomes. Startup marks unfinished work interrupted and does not resume/repeat it; repeated recovery is idempotent.
- CLI, Qt and Tk verification persist into the shared timeline. Legacy records, approval gates, Job 19 outcomes and Job 18 atomic persistence are preserved. Targeted suite: 86 passed; broad run details: `docs/JOB20_REPORT.md`.

## 2026-11-21 — Job 21: Repair history and recovery dashboard

- Added a common read-only history query with chronological attempt grouping, filters, legacy adaptation, interrupted-operation projection and visible corruption errors. CLI/JSON and ShellWatch consume the query; Qt/Tk Rescue now expose read-only history actions.
- Viewing does not trigger recovery or modify persisted records. Targeted suite: 90 passed; broad host limitations are detailed in `docs/JOB21_REPORT.md`.

## 2026-11-21 — Job 22: Evidence-first recovery assessment

- Added a read-only recovery assessor that evaluates durable attempt evidence, distinguishes missing/contradictory/interrupted steps, checks a narrow allowlist of local artifacts, and requires matching ownership evidence plus explicit approval before recommending rollback review. No recovery actions execute automatically.
- Integrated `rescue recover`, project history JSON assessments, and Qt/Tk review actions. Targeted suite: 96 passed; broad result and host limits: `docs/JOB22_REPORT.md`.

## 2026-11-21 — Job 23: Recovery probes and incident linking

- Added bounded read-only resource probes for Python environments, Node dependencies, build outputs, project config presence and Git worktree state; unsupported process/service requests remain uncertain, symlink escapes are rejected, and existence never implies verified success.
- Added durable incident/plan/attempt links and plan-ID-based incident/Rescue history joins, including Qt incident history and CLI details. Legacy records remain untouched. Targeted suite: 106 passed; broad results: `docs/JOB23_REPORT.md`.

## 2026-11-21 — Job 24 (partial)

- Added a typed read-only verification matrix for supported Python, Node, build-syntax, permissions, project-file, configuration and Git checks. Application scripts are not auto-run; app health stays unknown without independent evidence.
- ShellWatch no longer trusts arbitrary generic verification command success. Targeted suite: 66 passed. Broad suite: 373 passed, 23 failed, 2 skipped; details and a code regression are recorded in `docs/JOB24_REPORT.md`. M6 remains open.

## 2026-11-22 — Job 25

- Fixed Rescue history JSON regression by routing through common history projection, preserving filters/legacy/incident links; corrupt journals now fail visibly with exit 2.
- Restored read-only recovery CLI dispatch and added tests. Targeted 74 passed; CLI 6 passed. Remaining broad failures require unavailable GUI stack; see `docs/JOB25_REPORT.md`.

## 2026-11-22 — Job 26

- Added shared headless verification presentation/serialization and integrated it into history, CLI, Rescue, ShellWatch, and desktop notification paths. Contradictory or evidence-less verification fails closed. Targeted: 80 passed; broad runnable: 373 passed, 10 GUI-host failures, 10 skipped.

## 2026-11-22 — Job 27

- Preserved complete verification methods, expected/actual results, checks, evidence, limitations, timestamps, and presentations in append-only Rescue journal attempts; history keeps failed retries after later success. ShellWatch now keeps structured verification history. Qt incident success notifications require evidence-backed shared views.
- Lifecycle suite: 85 passed; broad runnable suite: 378 passed, 10 GUI-library failures, 10 skipped. See `docs/JOB27_REPORT.md`.

## 2026-11-22 — Job 28

- State art now requires confirmed importer provenance with exact mascot/state/path/SHA-256 match. Unapproved, modified, corrupt, symlinked/out-of-root, and oversized files are not rendered as approved art; Qt/Tk retain approved base plus generated fallback. Cache invalidates when provenance changes. Existing rendering work was audited rather than duplicated.
- Targeted: 101 passed; broad runnable: 382 passed, 10 GUI dependency failures, 10 skipped. State illustrations remain 0/60; no art was fabricated.

## 2026-11-22 — Job 29

- Added durable deduplicating notification router with severity priority, native/tray/in-app fallback, quiet-hour queue, bounded retries, safe action callbacks, and persistent history. Wired ShellWatch incident lifecycle and desktop history views. Delivery failures do not change repair outcomes; no notification action runs repair.
- Targeted: 112 passed; broad runnable: 393 passed, 10 GUI dependency failures, 10 skipped. See `docs/JOB29_REPORT.md`.

## 2026-11-22 — Job 30

- Added actionable notification centers in Qt/Tk with filtering, safe Inspect/History, gated approval workflow navigation, acknowledgement/dismissal, and persisted delivery details. Wired system tray and in-app fallback delivery polling; router transactions are cross-process serialized.
- Targeted: 115 passed; broad runnable: 396 passed, 10 GUI dependency failures, 10 skipped. See `docs/JOB30_REPORT.md`.

## 2026-11-22 — Job 31

- Added read-only 60-slot readiness projection and Qt/Tk summaries, richer confirmed-install provenance, and legacy-unapproved reporting. Missing/untrusted artwork remains generated fallback; overlays are not counted as illustrations. Details: `docs/JOB31_REPORT.md`.
- Targeted Job 31 suite: 19 passed; compileall passed. Native GUI acceptance remains unvalidated; M6 OPEN, M7 ON HOLD.

## 2026-11-22 — Job 32

- Added read-only native acceptance preflight with timestamped JSON evidence, dependency/capability checks, CLI route probes, safely scoped regression execution, and a manual GUI/hardware checklist. No tests or probes alter system configuration or trigger repair/notifications. See `docs/JOB32_REPORT.md`.
- Runnable regression set: 366 passed, 2 skipped; six GUI/NumPy-dependent modules deferred. Native Ubuntu acceptance remains blocked/not tested; M6 OPEN, M7 ON HOLD.

## 2026-11-23 — Job 37

- Added offline acceptance evidence reconciliation for all 17 M6 requirements, with timestamp/host/reference integrity, conflict and stale detection, explicit approval evidence, and conservative PASS rules. Extended harness with privacy-limited packaged artwork counts and integration prerequisite inventory.
- Targeted: 63 passed; broad strictly read-only: 379 passed with six GUI/NumPy and five fixture-action modules excluded. Debian baseline reconciles to 5 BLOCKED, 12 NOT TESTED; no native acceptance claim. See `docs/JOB37_REPORT.md`; M6 OPEN, M7 ON HOLD.

## 2026-11-23 — Job 36

- Audited Jobs 8–35 archive integrity/coverage; documented the absent standalone Job 9 report. Added a 17-requirement M6 matrix, exact native reproduction sequence and expanded read-only acceptance evidence for companion, tray prerequisites, ShellWatch, Rescue and shutdown.
- Sandbox preflight on Debian 12: 2 PASS (presence only), 7 BLOCKED, 7 NOT TESTED. Strictly read-only targeted 50 passed; broad 366 passed with six GUI/NumPy and five fixture-action modules excluded. No native acceptance claim. Handoff archive and SHA-256 manifests at `dist/checkpoints/softshell-jobs8-36-handoff*`; M6 OPEN, M7 ON HOLD.

## 2026-11-23 — Job 35

- Added headless cross-component regressions for GPU lifecycle and identity mismatch, notification persistence/deduplication, and Rescue verification journal reload. Acceptance preflight now gives read-only Ubuntu 26.10 dependency-remediation guidance and explicitly avoids package changes.
- Strictly read-only targeted integration suite: 50 passed; strictly read-only broad suite: 366 passed with six GUI/NumPy-dependent and five fixture-action modules excluded. The earlier 394-pass run is transparently described in `docs/JOB35_REPORT.md` but is not counted as read-only evidence. Native host/GPU/visual acceptance remains unverified; M6 OPEN, M7 ON HOLD.

## 2026-11-23 — Job 34

- Added normalized stable GPU identity and per-record evidence-backed mapping for AMD SMI/ROCm SMI. Multi-device readings, integrated GPU inventory, provider diagnostics, contradictions and identity-set cache invalidation are surfaced across telemetry, CLI/Qt and acceptance JSON.
- Targeted identity/telemetry tests pass; no physical GPU or native Ubuntu/ROCm validation is claimed. See `docs/JOB34_REPORT.md`; M6 OPEN, M7 ON HOLD.

## 2026-11-22 — Job 33

- Added per-measurement AMD telemetry provenance and normalized DRM/sysfs, AMD SMI, and ROCm SMI metrics; unsupported, stale, conflicting, malformed, timeout and permission states remain explicit. Qt/Tk use asynchronous sampling and CLI adds `stats --system`. Multi-GPU external-provider indices are not guessed.
- Targeted set: 38 passed, 8 skipped; broad runnable suite: 379 passed, 2 skipped. Native RX 7900 XTX and GUI checks remain unvalidated. See `docs/JOB33_REPORT.md`; M6 OPEN, M7 ON HOLD.

## Job 34 — stable GPU identity and provider correlation (2026-11-23)

- Added PCI/render-node/sysfs-aware GPU identity and per-record AMD SMI JSON / ROCm SMI mapping. Reordered provider records map by explicit identity evidence; duplicate, conflicting, or insufficient evidence is surfaced rather than guessed. Multi-device inventory, measurements and cache identities are retained.
- CLI/Qt/acceptance diagnostics include mapping status, source and freshness. Added deterministic fixtures for identity, reordered devices, duplicate models, integrated graphics, conflicts, partial failures and stale/device-drop handling.
- Verification: compileall passed; targeted `tests/test_gpu_identity_job34.py tests/test_gpu_telemetry_job33.py tests/test_m6_acceptance.py tests/test_m613_readability_gpu_deps_shutdown.py -k 'not test_close_event_runs_shutdown'`: 49 passed, 8 skipped, 1 deselected (PySide6 close-event test explicitly excluded); standalone identity/telemetry: 23 passed. Broad wrapper exited 0; reproduced with summary enabled: **390 passed, 2 skipped**, with six direct GUI/NumPy dependency modules excluded by the read-only harness. `git diff --check` passed.
- Native GPU/ROCm and Ubuntu 26.10 validation, physical metric accuracy, and interactive Qt/Tk visual checks have not occurred. M6 OPEN; M7 ON HOLD.
- Cumulative Jobs 8–34 archive: `dist/checkpoints/softshell-jobs8-34-source.zip`; checksum is recorded in its adjacent `.sha256` file and verified with `sha256sum -c`; `unzip -t` passed.
- Actionable M6 defects: no confirmed safe code defect remains from deterministic Job 34 evidence. Outstanding are host/manual gates: founder review of approved artwork, native Ubuntu startup/shell-hook/inference integration, Qt/Tk visual and tray/session-bus behavior, notifications/Rescue lifecycle on host, and actual multi-GPU provider accuracy. Job 35 prompt is in `docs/JOB34_REPORT.md`.
