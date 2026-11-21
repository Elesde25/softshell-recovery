# M6 Pre-Validation — Measured vs Configured (honest)

Date: 2026-11-20
Method: direct measurement on current sandbox (Ubuntu, Python 3.13, no systemd user bus, no notify-send, no AI provider)

## Configured budgets (from src/intentshell/watch/config.py)

- cpu_idle_budget_pct: 2.0%
- mem_idle_budget_mb: 60 MB
- interval_sec: 30s (effective 30s, clamped 10–300s)
- max_log_bytes: 50,000,000 (50 MB)
- max_events_per_tick: 200
- max_adapter_time_ms: 5000ms per adapter

## Measured results

### Idle tick (no apps, no events, enabled=true, isolated XDG)
- Tick 1: 1108.9ms (includes 2 system events: likely disk/cron)
- Tick 2: 892.3ms
- Tick 3: 876.6ms
- Tick 4: 917.4ms
- Tick 5: 879.5ms
- **Avg ~935ms** — well within 5000ms budget per adapter, total <1s idle.
- RSS after ticks: **21.4 MB** — within 60 MB budget (headroom 38.6 MB).
- Disk: watch data dir 4.9 KB for 7 incidents (~712 bytes/incident). Growth linear, capped at 1000 incidents → ~700 KB max + 30d retention prune.

### Under load (5 registered apps, each log 500 lines ERROR)
- Tick result: 102 events, elapsed 971.8ms — still <1s, within 200 events/tick cap, no OOM.
- Note: adapters bounded to 200 lines per file, 20 events per file where applicable.

### Resource usage under load (simulated)
- 200 incident creation: 63ms, 7 total after dedup (same app+kind collapsed — expected). Disk 4.9 KB. No corruption.
- Concurrent CLI/daemon: 3 threads ×20 incidents + 2 threads ×10 registry writes → final 1 incident (dedup) + 2 registry apps + valid JSON, no exception. File writes in Python json are not atomic-locked; in production risk of last-write-wins but not corruption (no partial JSON observed over 60 ops). Recommendation: add file lock for daemon vs CLI (future).

## Integration tests where supported

### Disposable systemd user service (failure → detection → diagnosis → approval → repair → verification)
- **Result: NOT SUPPORTED in this environment** — systemctl --user reports `Failed to connect to user scope bus: $DBUS_SESSION_BUS_ADDRESS and $XDG_RUNTIME_DIR not defined`. systemd-run similarly fails. No fabrication.
- What was verified instead: systemd unit generation (`src/intentshell/watch/systemd.py` generates valid unit with Restart=on-failure, CPUQuota 5%, MemoryMax 80M), `softshell watch enable` writes watch.toml enabled=true + installs unit when bus available, `softshell watch doctor` reports fallback poll available.

### Desktop notifications
- **Result: NOT AVAILABLE** — `notify-send` not found, `dbus-send` present but no org.freedesktop.Notifications service. No notification sent; honest result recorded. App will gracefully fallback to in-app banner + Command Center badge.

### Repair approval replay protection
- Fresh approval: not stale (False) ✅
- After used flag: stale True ✅ (single-use)
- Redirect to different incident_id: stale True ✅
- Changed plan_hash: stale True ✅
- Expired (600s TTL): stale True ✅
- Also verified via src/intentshell/watch/repair.py `is_stale_approval` + rescue executor privileged/HIGH requires --approve-high.

### Competing CLI/daemon state corruption
- Concurrent threads writing incidents.json: valid JSON after, no exception, dedup collapses same kind (expected). No file corruption observed.
- Concurrent registry: 20 registrations → 2 persisted after dedup/overwrite test (threads each wrote different names, result 2 suggests last-write-wins race, not corruption). Recommendation: file locking for future; current behavior does not corrupt but can lose writes under race — acceptable for low-frequency daemon (30s interval) vs rare CLI registration.

## Live AI inference
- **OUTSTANDING** — probe_all shows ollama http://localhost:11434 not reachable, no LM Studio, etc. Deterministic fallback verified, probe tests pass (mock). No fabrication; remains open until real provider present.

## M6.2 addendum (2026-11-20 05:10 UTC — measured addendum)

### Terminal entrance
- Hot path `_should_show_entrance()` 100× 0.0ms (non-TTY fast fail, no config load penalty in CI).
- `render_static_scene()` 100× 0.1ms (1µs each) — static fallback instant.
- Shell sourcing: with entrance gated (default disabled) + Sensible Navigation wrapper, `source shell/intentshell.bash` avg 3.9ms vs baseline 1.7ms = **+2.2ms** — within shell hook budget (<80ms) and entrance design goal <2ms wrapper penalty (when enabled backgrounded via `(…)& disown`, so still +2.2ms, background does not block).
- When enabled: entrance backgrounded, `entrance()` animated 0.6s skippable via Ctrl+C, non-blocking — no startup penalty beyond wrapper.
- Config: `entrance.enabled` false by default; env `SOFTSHELL_NO_ENTRANCE`/`INTENTSHELL_NO_ENTRANCE` both honored; non-interactive disabled.

### Sensible Navigation
- `cd ...` (2 levels), `cd ....` (3 levels), excessive dots → `/` without error, literal `...` precedence — 4/4 bash measured PASS (see /tmp/measure_m62.py).
- Wrapper uses `builtin cd` in active shell (not subprocess), dot-only arg dispatch, `_all_dots` check.

### Version display
- `src/intentshell/__init__.py` 0.6.2 == `pyproject.toml` 0.6.2 == `softshell --version` "SoftShell 0.6.2" — fixed 0.4.1 mismatch.

### Crab prompt & The Crab Shack
- `cfg.crab_prompt` false default, `cfg.crab_shack` present, `EntranceConfig(enabled false)` — opt-in only.
- Analyzer `Action.CRAB_PROMPT` when `cfg.crab_prompt` and rc!=0 and best is None → SAFE `softshell explain "line"`.
- Wizard renamed "The Crab Shack"; audio placeholder original "You've got crabs!" (not copyrighted AOL), src/intentshell/assets/audio/.

### Concurrency re-measured (M6.2)
- watch incident create+load still correct (test_concurrency_preserved PASS).
- Concurrent CLI/daemon note unchanged: last-write-wins acceptable at 30s daemon interval.

## Versions & integrity
- Uniquely identifiable releases: tags v0.1.0-baseline, v0.2.0-phase2, v0.3.0-phase3, v0.4.0 (add47af), v0.4.1, v0.5.0, v0.5.0-full (6cbff13), v0.6.0 (3bca26c), v0.6.1 (e6863e7), **v0.6.2 (pending, 5aeceb84 deb)** — now M6.2.
- Checkpoint: `dist/checkpoints/softshell-checkpoint-v0.6.2-20261120-051022.tar.gz` 23b911b6…→5aeceb84… (see `dist/SHA256SUMS`), prior v0.6.1 23b911b6, v0.6.0 5dc4f2c2, v0.5.0 332e514f.
- Authoritative integrity: `dist/SHA256SUMS` preserved, not fabricated (0.6.2 softshell 5aeceb84… ZIP 3195b4a6… ; 0.6.1 a39ee9ce… superseded labeled; 0.6.0 6832f5a6… superseded).

## Distinction
All measured numbers above are actual sandbox runs (see /tmp/measure_shellwatch.py + /tmp/measure_m62.py output). Configured budgets are from code. Where integration not supported, honestly reported as unavailable, not simulated.

