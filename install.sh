#!/usr/bin/env bash
# SoftShell / IntentShell — source installer (works from repo or source ZIP)
# Usage: ./install.sh [--prefix /usr/local] [--user] [--python /path/to/python3]
set -euo pipefail

PREFIX="/usr/local"
USER_ONLY=0
SHARE_SUB="share/softshell"
EXPLICIT_PY="${SOFTSHELL_PYTHON:-}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --prefix) PREFIX="$2"; shift 2 ;;
    --user) USER_ONLY=1; PREFIX="$HOME/.local"; shift ;;
    --python) EXPLICIT_PY="$2"; shift 2 ;;
    --help|-h) echo "Usage: $0 [--prefix PATH] [--user] [--python /path/to/python3]"; exit 0 ;;
    *) echo "Unknown arg: $1" >&2; exit 1 ;;
  esac
done

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
echo "SoftShell installer"
echo "  Source: $PROJECT_ROOT"
echo "  Prefix: $PREFIX"

INSTALL_ROOT="$PREFIX/$SHARE_SUB"
BIN_DIR="$PREFIX/bin"

# Resolve and validate installation Python >= 3.9 before copying/activating
resolve_install_python() {
  local cand
  if [[ -n "$EXPLICIT_PY" ]]; then
    if [[ "$EXPLICIT_PY" != */* ]]; then
      EXPLICIT_PY="$(command -v "$EXPLICIT_PY" 2>/dev/null || true)"
    fi
    if [[ -n "$EXPLICIT_PY" && -x "$EXPLICIT_PY" ]] && PYTHONPATH="$PROJECT_ROOT/src" "$EXPLICIT_PY" -c 'import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
      printf "%s\n" "$EXPLICIT_PY"
      return 0
    fi
    echo "Error: requested Python interpreter '$EXPLICIT_PY' is missing or incompatible (requires Python >= 3.9)." >&2
    exit 1
  fi

  local candidates=()
  if [[ -n "${VIRTUAL_ENV:-}" && -x "${VIRTUAL_ENV}/bin/python3" ]]; then
    candidates+=("${VIRTUAL_ENV}/bin/python3")
  fi
  candidates+=("/usr/bin/python3" "/usr/local/bin/python3")
  if command -v python3 >/dev/null 2>&1; then
    candidates+=("$(command -v python3)")
  fi

  for cand in "${candidates[@]}"; do
    [[ -n "$cand" && -x "$cand" ]] || continue
    if PYTHONPATH="$PROJECT_ROOT/src" "$cand" -c 'import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
      printf "%s\n" "$cand"
      return 0
    fi
  done

  echo "Error: no compatible Python >= 3.9 interpreter found." >&2
  exit 1
}

RESOLVED_PY="$(resolve_install_python)"
echo "  Python: $RESOLVED_PY"

# ---------------------------------------------------------------------------
# 1. Install Python package & shell scripts
# ---------------------------------------------------------------------------
echo "Installing to $INSTALL_ROOT ..."
mkdir -p "$INSTALL_ROOT"
if command -v rsync >/dev/null 2>&1; then
  rsync -a --exclude='.git' --exclude='__pycache__' --exclude='*.pyc' --exclude='.venv' --exclude='dist' --exclude='build' --exclude='.mypy_cache' --exclude='.pytest_cache' \
    "$PROJECT_ROOT/src/" "$INSTALL_ROOT/src/" 2>/dev/null || cp -r "$PROJECT_ROOT/src" "$INSTALL_ROOT/"
  rsync -a --exclude='.git' "$PROJECT_ROOT/shell/" "$INSTALL_ROOT/shell/" 2>/dev/null || cp -r "$PROJECT_ROOT/shell" "$INSTALL_ROOT/"
  rsync -a --exclude='.git' "$PROJECT_ROOT/docs/" "$INSTALL_ROOT/docs/" 2>/dev/null || true
  [[ -f "$PROJECT_ROOT/README.md" ]] && cp -a "$PROJECT_ROOT/README.md" "$INSTALL_ROOT/" || true
else
  cp -r "$PROJECT_ROOT/src" "$INSTALL_ROOT/" 2>/dev/null || true
  cp -r "$PROJECT_ROOT/shell" "$INSTALL_ROOT/" 2>/dev/null || true
  mkdir -p "$INSTALL_ROOT/docs"
  cp -r "$PROJECT_ROOT/docs" "$INSTALL_ROOT/" 2>/dev/null || true
fi

# Record validated installation interpreter for shell hooks & runtime.py
printf "%s\n" "$RESOLVED_PY" > "$INSTALL_ROOT/.python_interpreter"

# Create wrappers: bin/softshell and bin/intent
mkdir -p "$BIN_DIR"
for bin_name in softshell intent; do
cat > "$BIN_DIR/$bin_name" <<PYEOF
#!/usr/bin/env bash
# IntentShell launcher — pins validated installation interpreter + src
set -euo pipefail
SOFTSHELL_SHARE="\$(cd "\$(dirname "\$0")/../$SHARE_SUB" 2>/dev/null && pwd || echo "$INSTALL_ROOT")"
if [[ ! -d "\$SOFTSHELL_SHARE/src" ]]; then
  SOFTSHELL_SHARE="$INSTALL_ROOT"
fi
_SS_PY="\${SOFTSHELL_PYTHON:-}"
if [[ -z "\$_SS_PY" && -f "\$SOFTSHELL_SHARE/.python_interpreter" ]]; then
  IFS= read -r _SS_PY < "\$SOFTSHELL_SHARE/.python_interpreter" 2>/dev/null || true
fi
if [[ -z "\$_SS_PY" || ! -x "\$_SS_PY" ]]; then
  for _cand in "$RESOLVED_PY" /usr/bin/python3 /usr/local/bin/python3; do
    if [[ -x "\$_cand" ]] && PYTHONPATH="\$SOFTSHELL_SHARE/src" "\$_cand" -c 'import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
      _SS_PY="\$_cand"
      break
    fi
  done
fi
if [[ -z "\$_SS_PY" ]] || ! PYTHONPATH="\$SOFTSHELL_SHARE/src" "\$_SS_PY" -c 'import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
  echo "SoftShell error: no compatible Python >= 3.9 interpreter available for \$SOFTSHELL_SHARE/src." >&2
  exit 1
fi
export PYTHONPATH="\$SOFTSHELL_SHARE/src\${PYTHONPATH:+:\$PYTHONPATH}"
exec "\$_SS_PY" -m intentshell "\$@"
PYEOF
  chmod +x "$BIN_DIR/$bin_name"
done

echo "Installed softshell & intent to $BIN_DIR/"

# ---------------------------------------------------------------------------
# 2. Install shell hooks (preserves user config & custom comments)
# ---------------------------------------------------------------------------
echo ""
echo "Installing shell hooks..."
INTENTSHELL_SHARE="$INSTALL_ROOT" bash "$INSTALL_ROOT/shell/setup-shell.sh" 2>&1 || \
  INTENTSHELL_SHARE="$INSTALL_ROOT" bash "$PROJECT_ROOT/shell/setup-shell.sh" 2>&1 || true

# ---------------------------------------------------------------------------
# 3. Done
# ---------------------------------------------------------------------------
echo ""
echo "Done. Restart your shell or run: source ~/.bashrc"
echo "Check: softshell status  |  softshell doctor"
echo "To uninstall: softshell uninstall  or  ./uninstall.sh"
