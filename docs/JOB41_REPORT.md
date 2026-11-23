# Job 41 — Native Ubuntu Acceptance Execution & Evidence Collection

## Handoff verification

Reverified `dist/checkpoints/softshell-jobs8-40-handoff.zip`:

- Expected SHA-256: `441a0bf15caa1610916cc0e3a2cad5ccb5fcb1dcdf6670f7dd99cfd74359ce67`
- Actual SHA-256 matched.
- ZIP integrity: passed (`unzip -tq`).
- Embedded SHA256SUMS: **300 entries, zero mismatches**.
- Existing archive and prior checkpoints were not modified.

## Native access determination

No authorized Ubuntu workstation connection is available in this Agent Mode workspace. The `openclaw` connector lookup returned **unsupported**; no native-host shell/process channel is exposed. No SSH destination or host credentials were supplied. I did not attempt an alternate connection, inspect/store credentials, or claim remote activity. Consequently, no native commands, GUI reviews, GPU probes or evidence collections were executed.

## Native evidence state

No new native report or evidence package exists. Do not change any M6 matrix result based on this job. Continue to treat actual Ubuntu/GPU/GUI/approval requirements as unverified; manual visual/notification/host operation remains NOT TESTED. The sandbox's earlier preflight is Debian evidence only and is not used to satisfy native acceptance.

## Ready-to-run remote request

`docs/JOB41_NATIVE_ACCEPTANCE_REQUEST.md` is an executable request for the existing authorized OpenClaw agent. It reuses the existing Job 32 `scripts/m6-native-acceptance.sh --skip-tests` harness and Job 38 `scripts/collect-m6-evidence.sh` collector; it creates no new acceptance framework. It verifies the Jobs 8–40 archive and all 300 entries on the target before use; uses new user-owned paths and restrictive umask; captures bounded host/dependency and optional GPU provider command results; forbids install/configuration/repair/approval/rollback/induced notification; leaves UI results to independent manual review; and packages explicit files with SHA-256. The remote operator must privacy-review logs before transfer and keep imported files unexecuted.

After approved transfer, locally verify package `SHA256SUMS`, then use existing Job 37–39 reconciler/docs. Do not mark probe-only or self-reported GPU/GUI/approval claims PASS. Manual approval identity/authority remains external and must not be inferred from a digest.

## Defects and next action

- Reproducible implementation defect found: **none**; no source changes or unrelated feature work were performed.
- External blocker: no authorized remote-host connection in this environment; target evidence requires dispatch by the user's existing authorized remote agent.
- Cumulative handoff with this report and request: `dist/checkpoints/softshell-jobs8-41-handoff.zip` and adjacent `.sha256`; ZIP and checksum verified, embedded manifest **302 entries, zero mismatches**. Previous Jobs 8–40 archive is preserved and still matches its expected checksum.
- Next action: send `docs/JOB41_NATIVE_ACCEPTANCE_REQUEST.md` to that existing agent, obtain the privacy-reviewed package, and reconcile actual evidence. M6 remains OPEN; M7 remains ON HOLD.
