# SoftShell — Technical Limitations (honest, validated 2026-11-20)

This document states what SoftShell **cannot** do, why, and what the consequences are. Updated for Phase 4 Rescue; all claims checked via pty, analyzer tests, and live shells.

---

## 1. Bash pre-execution is command-not-found only (by default)

**What:** On Bash, automatic pre-execution corrections apply only when the shell would otherwise say `command not found`. That covers typos (`gti → git`), missing `./` (`hello.sh → ./hello.sh`), local `node_modules/.bin` bins (`devvit → node_modules/.bin/devvit`), `python → python3`, and Windows `dir → ls`. It does **not** cover argument-level mistakes like `sudo apt install foo.deb` when `foo.deb` exists locally.

**Why:** Bash has no official pre-execution hook. True interception requires either `bind -x` + `eval` on Enter (tested — breaks `PROMPT_COMMAND` and freezes starship/powerline) or `DEBUG` + `extdebug` preexec (tested — works, but bash-preexec adds overhead and has edge cases with completions, prompt commands, and subshells). The project validated both and chose reliability: CNFH for pre, `DEBUG`+`PROMPT_COMMAND` for post.

**Consequence:** Argument corrections (deb `./` prefix, parent `mkdir -p`, archive `tar -xzf`, case mismatch) are offered **post-error** as one-key approvals after the original fails, not before it runs. Once `sudo apt install foo.deb` fails to find the file in the repo, SoftShell immediately offers `sudo apt install ./foo.deb` with `Risk: safe`.

**Future:** An opt-in `bash_preexec = true` (DEBUG+extdebug, non-zero return skips original without re-execution) was prototyped and confirmed to skip `echo SHOULD_SKIP` without printing it. It will be offered as `intent config --set preexec_bash_intercept=true` in a later release, default off.

---

## 2. No stderr capture (by design)

**What:** SoftShell never captures `stderr`. Post-error diagnosis re-derives causes from read-only local state (cwd files, PATH, OS/PM, git, ports via `ss`/`lsof`/`/proc`, mounts, disk, project markers) and from the command line + exit code alone.

**Why investigated:** We tested `exec 2> >(tee /tmp/log)` and process-substitution wrappers. They break interactive programs (`vim`, `less`, `man`, `ssh`, `htop`, `watch tail -f`, `fzf`) and pipelines, add fork overhead per command, and interfere with redirects (`2>`, `&>`, `|&`). The Bash manual warns that redirecting the shell's own stderr inside hooks leaks into child processes.

**Consequence:** Port conflicts are found via `port_owner()` (not by parsing `EADDRINUSE` text), disk full via `df`/`statvfs`, missing deps via `cwd_files()`, etc. On truly novel failures (e.g., a custom app's unique log line), SoftShell will show no correction unless AI is enabled — but it will never corrupt the interactive session.

---

## 3. Parser is heuristic, not a full Bash grammar

**What:** `src/intentshell/parser.py` is a quote/escape-aware tokenizer that splits on `&&`/`||`/`|`/`;`/`&` and captures redirects, `VAR=value` prefixes, and `sudo` flags. It does **not** understand brace expansion (`{a,b}`), `case`/`for`/`while` bodies, function definitions `foo() { … }`, or arithmetic `$((…))` internals beyond balanced `$()`/`$(( ))` consumption.

**Consequence:** Corrections inside `eval "…"` strings, `case` branches, or nested `$(…)` expansions are not rewritten. Simple commands, pipelines, and multi-segment lines (`a && b | c`) work; `for f in *.zip; do unzip "$f"; done` is treated as one segment with a `for` prefix, not decomposed.

**Mitigation:** `LineEditor` applies surgical span edits (`replace`/`insert_before`/`prepend`) right-to-left so quoting and offsets stay correct for the cases we do handle.

---

## 4. Duplicate execution is prevented — but history semantics differ

**What:** When a correction is approved, the original is **not** re-run. Bash CNFH `eval`s the corrected command and `return`s its exit code; the shell's `history -s` replaces the failed entry with the corrected one. Zsh's `zle` widget replaces `BUFFER` and `zle .accept-line` with the corrected text.

**Consequence:** `history` will contain the corrected command, not the original typo. `fc -ln -1` in `precmd` therefore sees the corrected line after a CNFH fix. The audit log (`~/.local/share/intentshell/audit.log`) retains both original and corrected for forensics.

---

## 5. Learning generalization is deliberately narrow

**What:** Only `./` prefix, `sudo` insertion, quoting, same-extension swaps, and exact same-length single-token diffs become templates. Everything else is stored as an exact pair (`learned_rules.note = "exact pair"`).

**Consequence:** Approving `gti status → git status` does **not** generalize to `gti diff → git diff` via template; it matches `gti status` exactly unless a template shape applied. This avoids over-generalization (`rm foo → rm bar` would be dangerous). Auto-disable after 3 failures (`failures>=3 and successes==0`).

---

## 6. AI is optional, offline-by-default, and untrusted

**What:** No AI server required. When disabled (default) or unreachable, SoftShell is fully deterministic. When enabled, the model receives a redacted JSON payload (secrets, home paths, private keys stripped, capped at 4k), must return structured JSON, and its `corrected_command` is independently re-assessed for `Risk`. `DESTRUCTIVE` proposals are rejected outright.

**Consequence:** Latency and quality depend on the local endpoint (Ollama ~1–3s, LM Studio similar). Tests in `tests/test_ai.py` mock HTTP; live probe in `tests/phase2_validation.py` confirmed graceful degradation when no endpoint is up (analyzer <0.5s, deterministic fallback).

---

## 7. Zsh widget binds Enter

**What:** `zle -N accept-line __intentshell_zle_accept_line` wraps Enter. It passes through empty lines, `intent`/`ai`/`exit`, and disabled mode without calling the analyzer.

**Consequence:** Users with custom Enter widgets (e.g., fzf-tab, zsh-auto-suggestions accept tweaks) should set `preexec = false` in `~/.config/intentshell/config.toml` or unbind after SoftShell via `zle -N accept-line my_widget`.

---

## 8. Startup overhead & performance

Measured in Phase 2 (10× avg, Debian 13, Python 3.13):

- Analyzer 50× median: <2ms (budget 50ms).
- Bash startup: +2.0ms (`bash --norc` 1.7ms → with hook 3.7ms).
- Zsh startup: +1.2ms.
- Python import `intentshell`: 67ms.

No per-keystroke AI calls; shell helpers call `python3 -m intentshell analyze` only on Enter (pre) or prompt (post).

---

## 9. Installation footprint

- Backs up `~/.bashrc`/`~/.zshrc` to `~/.bashrc.pre-intentshell.<timestamp>.bak` before appending a guarded block (`# IntentShell >>>` … `# IntentShell <<<`). Re-running `setup-shell.sh` is idempotent (1 block).
- `teardown-shell.sh` removes only the guarded block, leaving original content verbatim; `bash -n` on restored file passes.
- `.deb` installs to `/usr/share/softshell` (with compat `/usr/share/intentshell`) + `/usr/bin/intent` + `/usr/bin/softshell`; no system-wide shell config modified. Personality data in `src/intentshell/personality/data/*.json` (≥100 lines/mascot) + community packs in `~/.config/softshell/personalities/*.json`.

---

## 10. Remaining open items (updated Phase 4)

- Opt-in bash true preexec (DEBUG+extdebug) for SAFE/LOW corrections (prototype done, not default).
- Personality is rendering-only: `intent personality`/`mascot`/`pack` never changes risk, correction, or approval (verified via separation tests).
- Repository Rescue does not auto-replace GPU drivers/kernels/system runtimes; CUDA/ROCm detection is heuristic via `nvidia-smi`/`/opt/rocm`; isolated venvs preferred over global downgrade; build troubleshooting limited to captured subprocess output (not interactive shell stderr) with attempt limits/timeouts to avoid loops.
- Milestone status: ShellWatch (M5) is implemented and automated-tested; Desktop Command Center & Companions (M6, recovered `v0.6.11`) are implemented with [documented test evidence and open checks](M6_RECOVERY_AND_ACCEPTANCE.md) and **awaiting Founder host approval**; **M7 (ShellSpeak and Shell School)**, **M8 (Pocket Crab)**, **M9 (Native Windows)**, **M10 (Native macOS)**, and **M11 (Cross-Platform Validation, Edition Packaging & Public Release)** remain on hold pending M6 sign-off. **ShellGlow**, **Sounds of Suffering**, and **Hall of Shame** are optional post-release features (not M7).
- Finer quarantine for `process` category (distinguish `kill <pid>` from `kill -9 -1` — currently `HIGH` vs `DESTRUCTIVE` already).

## 11. Repository Rescue limitations

- Discovery relies on manifest files; unsupported types honestly reported, not guessed via AI.
- Dependency analysis uses project evidence (requirements.txt, package.json, Cargo.toml, etc.) + env inspection; complex constraint solving (e.g., Poetry, transitive conflicts) is heuristic, not full SAT solver.
- Verification distinguishes env/deps/build/tests/launched/verified; credential-dependent launches correctly report blocker instead of false success.
- Rollback is best-effort (removes `.venv-rescue`, `node_modules`, `.env`); system package installs require manual `apt remove`.
- Personality commentary during rescue is decorative (via `rescue_quip`) and never influences risk/approval.

