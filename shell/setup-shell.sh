#!/usr/bin/env bash
# Idempotently add or upgrade IntentShell / SoftShell hook block in a user's rc files.
# Preserves all user configuration and custom comments outside the managed markers.

set -euo pipefail

if [[ -z "${INTENTSHELL_SHARE:-}" ]]; then
  if [[ -d "/usr/share/softshell/shell" ]]; then
    INTENTSHELL_SHARE="/usr/share/softshell"
  else
    INTENTSHELL_SHARE="/usr/share/intentshell"
  fi
fi

MARKER_START="# IntentShell >>>"
MARKER_END="# IntentShell <<<"

resolve_target_user() {
  if [[ -n "${SUDO_USER:-}" ]] && [[ "${SUDO_USER}" != "root" ]]; then
    echo "${SUDO_USER}"
    return
  fi
  if [[ $EUID -ne 0 ]]; then
    id -un
    return
  fi
  local u
  u="$(logname 2>/dev/null || true)"
  if [[ -n "$u" ]] && [[ "$u" != "root" ]]; then
    echo "$u"
    return
  fi
  awk -F: '$3 >= 1000 && $3 < 60000 && $7 ~ /(bash|zsh)$/ { print $1; exit }' /etc/passwd
}

TARGET_USER="${1:-$(resolve_target_user)}"
if [[ -z "$TARGET_USER" ]]; then
  echo "[softshell] Could not determine non-root user; run 'softshell enable' as your user." >&2
  exit 0
fi

if [[ $EUID -ne 0 && -z "${1:-}" && -n "${HOME:-}" ]]; then
  USER_HOME="$HOME"
else
  USER_HOME="$(getent passwd "$TARGET_USER" | cut -d: -f6)"
fi
if [[ -z "$USER_HOME" ]] || [[ ! -d "$USER_HOME" ]]; then
  echo "[softshell] Home directory for $TARGET_USER not found; skipping." >&2
  exit 0
fi

USER_GROUP="$(id -gn "$TARGET_USER" 2>/dev/null || echo "$TARGET_USER")"

build_block() {
  local shell_kind="$1"
  cat <<EOF
$MARKER_START
# Managed by SoftShell — remove with: softshell disable (or uninstall)
if [ -f "$INTENTSHELL_SHARE/shell/intentshell.${shell_kind}" ]; then
  . "$INTENTSHELL_SHARE/shell/intentshell.${shell_kind}"
fi
$MARKER_END
EOF
}

install_into_rc() {
  local rc_file="$1"
  local shell_kind="$2"
  local block
  block="$(build_block "$shell_kind")"

  if [[ ! -f "$rc_file" ]]; then
    if [[ "$shell_kind" == "bash" ]]; then
      touch "$rc_file"
      chown "$TARGET_USER:$USER_GROUP" "$rc_file" 2>/dev/null || true
    else
      return 0
    fi
  fi

  if grep -qF "$MARKER_START" "$rc_file" 2>/dev/null && grep -qF "$MARKER_END" "$rc_file" 2>/dev/null; then
    # Upgrade managed block in-place while preserving 100% of user config & custom comments outside markers.
    local tmp bfile
    tmp="$(mktemp "${rc_file}.softshell.XXXXXX")"
    bfile="$(mktemp "${rc_file}.block.XXXXXX")"
    printf "%s\n" "$block" > "$bfile"
    awk -v start="$MARKER_START" -v end="$MARKER_END" -v bfile="$bfile" '
      $0 == start {
        if (!replaced) {
          while ((getline bline < bfile) > 0) print bline
          close(bfile)
          replaced = 1
        }
        in_block = 1
        next
      }
      $0 == end {
        in_block = 0
        next
      }
      !in_block { print }
    ' "$rc_file" > "$tmp"
    rm -f "$bfile"
    chmod --reference="$rc_file" "$tmp" 2>/dev/null || true
    chown "$TARGET_USER:$USER_GROUP" "$tmp" 2>/dev/null || true
    mv "$tmp" "$rc_file"
    echo "[softshell] Refreshed managed hook in $rc_file (user config & comments preserved)"
    return 0
  fi

  local bak="${rc_file}.pre-intentshell.$(date +%Y%m%d%H%M%S).bak"
  cp -a "$rc_file" "$bak" 2>/dev/null || true
  chown "$TARGET_USER:$USER_GROUP" "$bak" 2>/dev/null || true

  {
    echo ""
    echo "$block"
  } >> "$rc_file"

  chown "$TARGET_USER:$USER_GROUP" "$rc_file" 2>/dev/null || true
  echo "[softshell] Installed hook into $rc_file"
}

report_workarounds() {
  local found=0
  if [[ "$INTENTSHELL_SHARE" == "/usr/share/softshell" || -x "/usr/bin/softshell" ]]; then
    local uw
    for uw in "$USER_HOME/.local/bin/softshell" "$USER_HOME/.local/bin/intent" "$USER_HOME/bin/softshell" "$USER_HOME/bin/intent"; do
      if [[ -f "$uw" ]] && ! grep -q "IntentShell launcher" "$uw" 2>/dev/null; then
        echo "[softshell] Migration note: temporary user wrapper detected at $uw"
        echo "            Safe cleanup: mv \"$uw\" \"${uw}.bak\" && hash -r"
        found=1
      fi
    done
  fi

  local rc
  for rc in "$USER_HOME/.bashrc" "$USER_HOME/.bash_aliases" "$USER_HOME/.zshrc"; do
    [[ -f "$rc" ]] || continue
    if awk -v s="$MARKER_START" -v e="$MARKER_END" '
      $0 == s { b=1; next }
      $0 == e { b=0; next }
      !b && $0 !~ /^[[:space:]]*#/ && $0 ~ /__intentshell_python[[:space:]]*\(/ { exit 0 }
      END { exit 1 }
    ' "$rc" 2>/dev/null; then
      echo "[softshell] Migration note: custom __intentshell_python() override detected in $rc"
      echo "            Built-in interpreter resolution is now active; you may safely remove that override and run: softshell doctor"
      found=1
    fi
  done
  return 0
}

install_into_rc "$USER_HOME/.bashrc" "bash"

USER_SHELL="$(getent passwd "$TARGET_USER" | cut -d: -f7)"
if [[ -f "$USER_HOME/.zshrc" ]] || [[ "$USER_SHELL" == *zsh ]]; then
  if [[ ! -f "$USER_HOME/.zshrc" ]]; then
    touch "$USER_HOME/.zshrc"
    chown "$TARGET_USER:$USER_GROUP" "$USER_HOME/.zshrc" 2>/dev/null || true
  fi
  install_into_rc "$USER_HOME/.zshrc" "zsh"
fi

report_workarounds || true
