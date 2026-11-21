# IntentShell / SoftShell — Bash integration
# Sourced from ~/.bashrc inside the IntentShell guard block.
# This file is intentionally idempotent (sourcing twice is safe).

# Never break the user's shell if anything here fails.
# shellcheck disable=SC2148,SC1090,SC1091,SC2154,SC2128

if [[ -n "${__INTENTSHELL_BASH_LOADED:-}" ]]; then
  return 0 2>/dev/null || exit 0
fi
__INTENTSHELL_BASH_LOADED=1

# Capture installation root at source time (zero subprocesses, <0.5ms).
__SOFTSHELL_HOOK_FILE="${BASH_SOURCE[0]:-}"
if [[ -n "$__SOFTSHELL_HOOK_FILE" ]]; then
  __SOFTSHELL_SHARE_DIR="$(cd "$(dirname "$__SOFTSHELL_HOOK_FILE")/.." 2>/dev/null && pwd)"
else
  __SOFTSHELL_SHARE_DIR=""
fi

__SOFTSHELL_PY_CHECKED=0
__SOFTSHELL_PY_OK=0
__SOFTSHELL_PY_BIN=""
__SOFTSHELL_PY_SRC=""
__SOFTSHELL_CACHED_OVERRIDE=""
__SOFTSHELL_WARNED_UNAVAILABLE=0

# Validate a candidate (python_binary, optional_src_dir) pair before selecting it.
# Never accepts Python < 3.9 or an interpreter that cannot import `intentshell`.
__softshell_validate_candidate() {
  local cand_py="$1" cand_src="$2"
  [[ -z "$cand_py" ]] && return 1
  if [[ "$cand_py" != */* ]]; then
    cand_py="$(command -v "$cand_py" 2>/dev/null)" || return 1
  fi
  [[ -f "$cand_py" && -x "$cand_py" ]] || return 1

  if [[ -n "$cand_src" ]]; then
    PYTHONPATH="$cand_src" "$cand_py" -c 'import os, sys, intentshell; ok = sys.version_info >= (3, 9) and os.path.realpath(intentshell.__file__).startswith(os.path.realpath(os.environ["PYTHONPATH"]) + os.sep); raise SystemExit(0 if ok else 1)' >/dev/null 2>&1 || return 1
  else
    PYTHONPATH="" "$cand_py" -c 'import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1 || return 1
  fi

  __SOFTSHELL_PY_BIN="$cand_py"
  __SOFTSHELL_PY_SRC="$cand_src"
  __SOFTSHELL_PY_OK=1
  return 0
}

# Resolve and cache the canonical Python interpreter + source path for this installation.
__softshell_ensure_runtime() {
  local cur_override="${SOFTSHELL_PYTHON:-${INTENTSHELL_PYTHON:-}}"
  if (( __SOFTSHELL_PY_CHECKED )) && [[ "$cur_override" == "$__SOFTSHELL_CACHED_OVERRIDE" ]]; then
    if (( __SOFTSHELL_PY_OK )) && [[ -x "$__SOFTSHELL_PY_BIN" ]]; then
      return 0
    elif (( ! __SOFTSHELL_PY_OK )); then
      return 1
    fi
  fi

  __SOFTSHELL_PY_CHECKED=1
  __SOFTSHELL_PY_OK=0
  __SOFTSHELL_PY_BIN=""
  __SOFTSHELL_PY_SRC=""
  __SOFTSHELL_CACHED_OVERRIDE="$cur_override"

  # Locate standalone `src/` directory if present.
  local active_src="" is_deb=0
  if [[ -n "$__SOFTSHELL_SHARE_DIR" && -f "$__SOFTSHELL_SHARE_DIR/src/intentshell/__init__.py" ]]; then
    active_src="$__SOFTSHELL_SHARE_DIR/src"
  elif [[ -f "/usr/share/softshell/src/intentshell/__init__.py" ]]; then
    active_src="/usr/share/softshell/src"
  elif [[ -f "/usr/share/intentshell/src/intentshell/__init__.py" ]]; then
    active_src="/usr/share/intentshell/src"
  elif [[ -f "/usr/local/share/softshell/src/intentshell/__init__.py" ]]; then
    active_src="/usr/local/share/softshell/src"
  elif [[ -f "/usr/local/share/intentshell/src/intentshell/__init__.py" ]]; then
    active_src="/usr/local/share/intentshell/src"
  fi

  case "${__SOFTSHELL_SHARE_DIR:-$active_src}" in
    /usr/share/softshell*|/usr/share/intentshell*) is_deb=1 ;;
  esac

  # 1. Explicit user/admin override: never silently fall back if invalid.
  if [[ -n "$cur_override" ]]; then
    if __softshell_validate_candidate "$cur_override" "$active_src"; then
      return 0
    fi
    __softshell_warn_unavailable "SOFTSHELL_PYTHON=$cur_override failed validation"
    return 1
  fi

  # 2. Dedicated SoftShell virtualenvs.
  local vpy
  for vpy in \
    "${__SOFTSHELL_SHARE_DIR:+$__SOFTSHELL_SHARE_DIR/venv/bin/python3}" \
    "/usr/share/softshell/venv/bin/python3" \
    "/usr/share/intentshell/venv/bin/python3" \
    "/usr/local/share/softshell/venv/bin/python3" \
    "/usr/local/share/intentshell/venv/bin/python3" \
    "$HOME/.local/share/softshell/venv/bin/python3" \
    "$HOME/.local/share/intentshell/venv/bin/python3"; do
    [[ -n "$vpy" && -x "$vpy" ]] || continue
    if __softshell_validate_candidate "$vpy" "$active_src"; then
      return 0
    fi
  done

  # 3. Debian package installation (/usr/share/softshell): pin strictly to system Python.
  #    Never fall back to Homebrew, Conda, pyenv shims, or unrelated virtualenvs on PATH.
  if (( is_deb )) && [[ -n "$active_src" ]]; then
    local spy
    for spy in /usr/bin/python3 /usr/bin/python3.15 /usr/bin/python3.14 /usr/bin/python3.13 /usr/bin/python3.12 /usr/bin/python3.11 /usr/bin/python3.10 /usr/bin/python3.9; do
      [[ -x "$spy" ]] || continue
      if __softshell_validate_candidate "$spy" "$active_src"; then
        return 0
      fi
    done
    __softshell_warn_unavailable "system Python (/usr/bin/python3 >= 3.9) is missing or incompatible"
    return 1
  fi

  # 4. Recorded interpreter from install.sh (.python_interpreter) or repo-local .venv/venv.
  if [[ -n "$__SOFTSHELL_SHARE_DIR" ]]; then
    if [[ -f "$__SOFTSHELL_SHARE_DIR/.python_interpreter" ]]; then
      local rec_py=""
      IFS= read -r rec_py < "$__SOFTSHELL_SHARE_DIR/.python_interpreter" 2>/dev/null || true
      if [[ -n "$rec_py" ]] && __softshell_validate_candidate "$rec_py" "$active_src"; then
        return 0
      fi
    fi
    for vpy in "$__SOFTSHELL_SHARE_DIR/.venv/bin/python3" "$__SOFTSHELL_SHARE_DIR/venv/bin/python3"; do
      if [[ -x "$vpy" ]] && __softshell_validate_candidate "$vpy" "$active_src"; then
        return 0
      fi
    done
  fi

  # 5. Active virtualenv where SoftShell was explicitly installed into that venv's site-packages.
  if [[ -n "${VIRTUAL_ENV:-}" && -x "${VIRTUAL_ENV}/bin/python3" ]]; then
    if __softshell_validate_candidate "${VIRTUAL_ENV}/bin/python3" ""; then
      return 0
    fi
  fi
  if [[ -n "${CONDA_PREFIX:-}" && -x "${CONDA_PREFIX}/bin/python3" ]]; then
    if __softshell_validate_candidate "${CONDA_PREFIX}/bin/python3" ""; then
      return 0
    fi
  fi

  # 6. Source checkout fallback: prefer validated OS /usr/bin/python3 over PATH shims, then validated PATH python3.
  local cpy
  for cpy in /usr/bin/python3 /usr/local/bin/python3 python3; do
    if __softshell_validate_candidate "$cpy" "$active_src"; then
      return 0
    fi
  done

  __softshell_warn_unavailable "no compatible Python >= 3.9 interpreter could import SoftShell"
  return 1
}

__softshell_warn_unavailable() {
  local detail="$1"
  if (( ! __SOFTSHELL_WARNED_UNAVAILABLE )) && [[ $- == *i* ]]; then
    __SOFTSHELL_WARNED_UNAVAILABLE=1
    printf "\033[2m[SoftShell] Hooks paused (%s). Normal terminal commands are unaffected. Run \`softshell doctor\` for details.\033[0m\n" "$detail" >&2
  fi
}

# Execute SoftShell Python with scoped PYTHONPATH (never pollutes interactive user PYTHONPATH).
__softshell_run_py() {
  __softshell_ensure_runtime || return 127
  if [[ -n "$__SOFTSHELL_PY_SRC" ]]; then
    PYTHONPATH="${__SOFTSHELL_PY_SRC}${PYTHONPATH:+:$PYTHONPATH}" "$__SOFTSHELL_PY_BIN" "$@"
  else
    "$__SOFTSHELL_PY_BIN" "$@"
  fi
}

# Backwards-compatible helper returning the resolved Python binary path.
__intentshell_python() {
  __softshell_ensure_runtime || return 1
  printf "%s\n" "$__SOFTSHELL_PY_BIN"
}

# Short-circuit when disabled.
__intentshell_is_disabled() {
  [[ -n "${INTENTSHELL_DISABLE:-}" ]] && [[ "${INTENTSHELL_DISABLE}" != "0" ]] && return 0
  [[ -f "${XDG_CONFIG_HOME:-$HOME/.config}/intentshell/disabled" ]] && return 0
  return 1
}

# Non-destructive check for temporary user workarounds (runs once in interactive shells, <0.5ms).
__softshell_check_migration_notice() {
  [[ $- == *i* ]] || return 0
  [[ "${SOFTSHELL_SILENCE_MIGRATION:-0}" == "1" ]] && return 0
  [[ -n "${__SOFTSHELL_MIGRATION_NOTIFIED:-}" ]] && return 0
  __SOFTSHELL_MIGRATION_NOTIFIED=1

  local found_hint=""
  if [[ -f "/usr/share/softshell/src/intentshell/__init__.py" || -x "/usr/bin/softshell" ]]; then
    local uw
    for uw in "$HOME/.local/bin/softshell" "$HOME/.local/bin/intent" "$HOME/bin/softshell" "$HOME/bin/intent"; do
      if [[ -f "$uw" ]]; then
        local head_txt=""
        IFS= read -r head_txt < "$uw" 2>/dev/null || true
        # Check if it's a manual workaround rather than install.sh launcher
        if ! grep -q "IntentShell launcher" "$uw" 2>/dev/null; then
          found_hint="$uw"
          break
        fi
      fi
    done
  fi

  if [[ -z "$found_hint" && -f "$HOME/.bashrc" ]]; then
    # Detect custom __intentshell_python() outside SoftShell's managed marker block
    local in_blk=0 line
    while IFS= read -r line || [[ -n "$line" ]]; do
      case "$line" in
        "# IntentShell >>>") in_blk=1 ;;
        "# IntentShell <<<") in_blk=0 ;;
        *__intentshell_python*\(*)
          if (( ! in_blk )) && [[ "$line" != [[:space:]]*\#* && "$line" != \#* ]]; then
            found_hint="$HOME/.bashrc (__intentshell_python override)"
            break
          fi
          ;;
      esac
    done < "$HOME/.bashrc"
  fi

  if [[ -n "$found_hint" ]]; then
    printf "\033[2m[SoftShell] Note: temporary workaround detected at %s. Built-in interpreter resolution is now active — run \`softshell doctor\` for safe cleanup steps.\033[0m\n" "$found_hint" >&2
  fi
}
__softshell_check_migration_notice

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

__softshell_has_dev_tty() {
  [[ -e /dev/tty ]] && { : >/dev/tty; } 2>/dev/null
}

# Resolve a correction via Python analyzer and show the one-key UI.
# Args: mode (pre|post) rc shell
# Reads command line from __intentshell_cmdline.
# Emits JSON on stdout when a correction exists; human output on stderr.
__intentshell_analyze() {
  local mode="$1" rc="$2" shell_name="$3"
  if __softshell_has_dev_tty; then
    INTENTSHELL_CMDLINE="$__intentshell_cmdline" __softshell_run_py -m intentshell analyze \
      --mode "$mode" --rc "$rc" --shell "$shell_name" -- "$__intentshell_cmdline" 2>/dev/tty
  else
    INTENTSHELL_CMDLINE="$__intentshell_cmdline" __softshell_run_py -m intentshell analyze \
      --mode "$mode" --rc "$rc" --shell "$shell_name" -- "$__intentshell_cmdline"
  fi
}

# Show correction from JSON and handle user choice.
# Returns:
#   0 + sets __intentshell_corrected to the corrected command (execute it)
#   1 = ignore
#   2 = auto-executed (caller should not re-execute)
__intentshell_handle_json() {
  local json="$1" mode="$2" rc="$3"
  __softshell_ensure_runtime || return 1

  # Parse all JSON fields in one Python call (no jq dependency).
  local corrected="" explanation="" risk_label="" category="" action="" reason="" quip="" mascot=""
  {
    IFS= read -r -d '' corrected || true
    IFS= read -r -d '' explanation || true
    IFS= read -r -d '' risk_label || true
    IFS= read -r -d '' category || true
    IFS= read -r -d '' action || true
    IFS= read -r -d '' reason || true
    IFS= read -r -d '' quip || true
    IFS= read -r -d '' mascot || true
  } < <(
    INTENTSHELL_JSON="$json" __softshell_run_py -c '
import json, os, sys
d = json.loads(os.environ.get("INTENTSHELL_JSON", "{}"))
for k, default in (
    ("corrected", ""),
    ("explanation", ""),
    ("risk_label", ""),
    ("category", ""),
    ("action", "suggest"),
    ("reason", ""),
    ("quip", ""),
    ("mascot", ""),
):
    sys.stdout.write(str(d.get(k, default) or "") + "\0")
' 2>/dev/null
  )

  if [[ -z "$corrected" ]]; then
    return 1
  fi

  local has_tty=0
  if __softshell_has_dev_tty; then
    has_tty=1
  fi

  __softshell_render_card() {
    if (( has_tty )); then
      INTENTSHELL_JSON="$json" INTENTSHELL_CARD_MODE="$1" __softshell_run_py -c '
import json, os, sys
d = json.loads(os.environ.get("INTENTSHELL_JSON", "{}"))
mode = os.environ.get("INTENTSHELL_CARD_MODE", "suggest")
tty = sys.stderr.isatty()
mag = "\033[35m" if tty else ""
reset = "\033[0m" if tty else ""
dim = "\033[2m" if tty else ""
bold = "\033[1m" if tty else ""
crab = "\033[38;2;245;71;71m" if tty else ""
expl = d.get("explanation", "")
corr = d.get("corrected", "")
risk = d.get("risk_label", "")
cat = d.get("category", "")
quip = d.get("quip", "")
if mode == "crab_prompt":
    print(f"{crab}🦀{reset} {mag}Do you need a crab?{reset} {dim}— I can help explain that error{reset}", file=sys.stderr)
    print(f"   {dim}Try:{reset} {crab}softshell explain\033[0m {dim}or press Enter for help, Esc to dismiss{reset}", file=sys.stderr)
elif mode == "explain":
    print(f"{mag}⚡{reset} IntentShell: {expl}", file=sys.stderr)
    print(f"   {dim}Suggested →{reset} {bold}{corr}{reset}", file=sys.stderr)
    if risk:
        print(f"   {dim}Risk:{reset} {risk}  {dim}Category:{reset} {cat}", file=sys.stderr)
    if quip:
        print(f"   {dim}{quip}{reset}", file=sys.stderr)
elif mode == "auto":
    print(f"{mag}⚡{reset} IntentShell: {expl}", file=sys.stderr)
    print(f"   {dim}Corrected →{reset} {bold}{corr}{reset} {dim}[auto]{reset}", file=sys.stderr)
    if quip:
        print(f"   {dim}{quip}{reset}", file=sys.stderr)
else:
    print(f"{mag}⚡{reset} IntentShell: {expl}", file=sys.stderr)
    print(f"   {dim}Corrected →{reset} {bold}{corr}{reset}", file=sys.stderr)
    if risk:
        print(f"   {dim}Risk:{reset} {risk}  {dim}Category:{reset} {cat}", file=sys.stderr)
    if quip:
        print(f"   {dim}{quip}{reset}", file=sys.stderr)
' 2>/dev/tty
    else
      INTENTSHELL_JSON="$json" INTENTSHELL_CARD_MODE="$1" __softshell_run_py -c '
import json, os, sys
d = json.loads(os.environ.get("INTENTSHELL_JSON", "{}"))
mode = os.environ.get("INTENTSHELL_CARD_MODE", "suggest")
tty = sys.stderr.isatty()
mag = "\033[35m" if tty else ""
reset = "\033[0m" if tty else ""
dim = "\033[2m" if tty else ""
bold = "\033[1m" if tty else ""
crab = "\033[38;2;245;71;71m" if tty else ""
expl = d.get("explanation", "")
corr = d.get("corrected", "")
risk = d.get("risk_label", "")
cat = d.get("category", "")
quip = d.get("quip", "")
if mode == "crab_prompt":
    print(f"{crab}🦀{reset} {mag}Do you need a crab?{reset} {dim}— I can help explain that error{reset}", file=sys.stderr)
    print(f"   {dim}Try:{reset} {crab}softshell explain\033[0m {dim}or press Enter for help, Esc to dismiss{reset}", file=sys.stderr)
elif mode == "explain":
    print(f"{mag}⚡{reset} IntentShell: {expl}", file=sys.stderr)
    print(f"   {dim}Suggested →{reset} {bold}{corr}{reset}", file=sys.stderr)
    if risk:
        print(f"   {dim}Risk:{reset} {risk}  {dim}Category:{reset} {cat}", file=sys.stderr)
    if quip:
        print(f"   {dim}{quip}{reset}", file=sys.stderr)
elif mode == "auto":
    print(f"{mag}⚡{reset} IntentShell: {expl}", file=sys.stderr)
    print(f"   {dim}Corrected →{reset} {bold}{corr}{reset} {dim}[auto]{reset}", file=sys.stderr)
    if quip:
        print(f"   {dim}{quip}{reset}", file=sys.stderr)
else:
    print(f"{mag}⚡{reset} IntentShell: {expl}", file=sys.stderr)
    print(f"   {dim}Corrected →{reset} {bold}{corr}{reset}", file=sys.stderr)
    if risk:
        print(f"   {dim}Risk:{reset} {risk}  {dim}Category:{reset} {cat}", file=sys.stderr)
    if quip:
        print(f"   {dim}{quip}{reset}", file=sys.stderr)
'
    fi
  }

  __softshell_read_one_key() {
    local _k=""
    if (( has_tty )) && command -v stty >/dev/null 2>&1; then
      local stty_save
      stty_save="$(stty -g < /dev/tty 2>/dev/null)"
      stty raw -echo < /dev/tty 2>/dev/null
      IFS= read -r -n1 _k < /dev/tty 2>/dev/null
      stty "$stty_save" < /dev/tty 2>/dev/null
      if [[ "$_k" == $'\x1b' ]]; then
        read -t 0.05 -r -n2 _extra < /dev/tty 2>/dev/null || true
        _k="esc"
      elif [[ "$_k" == "" || "$_k" == $'\r' || "$_k" == $'\n' ]]; then
        _k="enter"
      fi
    elif [[ -t 0 ]]; then
      IFS= read -r -n1 _k 2>/dev/null || true
      if [[ "$_k" == $'\x1b' ]]; then
        read -t 0.05 -r -n2 _extra 2>/dev/null || true
        _k="esc"
      elif [[ "$_k" == "" || "$_k" == $'\r' || "$_k" == $'\n' ]]; then
        _k="enter"
      fi
    else
      _k="esc"
    fi
    __softshell_last_key="$_k"
  }

  # Crab prompt: optional "Do you need a crab?" for unhandled errors (M6.2)
  if [[ "$action" == "crab_prompt" ]]; then
    __softshell_render_card "crab_prompt"
    if (( has_tty )); then
      printf "   \033[2m[Enter] for help · [Esc] to dismiss\033[0m " >/dev/tty 2>/dev/tty
    else
      printf "   \033[2m[Enter] for help · [Esc] to dismiss\033[0m " >&2
    fi
    __softshell_read_one_key
    if (( has_tty )); then printf "\n" >/dev/tty 2>/dev/tty; else printf "\n" >&2; fi
    if [[ "$__softshell_last_key" == "enter" ]] || [[ "$__softshell_last_key" == "y" ]]; then
      __intentshell_corrected="$corrected"
      return 0
    else
      return 1
    fi
  fi

  # Observe mode: explain only.
  if [[ "$action" == "explain" ]]; then
    __softshell_render_card "explain"
    return 1
  fi

  # Smart auto mode: apply immediately when allowed.
  if [[ "$action" == "auto" ]]; then
    __softshell_render_card "auto"
    __intentshell_corrected="$corrected"
    return 0
  fi

  # Suggest mode: interactive one-key prompt.
  __softshell_render_card "suggest"
  if (( has_tty )); then
    printf "   \033[2m[Enter] to apply · [n/q/Esc] to ignore\033[0m " >/dev/tty 2>/dev/tty
  else
    printf "   \033[2m[Enter] to apply · [n/q/Esc] to ignore\033[0m " >&2
  fi
  __softshell_read_one_key
  if (( has_tty )); then printf "\n" >/dev/tty 2>/dev/tty; else printf "\n" >&2; fi

  if [[ "$__softshell_last_key" == "enter" ]] || [[ "$__softshell_last_key" == "y" ]] || [[ "$__softshell_last_key" == "Y" ]] || [[ "$__softshell_last_key" == "1" ]]; then
    __intentshell_corrected="$corrected"
    return 0
  else
    return 1
  fi
}

# ---------------------------------------------------------------------------
# Pre-execution: command_not_found_handle (covers typos, missing ./, local bins)
# ---------------------------------------------------------------------------

command_not_found_handle() {
  if __intentshell_is_disabled || ! __softshell_ensure_runtime; then
    printf "bash: %s: command not found\n" "$1" >&2
    return 127
  fi

  local cmdline
  if [[ $# -gt 0 ]]; then
    local hist_line
    hist_line="$(HISTTIMEFORMAT='' history 1 2>/dev/null | sed 's/^[[:space:]]*[0-9]*[[:space:]]*//')"
    if [[ -n "$hist_line" ]] && [[ "$hist_line" == "$1"* ]]; then
      cmdline="$hist_line"
    else
      printf -v cmdline "%q " "$@"
      cmdline="${cmdline% }"
    fi
  else
    cmdline="$1"
  fi

  __intentshell_cmdline="$cmdline"
  local json
  json="$(__intentshell_analyze pre 127 bash)"
  if [[ -n "$json" ]]; then
    __intentshell_corrected=""
    if __intentshell_handle_json "$json" pre 127; then
      ORIG="$cmdline" CORR="$__intentshell_corrected" __softshell_run_py -c "
import os
try:
    from intentshell.learning import LearningStore
    s=LearningStore()
    rows=s.history(1)
    if rows: s.mark_success(rows[0]['id'], True)
    s.close()
    s2=LearningStore()
    s2.learn_from_approval(os.environ.get('ORIG',''), os.environ.get('CORR',''))
    s2.close()
except Exception:
    pass
" 2>/dev/null
      eval "$__intentshell_corrected"
      local eval_rc=$?
      history -s "$__intentshell_corrected" 2>/dev/null || true
      return $eval_rc
    fi
  fi

  printf "bash: %s: command not found\n" "$1" >&2
  return 127
}

# ---------------------------------------------------------------------------
# Post-error: DEBUG trap + PROMPT_COMMAND
# ---------------------------------------------------------------------------

__intentshell_last_cmd=""
__intentshell_last_rc=0
__intentshell_in_prompt=0
__intentshell_debug_depth=0
__intentshell_corrected=""

__intentshell_debug_trap() {
  if [[ -n "${COMP_LINE:-}" ]]; then
    return 0
  fi
  case "$BASH_COMMAND" in
    *__intentshell_*|*__softshell_*|*__vte_prompt_command*|*__bp_precmd*|*PROMPT_COMMAND*) return 0 ;;
  esac
  __intentshell_last_cmd="$BASH_COMMAND"
  return 0
}

__intentshell_prompt_command() {
  local rc=$?
  __intentshell_last_rc=$rc

  if (( __intentshell_in_prompt )); then
    return 0
  fi
  __intentshell_in_prompt=1

  if (( rc != 0 )) && ! __intentshell_is_disabled; then
    case "$__intentshell_last_cmd" in
      ""|__intentshell_*|__softshell_*|*command_not_found_handle*|*history*|*intent\ *|*softshell\ *)
        __intentshell_in_prompt=0
        return 0
        ;;
    esac

    if ! __softshell_ensure_runtime; then
      __intentshell_in_prompt=0
      return 0
    fi

    local hist_line
    hist_line="$(HISTTIMEFORMAT='' history 1 2>/dev/null | sed 's/^[[:space:]]*[0-9]*[[:space:]]*//')"
    local cmdline="$__intentshell_last_cmd"
    if [[ -n "$hist_line" ]]; then
      if [[ "$hist_line" == *"$__intentshell_last_cmd"* ]] || [[ "$__intentshell_last_cmd" == *"$hist_line"* ]] || [[ ${#hist_line} -gt ${#__intentshell_last_cmd} ]]; then
        cmdline="$hist_line"
      fi
    fi
    if [[ -z "$cmdline" ]] || [[ ${#cmdline} -lt 2 ]]; then
      __intentshell_in_prompt=0
      return 0
    fi

    case "$cmdline" in
      vim*|vi*|nano*|emacs*|less*|more*|man*|ssh*|tmux*|screen*|htop*|top*|watch*|tail\ -f*|less\ *)
        __intentshell_in_prompt=0
        return 0
        ;;
    esac

    __intentshell_cmdline="$cmdline"
    local json
    json="$(__intentshell_analyze post "$rc" bash)"
    if [[ -n "$json" ]]; then
      __intentshell_corrected=""
      if __intentshell_handle_json "$json" post "$rc"; then
        local to_run="$__intentshell_corrected"
        ORIG="$cmdline" CORR="$to_run" __softshell_run_py -c "
import os as _os
try:
    from intentshell.learning import LearningStore as _LS
    s=_LS()
    rows=s.history(1)
    if rows:
        try: s.mark_success(rows[0]['id'], True)
        except: pass
    s.close()
    s2=_LS()
    try: s2.learn_from_approval(_os.environ.get('ORIG',''), _os.environ.get('CORR',''))
    except: pass
    s2.close()
except Exception:
    pass
" 2>/dev/null
        history -s "$to_run" 2>/dev/null || true
        if __softshell_has_dev_tty; then
          printf "\033[2m→ Running: %s\033[0m\n" "$to_run" >/dev/tty 2>/dev/tty
        else
          printf "\033[2m→ Running: %s\033[0m\n" "$to_run" >&2
        fi
        eval "$to_run"
      fi
    fi
  fi

  __intentshell_in_prompt=0
  return 0
}

if [[ -z "${PROMPT_COMMAND:-}" ]]; then
  PROMPT_COMMAND="__intentshell_prompt_command"
else
  if [[ "$PROMPT_COMMAND" != *"__intentshell_prompt_command"* ]]; then
    PROMPT_COMMAND="__intentshell_prompt_command; ${PROMPT_COMMAND}"
  fi
fi

__intentshell_install_debug_trap() {
  local trap_out
  trap_out="$(trap -p DEBUG 2>/dev/null)"
  if [[ -z "$trap_out" ]]; then
    trap '__intentshell_debug_trap' DEBUG
    return
  fi
  local existing
  existing="${trap_out#*\'}"
  if [[ "$existing" == "$trap_out" ]]; then
    existing="${trap_out#*\"}"
    existing="${existing%\"*}"
  else
    existing="${existing%\'*}"
  fi
  if [[ "$existing" == *'__intentshell_debug_trap'* ]]; then
    return
  fi
  __intentshell_prev_debug="$existing"
  trap '__intentshell_debug_trap; eval "$__intentshell_prev_debug"' DEBUG
}
__intentshell_install_debug_trap

__intentshell_resolve_pending() {
  local rc=$?
  local pending_file="${XDG_DATA_HOME:-$HOME/.local/share}/intentshell/pending.json"
  if (( rc == 0 )) && [[ -f "$pending_file" ]]; then
    __softshell_run_py -c "
try:
    from intentshell.learning import read_pending, clear_pending, LearningStore
    p=read_pending()
    if p:
        clear_pending()
        s=LearningStore()
        s.mark_success(p['id'], True)
        s.close()
except Exception:
    pass
" 2>/dev/null || true
  fi
  return $rc
}

if [[ "$PROMPT_COMMAND" != *"__intentshell_resolve_pending"* ]]; then
  PROMPT_COMMAND="${PROMPT_COMMAND:+$PROMPT_COMMAND; }__intentshell_resolve_pending"
fi

# ---------------------------------------------------------------------------
# Sensible Navigation — cd ... navigates sensibly, not a child subprocess
# ---------------------------------------------------------------------------

if [[ -z "${__INTENTSHELL_SENSIBLE_CD:-}" ]]; then
  __INTENTSHELL_SENSIBLE_CD=1
  cd() {
    if [[ $# -eq 1 && "$1" =~ ^\.\.\.+$ ]]; then
      # Literal directory precedence: if ./... exists, use it
      if [[ -e "$1" ]] || [[ -d "$1" ]]; then
        builtin cd "$1"
        return $?
      fi
      local dots="$1"
      local n=${#dots}
      local levels=$((n - 1))
      local target=""
      local i
      for ((i=0; i<levels; i++)); do
        if [[ -z "$target" ]]; then target=".."; else target="$target/.."; fi
      done
      if ! builtin cd "$target" 2>/dev/null; then
        builtin cd / 2>/dev/null || true
      fi
      return 0
    fi
    builtin cd "$@"
  }
fi

# ---------------------------------------------------------------------------
# Terminal entrance — Scuttle in Style (in-place ANSI pixel-art, Bash interactive)
# ---------------------------------------------------------------------------
if [[ -z "${__INTENTSHELL_ENTRANCE_DONE:-}" ]] && [[ $- == *i* ]]; then
  __INTENTSHELL_ENTRANCE_DONE=1
  if ! __intentshell_is_disabled; then
    if [[ "${SOFTSHELL_NO_ENTRANCE:-0}" != "1" ]] && [[ "${SOFTSHELL_NO_ENTRANCE:-0}" != "true" ]] && \
       [[ "${INTENTSHELL_NO_ENTRANCE:-0}" != "1" ]] && [[ "${INTENTSHELL_NO_ENTRANCE:-0}" != "true" ]]; then
      if [[ -t 0 ]] && [[ -t 1 ]] && [[ -n "${TERM:-}" ]] && [[ "${TERM}" != "dumb" ]] && [[ -z "${CI:-}" ]]; then
        _intentshell_entrance_config_enabled() {
          local cfg1="${XDG_CONFIG_HOME:-$HOME/.config}/intentshell/config.toml"
          local cfg2="${XDG_CONFIG_HOME:-$HOME/.config}/softshell/config.toml"
          local cfg=""
          if [[ -f "$cfg2" ]]; then cfg="$cfg2"; elif [[ -f "$cfg1" ]]; then cfg="$cfg1"; else return 1; fi
          local in_ent=0 line
          while IFS= read -r line || [[ -n "$line" ]]; do
            case "$line" in
              \#*|[[:space:]]*\#*) ;;
              \[entrance\]*) in_ent=1 ;;
              \[*\]*) in_ent=0 ;;
              *entrance.enabled*=*true*) return 0 ;;
              *enabled*=*true*) [[ "$in_ent" -eq 1 ]] && return 0 ;;
            esac
          done < "$cfg"
          return 1
        }
        if _intentshell_entrance_config_enabled && __softshell_ensure_runtime; then
          __softshell_run_py -m intentshell.entrance 2>/dev/null || true
        fi
        unset -f _intentshell_entrance_config_enabled
      fi
    fi
  fi
fi

# ---------------------------------------------------------------------------
# User-facing helpers
# ---------------------------------------------------------------------------

ai() {
  if (( $# == 0 )); then
    echo "Usage: ai <natural language request>" >&2
    echo "Example: ai install that deb file" >&2
    return 1
  fi
  __softshell_ensure_runtime || return 1
  __softshell_run_py -m intentshell ai --execute -- "$*"
}

if ! command -v intent >/dev/null 2>&1; then
  for _p in "/usr/bin/intent" "/usr/local/bin/intent" "$HOME/.local/bin/intent"; do
    if [[ -x "$_p" ]]; then
      intent() { "$_p" "$@"; }
      break
    fi
  done
fi

if ! command -v softshell >/dev/null 2>&1; then
  for _p in "/usr/bin/softshell" "/usr/local/bin/softshell" "$HOME/.local/bin/softshell"; do
    if [[ -x "$_p" ]]; then
      softshell() { "$_p" "$@"; }
      break
    fi
  done
fi

intent-off() { export INTENTSHELL_DISABLE=1; echo "IntentShell disabled for this session (INTENTSHELL_DISABLE=1)."; }
intent-on()  { unset INTENTSHELL_DISABLE; echo "IntentShell re-enabled."; }

unset _p

# End of IntentShell Bash integration
