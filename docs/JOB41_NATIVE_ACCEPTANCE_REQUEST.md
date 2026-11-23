# Job 41/42 — One-command remote Ubuntu acceptance request

**Dispatch through the already-authorized OpenClaw remote agent only.** Arena Agent Mode has no OpenClaw connector and no native workstation shell; this document is a ready-to-run request, not proof any command ran. Do not establish alternate access, ask for credentials in chat, or transmit evidence until the owner authorizes the transfer path.

## Handoff artifact identity

Expected archive: `dist/checkpoints/softshell-jobs8-42-handoff.zip`; expected SHA-256: `f8a336f13d0d0265bdaf1d45270adc5ac0a6a2a9b2fe324069752388defc04b1`. Verify this independently supplied digest before extraction or launch. The current Job 43 workspace does not contain the archive, so this is the expected value, not a fresh verification. Do not substitute another archive under the same name.

## Safety boundary

- Use the approved Jobs 8–42 handoff archive and its SHA-256 delivered through the authorized handoff channel. Verify that outer digest against that independent value; the archive's internal manifest proves file consistency, not publisher identity.
- No package installation/update, setup/teardown, configuration changes, privileged operations, repair, rollback, approval, incident induction, or test notification. Run only the Job 32 harness with `--skip-tests`.
- Use a new, user-owned run directory and restrictive permissions. Never overwrite an earlier package. Do not collect environment variables, credentials, serials, unrelated personal data, or raw private logs. Review output before transfer.
- GUI/manual items remain NOT TESTED until an authorized human actually observes them. Presence probes do not establish app startup, visual quality, notification delivery, hardware accuracy, identity, or approval.

## Single command sequence

Run from a shell on the Ubuntu workstation using its already authorized file staging path. Supply `EXPECTED_SOURCE_SHA256` from the independent handoff message (not from an untrusted copy of the archive). The current code path reuses the existing Job 32 acceptance harness, Job 37 reconciler, and Job 38 collector; the launcher performs orchestration only.

```bash
set -euo pipefail
umask 077
BUNDLE="$HOME/softshell-jobs8-42-handoff.zip"
: "${EXPECTED_SOURCE_SHA256:?Set from the independently delivered handoff digest}"
ACTUAL="$(sha256sum "$BUNDLE" | cut -d ' ' -f1)"
[[ "$ACTUAL" == "$EXPECTED_SOURCE_SHA256" ]]
unzip -tq "$BUNDLE"
RUNROOT="$HOME/softshell-m6-source-$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$HOME/softshell-m6-evidence-$(date -u +%Y%m%dT%H%M%SZ)"
[[ ! -e "$RUNROOT" && ! -L "$RUNROOT" && ! -e "$OUT" && ! -L "$OUT" ]]
mkdir -m 700 -- "$RUNROOT"
unzip -q "$BUNDLE" -d "$RUNROOT"
cd -- "$RUNROOT"
bash scripts/m6-native-handoff.sh \
  --source-archive "$BUNDLE" \
  --source-sha256 "$EXPECTED_SOURCE_SHA256" \
  --output "$OUT"
(cd "$OUT" && sha256sum -c SHA256SUMS)
printf 'Evidence package: %s\n' "$OUT"
printf 'Package manifest SHA-256: '; (cd "$OUT" && sha256sum SHA256SUMS)
```

The launcher internally verifies the outer archive digest, bounded ZIP/member paths and resource limits, all 300+ manifest entries, and exact matches between the archive and critical extracted source files. It does not extract or execute imported evidence. It runs only `m6-native-acceptance.sh --skip-tests`, creates a 17-row conservative reconciliation through the existing reconciler, gathers an allowlisted host/dependency summary, and invokes the existing collector. Missing dependencies are represented as BLOCKED where supported. The overall report is preflight-only; visual/manual evidence stays NOT TESTED. Each run must use a fresh `OUT`; reruns preserve earlier outputs.

The launcher does **not** launch GUI windows because doing so may write personal settings or create notifications. The operator may independently complete `docs/M6_NATIVE_ACCEPTANCE_CHECKLIST.md` using existing safe application views and existing incidents only, without triggering a notification or repair. Record actual manual observations in a separate review sidecar only after review. For GPU, compare BDF/model/provider/version, sample timestamp, units and freshness against independently observed read-only provider output; redact private serials/UUIDs. No GPU PASS from device-name or tool-presence probes.

## Failure recovery

- A missing/incorrect source digest or a corrupt/unsafe ZIP fails closed. When output path checks have passed, archive-verification failure writes a minimal `BLOCKED` `result.json` plus `SHA256SUMS` and exits nonzero. Preserve it for diagnosis; do not retry into or delete it. Select a different output path after obtaining a verified bundle.
- If Python/harness prerequisites are absent, the launcher records a bounded blocked result or returns a clear failure. Do not install dependencies. Report the exact failing command, exit code, and `attachments/host-dependencies.txt`.
- If the collector fails after the preflight, retain the package/work files and report exact failure. Do not manually claim successful collection or overwrite a prior directory.
- No `sudo`, package manager, shell-hook setup, service mutation, repair, rollback, or cleanup command is part of recovery.

## Return and reconcile

Return the package only over the owner's authorized approved transfer path. Before transfer, inspect every attachment and the machine-readable `attachments/result.json` for private information; do not transmit it if redaction is uncertain. Return the package SHA-256, host OS/version/architecture, harness/launcher exit status, failures, and independent human checklist statuses; never paste secrets or private raw logs into chat.

Locally verify `SHA256SUMS` and package digest, preserve the original package read-only, then use the existing Job 37–39 reconciler/documentation. Evidence sidecars require the complete package manifest and explicit review digest. A digest is not identity authentication; self-reported host/hardware/approval remains unauthenticated unless validated against an independently configured trust root. Keep all 17 requirements PASS/FAIL/BLOCKED/NOT TESTED without inference.
