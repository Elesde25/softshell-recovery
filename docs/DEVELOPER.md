# IntentShell — Developer Guide

## Architecture

### Three intelligence layers

1. **Deterministic rules** — instant, no AI. ~20 rules in `src/intentshell/rules/` covering path, typo, permissions, package, interpreter, archive, git, node, compat, post-error (port conflicts, sudo, disk, deps).
2. **Contextual inspection** — read-only local state gathered per invocation (`src/intentshell/context.py`): cwd files, PATH executables, OS/package manager, git, ports (`ss`/`lsof`/`/proc`), project type, file ownership/permissions, mounts, disk usage, process info.
3. **Local AI reasoning** — optional, only on failure/natural-language; OpenAI-compatible + Ollama providers in `src/intentshell/ai/providers.py`; structured JSON responses, independent risk reassessment, secret redaction.

### Shell integration (validated with pty experiments)

| Shell | Pre-execution | Post-error | Natural language |
|---|---|---|---|
| **Bash** | `command_not_found_handle` (unknown commands: typos, missing `./`, local bins) | `DEBUG` trap (captures `BASH_COMMAND`) + `PROMPT_COMMAND` (fires after, has exit code) | `ai` shell function → `intent ai` |
| **Zsh** | `zle` `accept-line` widget (full pre-execution with zero prompt breakage) | `precmd` via `add-zsh-hook` | same `ai` function |

Key finding: `bind -x` + `eval` on Enter **breaks** `PROMPT_COMMAND` and freezes dynamic prompts (starship/powerline). Bash therefore does **not** use Enter interception by default; true pre-execution is limited to command-not-found cases. Zsh's widget has no such limitation.

### Module layout

```
src/intentshell/
  config.py      TOML config + XDG paths + env overrides
  parser.py      heuristic shell tokenizer + LineEditor (surgical span edits)
  context.py     local inspection (files, PATH, ports, git, mounts, disk)
  risk.py        SAFE/LOW/MEDIUM/HIGH/DESTRUCTIVE classification
  terminal.py    stderr notices, one-key approval, confirmation
  audit.py       JSONL audit log with rotation
  learning.py    SQLite: corrections, learned_rules, meta + template generalization
  analyzer.py    orchestration: learned → deterministic → AI → autonomy decision
  nl.py          natural-language patterns + AI fallback
  rules/         deterministic rule modules (self-register on import)
  ai/providers.py OpenAI-compatible + Ollama; validation + redaction
  cli.py         `intent` management CLI + internal `intent analyze` contract
shell/
  intentshell.bash   Bash integration (CNFH + DEBUG/PROMPT_COMMAND)
  intentshell.zsh    Zsh integration (zle widget + precmd)
  setup-shell.sh     idempotent hook installer (with backup)
  teardown-shell.sh  hook remover
packaging/
  build-deb.sh   .deb builder
  build-zip.sh   source ZIP builder
```

### Data flow

On Enter (Bash/Zsh) or after failure:
```
shell hook captures command line
  → PYTHONPATH=... python3 -m intentshell analyze --mode pre|post --rc N -- "$cmd"
    → load_config(), Context(cwd)
    → learned rule match? → correction
    → deterministic rules (iter_rules(mode)) → best by confidence
    → AI fallback (only if enabled && no high-conf hit && post/nl)
    → decide_action() via autonomy + category policy + risk
    → emits JSON on stdout (or nothing)
  ← shell parses JSON, shows one-key UI on /dev/tty, handles auto/suggest/explain
  ← on approval: eval corrected command, history -s, learning.mark_success + learn_from_approval
```

The `intent analyze` contract: **stdout is JSON or empty**; human output is on stderr (or `/dev/tty`). This keeps the shell integration machine-readable.

---

## Adding a correction rule

Create `src/intentshell/rules/myrule.py`:

```python
from ..parser import LineEditor
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register

@register
class MyRule(Rule):
    id = "my-rule"           # unique, used in history/learned_rules
    category = "path"        # see CATEGORIES in config.py
    modes = ("pre", "post")  # when this rule runs

    def find(self, ac: AnalysisContext) -> Correction | None:
        seg = ac.parsed.first
        if seg is None or seg.command != "mycommand":
            return None
        if not ac.ctx.is_file("something"):
            return None
        editor = LineEditor(ac.parsed)
        editor.replace(seg.command_token, "correct-command")
        return Correction(
            corrected=editor.build(),
            explanation="Explanation shown to user.",
            confidence=0.9,          # 0.0–1.0
            risk=Risk.SAFE,          # SAFE/LOW/MEDIUM/HIGH/DESTRUCTIVE
            category=self.category,
            rule_id=self.id,
        )
```

Then import it in `src/intentshell/rules/__init__.py`:

```python
from . import myrule  # noqa: F401
```

Never produce `DESTRUCTIVE` corrections — the analyzer rejects them. Use `LineEditor` span edits, not string replacement.

---

## Adding an AI provider

Subclass `AIProvider` in `src/intentshell/ai/providers.py`:

```python
class MyProvider(AIProvider):
    name = "myprovider"
    def complete(self, system: str, user: str) -> str | None:
        # POST to your endpoint, return raw completion text
        ...
```

Register it in `_PROVIDER_CLASSES` and add a preset to `PROVIDER_PRESETS`.

---

## Config

Config lives at `~/.config/intentshell/config.toml` (XDG). See `config.py` for full schema. Key knobs:

- `autonomy`: `observe` / `suggest` / `smart` / `custom`
- `permissions.<category>`: `auto` / `ask` / `deny`
- `smart_confidence_threshold` (default 0.85)
- `preexec`, `posterror`, `nl_fallback`, `learning_enabled`, `audit_enabled`, `quiet`, `colors`, `verbosity`
- `[ai]`: `enabled`, `provider`, `base_url`, `model`, `api_key_env`, `timeout`, `max_tokens`, `temperature`

Env overrides: `INTENTSHELL_DISABLE`, `INTENTSHELL_AUTONOMY`, `INTENTSHELL_QUIET`, `INTENTSHELL_AI_ENABLED`, etc.

---

## Tests

```bash
pip install -e .[dev]  # or: pip install pytest
pytest                          # unit tests (parser, risk, rules, learning, NL, AI, analyzer, config)
pytest -k integration           # shell integration (pty: bash/zsh)
pytest -k "not integration"     # skip pty tests (fast)
```

Integration tests spawn real Bash/Zsh via `pty` and assert hooks don't break aliases, history, pipes, redirects, interactive programs, or `PROMPT_COMMAND`. AI tests mock the HTTP layer; no network required.

---

## Building artifacts

```bash
./packaging/build-deb.sh 0.1.0        # -> dist/intentshell_0.1.0_all.deb
./packaging/build-zip.sh 0.1.0        # -> dist/intentshell-0.1.0-source.zip
```

The .deb installs to `/usr/share/intentshell` + `/usr/bin/intent` and runs `postinst` to hook the installing user's `~/.bashrc`/`~/.zshrc` (with timestamped backups). Uninstall via `sudo apt remove intentshell` or `intent uninstall`.

---

## Known limitations

- Bash pre-execution is command-not-found only (true Enter interception breaks dynamic prompts; available as opt-in if desired).
- Parser is a heuristic tokenizer, not a full Bash grammar (no brace expansion awareness, etc.).
- Post-error diagnosis re-derives causes from context + read-only diagnostics — no stderr capture (which would break interactive programs).
- Zsh widget binds Enter; users with custom Enter widgets should set `preexec=false` or adjust `~/.zshrc`.

See `docs/TRACKER.md` for the full up-to-date status.

