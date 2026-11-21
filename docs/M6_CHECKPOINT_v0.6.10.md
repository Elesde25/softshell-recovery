# SoftShell M6 Hardening & Verification Checkpoint — `v0.6.10`

- **Date:** `2026-11-19`
- **Status:** **M6 Active / Stabilization & Verification Checkpoint (`v0.6.10`)** — **NOT complete** until all M6 acceptance requirements are verified on the founder's host and explicitly approved by the founder.
- **M7 Gate:** **M7 (`ShellSpeak and Shell School`) remains strictly ON HOLD.** Zero M7 or unrelated feature work started.
- **Post-Release Feature Separation:** **ShellGlow**, **Sounds of Suffering**, and **Hall of Shame** are optional post-release features — **NOT M7**.
- **Rollback Checkpoints Preserved:**
  - Primary rollback checkpoint: **`v0.6.8` (`commit c3a1566`)** — verified `SHA256SUMS.v0.6.8`
  - Prior checkpoint: **`v0.6.9` (`commit b3d6f91`)** — verified `SHA256SUMS.v0.6.9`

---

## 1. Status Discipline Matrix (`implemented` vs `automated-tested` vs `founder-verified` / `pending`)

| Subsystem / Requirement | Implementation Status | Automated Test Status (`266 passed, 0 failed, 0 skipped` + `59/59 Phase 2`) | Founder Host Verification |
|---|---|---|---|
| **Roadmap & Milestone Hierarchy** (`M7 = ShellSpeak + Shell School`; `M8 = Pocket Crab`; `M9 = Native Windows`; `M10 = Native macOS`; `M11 = Cross-Platform Validation & Release`; `ShellGlow`/`Sounds of Suffering`/`Hall of Shame` strictly post-release) | `implemented` (`docs/`, `README.md`, Notion) | `automated-tested` (`test_roadmap_m7_and_post_release_separation`) | `pending` |
| **Permanent Interpreter Resolution & Workaround Migration** (`runtime.py`, `shell/intentshell.{bash,zsh}`, `softshell doctor --verify-hooks`, `--migrate-workarounds`, `--restore-workarounds`) | `implemented` | `automated-tested` (live Bash + Zsh subshells + hostile `fake-linuxbrew/bin/python3` PATH shim + reversible backup restore) | `pending` (Ubuntu 26.10 / Wave Terminal host run) |
| **Crab Crew Illustrated Artwork Assets & Qt/Tk Integration** (`20/20` core PNG cutouts `avatar`, `portrait`, `full`, `card` across `sebashian`, `crabigail`, `shellvis`, `clawrence`, `shelly` deterministically extracted from `docs/reference/SoftShell_Crab_Crew_Approved_Lineup.png`; `0/60` optional multi-pose expression state sheets honestly unpopulated; zero placeholder initials `S`/`C`/`Sv`/`Cl`/`Sh`, zero emoji) | `implemented` (`20/20` core slots bundled in `.deb` & wheel; `0/60` state pose sheets pending bespoke art) | `automated-tested` (`test_bundled_20_crab_crew_pngs_and_ui_surfaces` + offscreen rendered screenshots `00`–`10` visually audited) | `pending` (Ubuntu 26.10 desktop visual sign-off + bespoke multi-pose state sheets if required for M6) |
| **Scuttle Locomotion (`v0.6.8`), 5 Character Arrival Gestures & Caffeinated Crustacean Blooper (`v0.6.9`)** (`softshell entrance --all-mascots`, `--blooper`, coffee exclusive to Sebashian, preview side-effect isolation) | `implemented` | `automated-tested` (real PTY runs + kinematics + frame verification) | `pending` (Wave Terminal visual sign-off) |
| **Live Local HTTP AI Inference & Safety Guardrails** (`ai/probe.py`, `ai/providers.py`, `AIPanel`, `/v1` normalization, Ollama `/api/chat`, secret redaction on wire, independent `DESTRUCTIVE` command blocking) | `implemented` | `automated-tested` (local `ThreadingHTTPServer` OpenAI `/v1` + Ollama `/api/chat` + secret-leak wire audit + hostile `rm -rf /` block) | `pending` (live host Ollama / LM Studio / Lemonade check) |
| **Desktop Companion (`QtCompanionWindow`) & Real ShellWatch Lifecycle** (`watch/{adapters,daemon,diagnosis,incidents,repair,cli}.py`, HTTP 4xx/5xx `HTTPError` classification, `health_endpoints` polling, context-aware deterministic + live redacted AI diagnosis, canonical `assess_command` risk escalation, elevated `--approve-high` sudo gating, single-use 600s scoped approval consumption, bounded 3-retry verification -> `resolved` / `unresolved`) | `implemented` | `automated-tested` (`test_real_shellwatch_http_and_log_incident_lifecycle` + `test_shellwatch_risk_reassessment_sudo_gating_and_failure_recovery`) | `pending` (live desktop host review) |

---

## 2. Exact Safe Commands for Founder Host Verification (Ubuntu 26.10 / Wave Terminal)

```bash
# 1. Verify release bundle integrity before installing
sha256sum -c SHA256SUMS.v0.6.10

# 2. Install v0.6.10 .deb (reversible rollback to v0.6.8 / v0.6.9 preserved)
sudo apt install ./softshell_0.6.10_all.deb

# 3. Preview & retire any temporary ~/.bashrc, ~/.zshrc, or ~/.local/bin workarounds (creates timestamped backup)
softshell doctor --migrate-workarounds --dry-run
softshell doctor --migrate-workarounds
# (Reversible anytime via: softshell doctor --restore-workarounds)

# 4. Verify live Bash/Zsh hooks, PATH-shadow immunity, and bundled 20/20 Crab Crew artwork
softshell doctor --verify-hooks
softshell desktop --verify-artwork

# 5. Preview normal scuttle, all 5 character arrival gestures, & Sebashian's rare caffeine blooper
softshell entrance
softshell entrance --all-mascots --duration 1.5
softshell entrance --blooper

# 6. Probe local AI providers & launch Qt Command Center, Onboarding ("Open The Crab Shack"), & Companion
softshell doctor --ai
softshell desktop
softshell desktop --companion
```
