#!/usr/bin/env bash
# SoftShell — macOS Setup Script
# Idempotently install SoftShell hooks into Bash and Zsh profiles on macOS.
# Run with: bash setup-macos.sh

set -euo pipefail

# Determine installation share directory
SHARE_DIR=""
if [[ -d "/usr/local/share/softshell/shell" ]]; then
  SHARE_DIR="/usr/local/share/softshell"
elif [[ -d "/opt/softshell/shell" ]]; then
  SHARE_DIR="/opt/softshell"
elif [[ -d "$HOME/.local/share/softshell/shell" ]]; then
  SHARE_DIR="$HOME/.local/share/softshell"
elif [[ -d "$HOME/Library/Application Support/softshell/shell" ]]; then
  SHARE_DIR="$HOME/Library/Application Support/softshell"
else
  # Try to find from script location
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  SHARE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
fi

HOOK_BASH="$SHARE_DIR/shell/intentshell.bash"
HOOK_ZSH="$SHARE_DIR/shell/intentshell.zsh"

if [[ ! -f "$HOOK_BASH" ]]; then
  echo "[softshell] Bash hook not found at $HOOK_BASH" >&2
  exit 1
fi
if [[ ! -f "$HOOK_ZSH" ]]; then
  echo "[softshell] Zsh hook not found at $HOOK_ZSH" >&2
  exit 1
fi

echo "SoftShell macOS Setup"
echo "Share directory: $SHARE_DIR"
echo ""

MARKER_START="# SoftShell >>>"
MARKER_END="# SoftShell <<<"

build_block() {
  local shell_kind="$1"
  cat <<EOF
$MARKER_START
# Managed by SoftShell — remove with: softshell disable (or uninstall)
if [ -f "$SHARE_DIR/shell/intentshell.${shell_kind}" ]; then
  . "$SHARE_DIR/shell/intentshell.${shell_kind}"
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
    else
      return 0
    fi
  fi

  if grep -qF "$MARKER_START" "$rc_file" 2>/dev/null && grep -qF "$MARKER_END" "$rc_file" 2>/dev/null; then
    # Upgrade managed block in-place while preserving user config outside markers.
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
    cp "$tmp" "$rc_file"
    rm -f "$tmp"
    echo "[softshell] Refreshed managed hook in $rc_file (user config & comments preserved)"
    return 0
  fi

  local bak="${rc_file}.pre-softshell.$(date +%Y%m%d%H%M%S).bak"
  cp -a "$rc_file" "$bak" 2>/dev/null || true

  {
    echo ""
    echo "$block"
  } >> "$rc_file"

  echo "[softshell] Installed hook into $rc_file"
}

# Install for current user
install_into_rc "$HOME/.bashrc" "bash"

# Zsh - check if .zshrc exists or if zsh is the default shell
USER_SHELL="$(dscl . -read /Users/"$USER" UserShell 2>/dev/null | cut -d' ' -f2 || echo "/bin/zsh")"
if [[ -f "$HOME/.zshrc" ]] || [[ "$USER_SHELL" == *zsh ]]; then
  if [[ ! -f "$HOME/.zshrc" ]]; then
    touch "$HOME/.zshrc"
  fi
  install_into_rc "$HOME/.zshrc" "zsh"
fi

# Fish shell (optional)
if [[ -d "$HOME/.config/fish" ]]; then
  FISH_CONFIG="$HOME/.config/fish/config.fish"
  FISH_MARKER_START="# SoftShell >>>"
  FISH_MARKER_END="# SoftShell <<<"
  FISH_BLOCK="# SoftShell >>>\n# Managed by SoftShell — remove with: softshell disable (or uninstall)\nif test -f \"$SHARE_DIR/shell/intentshell.fish\"\n  source \"$SHARE_DIR/shell/intentshell.fish\"\nend\n# SoftShell <<<"
  # Note: Fish hook not yet implemented, placeholder for future
  echo "[softshell] Fish shell config directory found (Fish hook not yet implemented)"
fi

echo ""
echo "Setup complete!"
echo "Restart your terminal or run: source ~/.bashrc (or ~/.zshrc)"
echo "Run 'softshell doctor' to verify installation."