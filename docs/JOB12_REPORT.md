# Job 12 — M6 Feature Completion & Reliability

**Date:** 2026-11-21
**Branch:** `arena/d5bd2294-softshell-recovery` at `6b189b9` (no history changes)
**Milestone state:** M6 OPEN; M7 ON HOLD.

## Gap inventory (source + PRODUCT_BIBLE / ROADMAP / TRACKER review)

| Area | State | Evidence / boundary |
|---|---|---|
| Command Center, Crab Shack, 5 mascots, preference surfaces | Implemented | PySide6/Tk paths and screens exist; Job 8/10 readability and keyboard focus rules are present. Native visual acceptance still outstanding. |
| Companion | Implemented with procedural fallback | 12-state engine, event wiring, timers, drag/scale, quiet/reduced motion and shutdown exist. **0/60** bespoke state sheets are present; this is an honest artwork gap, not fabricated completion. Animation/close quality still needs native desktop evidence. |
| AMD GPU telemetry | Implemented, fixture validated | ROCm parser returns structured metrics; host has no ROCm device, so real hardware behavior remains unverified. |
| ShellWatch detection/notifications/repairs | Functional pipeline, reliability observability was partial | Existing adapters, incident lifecycle, notifications and approved repair path are implemented. Several adapter exceptions were silently swallowed; Job 12 now surfaces bounded per-adapter errors and clears them after recovery. Native systemd/journal/Docker behavior is host-dependent. |
| Repository Rescue | Core pipeline implemented; aggregate status had a verified defect | Scan/plan/approval/execute/verify/journal/rollback paths exist with risk gates. Job 12 fixed false overall success when a plan contains a successful step plus a skipped, dry-run, blocked or approval-required step. Destructive/high-risk approval policy was not altered. |
| AI providers | Implemented | Provider discovery, connection probes, OpenAI-compatible/Ollama request paths, malformed-response handling, deterministic fallback, redaction and risk reassessment exist. `tests/test_ai.py` passed; network providers were mocked, no live service was called. |
| Shell School / general ShellSpeak | M7 scaffold/partial groundwork, not M6 | `explainshell.py` is a deterministic 8-command explanation table with a generic fallback; full inline translations and curriculum belong to M7. **Not expanded** because M7 is expressly ON HOLD until M6 acceptance. |
| Native Ubuntu acceptance | Pending, host-only | Arena lacks Qt runtime shared libraries, Tk, display server and AMD GPU. These cannot be proven by source tests. |
| Missing M6 source functionality | No additional blocking absent subsystem found in the reviewed core | M6 code surfaces are present; gaps are reliability diagnostics, test coverage, bespoke-art asset production, and native acceptance rather than a missing new M7 feature. |

## Implemented in Job 12

1. **ShellWatch adapter failures are no longer invisible.** `daemon_tick()` now collects bounded error summaries by adapter (`disk`, `docker`, `journal`, `apt`, `cron`, `process`, `gpu`, `logfile`, `http_health`, or state persistence), stores them in daemon state, returns them in tick output, and exposes them through `health_status()`. A later healthy tick replaces the per-tick error list with an empty list. The outer poll-loop exception recorder from Job 11 remains; it atomically stores the last exception and clears it after recovery. Errors do not terminate monitoring.
2. **Headless GUI diagnostics and focus accessibility carry forward.** Job 11's no-GUI diagnostic returns actionable nonzero status when no toolkit exists; Job 10/11's inline palette and focus indicators remain. No visual success is claimed.
3. **Repository Rescue aggregate success is now truthful.** `execute()` previously returned `success=True` if any executed step succeeded while approval-required, dry-run, skipped, blocked or manual steps were excluded from the aggregate. It now reports success only when every planned step actually completed successfully; empty plans and dry runs cannot claim success. Three tests cover mixed approval, dry-run and complete success. Risk/approval checks are unchanged.
4. **AI, GPU parsing, and provider fallback reviewed.** Existing AI provider and deterministic-fallback tests pass. No live provider, dangerous repair, system service or GPU command was invoked.

## Validation

- Full suite attempted: **310 collected / 1 collection error**, at PySide6 import because `libGL.so.1` is missing. No full-suite result is claimed.
- Broad runnable selection: **253 selected / 249 passed / 2 failed / 2 skipped / 10 deselected**. The two known Python `==3.11` failures are environmental on host Python 3.11.2; native/Qt tests were explicitly excluded from this partial run because the full suite's Qt import is blocked, never silently skipped.
- Targeted AI + ShellWatch tests: **36 passed** (`tests/test_ai.py`, `tests/test_watch.py`, `tests/test_watch_daemon_recovery.py`); the final post-change watch-only rerun was **30 passed**.
- Rescue success-contract tests: **3 passed**; the combined legacy Rescue run had **32 passed / 2 known Python-version failures**.
- Targeted Qt-independent readability/focus/GPU/dependency tests: **16 passed** (15 deselected).
- No-GUI and interpreter diagnostics: **4 passed**.
- Cumulative source archive: `dist/checkpoints/softshell-job12-source.zip`; sidecar: `dist/checkpoints/softshell-job12-source.sha256`. The current SHA-256 is recorded in the adjacent sidecar; the outer checksum and all internal manifest entries were verified. The archive includes Jobs 8–12 source/docs/tests and earlier handoff artifacts; download it outside Arena for durable transfer.
- Python compile, setup-script syntax and `git diff --check` passed.

No native display, systemd, real Docker daemon, live AI service, or ROCm GPU was available or simulated for acceptance. Full Qt shutdown/animation tests require native Qt libraries or the documented synthetic environment; no new shim was introduced.

## Cumulative change inventory — Jobs 8–12

- **Job 8:** shared PySide6 WCAG palette/type floor; GPU ROCm/NVIDIA parsing and card summary; PySide6/Tk detection; Qt shutdown and SIGINT cleanup; 28 initial GUI/GPU/dependency/lifecycle tests; developer/tracker/checkpoint report.
- **Job 9:** full rerun of the prior suite and source handoff guide/archive; documented native validation boundary and unchanged three-failure set.
- **Job 10:** founder-approved red/logo/type choices; inline screen contrast and 8pt audit; Crab Shack toggles AA; explicit keyboard focus styles/tests; changelog and Job 10 report.
- **Job 11:** locked test environment and local setup helper; no-GUI path no longer imports unavailable screens; Tk guidance; ShellWatch outer-loop exception persistence; source bundle and checksum.
- **Job 12:** per-adapter ShellWatch failure visibility, health/tick output and recovery-clearing tests; fixed Repository Rescue false aggregate success and added mixed-approval/dry-run tests; updated feature-gap inventory; cumulative handoff.

## Files changed in Job 12

`src/intentshell/watch/daemon.py`, `src/intentshell/rescue/executor.py`, `tests/test_watch_daemon_recovery.py`, `tests/test_rescue_success_contract.py`, `docs/JOB12_REPORT.md`, `docs/TRACKER.md`, `docs/CHANGELOG.md`, `docs/M6_CHECKPOINT_v0.6.11.md`, plus updated cumulative source bundle and checksums in `dist/checkpoints/`.

No commits, merges, pushes, tags, releases, deploys, history rewrites, privileged operations or destructive cleanup. M6 OPEN; M7 ON HOLD.

**Next actionable task:** native Ubuntu validation remains needed for M6 closure; the next safe Arena-only task is add deterministic E2E tests for Repository Rescue's failure/rollback verification contract without executing privileged or destructive operations.
