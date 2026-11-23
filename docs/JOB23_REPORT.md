# Job 23 — Resource-Specific Recovery Probes & Incident Linking

## Implemented

- Added capability-gated `rescue.probes.inspect_resource`, consumed by Job 22 recovery assessment. It never evaluates plan shell text. Probes currently cover:
  - Python virtual environments: `pyvenv.cfg` readability and expected interpreter path; structural evidence only; interpreter is never launched.
  - Node dependencies: parse `package.json`, compare declared top-level dependency directories and inspect lockfile/hidden-lockfile indicators. Existence alone remains `unverifiable`; no package manager runs.
  - Build outputs: bounded directory sampling/file presence, labeled `present_unverified`; never proof that a build succeeded.
  - Project-local `.env`: existence/readability only; secret contents are not read.
  - Git working tree: fixed bounded `git status --porcelain --untracked-files=all`, with `GIT_OPTIONAL_LOCKS=0`, no plan-derived args. Clean is confirmed only when the plan explicitly expects clean/committed state; otherwise observation confidence is limited.
  - Service/process requests without a trusted resource identity remain unsupported/unverifiable; no process/service command or signal is issued.
- Probes distinguish missing, changed, inaccessible, outside-project symlinks, structurally present, limited-confidence, unsupported and unverifiable. Escaping symlinks are rejected before following. Evidence remains distinct from proof of repair; content/service health is never inferred from simple existence.
- ShellWatch now appends stable incident/plan/attempt links for execution and verification. Job 21 history joins incident and Rescue rows by plan ID (not descriptions), showing diagnosis, repair plan, approval, prior failures and current attempt. Legacy incidents without links remain visible as legacy. Qt ShellWatch adds a read-only incident History action; CLI human/JSON includes linked incident data.
- Preserved Job 18 atomic journal writes, Job 19 outcome contract, Job 20 append-only timelines, Job 21 read-only history, Job 22 no-auto-execution recovery, approval/risk policy, original artwork and previous archives.

## Tests and validation

- Exact targeted command: `.venv/bin/python -m pytest -q tests/test_recovery_probes_job23.py tests/test_recovery_correlation_job23.py tests/test_recovery_assessment_job22.py tests/test_repair_history_job21.py tests/test_repair_outcome_job19.py tests/test_rescue_journal_job18.py tests/test_rescue_success_contract.py tests/test_rescue_job13b.py tests/test_rescue_python_requirement.py tests/test_rescue.py tests/test_watch.py tests/test_watch_daemon_recovery.py tests/test_artwork_import_job17.py tests/test_companion_visuals_job16.py` — **106 passed**.
- Exact broad command: `.venv/bin/python -m pytest -q --tb=no --ignore=tests/test_caffeinated_crustacean.py` — **386 collected, 361 passed, 23 failed, 2 skipped**. Failures remain 20 Qt/native GUI tests blocked by missing `libGL.so.1`, two Tk failures due missing `tkinter`, and one historical Git-tag expectation absent in checkout. Excluded Qt test file cannot collect without `libGL.so.1`. No native Ubuntu acceptance is claimed.
- `.venv/bin/python -m compileall -q src/intentshell/rescue src/intentshell/watch/incidents.py src/intentshell/watch/cli.py src/intentshell/desktop/qt_app.py src/intentshell/desktop/rescue.py src/intentshell/cli.py` and `git diff --check` passed.

## Outstanding limitations

- Venv checks are structural; Node consistency is limited to top-level/lockfile markers; build output presence is not build verification. These are explicitly limited-confidence signals.
- Process/service inspection remains unsupported without a stable, trusted resource identity and a specified read-only probe. New incident links are durable; old records are not rewritten.
- Qt/Tk runtime acceptance remains blocked by host dependencies.

## Highest-impact remaining M6 task and Job 24 prompt

Highest impact: complete the supported verification matrix. Several planner/ShellWatch operations still lack typed resource extractors or evidence definitions; they safely remain uncertain.

**Job 24 — Supported Repair Verification Matrix:** Inventory each current Rescue planner and ShellWatch repair template. Define a typed resource/effect contract, expected condition, bounded read-only probe, confidence/evidence schema, contradictory/missing/unavailable handling, and recovery/rollback eligibility. Never execute arbitrary verification shell strings; no privileged actions or automatic retries. Unsupported templates remain explicitly unavailable/uncertain. Update the planner/recovery registry to consume the contracts; add process/service probes only with an explicit unambiguous identity and documented safe capability. Link all evidence by stable incident/plan/attempt/operation IDs. Ensure CLI/JSON/Qt/Tk display consistent evidence and limitations. Add deterministic offline tests per template, including permission errors, symlink escape, timeouts, contradictions, retries, legacy records, read-only behavior and approval preservation. Run targeted/broad suites with exact counts and host classification, update tracker/changelog/checkpoint/report, and create checksum-verified cumulative Jobs 8–24 source bundle preserving all earlier checkpoints and art. M6 OPEN; M7 ON HOLD. No commit/push/merge/tag/release/deployment/history rewrite/privileged operation/destructive cleanup. Continue autonomously.
