# IntentShell / SoftShell — Zsh integration
# Sourced from ~/.zshrc inside the IntentShell guard block.
# Unlike Bash, Zsh supports a real pre-execution hook via zle widgets.

if [[ -n "${__INTENTSHELL_ZSH_LOADED:-}" ]]; then
  return 0
fi
__INTENTSHELL_ZSH_LOADED=1

# Capture installation root at source time (zero subprocesses, <0.5ms).
__SOFTSHELL_HOOK_FILE="${(%):-%x}"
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

  # 5. Active virtualenv / Conda env where SoftShell was explicitly installed into site-packages.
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
  if (( ! __SOFTSHELL_WARNED_UNAVAILABLE )) && [[ -o interactive ]]; then
    __SOFTSHELL_WARNED_UNAVAILABLE=1
    print -u2 -- "%F{8}[SoftShell] Hooks paused ($detail). Normal terminal commands are unaffected. Run \`softshell doctor\` for details.%f"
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

__softshell_has_dev_tty() {
  [[ -e /dev/tty ]] && { : >/dev/tty; } 2>/dev/null
}

__softshell_read_key_zsh() {
  local _k=""
  if __softshell_has_dev_tty; then
    read -k 1 _k < /dev/tty 2>/dev/null || true
  elif [[ -n "${TTY:-}" && -e "$TTY" ]]; then
    read -k 1 _k < "$TTY" 2>/dev/null || true
  elif [[ -t 0 ]]; then
    read -k 1 _k 2>/dev/null || true
  else
    _k=$'\x1b'
  fi
  __softshell_last_key="$_k"
}

__intentshell_is_disabled() {
  [[ -n "${INTENTSHELL_DISABLE:-}" ]] && [[ "${INTENTSHELL_DISABLE}" != "0" ]] && return 0
  [[ -f "${XDG_CONFIG_HOME:-$HOME/.config}/intentshell/disabled" ]] && return 0
  return 1
}

# Non-destructive check for temporary user workarounds (runs once in interactive shells, <0.5ms).
__softshell_check_migration_notice() {
  [[ -o interactive ]] || return 0
  [[ "${SOFTSHELL_SILENCE_MIGRATION:-0}" == "1" ]] && return 0
  [[ -n "${__SOFTSHELL_MIGRATION_NOTIFIED:-}" ]] && return 0
  __SOFTSHELL_MIGRATION_NOTIFIED=1

  local found_hint=""
  if [[ -f "/usr/share/softshell/src/intentshell/__init__.py" || -x "/usr/bin/softshell" ]]; then
    local uw
    for uw in "$HOME/.local/bin/softshell" "$HOME/.local/bin/intent" "$HOME/bin/softshell" "$HOME/bin/intent"; do
      if [[ -f "$uw" ]]; then
        if ! grep -q "IntentShell launcher" "$uw" 2>/dev/null; then
          found_hint="$uw"
          break
        fi
      fi
    done
  fi

  if [[ -z "$found_hint" && -f "$HOME/.zshrc" ]]; then
    local in_blk=0 line
    while IFS= read -r line || [[ -n "$line" ]]; do
      case "$line" in
        "# IntentShell >>>") in_blk=1 ;;
        "# IntentShell <<<") in_blk=0 ;;
        *__intentshell_python*\(*)
          if (( ! in_blk )) && [[ "$line" != [[:space:]]*\#* && "$line" != \#* ]]; then
            found_hint="$HOME/.zshrc (__intentshell_python override)"
            break
          fi
          ;;
      esac
    done < "$HOME/.zshrc"
  fi

  if [[ -n "$found_hint" ]]; then
    print -u2 -- "%F{8}[SoftShell] Note: temporary workaround detected at $found_hint. Built-in interpreter resolution is now active — run \`softshell doctor\` for safe cleanup steps.%f"
  fi
}
__softshell_check_migration_notice

# ---------------------------------------------------------------------------
# Pre-execution: zle widget that intercepts Enter
# ---------------------------------------------------------------------------

__intentshell_last_cmd=""
__intentshell_last_rc=0
__intentshell_corrected=""

__intentshell_zle_accept_line() {
  local buf="$BUFFER"

  if __intentshell_is_disabled; then
    zle .accept-line
    return
  fi

  if [[ -z "${buf//[[:space:]]/}" ]]; then
    zle .accept-line
    return
  fi
  case "$buf" in
    " "*|intent\ *|softshell\ *|ai\ *|exit*|logout*|__intentshell_*|__softshell_*)
      zle .accept-line
      return
      ;;
  esac

  local first_word="${buf%%[[:space:]]*}"
  local check_word="$first_word"
  case "$check_word" in
    sudo|doas|command|builtin|exec|env|nice|time|nohup|stdbuf|timeout)
      local rest="${buf#*$first_word}"
      rest="${rest#"${rest%%[![:space:]]*}"}"
      check_word="${rest%%[[:space:]]*}"
      ;;
  esac

  local should_check=0
  if [[ -n "$check_word" ]] && ! command -v "$check_word" >/dev/null 2>&1 && ! builtin which "$check_word" >/dev/null 2>&1 2>/dev/null; then
    if ! type "$check_word" >/dev/null 2>&1; then
      should_check=1
    fi
  fi
  if (( ! should_check )) && [[ -n "$check_word" ]] && [[ -f "$check_word" ]] && [[ "$check_word" != */* ]] && [[ "$check_word" != .* ]]; then
    should_check=1
  fi

  if (( should_check )); then
    if ! __softshell_ensure_runtime; then
      zle .accept-line
      return
    fi
    local json
    if __softshell_has_dev_tty; then
      json="$(INTENTSHELL_CMDLINE="$buf" __softshell_run_py -m intentshell analyze --mode pre --rc 127 --shell zsh -- "$buf" 2>/dev/tty)"
    else
      json="$(INTENTSHELL_CMDLINE="$buf" __softshell_run_py -m intentshell analyze --mode pre --rc 127 --shell zsh -- "$buf")"
    fi
    if [[ -n "$json" ]]; then
      local corrected="" explanation="" risk_label="" action="" quip=""
      {
        IFS= read -r -d '' corrected || true
        IFS= read -r -d '' explanation || true
        IFS= read -r -d '' risk_label || true
        IFS= read -r -d '' action || true
        IFS= read -r -d '' quip || true
      } < <(
        INTENTSHELL_JSON="$json" __softshell_run_py -c '
import json, os, sys
d = json.loads(os.environ.get("INTENTSHELL_JSON", "{}"))
for k, default in (("corrected",""),("explanation",""),("risk_label",""),("action","suggest"),("quip","")):
    sys.stdout.write(str(d.get(k, default) or "") + "\0")
' 2>/dev/null
      )
      if [[ -n "$corrected" ]]; then
        zle -I 2>/dev/null || true
        if [[ "$action" == "crab_prompt" ]]; then
          print -P -u2 -- "%F{red}🦀%f %F{magenta}Do you need a crab?%f %F{8}— I can help explain that error%f"
          print -P -u2 -- "   %F{8}Try:%f %F{red}softshell explain%f %F{8}or press Enter for help, Esc to dismiss%f"
          print -P -n -u2 -- "   %F{8}[Enter] for help · [Esc] to dismiss%f "
          __softshell_read_key_zsh; local key="$__softshell_last_key"; print -u2 -- ""
          if [[ "$key" == "" ]] || [[ "$key" == $'\r' ]] || [[ "$key" == $'\n' ]] || [[ "$key" == "y" ]]; then
            BUFFER="$corrected"
          fi
          zle .accept-line
          return
        elif [[ "$action" == "auto" ]]; then
          print -P -u2 -- "%F{magenta}⚡%f IntentShell: $explanation"
          print -P -u2 -- "   %F{8}Corrected →%f %B$corrected%b %F{8}[auto]%f"
          if [[ -n "$quip" ]]; then print -P -u2 -- "   %F{8}$quip%f"; fi
          BUFFER="$corrected"
          zle .accept-line
          return
        elif [[ "$action" == "explain" ]]; then
          print -P -u2 -- "%F{magenta}⚡%f IntentShell: $explanation"
          print -P -u2 -- "   %F{8}Suggested →%f %B$corrected%b"
          if [[ -n "$risk_label" ]]; then print -P -u2 -- "   %F{8}Risk:%f $risk_label"; fi
          zle .accept-line
          return
        else
          print -P -u2 -- "%F{magenta}⚡%f IntentShell: $explanation"
          print -P -u2 -- "   %F{8}Corrected →%f %B$corrected%b"
          if [[ -n "$quip" ]]; then print -P -u2 -- "   %F{8}$quip%f"; fi
          if [[ -n "$risk_label" ]]; then print -P -u2 -- "   %F{8}Risk:%f $risk_label"; fi
          print -P -n -u2 -- "   %F{8}[Enter] to apply · [n/q/Esc] to ignore%f "
          __softshell_read_key_zsh
          local key="$__softshell_last_key"
          print -u2 -- ""
          if [[ "$key" == "" ]] || [[ "$key" == $'\r' ]] || [[ "$key" == $'\n' ]] || [[ "$key" == "y" ]] || [[ "$key" == "Y" ]] || [[ "$key" == "1" ]]; then
            BUFFER="$corrected"
            ORIG="$buf" CORR="$corrected" __softshell_run_py -c "
import os
try:
    from intentshell.learning import LearningStore as _LS
    s=_LS()
    rows=s.history(1)
    if rows:
        try: s.mark_success(rows[0]['id'], True)
        except: pass
    s.close()
    s2=_LS()
    try: s2.learn_from_approval(os.environ.get('ORIG',''), os.environ.get('CORR',''))
    except: pass
    s2.close()
except Exception:
    pass
" 2>/dev/null
            zle .accept-line
            return
          else
            zle .accept-line
            return
          fi
        fi
      fi
    fi
  fi

  zle .accept-line
}

zle -N accept-line __intentshell_zle_accept_line

# ---------------------------------------------------------------------------
# Post-error: precmd (runs before each prompt)
# ---------------------------------------------------------------------------

autoload -Uz add-zsh-hook 2>/dev/null || true

__intentshell_precmd() {
  local rc=$?
  __intentshell_last_rc=$rc

  if (( rc == 0 )) || __intentshell_is_disabled; then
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
    return 0
  fi

  local hist_line
  hist_line="$(fc -ln -1 2>/dev/null | sed 's/^[[:space:]]*//')"
  if [[ -z "$hist_line" ]]; then
    return 0
  fi

  case "$hist_line" in
    " "*|intent\ *|softshell\ *|ai\ *|__intentshell_*|__softshell_*) return 0 ;;
    vim*|vi*|nano*|emacs*|less*|more*|man*|ssh*|tmux*|screen*|htop*|top*|watch*|tail\ -f*|less\ *) return 0 ;;
  esac

  __softshell_ensure_runtime || return 0

  local json
  if __softshell_has_dev_tty; then
    json="$(INTENTSHELL_CMDLINE="$hist_line" __softshell_run_py -m intentshell analyze --mode post --rc "$rc" --shell zsh -- "$hist_line" 2>/dev/tty)"
  else
    json="$(INTENTSHELL_CMDLINE="$hist_line" __softshell_run_py -m intentshell analyze --mode post --rc "$rc" --shell zsh -- "$hist_line")"
  fi
  if [[ -n "$json" ]]; then
    local corrected="" explanation="" risk_label="" category="" action="" quip=""
    {
      IFS= read -r -d '' corrected || true
      IFS= read -r -d '' explanation || true
      IFS= read -r -d '' risk_label || true
      IFS= read -r -d '' category || true
      IFS= read -r -d '' action || true
      IFS= read -r -d '' quip || true
    } < <(
      INTENTSHELL_JSON="$json" __softshell_run_py -c '
import json, os, sys
d = json.loads(os.environ.get("INTENTSHELL_JSON", "{}"))
for k, default in (("corrected",""),("explanation",""),("risk_label",""),("category",""),("action","suggest"),("quip","")):
    sys.stdout.write(str(d.get(k, default) or "") + "\0")
' 2>/dev/null
    )
    if [[ -n "$corrected" ]]; then
      if [[ "$action" == "crab_prompt" ]]; then
        print -P -u2 -- "%F{red}🦀%f %F{magenta}Do you need a crab?%f %F{8}— I can help explain that error%f"
        print -P -u2 -- "   %F{8}Try:%f %F{red}softshell explain%f %F{8}for that command%f"
        print -P -n -u2 -- "   %F{8}[Enter] for help · [Esc] to dismiss%f "
        __softshell_read_key_zsh; local key="$__softshell_last_key"; print -u2 -- ""
        if [[ "$key" == "" ]] || [[ "$key" == $'\r' ]] || [[ "$key" == $'\n' ]] || [[ "$key" == "y" ]]; then
          print -z "$corrected"
        fi
        return 0
      elif [[ "$action" == "auto" ]]; then
        print -P -u2 -- "%F{magenta}⚡%f IntentShell: $explanation"
        print -P -u2 -- "   %F{8}Corrected →%f %B$corrected%b %F{8}[auto]%f"
        print -z "$corrected"
        return 0
      elif [[ "$action" == "explain" ]]; then
        print -P -u2 -- "%F{magenta}⚡%f IntentShell: $explanation"
        print -P -u2 -- "   %F{8}Suggested →%f %B$corrected%b"
        if [[ -n "$risk_label" ]]; then print -P -u2 -- "   %F{8}Risk:%f $risk_label"; fi
        print -z "$corrected"
        return 0
      else
        print -P -u2 -- "%F{magenta}⚡%f IntentShell: $explanation"
        print -P -u2 -- "   %F{8}Corrected →%f %B$corrected%b"
        if [[ -n "$risk_label" ]]; then print -P -u2 -- "   %F{8}Risk:%f $risk_label  %F{8}Category:%f $category"; fi
        print -P -n -u2 -- "   %F{8}[Enter] to apply · [n/q/Esc] to ignore  (press Enter to push to next prompt)%f "
        __softshell_read_key_zsh
        local key="$__softshell_last_key"
        print -u2 -- ""
        if [[ "$key" == "" ]] || [[ "$key" == $'\r' ]] || [[ "$key" == $'\n' ]] || [[ "$key" == "y" ]] || [[ "$key" == "Y" ]] || [[ "$key" == "1" ]]; then
          ORIG="$hist_line" CORR="$corrected" __softshell_run_py -c "
import os
try:
    from intentshell.learning import LearningStore as _LS
    s=_LS()
    rows=s.history(1)
    if rows:
        try: s.mark_success(rows[0]['id'], True)
        except: pass
    s.close()
    s2=_LS()
    try: s2.learn_from_approval(os.environ.get('ORIG',''), os.environ.get('CORR',''))
    except: pass
    s2.close()
except Exception:
    pass
" 2>/dev/null
          print -u2 -- "%F{8}→ Running: $corrected%f"
          eval "$corrected"
          print -s "$corrected" 2>/dev/null || true
        else
          print -z "$corrected"
        fi
      fi
    fi
  fi
}

if command -v add-zsh-hook >/dev/null 2>&1; then
  add-zsh-hook precmd __intentshell_precmd
else
  precmd_functions+=(__intentshell_precmd)
fi

# ---------------------------------------------------------------------------
# Sensible Navigation — cd ... (same as Bash: .. = 1 up, ... = 2 up, etc.)
# ---------------------------------------------------------------------------
if [[ -z "${__INTENTSHELL_SENSIBLE_CD:-}" ]]; then
  __INTENTSHELL_SENSIBLE_CD=1
  cd() {
    if [[ $# -eq 1 && "$1" =~ '^\.\.\.+$' ]]; then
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
# Terminal entrance — Scuttle in Style (in-place ANSI pixel-art, Zsh interactive)
# ---------------------------------------------------------------------------
if [[ -z "${__INTENTSHELL_ENTRANCE_DONE:-}" ]] && [[ -o interactive ]]; then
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

ai() {
  if (( $# == 0 )); then
    echo "Usage: ai <natural language request>" >&2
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
  unset _p
fi

if ! command -v softshell >/dev/null 2>&1; then
  for _p in "/usr/bin/softshell" "/usr/local/bin/softshell" "$HOME/.local/bin/softshell"; do
    if [[ -x "$_p" ]]; then
      softshell() { "$_p" "$@"; }
      break
    fi
  done
  unset _p
fi

intent-off() { export INTENTSHELL_DISABLE=1; echo "IntentShell disabled for this session."; }
intent-on()  { unset INTENTSHELL_DISABLE; echo "IntentShell re-enabled."; }

# End of IntentShell Zsh integration
