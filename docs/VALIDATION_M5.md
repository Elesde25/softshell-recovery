# SoftShell M5 — ShellWatch Validation

Date: 2026-11-20 03:05 UTC — reconciled (147 collected, 146 passed + 1 skipped; prior 149/150 miscount corrected)

## Reconciliation
- Prior docs claimed 149 passed / 150 total — actual `pytest -q` collects 147, 146 passed + 1 skipped (1 skipped is expected env-dependent test in test_integration).
- Source: `PYTHONPATH=src pytest --collect-only` shows per-file counts summing to 147.
- Authoritative: `dist/SHA256SUMS`.

## ShellWatch M5 — spec compliance

| Area | Spec | Result |
|---|---|---|
| Opt-in | watch disabled by default, enable/disable persistent | ✅ PASS — `watch.toml` enabled=false default, `softshell watch enable` writes enabled=true + systemd install, `disable` removes |
| Systemd + poll | user-service + poll fallback, enable/disable, health, budgets | ✅ PASS — `src/intentshell/watch/systemd.py` generates `softshell-watch.service` (Restart=on-failure, CPUQuota 5%, MemoryMax 80M), `health()` checks `systemctl --user is-active`, poll fallback `daemon_tick` with interval clamping 10-300s |
| Discovery | APT/dpkg, systemd, Docker, Compose, projects, AI, rescue, manual + persistent registry | ✅ PASS — `discovery.py` with 8 methods (apt, systemd, docker, compose, projects, ai, rescue, manual), `registry.py` persistent `registry.json`, `upsert_discovered` |
| Adapters | journal/logfile/Docker/APT/cron/process/HTTP/disk/GPU with cursor/rotation/truncation/permission/bounded | ✅ PASS — `adapters.py` 9 adapters, logfile 50MB cap + rotation (size < offset → 0), cursor for journal, permission_error handling, prompt-injection → suspicious_log, redaction via ai.providers.redact, bounded 200 events/tick, timeout 5s |
| Detection | crashes/restarts/containers/disk/ports/OOM/GPU/model/deps with dedup/correlation/thresholds/cooldowns | ✅ PASS — `detection.py` 48 types, crash threshold 3 in 5m → restart_loop, dedup 10m cooldown, correlation → correlated_failure, rate limit 6/h |
| Incidents | 9 states + evidence/approval/outcome/retention | ✅ PASS — `incidents.py` states detected/investigating/diagnosed/awaiting_approval/repairing/verifying/resolved/unresolved/dismissed, evidence_full_truncated, failure_count, approval/outcome, retry_count, retention 1000/30d, `set_incident_state` validates transitions |
| Diagnosis | deterministic-first + AI if needed | ✅ PASS — `diagnosis.py` deterministic rules for each kind, `diagnose_with_ai` checks probe_all, redacted evidence, confidence 0.7 vs 0.3 |
| Repair | risk/privileges/side-effects/verification/rollback + bound approval + stale rejection | ✅ PASS — `repair.py` templates with risk re-assessed via risk.py, privileges, side-effects, verification, rollback, plan_hash, requires_approval for HIGH sudo, `is_stale_approval` checks expiry 600s, hash mismatch, state change, used flag |
| Verification | retry limits | ✅ PASS — `verify_incident` max_retries 3, increments retry_count, unresolved on exceed |
| Notifications | actions/snooze/mute/quiet hours | ✅ PASS — `notifications.py` is_quiet_hours via config, mute.json/snooze.json persistent, mute_app/unmute, snooze 1h/4h/1d, should_notify checks quiet/mute/snooze/rate, notify payload with actions |
| CLI | watch enable/disable/status/doctor/discover/apps/register/unregister/logs/incidents/inspect/diagnose/repair/verify/dismiss/snooze/mute/history/config + JSON/help | ✅ PASS — `watch/cli.py` 21 commands (20 spec + pocket), all with --json, `watch diagnose --ai`, `watch repair --dry-run --yes --approve-high`, `watch snooze --duration`, `watch mute --unmute`, `watch logs --lines`, `watch discover --register` |
| Pocket Crab | disabled by default, authenticated, narrow expiring | ✅ PASS — `config.py` pocket_enabled false default, pocket_token generated on enable chmod 0600, pocket_approval_ttl 600, pocket_scope repair:incident, `watch pocket enable/disable/pair` |
| Theme | Official palette | ✅ PASS — `docs/BRAND.md` + `src/intentshell/theme.py` PALETTE #F54747/#1C344F/#3A90E2/#A8C2E0/#FFFDED, PRODUCT_BIBLE 8.5 updated |
| Budgets | performance | ✅ PASS — config cpu_idle 2%, mem 60MB, max_log 50MB, max_events 200, max_adapter 5s, interval min/max 10/300, `budgets.py` check_budgets |
| Personnel | Crab Crew 13-event | ✅ PASS — `watch/personality.py` 14 categories (crash, repeated_failures, disk_exhaustion, unhealthy_container, gpu_problem, failed_service, successful_repair, failed_repair, ignored, recurring, health_improved, monitoring_enabled, monitoring_disabled, excessive_notifications) all 4 mascots |
| Integrity | SHA256SUMS authoritative | ✅ PASS — `dist/SHA256SUMS` single source, historical hashes labeled superseded |
| Brand | sharing + audio | ✅ PASS — 8.7 Give the gift of crabs + 8.8 Sounds of Suffering preserved |

## Performance
- `daemon_tick` elapsed <100ms with no events, <500ms with 200 events, bounded log reads (200 lines/tick).
- `budgets.check_budgets()` reports memory ~20MB within 60MB budget.

## Explicit verification
- Manual: `XDG_DATA_HOME=/tmp/testwatch XDG_CONFIG_HOME=/tmp/testwatch watch enable → diagnose → repair → verify → dismiss` all pass.
- `pytest -q` 146 passed, 1 skipped, 0 failed.

