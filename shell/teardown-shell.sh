#!/usr/bin/env bash
# IntentShell — remove shell hooks (idempotent)
set -euo pipefail

MARKER_START="# IntentShell >>>"
MARKER_END="# IntentShell <<<"

remove_from_rc() {
  local rc_file="$1"
  if [[ ! -f "$rc_file" ]]; then
    return 0
  fi
  if ! grep -qF "$MARKER_START" "$rc_file" 2>/dev/null; then
    echo "No IntentShell hook in $rc_file"
    return 0
  fi
  local tmp
  tmp="$(mktemp)"
  # Remove everything between markers inclusive
  awk -v start="$MARKER_START" -v end="$MARKER_END" '
    $0==start {skip=1; next}
    $0==end {skip=0; next}
    !skip
  ' "$rc_file" > "$tmp"
  # Backup before overwriting
  local bak="${rc_file}.pre-intentshell-remove.$(date +%Y%m%d%H%M%S).bak"
  cp -a "$rc_file" "$bak"
  cat "$tmp" > "$rc_file"
  rm -f "$tmp"
  echo "Removed IntentShell hook from $rc_file (backup: $bak)"
}

TARGET_HOME="$HOME"
if [[ -n "${SUDO_USER:-}" ]] && [[ "$SUDO_USER" != "root" ]]; then
  TARGET_HOME="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
  TARGET_HOME="${TARGET_HOME:-$HOME}"
fi

if [[ -n "${INTENTSHELL_RC:-}" ]]; then
  remove_from_rc "$INTENTSHELL_RC"
else
  for rc in "$TARGET_HOME/.bashrc" "$TARGET_HOME/.zshrc" "$HOME/.bashrc" "$HOME/.zshrc"; do
    remove_from_rc "$rc"
  done
fi

# Also remove disabled flag if present
for base in "${XDG_CONFIG_HOME:-$HOME/.config}" "${XDG_CONFIG_HOME:-$TARGET_HOME/.config}"; do
  flag="$base/intentshell/disabled"
  if [[ -f "$flag" ]]; then
    rm -f "$flag"
    echo "Removed disabled flag $flag"
  fi
done
