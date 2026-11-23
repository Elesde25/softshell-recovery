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

`pyproject.toml` defines **no `[dev]` optional-dependency extra**. Use the pinned Python 3.11 test environment and helper script instead of relying on an incomplete `pip install -e .[dev]`:

```bash
scripts/setup-test-env.sh              # creates/reuses .venv, installs requirements-test.lock + editable project
scripts/setup-test-env.sh --test       # setup, then run full pytest suite
# Equivalent explicit run:
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts=''
```

The helper modifies only `.venv` under the repository. It does not modify system Python and does not run sudo/apt. The lock captures the verified Python 3.11.2 dependency set; regenerate it deliberately when changing the supported test interpreter or dependency versions.

Test prerequisites and why each is needed:

| Requirement | Needed by | If missing |
| --- | --- | --- |
| `pytest` | entire suite | collection fails |
| `Pillow` | `test_m611_artwork_and_companion.py`, `test_m610_hardening.py` | collection error |
| `numpy` | `test_m611_artwork_and_companion.py` | collection error |
| `scipy` | `scripts/extract_crab_crew_assets.py` (imported by the artwork audit) | collection error |
| `PySide6` | Qt desktop / companion tests | import error at collection |
| `tkinter` (`python3-tk`) | `desktop/companion.py`, Tk fallback | `ModuleNotFoundError`; install `sudo apt install python3-tk` |
| System OpenGL/EGL/xkbcommon/D-Bus libs | any `PySide6.QtWidgets` import | `ImportError: libGL.so.1: cannot open shared object file`; install `libgl1 libegl1 libxkbcommon0 libdbus-1-3` |
| `zsh` | `test_integration.py`, `test_interpreter_resolution.py`, Phase 2 perf check | tests **skip** and the Phase 2 check is not registered |
| `docker` on `PATH` | Phase 2 typo check | check is recorded as a skip note (count unchanged) |
| Shell hook in `~/.bashrc` | `test_m61_hardening.py::test_cli_status_without_tkinter` | `doctor` reports a missing hook and the test fails |

Run the suites:

```bash
pytest                          # full suite (record exact current collected count; it changes as tests are added)
pytest -k integration           # shell integration (pty: requires bash AND zsh)
pytest -k "not integration"     # skip pty tests (fast)

# Desktop / Qt suites must run headless without a display:
QT_QPA_PLATFORM=offscreen pytest

# On a host with no GL/EGL libraries, Qt also needs shims on LD_LIBRARY_PATH.
# These are synthetic stubs: they let Qt import, they do NOT render anything.
# Never cite such a run as GUI validation.
LD_LIBRARY_PATH=/tmp/shim QT_QPA_PLATFORM=offscreen pytest

# Phase 2 validation (writes docs/VALIDATION_REPORT.md; commit or discard afterwards)
PYTHONPATH=src python3 tests/phase2_validation.py
```

Integration tests spawn real Bash/Zsh via `pty` and assert hooks don't break aliases, history, pipes, redirects, interactive programs, or `PROMPT_COMMAND`. AI tests mock the HTTP layer; no network required.

**GUI toolkit detection (M6.13).** `intentshell/desktop/gui_deps.py` probes PySide6 and Tkinter and separates three states, because the fixes differ:

| State | Reported as | Fix |
| --- | --- | --- |
| `pyside6` | `✓ GUI toolkit: PySide6 <ver>` | none |
| Import fails on `libGL.so.1` etc. | `⚠ PySide6 present but libGL.so.1 is missing` | `sudo apt install libgl1 libegl1 libxkbcommon0 libdbus-1-3` |
| No PySide6 module | `⚠ PySide6 not installed — no Command Center` | `sudo apt install python3-pyside6.qtwidgets` or `pip install PySide6` |

Do not collapse these into one message: telling a user to `pip install PySide6` when the module is present and a system library is missing sends them down the wrong path.

**Launch policy.** `desktop/app.py` will use the Tk fallback when PySide6 is unusable, but it always explains why first and never claims parity — the Tk UI has no Command Center and no floating companion. `--toolkit qt` exits 1 with instructions rather than downgrading silently. If you change fallback behaviour, keep the stderr explanation; a test asserts it exists.

**Shutdown contract.** `MainWindow.shutdown()` must be idempotent and must stop *every* owned `QTimer` before tearing down panels or signals. `_watch_bridge_timer` was previously leaked. `run()` goes through `_exec_clean()`, which maps Ctrl-C to exit 130 and still runs teardown; do not call `app.exec()` directly.

**Reading the counts.** Collected ≠ passed, and Phase 2's check total depends on the host: it reports **58 checks without Zsh** and **59 with Zsh**. See [Test-count scope](TRACKER.md#test-count-scope-measured-2026-11-21) for measured figures, skip reasons, and the environment conditions they require. A run that passes without Zsh, Docker, or real Tk did not exercise those paths.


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

