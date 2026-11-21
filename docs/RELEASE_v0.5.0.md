# SoftShell v0.5.0 — ShellWatch (M5) — Full

## Summary
Opt-in watch mode: systemd user-service with poll fallback, registry-backed discovery, bounded adapters, detection → incident → diagnosis → repair → verification → notification. Full M5 spec delivered.

## Highlights
- **Opt-in & budgets:** `watch.toml` disabled by default, enable/disable persistent, health checks, CPU 2% / MEM 60MB / interval 10–300s / 50MB log cap / 200 events/tick budgets, `softshell watch status/doctor/daemon --health`.
- **Discovery:** APT/dpkg, systemd, Docker, Compose, projects (package.json/pyproject/Cargo/go.mod etc.), AI (Ollama/Lemonade probe), rescue journal, manual — persistent `registry.json`, `--register`.
- **Adapters:** journal (cursor), rotating log (rotation/truncation/permission), Docker (unhealthy/restart/oom), APT (dpkg logs), cron (timers), process (ps/ss/dmesg OOM), HTTP (bounded), disk (threshold 90%), GPU (nvidia-smi/ROCm) — all bounded, redacted, prompt-injection → suspicious_log.
- **Detection:** 48 incident types (crashes/restarts/containers/disk/ports/OOM/GPU/model/deps), dedup 10m cooldown, correlation → correlated_failure, thresholds (3 crashes → restart_loop), rate limit 6/h.
- **Incidents:** 9-state lifecycle (detected→investigating→diagnosed→awaiting_approval→repairing→verifying→resolved/unresolved/dismissed) + evidence/approval/outcome, failure_count, retry_count, retention 1000/30d.
- **Diagnosis:** deterministic-first + AI if needed (confidence 0.7/0.3, redacted evidence, probe check).
- **Repair:** risk (re-assessed via risk engine)/privileges/side-effects/verification/rollback, plan_hash, bound narrow expiring approval (600s TTL, pocket scope repair:incident, stale rejection on hash/state/expiry).
- **Verification:** retry limit 3, bounded observation.
- **Notifications:** quiet hours (22:00–07:00 wraps), mute/snooze (1h/4h/1d), rate limiting, actions (Investigate/View logs/Dismiss).
- **CLI:** `softshell watch enable/disable/status/doctor/discover/apps/register/unregister/logs/incidents/inspect/diagnose/repair/verify/dismiss/snooze/mute/history/config/daemon/pocket` all with `--json/--help`, plus rescue hardening (--approve-high, verified rollback).
- **Theme:** Official palette #F54747 (coral) / #1C344F (deep blue) / #3A90E2 (accent) / #A8C2E0 (light blue) / #FFFDED (neutral) — `docs/BRAND.md` + `src/intentshell/theme.py`, `src/intentshell/theme.py` CSS vars.
- **Integrity:** `dist/SHA256SUMS` authoritative; historical hashes superseded in docs.

## Verification
`pytest -q` — 146 passed, 1 skipped (147 collected) — see `dist/SHA256SUMS` authoritative. Prior “149/150 passed” was miscount; reconciled 2026-11-20 (see `docs/VALIDATION_M5.md`).

## Notes
- v0.4.1 preserved as tag `v0.4.1` (67a272a); v0.5.0 scaffold+hardening preserved as tag `v0.5.0` (4338290, tar `68ed83b7…`), full M5 at `332e514f…` (`dist/checkpoints/softshell-checkpoint-v0.5.0-20261120-0305.tar.gz`).
- Pocket Crab disabled by default, token 0600, scope repair:incident only, TTL 600s, QR pair design.
- Sharing campaign (“Give the gift of crabs”) + audio identity (“SoftShell: The Sounds of Suffering”) preserved, per PRODUCT_BIBLE 8.7/8.8.

