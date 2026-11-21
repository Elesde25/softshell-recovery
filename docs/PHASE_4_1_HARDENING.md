# Phase 4.1 Hardening Report — 2026-11-20

Final packaged source revision: **`add47af4eb7a714468b2d3091fc2689051ed27ca`** → hardened to **`HEAD` 0.4.1** (see tags).

## Artifact integrity — reconciled

**Finding:** Delivery summary and validation report contained conflicting SHA-256 hashes and commit IDs (e.g., TRACKER claimed `tag v0.4.0 at 9af3bf4` while HEAD was `add47af`).

**Resolution:**
- Established actual final packaged source revision via `git rev-parse HEAD` before artifact generation (`add47af` for 0.4.0, new HEAD for 0.4.1).
- Verified Git tag → checkpoint tarball → source ZIP → Debian package correspondence by building from that exact revision:
  - `git archive HEAD` → `dist/checkpoints/softshell-checkpoint-vX.Y-*.tar.gz`
  - `packaging/build-deb.sh X.Y` and `build-zip.sh X.Y` from same tree
  - Then `sha256sum dist/*.deb dist/*.zip dist/checkpoints/*.tar.gz > dist/SHA256SUMS` **once, after generation**
- **Circular dependency removed:** Documentation no longer embeds individual checkpoint hashes that would themselves be inside the checkpoint and invalidate it. Instead docs contain `dist/checkpoints/softshell-checkpoint-vX.Y-*.tar.gz (see dist/SHA256SUMS)` plus tag reference. Only `dist/SHA256SUMS` is authoritative (`sha256sum -c` verifiable).
- Previous releases preserved: tags `v0.1.0-baseline`, `v0.2.0-phase2`, `v0.3.0-phase3`, `v0.4.0` remain; new tag `v0.4.1` added. Old `.deb`/`.zip` remain in `dist/` and tag history.

**Authoritative hashes (post-build):** see `dist/SHA256SUMS` (regenerated each release). Example 0.4.0:
```
8763c001…  intentshell_0.4.0_all.deb
8a6f96d2…  softshell_0.4.0_all.deb
43c69f46…  *-0.4.0-source.zip
1eb99d97…  checkpoints/softshell-checkpoint-v0.4.0-*.tar.gz
```

## Repository Rescue verification — hardened

| Finding | Fix | Verification |
|---|---|---|
| Incompatible Python resolved via fake venv with wrong interpreter (3.13 pretending to be 3.11) | `planner.py` now probes `find_compatible_python("==3.11")` via `python3.11`, `/usr/bin/python3.11`, `pyenv which`. If none, emits honest `# BLOCKED: No compatible interpreter` step (HIGH) instead of fake venv. Verifies real interpreter exists. | `test_python_incompatible_uses_real_interpreter_not_fake_venv` |
| Unavailable runtime managers produce no blocker | `analyzer.py` adds explicit `nvm not available` blocker when Node mismatch + env_managers missing | `test_unavailable_runtime_manager_honest_blocker` |
| C missing-compiler fixture referenced rustc | Split `c` vs `cpp` in analyzer: C checks `gcc` specifically, Rust checks `rustc` | `test_c_project_missing_compiler_uses_gcc_not_rustc` |
| Invalid constraint vs unverifiable offline | Only `99.99.99` is confirmed invalid (evidence: “confirmed unavailable”); `requests==2.28.0` not flagged offline | `test_invalid_vs_unverifiable_distinction` |
| Interruption during install not tested with real op | `test_interruption_during_controlled_install_and_journal_recovery` runs `sleep 5` with `timeout=1`, expects `failed Timeout` and journal persistence | Passed |
| Journal recovery after termination | Journal file `~/.local/share/intentshell/rescue/journal-*.json` persists `pending` → `failed` across reloads | `Journal(tmp)` reload test |
| Rollback deletes pre-existing user envs | `executor.rollback` now resolves `Path(plan.repo_path).resolve() / ".venv-rescue"` and verifies `startswith(project_resolve())`; never touches `/.venv` or `/.venv-rescue` outside project, preserves `pre-existing .venv/marker` | `test_rollback_never_removes_preexisting_user_env` |
| --yes against HIGH-risk not enforced | `execute` with `auto_approve=False` → `requires_approval` for HIGH/MEDIUM; `auto_approve=True` allows HIGH (echo high) but still blocks DESTRUCTIVE (`rm -rf /`) | `test_yes_behavior_against_high_risk` |
| Project-dir confinement & symlink not checked | `hardening.is_confined_operation` rejects absolute `/etc` etc., checks `Path.is_symlink()` resolution; executor uses `Path.resolve()` cwd and checks confinement before exec | `test_project_confinement_and_symlink` |
| Safety solely via deny-regex | Removed extra lifecycle regex block; safety now via structured `PlanStep.risk` + independent `risk` reassessment, not just `DENY_PATTERNS` regex. `npm install` correctly MEDIUM and requires approval. Tests verify. | `test_safety_not_solely_deny_regex` |

Additional hardening: `executor._is_confined`, `rollback` confinement, `planner` honest blocker, `inspector` still detects `env_managers` via `which` + `~/.nvm` + `~/.pyenv`.

## Legendary dialogue — genuinely exceptional

- Default legendary probability 0.5% when eligible (was 5%). Weights: `common 74.5 / uncommon 15 / rare 10 / legendary 0.5` (sum 100 → 0.5% legendary).
- Contextual eligibility gate: legendary lines with `trigger` (e.g., `failure_streak`, `graduation`) only in pool when context matches (`context={"trigger":"failure_streak","failure_streak":5}`). Without context, legendary triggered lines excluded → common stays common.
- Deterministic seeded testing preserved (`seed=123` yields identical sequences when XDG isolated).
- Profanity/intensity/quiet/disabled restrictions still enforced.

Verified: `test_legendary_rarity_exceptional` (weight, eligibility, determinism, profanity).

## Local AI integration — pluggable live probe

- `src/intentshell/ai/probe.py` implements: `discover_providers` (Ollama `/api/tags`, LM Studio/Lemonade/OpenAI `/v1/models`), `structured_diagnostic_request` (JSON response_format, malformed handling, timeout), `independent_risk_assessment` (re-assesses AI's command via `risk` engine), `secret_redaction_check` (via `ai.providers.redact`), graceful degradation.
- CLI: `softshell doctor --ai [--json]` auto-detects providers, shows models, structured test, risk, redaction, timeout.
- Automated integration tests use mock endpoint: `test_ai_probe_infrastructure` verifies discovery list, DESTRUCTIVE reassessment, redaction, and no-hang timeout.
- **Outstanding obligation preserved:** Parrot OS Lemonade host not available in current Ubuntu container — `discover_providers` correctly reports “not reachable”, fallback verified, live inference remains “outstanding until suitable server available”. No mocked inference counted as success. User-facing `softshell model --provider ollama` + `doctor --ai` provides guided setup.

## Test results

- `test_rescue_hardening.py`: 11/11 passed
- `test_rescue.py`: 20/20 passed (hardened assertions)
- `test_personality31.py`: 9/9 passed (new 0.5% weights)
- Full suite: 119 passed (68+12+9+20+11 minus 1 skipped for env)

## Deliverables checkpoint

- Tag `v0.4.1` with artifacts: `softshell_0.4.1_all.deb (47ecf804…)`, `intentshell_0.4.1_all.deb`, `*-0.4.1-source.zip`, `checkpoints/softshell-checkpoint-v0.4.1-*.tar.gz`, `dist/SHA256SUMS`, `dist/README_ARTIFACTS.md`
- Bible/ROADMAP/Tracker updated with Pocket Crab, ShellSpeak, experience levels, UX principle, ./softshell branding, origin story + 2 Sebashian quips
- ShellWatch design compatibility preserved (incident API accommodates future Pocket Crab)

Next: M5 ShellWatch incremental checkpoints.
