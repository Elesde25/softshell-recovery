#!/usr/bin/env bash
# Rebuild SoftShell's isolated Python test environment without touching system Python.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PYTHON_BIN="${PYTHON:-python3}"
"$PYTHON_BIN" - <<'PY'
import sys
if sys.version_info[:2] != (3, 11):
    raise SystemExit(
        "The checked-in test lock targets Python 3.11; "
        f"found {sys.version.split()[0]}. Use Python 3.11 or deliberately refresh the lock."
    )
PY

if [[ ! -x .venv/bin/python ]]; then
  "$PYTHON_BIN" -m venv .venv
fi
VENV_PY=.venv/bin/python
"$VENV_PY" - <<'PY'
import sys
if sys.version_info[:2] != (3, 11):
    raise SystemExit(
        "The existing .venv does not match requirements-test.lock (Python 3.11); "
        "preserve it and select a matching interpreter/environment deliberately."
    )
PY
"$VENV_PY" -m pip install -r requirements-test.lock
"$VENV_PY" -m pip install --no-build-isolation --no-deps -e .

printf '\nPython test dependencies installed in %s/.venv\n' "$ROOT"
printf 'This script does not install or modify system packages.\n'
if ! "$VENV_PY" -c 'from PySide6.QtWidgets import QApplication' >/dev/null 2>&1; then
  cat <<'MSG'
NOTE: PySide6 is installed but Qt cannot load its native Linux libraries.
On Ubuntu, install the required system packages using the OS package manager:
  sudo apt install libgl1 libegl1 libxkbcommon0 libdbus-1-3 python3-tk
This script intentionally does not run sudo/apt. For Python Tk fallback,
python3-tk must match the Python interpreter that will run SoftShell.
MSG
fi
if ! "$VENV_PY" -c 'import tkinter' >/dev/null 2>&1; then
  echo 'NOTE: tkinter is unavailable in this interpreter (Tk fallback tests will be limited).'
fi

if [[ "${1:-}" == "--test" ]]; then
  shift
  QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}" .venv/bin/python -m pytest -o addopts='' "$@"
else
  cat <<'MSG'
To run the regression suite:
  QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -o addopts=''
To run it from this script after setup:
  scripts/setup-test-env.sh --test
MSG
fi
