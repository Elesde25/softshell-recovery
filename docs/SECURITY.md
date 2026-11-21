# SoftShell — Security Model (updated 2026-11-20 for Repository Rescue)

SoftShell is **exceptionally good software that happens to be hilarious, not hilarious software that happens to occasionally work.** Security is independent of personality.

## Core principles

- **Read-only default:** Repository Rescue's scan and plan are read-only; no changes without approval.
- **Untrusted data:** Repository contents (README, scripts, package.json lifecycle hooks, command output, AI responses) are treated as untrusted. Do not execute `curl | bash`, `wget | sh`, `rm -rf /`, fork bombs, or `mkfs` found in repo.
- **Risk-assessed execution:** Every proposed operation specifies problem, evidence, exact operation, privileges, risk (`SAFE..DESTRUCTIVE` via `src/intentshell/risk.py`), expected outcome, verification, rollback. `DESTRUCTIVE` is never auto-applied; `HIGH`/`MEDIUM` require `--yes` or interactive approval.
- **No silent bypasses:** Never use `--force` or `--legacy-peer-deps` as diagnosis substitute. Prefer lockfiles, isolated venvs (`.venv-rescue`), project-local deps, reproducible installs. Never globally install/downgrade/remove when isolated alternative exists.
- **Isolation offered:** Containers/restricted envs for untrusted scripts; Python `venv`, `conda`, `nvm` where available.
- **Secrets never exposed:** Missing env vars reported as keys only (`API_KEY`, `SECRET`) without values. AI payloads redacted (secrets, home paths, private keys capped 4k).
- **Authentication not bypassed:** Never grant blanket privileges or bypass auth because README/AI recommends it.
- **Journal:** Complete local execution journal `~/.local/share/intentshell/rescue/journal-*.json` (timestamps, operation, risk, output, status) for audit and rollback.
- **Rollback availability:** Each step lists rollback (e.g., `rm -rf .venv-rescue`, `rm -rf node_modules`, `rm .env`); system packages manual.
- **AI untrusted:** AI-generated recovery plans re-assessed for risk; destructive proposals rejected even if AI says so. AI offline → deterministic fallback verified (<0.5s, no hang).

## What Rescue does NOT do

- Automatically replace GPU drivers, kernels, or system-wide runtimes.
- Execute arbitrary `install.sh` or `postinstall` scripts without explaining and obtaining approval.
- Expose `.env` values or send secrets to AI.
- Falsely report success when credentials/hardware/unavailable.

## Verified mitigations (tests)

- Malicious README `curl | bash` → `security` issue + plan warning, blocked without `--yes`.
- Unsafe `install.sh` `curl | bash` → warning.
- AI unsafe plan `rm -rf /` → executor blocks destructive (skipped with “destructive denied”).
- Missing AI server → deterministic plan succeeds (no hang).
- Port conflict, missing compiler, unsupported project → honest reporting.
- User declines → `requires_approval`, no execution.
- Interrupted → journal saved, resumable.

See `docs/LIMITATIONS.md` §10-11 and `tests/test_rescue.py` for all 20 fixtures.
