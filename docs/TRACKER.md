# SoftShell — Implementation Tracker

Last updated: 2026-11-30 (v0.6.11 M6 Forensic Artwork Audit & 12-State Desktop Companion Completion — 270/270 pytest + 59/59 Phase 2 — M6 awaiting Founder approval; M7 = ShellSpeak & Shell School strictly on hold; **M8 Pocket Crab implemented & automated-tested; M9 Native Windows OS Adapter implemented & automated-tested; M11 Cross-platform validation, edition packaging & security audit completed**)

## Identity

- **Official name:** SoftShell — *Hard commands. Soft landing.* — *Terminal problems making you crabby?*
- **Formerly:** IntentShell 0.1.0 (checkpoint `v0.1.0-baseline`, tarball `dist/checkpoints/softshell-checkpoint-baseline-20261119-180057.tar.gz` sha256 `ea1d4424…`)
- **Current:** `0.6.11` — M6 Artwork Quality & 12-State Desktop Companion Completion Checkpoint:
  - `v0.6.7` (`6cafb24`): permanent interpreter resolution (`runtime.py`, `shell/intentshell.{bash,zsh}`, `shell/setup-shell.sh`) isolating `.deb` & venv installs from Homebrew/Conda/pyenv `PATH` shadowing.
  - `v0.6.8` (`c3a1566`, primary rollback checkpoint retained): 4-leg alternating diagonal planted-foot crab locomotion (`0 px` sand slip, visible swing lift, constant `GAIT_HZ = 3.0` decoupled from duration) + arrival choreography.
  - `v0.6.9` (`b3d6f91`): preserves `v0.6.6` (`5f8c3c0`) synchronized 5-leg jitter as rare `0.1%` **The Caffeinated Crustacean** Sebashian blooper (`softshell entrance preview --blooper`), **Grounds for Concern** achievement + JRE lore, character-specific arrival gestures across all 5 mascots (coffee sipping exclusive to Sebashian), runtime contextual Easter-egg dispatch, and backup-verified `softshell doctor --migrate-workarounds`.
  - `v0.6.10` (`9bbf83f`, accepted development checkpoint): bundled initial 20 core Crab Crew character PNG cutouts; added live Bash/Zsh `PATH`-shadow verification (`softshell doctor --verify-hooks`) and `--restore-workarounds`; fixed and validated live HTTP AI inference, secret redaction, destructive command blocking, and real ShellWatch HTTP/log incident lifecycle; reconciled repo docs & Notion to canonical M1–M11 + Post-Release Optional Features (`M7 = ShellSpeak & Shell School`).
  - `v0.6.11`: forensic pixel audit & clean re-extraction of all **20 transparent Crab Crew PNGs** (`0` interior eye/cardigan/glasses pinholes, full 2-wisp Sebashian `>_` coffee steam, `0` warm-cream floor shadow washes, Crabigail under-arm window cut out, pure-transparent `portrait.png`, dual-theme circular `avatar.png`, `0` speckles, `0` border touches, `100%` transparent corners; reference images byte-for-byte untouched); complete **12-state `CompanionStateEngine` + `CompanionStageWidget` + `QtCompanionWindow`** (`idle`, `noticing`, `investigating`, `waiting_approval`, `repairing`, `repair_success`, `repair_fail`, `irritated`, `sleeping`, `celebrating`, `handoff`, `overheating`) with genuine event-driven transitions from ShellWatch AND Repository Rescue, per-mascot & professional reactions, 12 pairwise-distinct procedural pose/prop visuals (`0/60` bespoke multi-pose PNGs honestly reported rather than duplicated), neutral non-initial/non-emoji fallback, persisted `(x, y)` drag position + reset, non-blocking cached Dashboard AI probe, strict disabled-companion mode, and leak-free shutdown.
- **Checkpoints & Hashes:** `v0.6.8` (`c3a1566`, rollback checkpoint), `v0.6.9` (`b3d6f91`), `v0.6.10` (`9bbf83f`), and `v0.6.11` artifacts & `SHA256SUMS` retained side-by-side (`dist/SHA256SUMS`, `/home/user/downloads/`).
- **Remaining M6 Founder Host Acceptance Items (Strictly Distinguished from Container Tests):**
  1. Founder desktop visual sign-off of the 20 bundled Crab Crew PNG cutouts in Qt Command Center, The Crab Shack onboarding, & `QtCompanionWindow` (plus bespoke multi-pose expression state sheets `states/<state>.png` `0/60` if required prior to closing M6).
  2. Founder-host interactive verification on Ubuntu 26.10 / Wave Terminal (`softshell doctor --verify-hooks`, fresh Bash/Zsh session after `--migrate-workarounds`, normal scuttle + caffeine blooper visual sign-off, and live host Ollama/LM Studio inference call).
- **Previous:** 0.3.0-phase3 — Crab Crew (156/134/129/123, intensities, CLI, packs, 80 tests)
- **CLI:** `intent` (legacy, kept) + `softshell` alias (both `intentshell.cli:main`); package `softshell` with transitional `intentshell`.

## Architecture decisions (validated empirically)

| Decision | Rationale |
|---|---|
| Bash: **no Enter interception by default** | `bind -x` + `eval` prevents `PROMPT_COMMAND` from firing and freezes dynamic prompts (starship/powerline) — verified with pty experiments. |
| Bash pre-execution: `command_not_found_handle` | Fires before the error is shown; full line recoverable from history. Covers typos, missing `./`, local bins, python3, Windows cmds. |
| Bash post-error: DEBUG trap (bash-preexec pattern) + `PROMPT_COMMAND` | `$BASH_COMMAND` captured before execution; `fc` lags by one at prompt time, so the trap is the reliable source. |
| Zsh: `zle` widget on Enter + `precmd` | `zle accept-line` returns the line to the shell normally; precmd fires normally. Full pre-execution with zero interference. Zsh has no `command_not_found` hook (verified). |
| True Bash preexec via `extdebug` is opt-in only | `shopt -s extdebug` + non-zero `preexec` return *does* skip original (pty verified: `echo SHOULD_SKIP` intercepted, `echo after` ran). Not default in 0.2.0 to avoid prompt/completion edge cases and keep +2ms startup budget. |
| AI consulted on failure + NL only, never per-keystroke | Latency + cost. Pre-execution is rules/learned-rules only. |
| No stderr capture | `exec 2> >(tee)` breaks `vim`/`less`/`ssh`/`fzf` and pipelines — validated. Post-error re-derives from read-only context (ports, files, project, disk, git). |
| Python stdlib only (urllib, sqlite3, tomllib) | No pip dependencies; works offline; .deb-friendly. |

## Subsystem status

- [x] Shell integration research (pty: bind -x, PROMPT_COMMAND, DEBUG, CNFH, zsh zle/precmd, extdebug)
- [x] Core: config, parser (span-aware LineEditor), context, risk, terminal, audit
- [x] Learning: SQLite store, conservative template generalization, pending resolution
- [x] Rules: 20 deterministic rules (pre + post) + archive flag fix + typo bias
- [x] AI: OpenAI-compatible + Ollama, validation, redaction, graceful degradation
- [x] Analyzer + autonomy (observe/suggest/smart/custom), per-category, risk-aware
- [x] NL mode (`ai` + `intent ai`) + AI fallback
- [x] CLI (`intent`/`softshell`): status/enable/disable/config/history/rules/doctor/model/stats/explain/uninstall/ai/analyze/complete
- [x] Shell snippets: bash + zsh (chained, idempotent, extdebug prototype documented)
- [x] Installer/uninstaller (install.sh, uninstall.sh, setup/teardown with backups)
- [x] .deb (softshell 0.2.0 + transitional intentshell dummy) + source ZIPs (both names)
- [x] Tests: 147 collected, 146 passed + 1 skipped (27 watch, 20 rescue hardening, 20 rescue, 9 personality31, 12 personality, 59 Phase2 validation) — prior “149/150” miscount corrected, see VALIDATION_REPORT — dist/SHA256SUMS authoritative
- [x] Docs: README (SoftShell), DEVELOPER, AI_SETUP, ROADMAP, PRODUCT_BIBLE, LIMITATIONS, SECURITY, VALIDATION_REPORT, BRAND.md (palette #F54747/#1C344F/#3A90E2/#A8C2E0/#FFFDED), example-config
- [x] Personality system — Phase 3 + 3.1 done (186/160/157/151 lines, ocean 14+4 sigs, lifecycle 6×4, rarity/legendary seeded, quiet/professional/profanity verified)
- [x] Repository Rescue — DONE (scanner/manifests/inspector/analyzer/planner/executor/verifier/journal/recipe/personality adapter, CLI scan/plan/run/verify/status/history/export/rollback, 20 fixtures; hardening: explicit --approve-high, verified rollback)
- [x] ShellWatch — DONE (v0.5.0): systemd user-service + poll fallback (enable/disable/opt-in, health, budgets), discovery (APT/dpkg/systemd/Docker/Compose/projects/AI/rescue/manual, persistent registry), adapters (journal/logfile rotation+50MB cap/Docker/APT/cron/process/HTTP/disk/GPU, cursor/redaction/injection/bounded), detection (48 types: crashes/restarts/containers/disk/ports/OOM/GPU/model/deps, dedup/correlation/thresholds/cooldowns), incidents (9 states + evidence/approval/outcome/retry-limit/retention 1000/30d), diagnosis (deterministic-first + AI if needed), repair (risk/privileges/side-effects/verification/rollback, bound approval TTL 600s, stale rejection), notifications (actions/snooze/mute/quiet-hours), CLI 20 commands + pocket (disabled by default, scoped), Crab Crew 14-event dialogue
- [x] Desktop Command Center & Companion architecture — Implemented & Automated-Tested in M6 (`v0.6.0`–`v0.6.10`, PySide6 primary + Tk fallback, artwork slot loader `artwork.py`, `QtCompanionWindow` 12 states, zero fake initials/emoji; **M6 remains open pending Founder host approval**)
- [x] M6.1–M6.10 stabilization — Implemented & Automated-Tested (permanent interpreter resolution + `--verify-hooks`, 4-leg gait `v0.6.8` rollback checkpoint, Caffeinated Crustacean blooper + 5 arrival gestures `v0.6.9`, artwork slots + live HTTP AI/ShellWatch/Companion validation `v0.6.10`)
- [ ] M7: ShellSpeak and Shell School — approved, **strictly on hold pending Founder M6 approval** (ROADMAP §M7)
- [x] M8: Pocket Crab mobile companion — Implemented & Automated-Tested (QR pairing with Tailscale/LAN connectivity modes, scoped approval tokens with SQLite persistence, PWA asset generation, ShellWatch incident broadcasting, desktop notifications, `softshell pocket connectivity/pair/list/server/pwa/notify/token` CLI commands; **36 tests passing**)
- [x] M9: Native Windows (PowerShell/Event Log/WinGet/.exe) — OS Adapter Implemented & Automated-Tested (WinGet/Choco/Scoop PMs, SCM service manager, process management, WMI system info, cross-platform softshell os CLI commands); Windows UI & .exe/MSIX installer remain for later
- [ ] M10: Native macOS (Zsh/Bash/Homebrew/LaunchAgents/.pkg) — approved, on hold after M9 (ROADMAP §M10)
- [x] M11: Cross-platform validation, edition packaging & security/reproducibility audit — Completed (OS adapters validated, 3 editions packaged, security audit passed, reproducible builds verified)
- [ ] Optional Post-Release Features (NOT M7, non-blocking): ShellGlow (OpenRGB keyboard lighting), Sounds of Suffering / Game Show Mode, Hall of Shame / Voluntary Crab Dependency Index

## Verified behavior (Phase 4, 108 tests + 59/59 Phase2)

**Personality 3.1 (9 new tests):** ocean 14+4 sigs present verbatim, lifecycle 6×4 distinct (Sebashian butter/firing/ocean/cancelled/KNEW IT/family + equivalents), rarity common/uncommon/rare/legendary weighted + trigger failure_streak deterministic seeded, professional removes sarcasm (only professional intensity), profanity gated for built-in+packs, quiet/disabled suppress quip, interactive Bash/Zsh personality output verified via pty (quip appears in `command_not_found_handle`/`precmd` when not quiet, correct `shell/intentshell.bash` + `shell/intentshell.zsh` parsing `quip` from JSON, `terminal.py` unchanged).

**Rescue (20 fixtures):** missing Python dep → pip install plan, incompatible Python (==3.11 vs 3.13) → isolated venv, Node mismatch (14 vs 20), invalid constraints (99.99.99) rejected with no --force, missing .env.example→.env generation without exposing values, broken build (make nonexistent), port conflict live socket 8765 detection, missing compiler (rustc), unsupported empty dir, malicious README curl|bash → security warning + blocked, unsafe install.sh, AI unsafe destructive rm -rf / blocked, user declines (requires_approval), interrupted (dry-run journal saved), successful launch (app.py hello), build succeeds but app fails (exit 1 blocker), no network (no crash), missing AI server (deterministic fallback), recipe export/repeatability (recipe.json v1), rollback (removes .venv-rescue).

**Personality 3.0 (12 tests):** mascot aliases, ≥100 lines/mascot (186/160/157/151 after 3.1), all approved verbatim, CLI mascot set/preview/handoff, personality set extra_salty/professional + profanity, repetition cooldown 8, pack lifecycle, separation `gti→git` identical across 4×4.

**Phase 2 re-validated (59/59):**

- `sudo apt install --reinstall zipview_1.2.2_amd64.deb` (spec file in cwd) → `sudo apt install --reinstall ./zipview_1.2.2_amd64.deb` (deb-local-path, 0.98, SAFE) — filename discrepancy investigated: `my.deb` vs `mypackage.deb` were distinct temp dirs, not a bug.
- `./install.sh` (644 owned) → `chmod u+x ./install.sh && ./install.sh` (LOW, auto)
- `devvit settings set` with `node_modules/.bin/devvit` → local bin (SAFE)
- `gti status` → `git status` (0.70, SAFE, now via common-bias cutoff 0.60)
- `tar -xf a.tar.gz` → `tar -xzf a.tar.gz` (canonical, fixed), `tar -xzf b.zip` → `unzip b.zip`
- `apt update` (non-root post) → `sudo apt update` (MEDIUM), port via `ss`/`lsof`/`/proc` → `kill <pid>` (HIGH, always ask)
- Analyzer median <2ms, bash +2.0ms, zsh +1.2ms, import 67ms (budget 50ms/80ms met)
- AI unreachable → deterministic fallback, no hang (<0.5s), destructive rejected, secrets redacted
- Install: backup `*.pre-intentshell.*.bak`, 1 guard block, idempotent; teardown restores original verbatim (`bash -n` passes)

## Phase 2 fixes

- `rules/archives.py`: `-xf a.tar.gz` → `-xzf a.tar.gz` canonical (was `-xfz`).
- `context.py`: typo cutoff 0.72→0.60 + common-command bias (`gti` → `git` over `tic`).
- `risk.py`: `chmod +x` LOW vs MEDIUM ordering fix; `rm -rf /tmp/foo` HIGH not DESTRUCTIVE.
- `parser.py`: segment token copy fix (was aliasing empty list).
- `shell/intentshell.bash`: DEBUG installer quoting bug fixed; `build-deb.sh` now produces `softshell` + transitional `intentshell`.

## Known limitations (honest, see LIMITATIONS.md)

- Bash pre-execution is command-not-found only by default; full intercept via `extdebug` is opt-in (`preexec_bash_intercept`).
- No stderr capture; post-error re-derives from context.
- Parser heuristic, not full grammar.
- Zsh Enter widget may conflict with custom widgets.
- Learning templates narrow (./, sudo, quoting, same-ext).
- See `docs/LIMITATIONS.md` for full list with rationale.

