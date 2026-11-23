# Job 36 — Native Acceptance Evidence & M6 Handoff

## Completeness and integration audit

Audited current tracker, checkpoint, changelog, available Jobs 8–35 reports, acceptance checklist, source/tests/docs/scripts/shell and Jobs 8–35 ZIP. The prior ZIP checksum and ZIP CRC passed. A workspace comparison found zero missing existing files under `src/`, `tests/`, `docs/`, `scripts/`, and `shell/`, plus required root metadata. Payload has 272 entries, 35 PNGs, and the existing acceptance wrapper/report/tests. It includes the 20 mascot base PNGs plus existing screenshots/references. It does not contain `docs/JOB9_REPORT.md` because no such file exists in the workspace; the checkpoint and changelog contain its historical summary. This limitation is explicit, not silently filled with a fabricated report.

M6 is implemented across desktop/companion, artwork provenance/readiness, notifications, ShellWatch, Rescue, CLI/GUI, and telemetry. Automated tests cover headless logic and cross-component contracts, but cannot prove visible UI behavior, physical GPU accuracy, native session integration, or founder approval. `docs/M6_ACCEPTANCE_MATRIX.md` maps 17 requirements to implementation, automated evidence, native requirement, result and remaining action.

The acceptance harness lacked explicit separate inventory records for companion lifecycle, tray prerequisites, ShellWatch, Rescue and shutdown. Added static source/test/prerequisite inventory for these categories and labelled them NOT TESTED; no runtime success is inferred from file presence. Existing dependency/hardware checks remain. The harness records BLOCKED vs NOT TESTED distinctly and emits Ubuntu 26.10 package inspection guidance without installation/configuration.

## Job 36 sandbox preflight evidence

Command: `bash scripts/m6-native-acceptance.sh --skip-tests --output dist/checkpoints/job36-sandbox-preflight.json`

Observed host: Debian GNU/Linux 12, Python 3.11.2. Classification: `preflight_only_not_native_acceptance`. Result totals: **2 PASS, 7 BLOCKED, 7 NOT TESTED** (reported by the harness). `ubuntu_target` BLOCKED; Qt and Tk unavailable; no GUI session; notifications blocked; GPU inventory has 0 devices and `lspci`, `rocminfo`, `rocm-smi`, `sensors` are missing. `systemctl` and `journalctl` PASS means executable presence only. Companion lifecycle, tray, ShellWatch, Rescue, shutdown, physical GPU accuracy and all manual items remain NOT TESTED. No Ubuntu 26.10 acceptance is claimed.

## Validation

- `.venv/bin/python -m compileall -q src/intentshell` — passed.
- Strictly read-only targeted command: `.venv/bin/pytest -o addopts= -q tests/test_job35_integration.py tests/test_gpu_identity_job34.py tests/test_gpu_telemetry_job33.py tests/test_m6_acceptance.py tests/test_notification_router_job29.py tests/test_verification_lifecycle_job27.py` — **50 passed**.
- Broad strictly read-only regression command:

```bash
PYTHONPATH=src .venv/bin/python -m pytest -o addopts= -q \
  --ignore=tests/test_caffeinated_crustacean.py \
  --ignore=tests/test_m610_hardening.py \
  --ignore=tests/test_desktop.py \
  --ignore=tests/test_m612_job4_companion.py \
  --ignore=tests/test_m613_readability_gpu_deps_shutdown.py \
  --ignore=tests/test_m611_artwork_and_companion.py \
  --ignore=tests/test_integration.py \
  --ignore=tests/test_interpreter_resolution.py \
  --ignore=tests/test_repair_outcome_job19.py \
  --ignore=tests/test_rescue_job13b.py \
  --ignore=tests/test_rescue_success_contract.py
```

Result: **366 passed**. Six GUI/NumPy-dependent modules and five modules with tests invoking setup/teardown or Rescue execution/rollback fixture operations were excluded. There were no failures or skips in this selected broad run. Do not describe this as the full suite.
- `git diff --check` — passed after package assembly.
- Tests containing project setup/repair fixture actions were previously run during earlier job sessions; those runs are disclosed in Job 35 and are not counted as read-only evidence. They were not repeated for Job 36.

## Defects, blockers, assets, release classification

- **Implementation defects:** none newly reproduced; no speculative fixes made.
- **Environment blockers:** current host is Debian, not Ubuntu 26.10; PySide6/Tk and GUI session absent; notification session prerequisites absent.
- **Hardware validation:** no AMD GPU or ROCm tools; no physical telemetry comparison.
- **External assets/approval:** 20 existing mascot base images are packaged; founder visual review outstanding. Bespoke companion state illustrations remain 0/60. Whether those are required before closure remains the existing approval decision, not newly escalated here.
- **Founder acceptance:** interactive GUI/readability/focus, companion lifecycle, tray/notifications, ShellWatch navigation, Rescue read-only history, shutdown and explicit sign-off remain open.
- These items block M6 closure; do not infer PASS from automated tests or dependencies. Optional enhancements are not release blockers unless required by the existing M6 criteria. M6 OPEN; M7 ON HOLD.

## Dependencies and installation boundary

The package declares Python `>=3.9` and no mandatory runtime dependencies (`pyproject.toml`). PySide6 and Tk are optional desktop capabilities; `requirements-test.lock` documents a test environment only. No package or system configuration changes were made. Ubuntu dependency inspection commands are in `docs/JOB36_HANDOFF.md` and `docs/M6_ACCEPTANCE_MATRIX.md`.

## Jobs 8–35 bundle integrity

`dist/checkpoints/softshell-jobs8-35-source.zip` was verified using its adjacent SHA-256 file and `unzip -t`. Workspace-vs-archive comparison found no missing current source/test/docs/script/shell files. The absent Job 9 standalone report is documented above. All prior checkpoint files and previous ZIPs remain preserved; no existing artifact was overwritten or deleted.

## Job 8–36 handoff archive

`dist/checkpoints/softshell-jobs8-36-handoff.zip` contains a complete source snapshot, tests, available docs/artwork, acceptance harness, current sandbox JSON, acceptance matrix, known limitations and reproduction/history guide. Adjacent files provide archive SHA-256 and per-file SHA-256 manifest. Verify with:

```bash
sha256sum -c dist/checkpoints/softshell-jobs8-36-handoff.zip.sha256
unzip -t dist/checkpoints/softshell-jobs8-36-handoff.zip
```

No commit/push/merge/tag/release/deployment or privileged/destructive action occurred.

## Next task

No Job 37 implementation prompt is warranted absent a reproducible defect. Next actionable work is native Ubuntu 26.10 evidence collection and M6 acceptance reconciliation using the exact sequence in `docs/M6_ACCEPTANCE_MATRIX.md` and `docs/JOB36_HANDOFF.md`. Until that external evidence and explicit approval arrive, implementation is awaiting acceptance evidence; keep M6 OPEN and M7 ON HOLD.
