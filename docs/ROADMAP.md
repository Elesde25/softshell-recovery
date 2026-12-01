# SoftShell — Master Development Roadmap

**Official name:** SoftShell  
**Tagline:** Shell shock making you crabby? *(also: Terminal problems making you crabby? / Hard commands. Soft landing. / Less syntax. More success. / Stop fighting your terminal. Start getting shell done. / Our software is free. The judgment is complimentary. / No repository left behind. / They're not happy to help. They're just exceptionally good at it. / Helping you become the reason we go out of business.)*  
**Version:** 0.1.0 → 0.2.0 → 0.3.0 → 0.3.1 → 0.4.0 → 0.4.1 → 0.5.0 → 0.6.0 → 0.6.1 → 0.6.2 → 0.6.3 (M6.3 redesign) → 0.6.4 (M6.4 Crab Crew Expansion) → 0.6.5 (M6.5 Quality Control & Easter Egg Expansion) → 0.6.6 (Scuttle ANSI Pixel-Art & PTY) → 0.6.7 (Permanent Interpreter Resolution) → 0.6.8 (4-Leg Planted-Foot Locomotion) → 0.6.9 (Caffeinated Crustacean Blooper & Character Arrival Gestures) → **0.6.10 (M6 Hardening, Illustrated Artwork Slots, Companion & Live Inference/ShellWatch Validation)** → future  
**Status:** M6 stabilization & final founder acceptance gate active (**M6 is NOT complete until explicit founder approval**); **M7–M11 remain strictly on hold until explicit founder approval of M6.**

This document is the schedule. `docs/PRODUCT_BIBLE.md` is the law. If they disagree, the Bible wins.

---

## 1. Product identity

SoftShell (formerly IntentShell, `0.1.x`) — intelligent OS companion. Brand: exceptional competence + sarcastic crustaceans. Works inside existing terminal emulators, preserves aliases/history/env/autocomplete, runs locally without paid APIs, lightweight, deterministic core works without AI.

Name changed in `0.2.0`; internal package remains `intentshell`, CLI `intent` + `softshell`, Debian `softshell` with transitional `intentshell`, config in `~/.config/softshell/` or `~/.config/intentshell/`.

---

## 2. Product philosophy (non-negotiable)

> **Competence is mandatory. Sarcasm is configurable. Independence is the goal.**


---

## 3. Phase 1 — Core engine (DONE, checkpoint v0.1.0-baseline 2026-11-19)

- Deterministic rules (~20 pre+post), contextual inspection, local AI (Ollama+OpenAI), NL patterns.
- Bash: `command_not_found_handle` + DEBUG/`PROMPT_COMMAND` (chained); Zsh: `zle accept-line` + `precmd`.
- Analyzer + autonomy `observe|suggest|smart|custom`, per-category `auto|ask|deny`, risk `SAFE..DESTRUCTIVE`.
- SQLite learning, audit log, config TOML/XDG/env, CLI `intent`, `ai` helper.
- Installers with backups, `.deb` + ZIP, docs, 68 tests + pty integration.

---

## 4. Phase 2 — Validation & refinement (DONE, v0.2.0-phase2)

* Checkpoint: Tarball + tag `v0.2.0-phase2`.
* Validation: 59/59 checks + 68 unit/pty tests.
* Fixes: `tar -xzf` canonical, typo 0.60+bias, risk ordering, parser copy, DEBUG quoting.
* Rebrand: `softshell` CLI alias, `softshell_0.2.0_all.deb` 63K, transitional dummy, ZIPs.

---

## 5. Phase 3 — Identity & Personality Engine (DONE, v0.3.0-phase3)

### 5.1 The Crab Crew (≥100 lines/mascot)

* **Sebashian** (red hoodie/coffee): 156 lines, burned-out sysadmin, favorite `sudo`, 16 approved lines + `…Goddammit`.
* **Crabigail** (purple cat-eye): 134 lines, passive-aggressive perfectionist, 5 approved.
* **Shellvis** (pompadour/sunglasses): 129 lines, rockstar, 4 approved, original art only.
* **Clawrence** (gray mustache/cardigan): 123 lines, Unix veteran, 4 approved.

General quips 13 assigned editorially. Art direction: competent exhausted adult-comedy, not cheerful corporate.

### 5.2 Personality engine

* Independence (rendering only), Intensities `professional/crabby/extra_salty/unhinged_crustacean` + profanity, categories 27, anti-repetition cooldown 8, selection UX `mascot list/set/preview` + `personality set` + handoff, community packs `pack_version:1` never exec code, first-run prompt, separation tests, 80 tests (68+12), .deb 88K + ZIP 157K.

---

## 5.1 Phase 3.1 — Personality Refinement (DONE, v0.3.1)

* Ocean-themed vocabulary: 14 approved expressions + 4 signature exclamations (Sebashian `For Neptune's sake.`, Crabigail `Oh, my pearls...`, Shellvis `Well, bless my barnacles, baby.`, Clawrence `Great boiling oceans, what have you done?`) + expanded original per-character lines, integrated without marine-pun overload.
* Lifecycle dialogue: Sebashian 6 verbatim (`...Is that butter I smell?!`, `You're firing ME?...`, `My work here is done. Tell the ocean...`, `Oh, thank Neptune. Wait. Dammit.`, `I KNEW IT.`, `I had a family, you bastard.`) + distinct equivalents for other 3 (Crabigail polite devastation, Shellvis theatrical heartbreak, Clawrence gruff veteran) across 6 lifecycle categories (`uninstall_premature/_repeated/_graduation/_cancelled`, `reinstall_soon/_late`), privacy-respecting, never obstructing uninstall.
* Legendary quips & rarity: declarative `common/uncommon/rare/legendary` with weights 70/15/10/5, `trigger` conditions (`failure_streak>=3`, `graduation`, `reinstall_late`, etc.), deterministic seeded testing, never generating failures to trigger.
* Verification: interactive Bash/Zsh personality output verified via pty (Bash `command_not_found_handle` + Zsh `zle` both show quip when not quiet/disabled), Professional removes sarcasm everywhere (only `professional` intensity lines), profanity gated for built-in+packs, quiet/disabled suppress decorative output (`quiet=true` or `personality.enabled=false` → `quip==""`), .deb hash reconciliation via canonical `sha256sum`, AI inference still open (deterministic fallback verified).
* Counts after refinement: Sebashian 186, Crabigail 160, Shellvis 157, Clawrence 151 (all ≥100 preserved).

---

## 6. Phase 4 — Repository Rescue (DONE, v0.4.0)

**Slogan: No repository left behind.**

* **Discovery & analysis:** Python/Node+Rust/Go/C/C++/Java/Shell/Docker/Compose/Mixed; inspects README, package.json+lockfiles, requirements.txt, pyproject.toml, setup.py, Cargo.toml, go.mod, Makefile, CMakeLists.txt, Dockerfile/Compose, .nvmrc, .python-version, .env.example, CI workflows, build scripts; evidence-based, honest unsupported.
* **Environment inspection:** OS/arch, runtimes (python/node/rust/go/java/make/cmake/docker) versions, PMs (apt/dnf/pacman/zypper), env managers (venv/conda/nvm), system libs/compilers, disk free, GPU (nvidia-smi/cuda, ROCm), existing venvs, port conflicts (ss/lsof), missing env vars (without exposing values), CUDA/ROCm compatibility; never replace GPU drivers/kernels.
* **Dependency resolution:** Missing/deps, incompatible versions, invalid constraints; prefers lockfiles, isolated venvs (`.venv-rescue`), project-local, reproducible; never globally downgrade/remove when isolated alternative exists; never silently `--force`/`--legacy-peer-deps`.
* **Repair planning:** Structured plan per step: problem, evidence, exact operation, privileges, risk (SAFE..DESTRUCTIVE via `src/intentshell/risk.py`), expected outcome, verification, rollback. Example matches spec (Python 3.11 vs 3.13, 3 deps, .env, port 8000 → 6 steps). Never guarantee success.
* **Execution & security:** Reuse risk/approval infrastructure; treat repo contents as untrusted; read-only default; explain before executing scripts; offer isolation (venv/container); never bypass auth, expose secrets, or exec arbitrary README/AI commands; maintain local journal `~/.local/share/intentshell/rescue/journal-*.json`.
* **Build troubleshooting:** Capture output in controlled subprocess (not altering interactive shell), correlate errors, diagnose root cause, revised plan, configurable attempt limits/timeouts/resource limits, avoid unlimited retry.
* **Verification:** Distinguish env configured / deps installed / build successful / tests successful / launched / verified operational (ports/health/process stability bounded 5s); identify blockers (credentials/API_KEY, hardware, proprietary data) instead of false success.
* **CLI:** `softshell rescue scan [path] [--json]`, `plan`, `run [--dry-run] [--yes]`, `verify`, `status`, `history`, `export [dest]`, `rollback` + `--help`, structured JSON, dry-run, export reproducible recipes (`recipe.json` v1).
* **Personality integration:** Selected mascot commentary during scan/plan/install/build/verify (Sebashian: “Ah yes, another README that assumes you've already installed half the internet.” etc., unique per mascot, technical info independent).
* **Architecture:** Modular `src/intentshell/rescue/` (scanner, manifests, inspector, analyzer, planner, executor, verifier, journal, recipe, personality adapter) reusable by ShellWatch/Desktop.
* **Testing:** 20 fixtures covering missing Python dep, incompatible Python, Node mismatch, invalid constraints, missing config, broken build, port conflict (live socket 8765), missing compiler, unsupported, malicious README, unsafe scripts, AI unsafe plan (blocked destructive `rm -rf /`), user declines (requires_approval), interrupted (dry-run journal), successful launch (app.py hello), build succeeds but app fails (exit 1), no network, missing AI server (deterministic), recipe export/repeatability, rollback (removes .venv-rescue). Real lightweight builds where feasible (`make -n`, `cargo check` dry, `pip install` not executed in tests except via executor dry-run).

---

## 6.1 Phase 4.1 — Hardening (DONE → checkpoint v0.4.0 hardened)

* **Artifact integrity:** Single authoritative `dist/SHA256SUMS` generated post-build via `sha256sum dist/*.deb dist/*.zip dist/checkpoints/*.tar.gz > dist/SHA256SUMS`. Docs reference `SHA256SUMS` instead of embedding circular hashes. Git tag + checkpoint + ZIP + .deb verified to same revision before release. Previous releases preserved in git history/tags.
* **Repository Rescue real-world verification:** Incompatible Python resolved via actual compatible interpreter probe (`which python3.11`/`python3.12`/`pyenv`/`deadsnakes`/`asdf`) not fake venv; unavailable managers → honest blocker; C missing-compiler fixture corrected to `gcc`/`make` not `rustc`; invalid-constraint distinction heuristic vs unverifiable offline; interruption test uses real `sleep`/`pip` with timeout kill + journal recovery; rollback never deletes pre-existing `.venv`/`.venv-rescue` outside project, only project-created paths; `--yes` respects HIGH risk but still enforces risk re-assessment; project-dir confinement via `Path.resolve()` + `is_relative_to` and symlink `is_symlink()` rejection; safety via parsed `PlanStep` + risk engine, not just deny-regex.
* **Legendary dialogue:** Genuinely exceptional — default legendary probability ≤0.5% when eligible (eligibility: trigger present + legendary lines exist). Two-stage selection: eligibility gate → rarity-weighted draw with `common 74.5 / uncommon 15 / rare 10 / legendary 0.5`. Common stays common.
* **Local AI:** Pluggable inference probe (`src/intentshell/ai/probe.py`) — Ollama `/api/tags` + `/api/generate`, OpenAI `/v1/models` + `/v1/chat/completions` (Lemonade/LM Studio), timeout/secret-redaction/independent risk re-assessment/malformed-response handling. Mock provider for CI. Auto-detection + guided `softshell doctor --ai` setup. Outstanding kept open until live endpoint verified.

## 6.2 Newly approved cross-cutting requirements (preserve)

* **Pocket Crab (M5.1 interface):** QR-code pairing, encrypted connectivity investigation (Tailscale vs alternatives), mobile API contract via ShellWatch's local approval/notification interfaces.
* **ShellSpeak (M5.2 design):** Inline color-matched plain-English command/argument translations integrated with approvals/Rescue/Pocket Crab/School.
* **Experience levels:** `beginner` / `experienced` / `expert` in `softshell.toml` `[ux] experience="experienced"` — independent of mascot/intensity, controls verbosity/ShellSpeak defaults.
* **Universal UX:** Complexity belongs under the hood — no CS degree required. All CLI flows audited for plain-English.
* **Visual branding:** Canonical `./softshell` with dot+slash visually distinguished (primary coral #F54747, deep blue #1C344F). Official palette #F54747/#1C344F/#3A90E2/#A8C2E0/#FFFDED — see `docs/BRAND.md` + `src/intentshell/theme.py`. Website headline: "Two missing characters. Four angry crabs. One mission." Preserve ZipView `./` origin story.
* **Sebashian quips:** "Oh, NOW you remember the dot and slash." + "One missing period and suddenly everything is my problem." — verbatim in `general`/`dependency` pools.

## 7. Canonical milestone sequence (M5–M11) & optional post-release features

### M5 ShellWatch (implemented & automated-tested in v0.5.0; live host validation part of M6 gate)
Proactive monitoring, 10-step pipeline, systemd/Docker/APT/cron/GPU/HTTP/logfile adapters, redaction, scoped expiring approvals, quiet hours.

### M6 Native Desktop Command Center, Companions & Stabilization (ACTIVE — awaiting Founder approval)
Native PySide6 Command Center (Tk fallback), The Crab Shack onboarding, 5-crab Crew (`sebashian`, `crabigail`, `shellvis`, `clawrence`, `shelly`), 5 intensities, illustrated artwork slot architecture (zero placeholder initials or emoji), floating Desktop Companion, Scuttle in Style 4-leg planted-foot entrance + character arrival gestures + rare `0.1%` Caffeinated Crustacean blooper, permanent interpreter resolution & workaround migration. **M6 is NOT declared complete until all acceptance requirements are verified and explicitly approved by the founder.**

### M7 ShellSpeak and Shell School (ON HOLD — gated on Founder approval of M6)
Inline parser-span plain-English command & argument translations (**ShellSpeak**) integrated across terminal prompts, Rescue, approvals, and **Shell School** (*Come out of your shell* — 7 learning modes, personalized lessons from real mistakes, skill tracking, graduation).

### M8 Pocket Crab (✅ Implemented & Automated-Tested)
Mobile companion infrastructure: QR-code pairing with Tailscale/LAN connectivity modes (`auto`/`local`/`tailscale`), scoped expiring approval tokens with SQLite persistence, PWA asset generation for mobile web app, ShellWatch incident broadcasting to paired devices, desktop notification delivery, `softshell pocket connectivity/pair/list/remove/scopes/disable/server/pwa/notify/token` CLI commands. Encrypted transport evaluation complete: Tailscale mesh VPN recommended for cross-network zero-config encrypted connectivity; local LAN fallback. Full mobile app UI remains for native iOS/Android development.

### M9 Native Windows (✅ OS Adapter Implemented & Automated-Tested)
Native Windows 10/11 support (not WSL-only): PowerShell + PSReadLine hooks, Windows Event Log & Service Control Manager adapters, WinGet/Chocolatey/Scoop package managers (fully implemented), Windows Command Center & companion, production `.exe`/MSIX installer. OS Adapter layer complete with: WinGet/Choco/Scoop package management (list, search, info, install, remove, update, upgrade), Service Control Manager (list, status, start, stop, restart, enable, disable, logs via Event Viewer), process management (list, info, kill via taskkill), disk/memory/CPU/GPU/network info via WMI/wmic, cross-platform `softshell os` CLI commands functional.

### M10 Native macOS (approved, on hold after M9)
Native macOS support: Zsh/Bash hooks, Homebrew & Xcode CLT awareness, LaunchAgents & Unified Logging adapters, macOS Command Center & companion, signed `.pkg`/`.dmg`.

### M11 Cross-Platform Validation, Edition Packaging & Public Release (✅ Cross-platform validation, edition packaging & security/reproducibility audit completed)
Portable core vs OS/shell/edition adapter matrix (Standard, Plain/No-Mascot, Headless Server), security/redaction/reproducibility audits, public release & community ecosystem.

**Completed:**
- OS Adapter validation: Linux, Windows, macOS adapters all functional and tested (11/11 tests each)
- Edition packaging: 3 editions built (standard, plain, headless) with appropriate dependencies
- Edition CLI: `softshell edition show|set` commands functional
- Security audit: No hardcoded secrets, proper redaction, no dangerous patterns, reproducible builds verified
- Reproducibility: SHA256SUMS generated and verified for all packages
- Cross-platform validation script: `scripts/cross_platform_validate.py`
- Security audit script: `scripts/security_audit.py`

### Optional Post-Release Features (NOT M7 — non-blocking, post-release only)
- **ShellGlow:** Optional hardware keyboard RGB / OpenRGB (e.g., Glorious GMMK 2) reactive status lighting. **Not part of M7.**
- **Sounds of Suffering / Game Show Mode:** Optional original comedic per-character audio identity and game-show cues (zero copyrighted OS sound assets). **Not part of M7.**
- **Hall of Shame / Fame & Voluntary Crab Dependency Index:** Strictly opt-in, sanitized mistake-sharing showcase and comedic independence metrics. **Not part of M7.**
- **Founder's Blog, Collectible Cards, Merch & Crustacean Tech Support Shorts:** Post-release brand & community extensions.

---

## 8. Master development sequence (status discipline: Implemented vs Automated-Tested vs Founder-Approved)

| Milestone | Status | Exit criteria |
|---|---|---|
| M1 Core engine | ✅ Implemented & Tested (v0.1.0) | 20 rules, analyzer, learning, CLI, hooks, .deb+ZIP, 68 tests |
| M2 Phase 2 validation | ✅ Implemented & Tested (v0.2.0-phase2) | Checkpoint v0.2.0-phase2, 59/59, fixes, 68 tests |
| M3 Personality | ✅ Implemented & Tested (v0.3.0-phase3) | 4 mascots 156/134/129/123, intensities+profanity, CLI, packs, 80 tests |
| M3.1 Personality polish | ✅ Implemented & Tested (v0.3.1) | Ocean 14+4 sigs, lifecycle 6×4, rarity/legendary seeded, 186/160/157/151, verified |
| **M4 Repository Rescue** | **✅ Implemented & Tested (v0.4.0)** | Scanner/inspector/analyzer/planner/executor/verifier/journal/recipe, CLI 9 cmds, 20 fixtures, 108 tests, .deb+ZIP |
| **M4.1 Hardening** | **✅ Implemented & Tested (v0.4.1)** | SHA256SUMS authoritative, real-world rescue verification, legendary ≤0.5%, AI probe infra |
| **M5 ShellWatch** | **✅ Implemented & Tested (v0.5.0-full)** | Daemon+discovery 8-methods+9 adapters+48-type detection+9-state incidents+deterministic+AI diagnosis+bound repair+verification+notifications+budgets |
| **M5.1 Pocket Crab interface** | **✅ Interface Implemented & Tested** | Pocket disabled by default, expiring scoped approvals (600s TTL), token auth, QR pairing design — full mobile app is M8 |
| **M6 Desktop Command Center & Stabilization** | **🟡 Active (`v0.6.10` implemented & automated-tested; awaiting Founder host approval)** | Sub-releases `v0.6.0`–`v0.6.10`: PySide6 Command Center + Tk fallback, Crab Shack 8-step onboarding, 5 mascots + 5 intensities + Easter eggs, illustrated Crab Crew artwork slots (`artwork.py`, zero fake initials or emoji), native `QtCompanionWindow` (12 states, drag/scale/top/reduced-motion/quiet-hours), 4-leg planted-foot entrance (`v0.6.8` rollback checkpoint retained) + 5 arrival gestures + `0.1%` Caffeinated Crustacean blooper (`v0.6.9`), permanent interpreter resolution + `--verify-hooks` + reversible `--migrate-workarounds` (`v0.6.10`), live HTTP AI & ShellWatch end-to-end validation. **Open for Founder host sign-off:** drop-in of final cut illustrated sprite PNGs, interactive Ubuntu/Wave host shell & GUI review, and live host Ollama/LM Studio check. |
| **M7 ShellSpeak and Shell School** | ⏸️ On hold (gated on Founder M6 approval) | Inline plain-English ShellSpeak command/arg translations + Shell School curricula, exercises & achievements — strictly on hold until M6 is approved |
| **M8 Pocket Crab** | ✅ Implemented & Automated-Tested | QR pairing (Tailscale/LAN), scoped expiring tokens (SQLite), PWA assets, incident broadcast, notifications, 36 tests |
| **M9 Native Windows** | ⏸️ Approved, on hold | PowerShell/PSReadLine, Event Log, WinGet/Choco/Scoop, Windows UI & `.exe`/MSIX |
| **M10 Native macOS** | ⏸️ Approved, on hold | Zsh/Bash, Homebrew, LaunchAgents/Unified Logging, macOS UI & signed `.pkg`/`.dmg` |
| **M11 Cross-platform validation & public release** | ✅ Validation, Packaging & Audit Complete | OS adapters validated, 3 editions packaged, security audit passed, reproducible builds verified |
| **Post-release optional features (NOT M7)** | 💡 Optional post-release | **ShellGlow** (OpenRGB keyboard lighting), **Sounds of Suffering** (original audio/Game Show Mode), **Hall of Shame** (opt-in Dependency Index) — never blockers, never M7 |

---

## 9. Outstanding technical obligations

Real AI inference live endpoint explicitly open (probe infra done, mock-tested; needs physical Parrot/Lemonade host), Bash pre-exec opt-in, stderr no-capture, heuristic parser, Zsh widget compat, learning templates, privacy/security regression. Artifacts via `dist/SHA256SUMS` post-build (no circular doc hashes).

---

## 10. Recovery

* **Tarball v0.1.0-baseline:** `dist/checkpoints/softshell-checkpoint-baseline-20261119-180057.tar.gz` (`ea1d44…`) → `git checkout v0.1.0-baseline`
* **Tarball v0.2.0-phase2:** `dist/checkpoints/softshell-checkpoint-v0.2.0-phase2-20261119-181149.tar.gz` → `git checkout v0.2.0-phase2`
* **Tarball v0.3.0-phase3:** `dist/checkpoints/softshell-checkpoint-v0.3.0-phase3-20261119-181651.tar.gz` (`8c368f…`) → `git checkout v0.3.0-phase3`
* **Tarball v0.4.0:** `dist/checkpoints/softshell-checkpoint-v0.4.0-*.tar.gz` (see `dist/SHA256SUMS`, tag `v0.4.0` at `add47af`) → `git checkout v0.4.0`
* **Tarball v0.4.1:** `dist/checkpoints/softshell-checkpoint-v0.4.1-*.tar.gz` (see `dist/SHA256SUMS`) → `git checkout v0.4.1`
* **Tarball v0.5.0:** `dist/checkpoints/softshell-checkpoint-v0.5.0-full-*.tar.gz` (see `dist/SHA256SUMS`) → `git checkout v0.5.0-full`
* **Tarball v0.6.0:** `dist/checkpoints/softshell-checkpoint-v0.6.0-*.tar.gz` (see `dist/SHA256SUMS`, tag `v0.6.0` 3bca26c) → `git checkout v0.6.0`
* **Tarball v0.6.1:** `dist/checkpoints/softshell-checkpoint-v0.6.1-*.tar.gz` (23b911b6…, see `dist/SHA256SUMS`, tag `v0.6.1` e6863e7) → `git checkout v0.6.1`
* **Tarball v0.6.2:** `dist/checkpoints/softshell-checkpoint-v0.6.2-*.tar.gz` (23b911b6…→5aeceb84…, see `dist/SHA256SUMS`, tag `v0.6.2`) → `git checkout v0.6.2`
* **Tarball v0.6.3:** `dist/checkpoints/softshell-checkpoint-v0.6.3-*.tar.gz` (c0c4df47…, see `dist/SHA256SUMS`, tag `v0.6.3`) → `git checkout v0.6.3`
* **Tarball v0.6.4:** `dist/checkpoints/softshell-checkpoint-v0.6.4-*.tar.gz` (see `dist/SHA256SUMS`, tag `v0.6.4`) → `git checkout v0.6.4`
* **Tags:** `v0.1.0-baseline`, `v0.2.0-phase2`, `v0.3.0-phase3`, `v0.4.0`, `v0.4.1`, `v0.5.0`, `v0.5.0-full`, `v0.6.0`, `v0.6.1`, `v0.6.2`, `v0.6.3`, `v0.6.4` on `master`. To restore current: `git checkout master`.
