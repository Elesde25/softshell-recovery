#!/usr/bin/env bash
# Build SoftShell source ZIP
set -euo pipefail
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:-0.2.0}"
DIST_DIR="$PROJECT_ROOT/dist"
ZIP_NAME="softshell-${VERSION}-source.zip"
LEGACY_ZIP="intentshell-${VERSION}-source.zip"

mkdir -p "$DIST_DIR"
# Build from current tree (exclude build artifacts)
tmpdir="$(mktemp -d)"
# Use git if available to get clean list, else manual
if git -C "$PROJECT_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  # Include all tracked + docs, but exclude caches
  (cd "$PROJECT_ROOT" && git archive --format=tar HEAD | tar -x -C "$tmpdir")
  # Also ensure dist is not included
  rm -rf "$tmpdir/dist" 2>/dev/null || true
  (cd "$tmpdir" && zip -r "$DIST_DIR/$ZIP_NAME" . -q -x "*.pyc" -x "__pycache__/*")
else
  (cd "$PROJECT_ROOT" && zip -r "$DIST_DIR/$ZIP_NAME" . -x "*.git*" -x "dist/*" -x "__pycache__/*" -x "*.pyc" -x ".venv/*" -q)
fi
rm -rf "$tmpdir"
# Keep legacy filename as symlink/copy for backward compat
cp -a "$DIST_DIR/$ZIP_NAME" "$DIST_DIR/$LEGACY_ZIP" 2>/dev/null || true
echo "Built $DIST_DIR/$ZIP_NAME ($(du -h "$DIST_DIR/$ZIP_NAME" | cut -f1))"
ls -lh "$DIST_DIR"/*.zip 2>/dev/null | tail -10
