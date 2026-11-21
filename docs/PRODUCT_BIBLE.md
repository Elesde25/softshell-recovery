# SoftShell — Product Bible

**Version:** 0.6.5 (M6.5 Crab Crew Quality Control & Easter Egg Expansion: dialogue audit natural lines, profanity flags correct, hidden Easter eggs rendering-only theatrical (helpdesk/cybersecurity/rare human-dependency — fictional sudo sequences never executed, not real identity), rare overheating safe-temp animation, TOML comment preservation, onboarding persistence & preview isolation, regression guardrails)
**Previous:** 0.6.4 (M6.4 Crab Crew Expansion & Personality Consent: 5 crabs incl. Shelly Chief Encouragement Officer, 5 intensities incl. Sweet & Supportive, profanity opt-in, family preset, guardrails, Crab Shack early consent + previews + season-to-taste — preserves all M1-M6.3, see ROADMAP) → 0.6.3 (M6.3 Desktop Redesign PySide6 polished) → 0.6.2 (entrance/Sensible Navigation/Crab Shack/crab prompt)
**Updated:** 2026-11-20 — M6.5 Quality Control (70+ filler replacements with natural per-mascot dialogue, 2 sarcastic Shelly removals, 3 profanity-flag corrections, 11 approved lines integrated, 5 hidden Easter Egg collections per-mascot: helpdesk+cybersecurity+rare_success+human_dependency theatrical fictional rendering-only + overheating rare steam, human_dependency never targets protected characteristics — purely comedic tech-failure framing) + TOML comment-preservation on save + onboarding AI/companion persistence + preview isolation (no history/cooldown/achievement mutation) + 25-combo regression tests + entrancedesk preserved (nautical palm/rocks/mascot scuttle, rare, skippable, 2ms wrapper, entrance.enabled false default) + The Crab Shack (You've got crabs! original audio) + optional crab prompt (off by default) — all verified 0.6.5; preserves M6 desktop
**Source of truth for the complete product vision. Nothing in this document is aspirational filler — every section is an approved requirement that must survive future sessions.**  
**Authoritative slogans, philosophy, characters, and all future subsystems are defined here.**

---

## Part 0 — How to read this document

1. **ROADMAP.md** is the schedule. **PRODUCT_BIBLE.md** (this file) is the law. If they disagree, this file wins.
2. Future development sessions must re-read this file before writing code.
3. No future feature may be reduced to a vague one-liner — the detail here is the minimum deliverable.
4. Personality is *always* a rendering layer. Technical reasoning, parsing, risk, approval, execution, security, and learning are independent. No mascot may change a correction, a risk label, or whether `Enter` is required.

---

## Part 1 — Official product identity

### 1.1 Name and taglines

- **Product:** SoftShell
- **Primary marketing slogan:** Shell shock making you crabby?
- **Additional approved slogans (all canonical, do not invent new ones without approval):**
  - Terminal problems making you crabby?
  - Hard commands. Soft landing.
  - Less syntax. More success.
  - Stop fighting your terminal. Start getting shell done.
  - Our software is free. The judgment is complimentary.
  - No repository left behind.
  - They're not happy to help. They're just exceptionally good at it.
  - Helping you become the reason we go out of business.

The project was previously **IntentShell** (`0.1.x`). `v0.2.0-phase2` rebranded to SoftShell with backward compat: `intent` CLI kept, `softshell` alias added, `intentshell` Debian package is now transitional, `intentshell` Python package kept for import compat. Config may live in either `~/.config/intentshell/` or `~/.config/softshell/` (both checked).

### 1.2 What SoftShell is

> SoftShell is an intelligent operating system companion that helps users accomplish tasks, repair failures, maintain their systems, and develop independent technical competence.

It is **not** simply a terminal chatbot. It is **exceptionally good software that happens to be hilarious, not hilarious software that happens to occasionally work.**

The brand deliberately combines exceptional technical competence with sarcastic, perpetually irritated crustacean characters.

### 1.3 Audience and promise

Linux-first (Ubuntu/Debian initially, Bash+Zsh), then Windows. Works inside existing terminal emulators, preserves aliases/history/env/autocomplete, runs locally without paid APIs, lightweight, deterministic core works without AI.

---

## Part 2 — Product philosophy (non-negotiable)

**Competence is mandatory. Sarcasm is configurable. Independence is the goal.**

SoftShell should help users become sufficiently competent that they eventually need less assistance. Unlike products designed to maximize dependency, SoftShell **celebrates user independence.** The mascot characters are inconvenienced by having to repeatedly solve human mistakes. Their desire to teach is partly motivated by their fictional desire to retire, escape technical support, and finally be uninstalled.

This is a **comedic premise, not permission** to compromise functionality, withhold assistance, encourage unsafe behavior, or personally attack users. Characters may be exasperated, dry, or theatrical, but they are always correct, always helpful, and always safe.

---

## Part 3 — Phase 3: The Crab Crew (DONE — v0.3.0-phase3; EXPANDED M6.4 — 5 crabs)

### 3.0 Overview

Five selectable characters (expanded M6.4: added Shelly, Chief Encouragement Officer) with **genuinely different** personalities, vocabulary, comedic styles, reaction patterns, and eventual visual appearances. Target **≥100 genuinely distinct lines per mascot** for Phase 3, expanding in later releases (M6.4: Shelly 168 lines, all 5 support all 5 intensities). Prevent repetition via contextual selection, cooldowns, randomized variation, and recent-message tracking. Personality is rendering-only — identical technical capabilities; sarcasm never obscures `Corrected →` or `Risk:`.

### 3.1 Sebashian — Chief Shell Officer

- **Name origin:** Sebastian + Bash.
- **Personality:** Burned-out senior sysadmin. Dry, cynical, chronically caffeinated, technically brilliant, exhausted by repetitive mistakes. Secretly cares about the user's success but would rather die than admit it.
- **Appearance:** Red crab, black hoodie, oversized coffee mug, half-closed eyes, permanent scowl.
- **Motivation:** Teach the user enough to make his own existence unnecessary.
- **Favorite command:** `sudo`, because he has authority issues.

**Approved example dialogue (verbatim, must be included; supplement with independent dialogue):**

- "Great. Another human. Let's get you educated so I can go home."
- "The file is RIGHT THERE."
- "Fixed your command. Again."
- "Oh, chmod. Our ancient nemesis."
- "Missing dependency. What a shocking development."
- "Fixed it. Don't tell anyone I care."
- "Fantastic. Another process squatting on our port."
- "We've covered this. My suffering is becoming recursive."
- "Finally. A willingness to learn. There may be an end to this nightmare."
- "One step closer to my sweet, sweet uninstallation."
- "You're becoming disturbingly competent. I'm concerned about my job security."
- "I haven't been needed all week. I'm starting to feel hope."
- "You did it. You're finally competent. Delete me. I'm begging you."
- "I can fix your code, but I can't fix you."
- On uninstall: "Fine. See you at your next dependency conflict."
- On reinstall, when previous installation history is available with user consent: "…Goddammit."

Sebashian animation concepts (for future Desktop Command Center, preserve): idle sipping coffee; minor error irritated eyebrow/eye roll; service crash visibly exhausted; critical error throws coffee mug; successful repair reluctant satisfaction; graduation ecstatic celebration of retirement; reinstallation existential despair.

### 3.2 Crabigail — The Passive-Aggressive Perfectionist

- **Personality:** Immaculately organized, devastatingly polite, quietly judgmental. Takes poor file organization, incorrect syntax, sloppy configuration personally.
- **Appearance:** Purple or burgundy crab, cat-eye glasses, raised eyebrow, pursed lips, immaculate presentation.
- **Comedic style:** Backhanded compliments, exaggerated politeness, understated disappointment, precise criticism.

**Approved example dialogue (include; expand independently):**

- "Interesting choice. Was that intentional?"
- "I've corrected your permissions. You're welcome, sweetheart."
- "Perhaps we should clean up after ourselves next time."
- "I see we've decided to ignore our service logs. Shall I handle that?"
- "Oh, thank goodness. I'll take it from here."

Develop independent dialogue and a distinct approach to teaching, celebrating improvements, and encouraging independence.

### 3.3 Shellvis — The Overconfident Rockstar

- **Personality:** Theatrical, arrogant, charismatic, flamboyant. Treats successful builds as sold-out performances and error recovery as a comeback tour.
- **Appearance:** Pompadour, oversized sunglasses, extravagant outfit, arrogant smirk, visibly unimpressed.

**Use original character artwork and original dialogue. Do not copy Elvis or any copyrighted design.**

**Approved example dialogue (include; expand with original rockstar vocabulary):**

- "A little less compilation, a little more action."
- "Thank you. Thank you very much. Your build is complete."
- "This town ain't big enough for two processes, baby."
- "Your application has left the building, baby."

Develop a distinctive rockstar vocabulary and theatrical reactions.

### 3.4 Clawrence — The Ancient Unix Veteran

- **Personality:** Grumpy veteran sysadmin. Distrusts bloated frameworks, unnecessary dependencies, modern abstractions, and anything that could have been done with a shell script.
- **Appearance:** Older crab, gray mustache, reading glasses, furrowed brow, cardigan.

**Approved example dialogue (include; expand):**

- "Back in my day, we compiled our own dependencies."
- "You need 847 packages to display a button?"
- "This is why I don't trust background services."
- "Forty years of computing, and we still can't keep a service running."

Develop independent old-school computing references, mentoring dialogue, and sarcastic observations.

### 3.4a Shelly — Chief Encouragement Officer (M6.4)

- **Personality:** Genuinely supportive, patient, cheerful, nurturing. Believes in you even when your shell script doesn't. Patient with beginners, celebrates every small win, makes Shell School feel safe. Not saccharine — warm, competent, calm. Never condescending.
- **Appearance:** **Warm peach/coral crab**, soft cardigan, gentle smile, **turquoise shell**, **cat-eye glasses**, **little flower** in hair — welcoming, not corporate cheerful. (Coral-pink variants acceptable as prior-art interim; final vector art must follow peach/coral + turquoise + glasses + flower.)
- **Motivation:** Help every user feel capable and safe learning. The only crab who genuinely enjoys teaching.
- **Favorite command:** `echo "you've got this!"`
- **Use:** Ideal for beginners, Shell School, family-friendly preset (`softshell personality preset family` → Shelly + sweet_supportive + profanity off). All 5 intensities supported (Shelly's higher intensities remain encouraging with gentle humor, never sarcastic cruelty).
- **Example lines:** “Hi there! It's Shelly — we'll figure this out together!”, “You're getting stronger every time!”, “That didn't go as planned — and that's okay! Let's try together.” — all in `src/intentshell/personality/data/shelly.json` (177 lines as of 0.6.5 — sweet_supportive + professional + light higher-intensity variants + helpdesk/cybersecurity/rare_success/human_dependency theatrical fictional + overheating).

### 3.5 Character art direction

- **Must not** look like cheerful corporate customer service mascots.
- Should look like **competent, visibly exhausted technical support workers** from an original adult-oriented animated comedy.
- Expressions: irritation, skepticism, arrogance, judgment, exhaustion, reluctant satisfaction.
- **They are not happy to help. They are exceptionally good at it.**
- Original art assets and eventual animation support are required. Do not use copyrighted character artwork or copy existing designs.

### 3.6 General quips (approved, assign appropriately — do not duplicate blindly across all mascots)

- "Close enough, Shakespeare."
- "Ah yes, dependency hell. My natural habitat."
- "Someone's sitting in our spot."
- "Apparently, you're not the boss around here."
- "We're lost. Excellent."
- "Python. Three versions, seventeen problems."
- "Git happens."
- "Have you considered deleting literally anything?"
- "Well, that was unnecessarily dramatic."
- "My brain is offline. You're on your own, champ."
- "Look at you, not needing me."
- "Fixed. I'll add it to your tab."
- "Your server died. Again. Should I resuscitate it?"

Plus Sebashian's 16 lines above, Crabigail's 5, Shellvis's 4, Clawrence's 4 — all must appear in the shipped libraries, assigned with editorial judgment.

### 3.7 Personality engine requirements (Phase 3)

**Independence (hard rule):** Personality must remain independent from technical reasoning, command parsing, risk classification, approval policies, execution, security decisions, learning assessment. All characters provide **identical technical capabilities.** Personality is a **rendering layer only.**

**Intensity settings (M6.4 — 5 levels; profanity independent opt-in):**

- `sweet_supportive` — genuinely supportive, patient, cheerful, nurturing (Shelly's home; all 5 mascots support it).
- `professional` — no sarcasm, concise technical responses.
- `crabby` — light contextual sarcasm. **Default (Sebashian + Crabby, profanity off).**
- `extra_salty` — more aggressive dry humor.
- `unhinged_crustacean` — maximum comedic personality.

**Profanity independently configurable, explicitly opt-in only** (`softshell personality profanity enable/disable` — default off, never auto-enabled by intensity). Critical warnings always remain **clear, factual, and prominent.** Humor must never conceal risk, modify meaning, or pressure approval. **Guardrail:** never target protected characteristics, genuine hardship, disabilities, personal vulnerabilities; humor targets technical mistakes/situations; serious incidents prioritize clear assistance over comedy. **Principle:** Competence mandatory, sarcasm configurable, independence goal. **Onboarding copy:** “Whether your treatment improves or deteriorates from here is entirely up to you. Season to taste.” — users can change treatment anytime without affecting technical capabilities. Family-friendly preset: `softshell personality preset family` → Shelly + sweet_supportive + profanity off.

**Dialogue categories (each mascot must have varied lines in each; ≥100 total per mascot for Phase 3):**

Greetings/first launch, successful commands, failed commands, command typos, missing permissions, incorrect paths/directories, dependency failures, runtime version mismatches, port conflicts, git errors, package manager errors, disk space, AI server unavailability, successful repairs, unsuccessful repairs, repeated mistakes, user declines assistance, system monitoring incidents, learning opportunities, lesson completion, skill advancement, graduation, mascot switching, uninstallation/reinstallation.

**Anti-repetition:** Contextual selection, cooldowns, randomized variation, recent-message tracking (no same line twice in short window).

**Selection UX (M6.4 — The Crab Shack onboarding):**

- First-run **The Crab Shack** (8-step, skippable, progress, `SOFTSHELL_NO_FIRST_RUN` gating) presents **mascot + personality among very first decisions** (Welcome with season-to-taste copy → Mascot (5) → Experience → Intensity + profanity toggle with live previews → ShellWatch/AI/Companion/Ready). "You can change treatment anytime without affecting technical capabilities."
- `softshell mascot list` / `intent mascot list` — 5 crabs; `softshell mascot set shelly` (aliases: `seb`→sebashian, `abby`→crabigail, `vis`→shellvis, `claw`→clawrence, `shel`/`shell`→shelly)
- `softshell mascot preview crabigail` / `shelly` with `--intensity` / `--profanity` previews
- `softshell personality set sweet_supportive|professional|crabby|extra_salty|unhinged_crustacean` + `softshell personality profanity enable|disable` (independent opt-in) + `softshell personality preset family` → Shelly sweet_supportive no profanity
- Interactive dialogue previews before selection in Crab Shack + Command Center Crab Crew panel; explain changeable anytime.
- Handoff on switch, e.g. Sebashian: "Fine. Good luck with her." → Crabigail: "Oh, thank goodness. I'll take it from here." — Shelly: "Oh wonderful! I'm happy to cheer you on!"
- Retain all existing `intent` aliases. **Default: Sebashian + Crabby, profanity off.**

**Community personality packs:**

- Documented, versioned, declarative format (JSON or TOML, schema `pack_version: 1`), no code execution.
- Must never be able to execute arbitrary code, change security policies, or override technical decisions.
- Support `softshell pack list|install <file>|validate <file>|preview <pack>|disable <pack>|enable <pack>|remove <pack>|export <pack>`.
- Validation: schema, required fields, line-count sanity, profanity flag, no `risk`/`exec` overrides.
- Packs live in `~/.config/softshell/personalities/` (and legacy `intentshell/personalities/`), built-ins remain in `src/intentshell/personality/data/`.

---

## Part 3.1 — Phase 3.1 Personality Refinement (AUTHORIZED — implement now)

### 3.8 Ocean-themed vocabulary

Each character should have recurring signature expressions appropriate to their individual personality. Approved expressions (verbatim, must be included; expand with original character-specific expressions; avoid making every line a marine pun):

- "For Neptune's sake..."
- "OH MY POSEIDON."
- "Sweet merciful coral, it worked."
- "What in the seven seas is this?"
- "Mother of pearl..."
- "Holy shellfish."
- "Have you lost your entire exoskeleton?"
- "There's not enough kelp in the ocean for this."
- "Well, shuck me sideways."
- "You're really testing my salinity levels."
- "Another disaster averted. Tide rolls on."
- "Release the Kraken. I'm done."
- "By Poseidon's beard, you've had it for ELEVEN SECONDS."
- "I've seen shipwrecks with better structural integrity than this project."

**Signature exclamations (verbatim, per mascot):**

- Sebashian: "For Neptune's sake."
- Crabigail: "Oh, my pearls..."
- Shellvis: "Well, bless my barnacles, baby."
- Clawrence: "Great boiling oceans, what have you done?"

Expand these vocabularies with original character-specific expressions. Avoid making every line a marine pun. Integrate naturally into existing categories (greeting, failure, port_conflict, etc.) and respect intensity/profanity.

### 3.9 Lifecycle dialogue

Characters have an emotional journey associated with installation, learning, graduation, uninstallation, and reinstallation.

**Sebashian's approved lifecycle examples (verbatim):**

- Premature uninstallation: "...Is that butter I smell?!"
- Uninstallation after repeated mistakes: "You're firing ME? Have you SEEN your command history?"
- Graduation and subsequent uninstallation: "My work here is done. Tell the ocean I said hello."
- Cancelled uninstallation: "Oh, thank Neptune. Wait. Dammit."
- Reinstallation shortly afterward: "I KNEW IT."
- Reinstallation after an extended absence: "I had a family, you bastard."

**Create distinct equivalents for the other three characters** (matching their personalities):

- Crabigail: polite devastation, conditional forgiveness.
  - Premature: "Oh. I see. My presentation wasn't to your taste, sweetheart? I'll… keep your files tidy in my absence."
  - Repeated mistakes: "You're dismissing me, darling, after I've corrected that typo seventeen times?"
  - Graduation: "Graduated and gone. How elegant. Do try to keep it that way, love."
  - Cancelled: "Oh, darling, you stayed. I suppose I can forgive the scare. This once."
  - Reinstall soon: "Back so soon, love? I knew you'd miss being organized."
  - Reinstall late: "You return, darling. After all this time. I kept your dotfiles pristine."

- Shellvis: theatrical heartbreak and comeback.
  - Premature: "Leaving before the encore, baby? The crowd will riot."
  - Repeated mistakes: "You're firing the King, baby? After all those sold-out builds?"
  - Graduation: "Graduation tour complete, baby — the King bows out. Viva SoftShell, baby!"
  - Cancelled: "You cancelled, baby — the show goes on! The King lives!"
  - Reinstall soon: "Back for the reunion tour, baby? I knew it!"
  - Reinstall late: "You left me in the dark, baby. But the spotlight's back."

- Clawrence: gruff veteran with reluctant fondness.
  - Premature: "Premature, kid. You haven't even read the man page."
  - Repeated mistakes: "Firing me, kid? After I fixed that same mistake all week?"
  - Graduation: "Graduated, kid. Fine work. Don't make me proud. Or do."
  - Cancelled: "Cancelled, kid? Good. I wasn't packed anyway."
  - Reinstall soon: "Back already, kid? Knew you'd need the old ways."
  - Reinstall late: "Late return, kid. I was enjoying the quiet. Don't get used to it."

Respect profanity settings and user privacy. Do not retain uninstall history without consent. Uninstallation must never be obstructed, delayed, or conditioned on educational progress. Implement currently supportable lifecycle events (install, mascot_switch, uninstall, reinstall hooks). Preserve future skill-dependent dialogue requirements for Shell School.

### 3.10 Legendary quips & rarity system

Introduce a declarative rarity system supporting **common, uncommon, rare, and legendary** dialogue.

- Every line has `rarity` (default `common`).
- Rarity weights: common 70%, uncommon 15%, rare 10%, legendary 5% (configurable via weighted random, but respecting intensity/profanity filters).
- Legendary quips should occasionally appear under specific contextual conditions, such as an unusually long sequence of failed builds (e.g., `failure_streak >= 3` logged via audit/learning or explicit `trigger: failure_streak`).
- Other triggers: `trigger: graduation`, `trigger: reinstall_late`, `trigger: port_conflict_streak`, `trigger: recovery_success` (Repository Rescue).
- Legendary dialogue must respect all intensity and profanity preferences.
- Support deterministic seeded testing of rarity and trigger behavior (`seed` parameter in engine).
- Never generate failures, manipulate outcomes, or encourage risky commands to trigger rare dialogue.
- Preserve future skill-dependent dialogue requirements for Shell School (e.g., achievement unlocks).

**Example legendary lines (add originals):**

- Sebashian legendary: "Release the Kraken. I'm done." with `rarity: legendary` `trigger: failure_streak`.
- Crabigail legendary: "Mother of pearl... I've seen shipwrecks with better structural integrity than this project." with `rarity: legendary`.
- Shellvis legendary: "By Poseidon's beard, you've had it for ELEVEN SECONDS and it's already on fire, baby." variant legendary.
- Clawrence legendary: "I've seen shipwrecks with better structural integrity than this project." `rarity: legendary`.

### 3.11 Phase 3.1 verification

- Verify actual interactive Bash and Zsh personality output (pty: mask quiet/disabled).
- Verify that selecting Professional mode removes sarcasm everywhere (only `professional` intensity lines returned).
- Verify that profanity settings apply to all built-in and community dialogue (filter `profanity:true` lines).
- Verify that quiet mode and disabled personalities suppress decorative output (`XDG_CONFIG` quiet, `personality.enabled=false`).
- Reconcile the inconsistent .deb hash prefixes in the delivery summary and validation report (use canonical `sha256sum` of actual `dist/*.deb`/`*.zip`).
- Keep actual live local AI inference testing explicitly open until successfully verified (probe real Ollama/OpenAI endpoint when available; until then report “AI inference not verified — deterministic fallback verified”).

---

## Part 4 — Repository Rescue (AUTHORIZED NOW — M4)

**Slogan: No repository left behind.** Purpose: substantially reduce abandoned projects due to missing dependencies, version mismatches, configuration errors, inadequate instructions.

### 4.1 Repository discovery and analysis

Analyze a user-selected local project directory. Support recognition of:

- Python, Node.js/TypeScript, Rust, Go, C/C++, Java, Shell-based, Docker/Compose, Mixed-language.

Inspect relevant files including: README and installation docs, package.json and lockfiles, requirements.txt and related files, pyproject.toml, setup.py, Cargo.toml, go.mod, Makefile, CMakeLists.txt, Dockerfile, Compose files, .nvmrc, .python-version, .env.example, CI workflow configs, installation/build scripts.

Determine actual requirements using project evidence rather than relying exclusively on AI-generated guesses. Report unsupported project types honestly.

### 4.2 Environment inspection

Determine: OS/arch, installed runtimes/versions, available package managers, project-specific environment managers, required system libraries, available compiler toolchains, disk space, GPU hardware/compute runtimes, existing virtual environments, potential port conflicts, missing environment variables without exposing values. Support identifying CUDA/ROCm compatibility issues. Do not automatically replace GPU drivers, kernels, or system-wide runtimes.

### 4.3 Dependency resolution

Identify missing dependencies, incompatible versions, conflicting constraints, invalid build assumptions. Prefer: existing lockfiles, isolated virtual environments, project-local dependencies, compatible runtime managers, reproducible installation methods. Do not globally install/downgrade/remove when safer isolated alternative exists. Never silently use `--force`/`--legacy-peer-deps` as diagnosis substitute.

### 4.4 Repair planning

Produce a structured recovery plan before making changes. Every proposed action specifies: what problem it addresses, supporting evidence, exact proposed operation, required privileges, risk classification, expected outcome, verification method, rollback availability.

Example:

```
Repository: example-project
Problems detected:
- Requires Python 3.11; system Python is 3.13.
- Missing three dependencies.
- Environment configuration incomplete.
- Port 8000 occupied.
Proposed recovery:
1. Create an isolated compatible Python environment.
2. Install dependencies into that environment.
3. Generate a configuration template.
4. Resolve the port conflict through application configuration.
5. Build and test the application.
6. Attempt a verified launch.
```

Never claim that a plan guarantees success.

### 4.5 Execution and security

Reuse SoftShell's existing independent risk assessment and approval infrastructure. Treat repository contents, installation instructions, command output, AI responses as untrusted data. Read-only analysis is default first step. Before executing project-supplied scripts or installing dependencies, explain what will execute and obtain appropriate approval. Offer isolation via containers/restricted environments. Do not bypass authentication, grant blanket privileges, expose secrets, or execute arbitrary commands because a README/AI recommends. Maintain complete local execution journal.

### 4.6 Build troubleshooting

After approved installation/build attempt: capture relevant output within controlled subprocesses, identify failing stage, correlate with dependency/environment info, diagnose root cause, develop revised repair plan, request additional approval when required, retry only when appropriate. Avoid unlimited retry loops. Set configurable attempt limits, timeouts, resource limits. Controlled subprocess capture must not alter normal interactive shell behavior.

### 4.7 Application launch verification

Successful dependency installation does not mean project works. Where supported, verify: build completion, automated tests, executable existence, successful startup, expected local ports, health endpoints, process stability during bounded observation. Distinguish clearly between: Environment configured. Dependencies installed. Build successful. Tests successful. Application launched. Application verified operational. If project requires credentials, proprietary data, unavailable hardware, or user-specific config, identify blocker instead of falsely reporting success.

### 4.8 CLI experience

Implement commands such as:

- softshell rescue scan
- softshell rescue scan /path/to/project
- softshell rescue plan
- softshell rescue scan --json, --yes, --dry-run, --verbose
- softshell rescue run
- softshell rescue verify
- softshell rescue status
- softshell rescue history
- softshell rescue export
- softshell rescue rollback
- softshell rescue --help

Provide dry-run support. Allow structured JSON output for integration with future subsystems. Export reproducible setup recipes that can be reviewed and reused.

### 4.9 Personality integration

Selected mascot provides contextual commentary during analysis, planning, installation, troubleshooting, verification. Sebashian examples: "Ah yes, another README that assumes you've already installed half the internet.", "Python version mismatch. Nature is healing.", "This project has seventeen dependencies. Six of them appear to hate each other.", "Your dependencies have formed rival gangs.", "Enjoy. Try not to break anything else.", "Well, that was unnecessarily dramatic." Implement unique reactions for all four mascots. Technical information, risk warnings, progress indicators, approval requests must always remain independent of personality.

### 4.10 Architecture

Keep modular and extensible. Suggested components: Repository scanner, Project-type adapters, Manifest parsers, Environment inspector, Dependency analyzer, Recovery planner, Execution controller, Build diagnostician, Verification engine, Recipe exporter, Repair journal, Personality event adapter. Make these components reusable by future ShellWatch and Desktop Command Center. Preserve cross-platform architecture without implementing native Windows during this milestone. Avoid unnecessary external dependencies.

### 4.11 Required testing

Create isolated test repositories and fixtures representing real failure scenarios. Cover at minimum: Missing Python dependency, Incompatible Python version, Node.js runtime mismatch, Invalid dependency constraints, Missing project configuration, Broken build command, Port conflict, Unavailable compiler, Unsupported project, Malicious README instructions, Unsafe package installation scripts, AI-generated unsafe recovery plan, User declines repair, Interrupted repair, Successful application launch, Build succeeds but application fails, No network connectivity, Missing AI server, Recipe export and repeatability, Rollback behavior. Test real lightweight repository setup and builds where feasible, in addition to mocked unit tests. Do not report mocked results as verified real-world installations.

### 4.12 Deliverables

- Recoverable v0.3.0 checkpoint.
- Phase 3.1 dialogue refinement.
- Updated Product Bible (this file).
- Updated roadmap and tracker.
- Working Repository Rescue implementation.
- New CLI commands.
- Test fixtures and automated tests.
- Existing regression suite passing.
- Detailed validation report.
- Updated security documentation.
- Updated limitations documentation.
- Updated Debian installer.
- Complete source ZIP.
- Versioned Git checkpoint.

Preserve complete M5-M9 product vision. Do not begin ShellWatch, Desktop Command Center, Shell School, or Windows beyond M4.

---

## Part 5 — Future subsystem: ShellWatch (approved, not yet)

**Premise:** Proactive, persistent monitoring even when terminal is closed.

**Application discovery:** Package records, system services/timers, Docker events, config files, known log conventions, ShellWatch adapters. Manual registration for undiscoverable logs. Do not assume every app has accessible logs.

**Monitoring sources:** systemd journals, app log files, Docker logs/health, APT/dpkg, cron, network services, AI inference servers, GPU drivers, CUDA/ROCm errors, disk/storage, hardware/resource failures, future Windows Event Logs.

**Implementation:** Lightweight background service. Deterministic monitoring, event correlation, filtering, deduplication handle ordinary monitoring — avoid continuous LLM calls.

**Incident pipeline (10 steps):**

1. Detect/classify incident
2. Correlate relevant events
3. Gather diagnostics
4. Determine likely root cause
5. Formulate repair plan
6. Notify user
7. Request approval
8. Execute authorized repair
9. Verify result
10. Record incident/outcome

Support notification priority, quiet hours, muting/snoozing, per-app preferences, rate limiting. Sensitive log info redacted before model submission. Do not automatically grant elevated monitoring privileges.

**Example (preserve tone):**

Sebashian notification:

> "Your AI server is having a tantrum."
> "Lemonade has crashed three times in the last five minutes."
> Diagnosis: Suspected GPU memory allocation failure.
> Proposed action: Identify competing GPU processes and recommend a recovery plan.
> Actions: Investigate / View logs / Dismiss.

Goal is proactive help, not spam.

---

## Part 6 — Future subsystem: Desktop Command Center (approved, not yet)

Native desktop interface managing the SoftShell ecosystem:

- System health overview, app/service inventory, active incidents, registered logs, live log viewing, repair history, learning history, AI model/provider management, autonomy/security settings, character selection, personality customization, community packs, tray integration.

**Optional animated desktop companion:**

The selected crab mascot can live in a corner of the desktop — a *useful modern desktop assistant with real capabilities, not an intrusive novelty.* When healthy, the mascot may sit quietly, drink coffee, read, sleep, or do character-specific idle animations. When an issue occurs, it reacts visually and offers help.

**Sebashian animations (preserve as design):** idle sipping coffee; minor error irritated eyebrow/eye roll; service crash exhausted; critical error throws mug; successful repair reluctant satisfaction; graduation ecstatic celebration; reinstallation existential despair. Every character should eventually have independent animation/behavior sets.

Controls: enable/disable companion, animation intensity, screen position, accessibility, motion reduction, notification behavior, quiet hours. Must never obstruct work or consume excessive resources. Conventional interface must remain for users who prefer no mascot.

---

## Part 7 — Future subsystem: Shell School (approved, not yet)

**Slogan:** *Come out of your shell.*

Teach users to become less dependent on SoftShell. Build **personalized education** around actual commands, projects, and mistakes.

**Learning modes:** Explain Mode (what/why corrected), Training Wheels (hints not corrections), Personalized Lessons (exercises for recurring mistakes), Practice Sandbox (safe envs), Challenge Mode (real troubleshooting problems), Skill Tracking (demonstrated proficiency), Graduation (celebrate mastery, optionally decrease assistance). Users explicitly choose assistance level — never silently withdraw help.

**Educational topics:** Linux fundamentals, filesystem navigation, absolute/relative paths, permissions, package management, terminal syntax, Bash/Zsh scripting, PowerShell, Git, Python envs, Node envs, dependency management, Docker, system services, networking, troubleshooting, local AI infra, GPU runtimes, general sysadmin.

**Contextual learning opportunities (example pattern to preserve):**

> Sebashian notices user forgot `./` prefix for local `.deb` several times.
> "Impressive commitment to the same mistake."
> Offer brief explanation of repo package names vs local file paths.
> Options: learn, practice, quiz, dismiss, disable similar prompts.
> Must be optional, relevant, minimally disruptive.

**Achievements (approved concepts, award for demonstrated ability, not vanity metrics):**

- Baby Crab — Execute your first terminal command.
- Shell Yeah! — Complete your first successful build.
- Permission Granted — Master Linux file permissions.
- Dependency Survivor — Resolve a dependency conflict independently.
- Claws of Steel — Troubleshoot a failed service.
- Out of Your Shell — Complete a learning path.
- Certified Crustacean — Demonstrate advanced sysadmin skills.

**Character motivation (preserve):** Sebashian fictional tech support is a burden; every lesson brings retirement closer. Use humor to encourage learning. User should feel genuinely accomplished when corrections become rare.

---

## Part 8 — Future platform expansion: Windows (approved, not yet)

Native Windows 10/11 (not just WSL):

- PowerShell integration, PSReadLine compatibility, Windows command correction, Windows Event Log + service monitoring, WinGet/Chocolatey/Scoop, Windows dependency troubleshooting, Windows runtime management, Windows desktop companion, native notifications, production-quality `.exe` installer (Inno Setup/MSIX, registry backup).
- Retain cross-platform architecture where practical (abstract `Context.package_manager()` already handles apt/dnf/pacman/zypper → add `winget`/`choco`).

---

## Part 8.1 — Pocket Crab — Mobile Companion (approved, not yet — design for compatibility)

Pocket Crab is SoftShell's mobile companion application for remote monitoring, notifications, repair approvals, task continuation, and direct communication with the user's selected mascot.

- **Pairing:** Extremely simple QR-code pairing. User runs `softshell pocket pair` on desktop, scans QR in phone app, secure connection established with minimal configuration.
- **Connectivity:** Secure encrypted connectivity. Investigate the easiest suitable connection technology rather than committing prematurely to Tailscale — evaluate Tailscale, WireGuard, WebRTC, encrypted relay, local network mDNS, etc., on criteria of zero-config, NAT traversal, end-to-end encryption, and minimal user friction. Document decision.
- **Features (future):** Receive ShellWatch incident notifications, approve/reject repairs from phone, continue Repository Rescue tasks, chat with selected Crab Crew mascot, view system health, manage quiet hours/muting, secure approval binding identical to desktop.
- **Design constraint:** ShellWatch's incident, notification, and approval interfaces must already accommodate Pocket Crab — expose stable local API (IPC/HTTP on loopback with token auth) that the mobile app can later consume without redesign. Do not implement the full mobile app in M5; preserve the interface contract.

## Part 8.2 — ShellSpeak — Plain-English Command Translations (approved, not yet — design for compatibility)

ShellSpeak provides inline, color-matched, plain-English translations of commands and individual arguments, displayed directly in the terminal alongside or beneath the typed command.

- **Presentation:** Inline, visually tied to the command (e.g., faint/color-matched line under prompt). Does not alter command execution.
- **Scope:** Translate full commands and per-argument glosses (e.g., `tar -xzf` → "extract gzip-compressed archive", `chmod +x` → "make executable").
- **Integration points:** Repair approval screens (explain proposed commands before user approves), Repository Rescue (explain each recovery step), Pocket Crab (show translations on phone), Shell School (core teaching aid), and every `softshell explain` output.
- **Implementation note:** Reuse parser span information (`src/intentshell/parser.py`) and risk/description metadata. Keep rendering separate from correction logic. Respect `professional` intensity (plain factual), `quiet` (no decorative), and experience level (see below).

## Part 8.3 — Experience Levels (approved)

Independent of mascot and sarcasm settings. User selects one of three experience levels, persisted in config:

- **Beginner:** Maximum guidance — verbose explanations, ShellSpeak always on, Training Wheels hints, explicit verification steps in Rescue, gentle tone even in `crabby`.
- **Experienced:** Balanced — concise explanations, ShellSpeak on demand, standard approvals.
- **Expert:** Minimal chrome — terse output, ShellSpeak only via `explain`, no duplicate warnings, fastest path.

Experience level influences default verbosity, whether ShellSpeak auto-renders, how much context repair plans include, and tutorial surfacing — never risk classification or approval requirements.

## Part 8.4 — Universal UX Principle (non-negotiable)

> **Complexity belongs under the hood. No computer science degree should be necessary to use any SoftShell feature.**

Every feature — Rescue, ShellWatch, Pocket Crab, Shell School — must be usable by a motivated non-expert via clear language, sensible defaults, guided setup, and plain-English error messages. Power users get full CLI fidelity and JSON output, but the happy path requires no arcane flags or manual JSON editing.

## Part 8.5 — Visual Branding: ./softshell

- The canonical visual rendering of the product name is **`./softshell`** — with the dot and slash visually distinguished (e.g., dot+slash in accent color, `softshell` in base color) to foreground the origin story.
- Use `./softshell` on the website hero, installer banners, and README header where typographically feasible. Technical identifiers (package name `softshell`, CLI `softshell`/`intent`, import `intentshell`) remain unchanged for compatibility.
- Tagline lockup for origin-story pages: **`./softshell` — with the dot and slash visually distinguished.**
- **Official theme palette (2026-11-20, recommended main — alternative themes allowed, this is the default unless superseded):**
  - Primary coral: `#F54747`
  - Main deep blue: `#1C344F`
  - Accent blue: `#3A90E2`
  - Light blue: `#A8C2E0`
  - Light neutral: `#FFFDED`
  - See `docs/BRAND.md` for usage and `src/intentshell/theme.py` for constants.

## Part 8.6 — Origin Story & Signature Quips

Preserve the original ZipView installation failure caused by the missing `./` prefix as SoftShell's canonical origin story.

- **Website headline:** "Two missing characters. Four angry crabs. One mission."
- **Narrative:** The founder tried `sudo apt install zipview_1.2.2_amd64.deb` with the `.deb` in the current directory; APT looked in the repo, not the cwd. Adding `./` fixed it. The four crabs were born from that frustration.
- **Sebashian origin-story quip (verbatim, must be included):** "Oh, NOW you remember the dot and slash."
- **Sebashian missing-period quip (verbatim, must be included):** "One missing period and suddenly everything is my problem."
- Both quips belong in the `dependency`/`repair_success`/`port_conflict` or `general` pools as appropriate and must respect intensity/profanity/rarity.

## Part 8.7 — Sharing Campaign: Give the Gift of Crabs (approved)

- **Tagline:** "Give the gift of crabs."
- **Description:** "Send a friend (or foe) an unforgettable gift. No comb necessary."
- **Share button copy:** "Give someone crabs."
- **Follow-up line:** "Highly contagious. Technically beneficial."
- **Sebashian sharing reaction (verbatim, must be included):** "You're condemning another crab to this existence? Have you no conscience?"
- This reaction belongs in the sharing/success pools and respects intensity/profanity/rarity.
- The campaign should be light-hearted, clearly consensual (user explicitly clicks share), and never auto-share.

## Part 8.8 — Future Optional Original Audio Identity (approved, not yet)

- **Character-specific notification sounds:** Each crab has a distinct short sound for notifications (e.g., Sebashian tired sigh + mug clink, Crabigail polite chime, Shellvis flamboyant riff, Clawrence gruff grunt).
- **Original comedic sound effects** inspired by terminal bells, computer error tones, keyboard sounds and clicking claws.
- **Configurable:** Volume slider, sound disabling, quiet hours and accessibility controls (respect OS reduced-motion/audio preferences; provide visual alternative).
- **Do not include copyrighted operating system sound assets without appropriate rights.** All sounds must be original or permissively licensed.
- **Preserve "SoftShell: The Sounds of Suffering" as a future promotional concept** — a playful showcase of the audio identity.

M6.2: Installation completion audio concept "You've got crabs!" — deliberately NOT the copyrighted AOL "You've got mail" voice (Tom Labs), but an original playful crab-themed notification (placeholder at src/intentshell/assets/audio/youve_got_crabs.txt + README.md). Configurable/skippable, respects quiet hours.
Do not implement desktop audio playback in M5 beyond configuration plumbing and documentation; preserve for Desktop Command Center.

---

## Part 9 — Master development sequence (Canonical M1–M11 + Post-Release Optional Features)

- **M1 Core engine — implemented & tested.** (`0.1.0` baseline)
- **M2 Validation — implemented & tested.** (`0.2.0-phase2`, 68 tests + 59/59 validation, checkpoint `v0.1.0-baseline` preserved)
- **M3 Identity & personality engine — implemented & tested.** (`0.3.0-phase3`, 4 mascots ≥100 lines, intensities, selection/preview, packs, first-run, 80 tests)
- **M3.1 Personality refinement — implemented & tested.** Ocean vocab + signatures, lifecycle dialogue, rarity/legendary, interactive verification, hash reconciliation.
- **M4 Repository Rescue — implemented & tested.** (`0.4.0`, No repository left behind, scanner/inspector/planner/executor/verifier/journal, CLI scan/plan/run/verify/status/history/export/rollback, 20+ fixtures)
- **M4.1 Phase 4.1 Hardening — implemented & tested.** (`0.4.1`, Artifact integrity, real-world Rescue verification, legendary ≤0.5% rarity, pluggable live-AI probe infrastructure)
- **M5 ShellWatch — implemented & tested.** (`0.5.0-full`, Proactive daemon, discovery, log/HTTP/system watchers, incidents, diagnostics, secure scoped approvals, notifications, Crab Crew monitoring dialogue)
- **M5.1 Pocket Crab interface — interface implemented & tested.** (QR pairing investigation, ShellWatch approval API for mobile, encrypted connectivity evaluation — full mobile app is M8)
- **M5.2 ShellSpeak groundwork — parser-span foundation implemented; full inline ShellSpeak scheduled in M7.**
- **M6 Desktop Command Center, Animated Companions & Stabilization — ACTIVE (`v0.6.10`), awaiting explicit Founder approval.** (PySide6 Command Center + Tk fallback, Crab Shack 8-step onboarding, 5-crab Crew + 5 intensities, illustrated artwork slots with zero fake initials or emoji, native `QtCompanionWindow`, 4-leg planted-foot Scuttle entrance + 5 character arrival gestures + rare `0.1%` Caffeinated Crustacean blooper, permanent interpreter resolution & reversible workaround migration. **M6 is NOT complete until explicit Founder approval.**)
- **M7 ShellSpeak and Shell School — approved, STRICTLY ON HOLD pending Founder approval of M6.**
- **M8 Pocket Crab — approved, on hold after M7.**
- **M9 Native Windows — approved, on hold after M8.**
- **M10 Native macOS — approved, on hold after M9.**
- **M11 Cross-platform validation, edition packaging & public release — approved, on hold after M10.**
- **Optional Post-Release Features (NOT M7, non-blocking):** **ShellGlow** (hardware keyboard RGB / OpenRGB reactive lighting), **Sounds of Suffering / Game Show Mode** (original comedic audio identity), and **Hall of Shame / Fame** (voluntary sanitized Crab Dependency Index).

Milestones may be subdivided. M7–M11 remain strictly on hold until explicit Founder approval of M6. Preserve later requirements verbatim.

---

## Part 10 — Outstanding technical obligations

Track (do not treat as solved):

- Real inference testing against an actual configured local AI endpoint (when available) — **explicitly open.**
- Bash pre-execution interception limitations (opt-in extdebug prototype documented).
- Safe access to useful error output without breaking interactive apps (no stderr capture; see LIMITATIONS.md).
- Heuristic shell parser limitations.
- Zsh widget compatibility.
- Expanded learning templates.
- Privacy/security regression testing.
- Hash reconciliation must use canonical `sha256sum dist/*.deb dist/*.zip`.

Protect existing functionality and performance. Hash reconciliation must now produce a single authoritative `dist/SHA256SUMS` after final artifact generation, with docs referencing it rather than embedding circular hashes.

---

## Part 11 — Governance for future sessions

- This bible must be copied verbatim into `dist/` builds.
- No future prompt may override the slogans, mascots, or the rule that competence is mandatory and sarcasm is configurable.
- The four mascot names, origins, appearances, and motivations are locked.
- Personality never overrides `risk`, `corrected →`, or approval requirement.
- The comedic frame (mascots want to be uninstalled by teaching you) is approved; it does not authorize withholding help, encouraging unsafe behavior, or personal attacks.
- All example dialogue in this bible must be present in shipped libraries (plus expansions).

---

### Part 8.9 — Terminal Entrance (approved, M6.2)
Optional animated ANSI/Unicode pixel-art nautical scene on shell startup: palm trees, rocks, wave line, selected mascot scuttles into view with contextual greeting. Requirements: 4 mascot-specific greeting sets + 5% rare alternates, short (~0.6s) animation skippable via Ctrl+C, configurable (disabled by default `entrance.enabled=false`), gated by isatty + SOFTSHELL_NO_ENTRANCE env + config, disabled in noninteractive/CI, backgrounded so startup penalty <2ms (sourcing wrapper 2.2ms measured), never breaks shell on failure. Implementation: src/intentshell/entrance.py + shell/intentshell.bash/.zsh backgrounded launcher via /usr/bin/python3.

### Part 8.10 — Sensible Navigation (approved, M6.2)
Shell `cd` convenience: `cd ...` → 2 parents (../../), each extra dot adds one parent (`....` → ../../..), excessive dots stop at / without error. Literal directory precedence: `mkdir ...` then `cd ...` enters the literal dir. Applies only to `cd` with dot-only argument; stays in active shell via builtin wrapper (not subprocess). Implementation: shell/intentshell.bash/.zsh `cd() {}` function with builtin dispatch.

### Part 8.11 — The Crab Shack & Unhandled Errors (approved, M6.2)
First-run wizard renamed "The Crab Shack" — playful mascot selection/onboarding hub. Unhandled-errors optional prompt "Do you need a crab?" (analyzer Action.CRAB_PROMPT, cfg.crab_prompt false default, SAFE diagnostic `softshell explain "line"`), shell handler offers [Enter] for help / [Esc] dismiss. Config: crab_shack + crab_prompt fields.

### Part 8.12 — Version Display (approved, M6.2)
`softshell --version` / `intent --version` must display actual release version matching pyproject.toml.__version__ and tag; fixed 0.4.1/0.6.1 mismatch.

### Part 8.13 — Scuttle Locomotion, Character Arrival Gestures & The Caffeinated Crustacean (approved, M6.8–M6.9)
Normal animated terminal entrances use four-leg alternating diagonal planted-foot crab locomotion (`0 px` sand slip, lifted return legs, constant gait frequency decoupled from total entrance duration), settling with all four feet planted, a character-specific arrival gesture (coffee sipping exclusive to Sebashian; pearl/spectacles poise for Crabigail, rockstar encore flourish for Shellvis, reading-glasses nudge for Clawrence, warm welcome wave for Shelly), and then the greeting. Sebashian's historical `v0.6.6` (`5f8c3c0`) synchronized 5-leg jitter is preserved as a rare `0.1%` (`1 in 1,000`) **The Caffeinated Crustacean** blooper entrance on eligible animated Sebashian launches (or deterministically via `softshell entrance preview --blooper`), displaying clearly-labeled `🎭` fictional theatrical status lines (`[WARNING] Caffeine saturation: 317%`, `[WARNING] Locomotion driver unstable`, `[INFO] Switching to emergency scuttle protocol`, lore `JRE = Java: Excessive. Running: Erratic. Environment: Hostile.`), Sebashian's coffee sip, `"I'll switch to decaf when you switch to competent."`, and unlocking the **Grounds for Concern** achievement (*"Witness Sebashian experience a Java runtime error."*) on real runtime triggers while keeping preview mode side-effect-free.

*End of Product Bible v0.6.10 (M6 stabilization & verification checkpoint; M6 awaits explicit Founder approval; M7 = ShellSpeak & Shell School remains strictly on hold; ShellGlow, Sounds of Suffering, and Hall of Shame are optional post-release features, NOT M7). If you are a future agent reading this, you are now inducted. Keep the crabs employed — until the user no longer needs them. Then let them go.*
