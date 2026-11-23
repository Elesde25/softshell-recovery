#!/usr/bin/env bash
# Read-only M6 acceptance preflight. Does not install, configure, repair, or notify.
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
if [[ -n "${PYTHON:-}" ]]; then
  EXECUTABLE="$PYTHON"
elif [[ -n "${VIRTUAL_ENV:-}" && -x "${VIRTUAL_ENV}/bin/python" ]]; then
  EXECUTABLE="${VIRTUAL_ENV}/bin/python"
elif [[ -x "$ROOT/.venv/bin/python" ]]; then
  EXECUTABLE="$ROOT/.venv/bin/python"
else
  EXECUTABLE="python3"
fi
exec "$EXECUTABLE" -m intentshell.acceptance "$@"
