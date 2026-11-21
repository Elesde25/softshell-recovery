# SoftShell — Intelligent, Self-Healing Linux Shell

> **Hard commands. Soft landing.**  
> *Terminal problems making you crabby? SoftShell understands intent and fixes it for you.*

SoftShell (formerly IntentShell — same engine, new shell) is an AI-enhanced extension for Bash and Zsh that understands what you intended, automatically corrects common mistakes, diagnoses failures, and safely resolves problems — transparently inside your existing terminal.

It is **not a chatbot in a terminal**. It is your normal shell, made more forgiving, intuitive, and intelligent without sacrificing its power. The name changed in 0.2.0; the CLI still answers to `intent` and the new `softshell` alias.

---

## What it does

**Automatic correction** before you even see an error:

```bash
$ sudo apt install zipview.deb          # missing ./
⚡ SoftShell: Local package detected.
   Corrected → sudo apt install ./zipview.deb
   [Enter] to apply · [n] to ignore

$ ./install.sh                          # not executable
⚡ SoftShell: Script lacks execute permission.
   Corrected → chmod u+x ./install.sh && ./install.sh

$ gti status                            # typo
⚡ SoftShell: Command 'gti' not found; did you mean 'git'?
   Corrected → git status
```

**Error recovery** after a failure — with real investigation, not generic advice:

```bash
$ npm run playtest
Error: EADDRINUSE: address already in use :::5678

⚡ SoftShell: Port 5678 is occupied by n8n (PID 1622013)
   Corrected → kill 1622013
   Risk: high  [Enter] to apply · [n] to investigate
```

Other corrections include: spaces in paths, wrong caps, missing parent dirs, `python` → `python3`, archive commands, package manager syntax, Git typos, wrong directory, Windows commands on Linux, and more — with an extensible rule system for hundreds more.

**Natural language** when you don't know the command:

```bash
ai install that deb file
ai find what is using port 5678
ai extract all zip files in this directory
ai undo the last git commit but keep my changes
```

**Adaptive learning**: approve a fix once, and SoftShell remembers it for next time (stored locally in SQLite; inspect with `intent rules`).

---

## Installation

### Ubuntu / Debian — .deb (recommended)

```bash
sudo apt install ./softshell_0.2.0_all.deb
# or legacy name still works: ./intentshell_0.2.0_all.deb
# Restart your shell or: source ~/.bashrc
intent status   # or: softshell status
intent doctor
```

### From source ZIP / repo

```bash
unzip softshell-0.2.0-source.zip && cd intentshell   # zip still extracts to intentshell/ for now
./install.sh                # system: /usr/local (needs sudo for /usr/local)
./install.sh --user         # per-user: ~/.local
source ~/.bashrc
intent status
```

The installer **backs up** your `~/.bashrc` and `~/.zshrc` before modifying them and adds a guarded block:

```bash
# IntentShell >>>   (now SoftShell >>> in fresh installs; both recognised)
... hooks ...
# IntentShell <<<
```

To remove: `intent uninstall` / `softshell uninstall` (or `sudo apt remove softshell`) — your original files are restored from backup. Legacy `intentshell` package is transitional.

---

## Usage

| Command | What it does |
|---|---|
| `intent status` / `softshell status` | Show status, config file, AI, learned rules |
| `intent enable` / `disable` | Enable/disable for this user |
| `intent config --list` | Show all settings |
| `intent config --set autonomy=smart` | Change a setting (`observe`/`suggest`/`smart`/`custom`) |
| `intent history` | Correction history |
| `intent rules` | Inspect/manage learned rules |
| `intent doctor` | Health checks |
| `intent model --provider ollama` | Configure local AI (see [AI Setup](docs/AI_SETUP.md)) |
| `intent stats` | Learning statistics |
| `intent explain "gti status"` | Preview what would happen |
| `intent mascot list|set|preview` | Crab Crew (5 crabs) — see above |
| `intent personality set|profanity|preset` | Sarcasm & consent (see Crab Crew) |
| `ai <natural language>` | Translate natural language to a command |

**One-key approval**: when a correction is suggested, press **Enter** (or `y`/`1`) to apply, **Esc**/**n**/**q** to ignore. No typing needed.

**Temporarily disable** for one session: `INTENTSHELL_DISABLE=1 bash` or run `intent-off` / `intent-on` inside the shell. For a full disable: `intent disable`.

---

## Autonomy modes

- **Observe** — explain errors, never modify anything.
- **Suggest** — show corrections, one-key approval.
- **Smart** (default) — auto-apply safe, high-confidence fixes; ask for anything consequential.
- **Custom** — per-category `auto`/`ask`/`deny` for `path`, `typo`, `permissions`, `package`, `process`, etc.

Configure via `intent config --set` or edit `~/.config/intentshell/config.toml` (or `~/.config/softshell/config.toml` — XDG, both checked):

```toml
autonomy = "smart"
smart_confidence_threshold = 0.85

[permissions]
path = "auto"
typo = "auto"
permissions = "auto"
package = "ask"
process = "ask"
```

Never bypasses `sudo` authentication. Requires explicit approval for destructive operations, privilege escalation beyond your request, disk partitioning, etc. Never retries operations that may have partially succeeded.

---

## Local AI (optional)

SoftShell works fully without AI — all core corrections are deterministic. When a deterministic rule can't help, it can consult a **local** model:

- Ollama, LM Studio, llama.cpp server, Lemonade, or any OpenAI-compatible endpoint

```bash
intent model --provider ollama
intent model --status   # ping the server
intent model --test     # send a test diagnosis
```

See [docs/AI_SETUP.md](docs/AI_SETUP.md) for endpoint, API key, timeout, and context-limit settings.

AI output is treated as **untrusted**: proposed commands are validated and re-assessed for risk; secrets and home paths are redacted before sending.

---

## How it works (technical)

- **Bash**: `command_not_found_handle` (pre-execution for unknown commands) + `DEBUG` trap + `PROMPT_COMMAND` (post-error), chained without clobbering your existing hooks.
- **Zsh**: `zle` `accept-line` widget (pre) + `precmd` via `add-zsh-hook`.
- **Three intelligence layers**: deterministic rules → contextual inspection (files, PATH, ports, git, OS, permissions, etc.) → local AI reasoning.
- **SQLite learning** in `~/.local/share/intentshell/learning.db` — conservative template generalization.
- **Stdlib-only Python** (`tomllib`, `sqlite3`, `urllib`) — no pip dependencies, works offline.

Full architecture and how to add rules/providers: see [docs/DEVELOPER.md](docs/DEVELOPER.md).

---

## The Crab Crew — Personality & Consent (M6.4)

SoftShell's **5 crabs** greet you in **The Crab Shack** (first-run onboarding) — mascot + personality are among your very first choices. **Default: Sebashian + Crabby, profanity off.** Change anytime without affecting technical capabilities: personality is rendering-only; risk, corrections, approvals never change.

> *Whether your treatment improves or deteriorates from here is entirely up to you. Season to taste.*  
> *Competence is mandatory. Sarcasm is configurable. Independence is the goal.*

| Mascot | Role | Vibe |
|---|---|---|
| **Sebashian** | Chief Shell Officer | Burned-out sysadmin, dry, secretly cares |
| **Crabigail** | The Perfectionist | Devastatingly polite, quietly judgmental |
| **Shellvis** | The Rockstar | Pompadour, theatrical — your build is his stage |
| **Clawrence** | The Unix Veteran | 40 years computing, gruff mentoring |
| **Shelly** | Chief Encouragement Officer | Warm, patient, cheerful — ideal for beginners & Shell School 💛 |

**5 intensities** (profanity is independent, explicitly opt-in only):

| Level | Tone |
|---|---|
| `sweet_supportive` | Genuinely encouraging, patient, nurturing |
| `professional` | Clean, respectful, no sarcasm |
| `crabby` | Dry remarks — **default** |
| `extra_salty` | Frequent sarcasm |
| `unhinged_crustacean` | Maximum crustacean |

```bash
softshell mascot list                          # see all 5
softshell mascot set shelly                   # aliases: seb, abby, vis, claw, shel
softshell mascot preview shelly --intensity sweet_supportive
softshell personality set crabby              # sweet_supportive|professional|crabby|extra_salty|unhinged_crustacean
softshell personality profanity enable        # independent opt-in only (default off)
softshell personality preset family           # → Shelly + sweet_supportive + no profanity (family-friendly)
softshell config --get mascot
```

The Crab Shack shows **interactive dialogue previews** before you pick. Guardrail: humor never targets protected characteristics, genuine hardship, disabilities, or vulnerabilities — it targets **technical mistakes & situations**. Serious incidents prioritize clear assistance over comedy.

### Meet the Crab Crew & the brand story

**Hard commands. Soft landing. Shell shock making you crabby? We fix that.**

- **Sebashian** — *The Burned-Out Sysadmin* — Red crab, black hoodie, coffee mug, exhausted. Secretly cares.
- **Crabigail** — *The Passive-Aggressive Perfectionist* — Cat-eye glasses, immaculate, devastatingly polite.
- **Shellvis** — *The Overconfident Rockstar* — Pompadour, sunglasses, sold-out builds.
- **Clawrence** — *The Ancient Unix Veteran* — Gray mustache, reading glasses, cardigan, 40 years computing.
- **Shelly** — *Chief Encouragement Officer* — Warm **peach/coral** cardigan, **turquoise shell**, cat-eye **glasses**, little **flower** — nurturing, patient, ideal for **Shell School** & beginners.

All support all intensities. **Competence is mandatory. Sarcasm is configurable.**

### Slogans (interchangeable)

> **Hard commands. Soft landing.**
> **Shell shock making you crabby? We fix that.**
> **Mistakes shouldn't make you feel small. Just fix them.**

> **You've got crabs!** — SoftShell install audio (original, not copyrighted)

Brand marks: **Made in America** 🇺🇸 · **100% genuine artificial crustacean** · **Sustainably sourced sarcasm** ♻️ · **Hard commands. Soft landing.** · **Scuttle in Style** (*in-place ANSI half-block pixel-art terminal entrance with palm trees, rocks, surf & all 5 mascots scuttling sideways — optional, off by default to preserve <2ms startup; preview via `softshell entrance preview --duration 1.5` or opt in via `softshell entrance enable`*) — **Report Crab to HR** (*Crabigail HR — all 5 crabs on payroll*) · Built-in **Easter eggs** (*helpdesk / cybersecurity / rare successes / theatrical pseudo-human-dependency fixes: rendering-only text animations like `sudo apt reinstall common-sense`, `sudo apt upgrade intelligence`, etc. — never executed, never target real identity*) · **Rare animations** (*Crab overheating: you may resume using your crab when it returns to a safe temp — red + steam, assistance uninterrupted*) · **Profanity independent opt-in** — five levels including **Sweet & Supportive** (no sarcasm, ideal for family/shared classrooms) · **Family preset** (`softshell personality preset family` → Shelly + sweet + profanity off).

> **Whether your treatment improves or deteriorates from here is entirely up to you. Season to taste.** — The Crab Shack

See `docs/PRODUCT_BIBLE.md` and `docs/AI_SETUP.md`.

## What's next (approved roadmap)

- **M6 (Active — awaiting Founder sign-off):** Native PySide6 Desktop Command Center, 12-State Floating Desktop Companion, Forensic-Audited Crab Crew Artwork Slots (`20/20` core PNGs + procedural 12-state engine), Scuttle in Style 4-leg locomotion + 5 arrival gestures + rare `0.1%` Caffeinated Crustacean blooper, and permanent interpreter resolution (`v0.6.11`).
- **M7 (On hold pending M6 approval):** **ShellSpeak** (inline plain-English command & argument translations) and **Shell School** (*Come out of your shell* personalized terminal education).
- **M8–M11 (Approved, queued after M7):** **M8 Pocket Crab** (mobile companion & QR-paired scoped approvals) → **M9 Native Windows** → **M10 Native macOS** → **M11 Cross-platform validation, edition packaging & public release**.
- **Optional Post-Release Features (NOT M7, non-blocking):** **ShellGlow** (OpenRGB keyboard lighting), **Sounds of Suffering** (original comedic audio / Game Show Mode), and **Hall of Shame** (opt-in sanitized Crab Dependency Index). See [docs/ROADMAP.md](docs/ROADMAP.md).

---

## Scuttle in Style locomotion, arrival gestures & The Caffeinated Crustacean (`v0.6.8` – `v0.6.9`)

- **Alternating planted-foot crab locomotion (`v0.6.8`)**: replaces simultaneous leg sweeping with four distinct 8-connected walking legs (two per side) alternating in diagonal pairs through `plant → push → lift → reach`. Planted feet lock to world-space sand columns (`0 px` slip) while the torso advances, returning swing legs visibly lift clear of the sand, stride length is synchronized with horizontal travel speed, and gait frequency remains constant regardless of configured entrance duration.
- **Character-specific arrival choreography (`v0.6.9`)**: finishes with all four feet planted, a mascot-specific arrival gesture — Sebashian's coffee sip (`coffee_sip`), Crabigail's pearl & cat-eye poise (`pearl_poise`), Shellvis's twin-claw encore flourish (`encore_flourish`), Clawrence's reading-glasses nudge (`glasses_adjust`), and Shelly's warm welcome wave (`welcome_wave`) — and then the greeting.
- **The Caffeinated Crustacean (`v0.6.9`)**: preserves the historical `v0.6.6` (`5f8c3c0`) synchronized 5-leg windshield-wiper jitter as a rare `0.1%` (`1 in 1,000`) blooper entrance on eligible animated Sebashian launches (or deterministically via `softshell entrance preview --blooper`), complete with clearly-labeled `🎭` fictional JRE status lines (`JRE = Java: Excessive. Running: Erratic. Environment: Hostile.`), Sebashian's restorative coffee sip, `"I'll switch to decaf when you switch to competent."`, and the **Grounds for Concern** Easter-egg achievement (*"Witness Sebashian experience a Java runtime error."*).

---

## Interpreter resolution & upgrading (`v0.6.7`)

- **Debian `.deb` packages** (`/usr/share/softshell/src`) pin strictly to validated system Python (`/usr/bin/python3 >= 3.9`) with `PYTHONPATH` scoped exclusively to SoftShell's own invocations — Homebrew Python, Conda environments, and active project virtual environments in `PATH` are never hijacked or polluted.
- **Virtualenv & source installs** (`./install.sh`) record and validate the installation-specific interpreter (`<share>/.python_interpreter`) and expose both `softshell` and `intent`. Advanced overrides via `SOFTSHELL_PYTHON=/path/to/python3` are validated before use and never silently fall back to an incompatible runtime.
- **Safe migration from temporary workarounds**: `softshell doctor` (and `.deb` upgrade `postinst`) automatically detects temporary user-level wrappers (`~/.local/bin/softshell`, `~/.local/bin/intent`) or custom `__intentshell_python()` / `PYTHONPATH` overrides in `~/.bashrc` and `~/.zshrc`, providing non-destructive cleanup instructions or backup-verified retirement via `softshell doctor --migrate-workarounds` while preserving all existing user configuration and custom comments.

---

## Safety & privacy

- AI-generated commands are validated; destructive proposals are rejected.
- Shell integration never uses fragile `eval` on raw user input beyond executing the *corrected* command you approved.
- Secrets (`OPENAI_API_KEY`, tokens, passwords) and home paths are redacted before any model submission.
- All events are audited to `~/.local/share/intentshell/audit.log` (size-rotated).
- No network requests except to your configured AI endpoint.

---

## Documentation

- [M6 recovery and acceptance](docs/M6_RECOVERY_AND_ACCEPTANCE.md)
- [Platform and edition plans](docs/PLATFORMS_AND_EDITIONS.md)
- [Brand palette](docs/BRAND.md) and [Crab Crew art direction](docs/CRAB_CREW.md)
- [Notion synchronization changelog](docs/NOTION_SYNC_CHANGELOG.md)

- [Validation Report](docs/VALIDATION_REPORT.md) — Phase 2 rigorous checks (59/59).
- [Technical Limitations](docs/LIMITATIONS.md) — honest, validated limits.
- [Roadmap](docs/ROADMAP.md) — SoftShell future (personality, rescue, Windows).
- [AI Setup](docs/AI_SETUP.md) — local model setup.
- [Developer Guide](docs/DEVELOPER.md) — architecture, adding rules/providers, tests.
- [Implementation Tracker](docs/TRACKER.md) — what was built per phase.

---

## License

MIT — see `LICENSE` in the source ZIP.

