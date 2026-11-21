#!/usr/bin/env bash
# SoftShell / IntentShell — source uninstaller
set -euo pipefail

echo "SoftShell uninstaller"

# Remove shell hooks
for td in \
  "./shell/teardown-shell.sh" \
  "/usr/share/softshell/shell/teardown-shell.sh" \
  "/usr/share/intentshell/shell/teardown-shell.sh" \
  "/usr/local/share/softshell/shell/teardown-shell.sh" \
  "/usr/local/share/intentshell/shell/teardown-shell.sh" \
  "$HOME/.local/share/softshell/shell/teardown-shell.sh" \
  "$HOME/.local/share/intentshell/shell/teardown-shell.sh"; do
  if [[ -f "$td" ]]; then
    bash "$td" 2>&1 || true
    break
  fi
done

for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
  if [[ -f "$rc" ]] && grep -q "IntentShell >>>" "$rc" 2>/dev/null; then
    tmp="$(mktemp)"
    awk '/# IntentShell >>>/ {skip=1; next} /# IntentShell <<</ {skip=0; next} !skip' "$rc" > "$tmp"
    bak="${rc}.pre-softshell-remove.$(date +%Y%m%d%H%M%S).bak"
    cp -a "$rc" "$bak"
    cat "$tmp" > "$rc"
    rm -f "$tmp"
    echo "Removed hook from $rc (backup $bak)"
  fi
done

for dir in \
  "/usr/share/softshell" \
  "/usr/share/intentshell" \
  "/usr/local/share/softshell" \
  "/usr/local/share/intentshell" \
  "$HOME/.local/share/softshell" \
  "$HOME/.local/share/intentshell"; do
  if [[ -d "$dir" ]]; then
    if [[ $EUID -eq 0 ]] || [[ "$dir" == "$HOME"* ]]; then
      echo "Removing $dir ..."
      rm -rf "$dir"
    else
      echo "Skipping $dir (needs sudo: sudo rm -rf $dir)"
    fi
  fi
done

for bin in \
  "/usr/bin/softshell" \
  "/usr/bin/intent" \
  "/usr/local/bin/softshell" \
  "/usr/local/bin/intent" \
  "$HOME/.local/bin/softshell" \
  "$HOME/.local/bin/intent"; do
  if [[ -f "$bin" ]] || [[ -L "$bin" ]]; then
    if [[ $EUID -eq 0 ]] || [[ "$bin" == "$HOME"* ]]; then
      echo "Removing $bin ..."
      rm -f "$bin"
    else
      echo "Skipping $bin (needs sudo)"
    fi
  fi
done

echo "Done. Restart your shell."
