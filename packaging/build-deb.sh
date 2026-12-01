#!/usr/bin/env bash
# Build SoftShell .deb packages for editions (standard, plain, headless)
# Usage: ./packaging/build-deb.sh 0.6.11 [all|amd64] [standard|plain|headless|all]
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="${1:-0.6.11}"
ARCH="${2:-all}"
EDITION="${3:-all}"
DIST_DIR="$PROJECT_ROOT/dist"

EDITIONS=("standard" "plain" "headless")
if [[ "$EDITION" == "all" ]]; then
    BUILD_EDITIONS=("${EDITIONS[@]}")
else
    BUILD_EDITIONS=("$EDITION")
fi

echo "Building SoftShell ${VERSION} (${ARCH}) for editions: ${BUILD_EDITIONS[*]} -> $DIST_DIR"

mkdir -p "$DIST_DIR"

for ED in "${BUILD_EDITIONS[@]}"; do
    echo ""
    echo "=== Building edition: $ED ==="

    PKG_NAME="softshell"
    if [[ "$ED" != "standard" ]]; then
        PKG_NAME="softshell-${ED}"
    fi
    PKG_DIR="$DIST_DIR/${PKG_NAME}_${VERSION}_${ARCH}"

    rm -rf "$PKG_DIR"
    mkdir -p "$PKG_DIR/DEBIAN" "$PKG_DIR/usr/bin" "$PKG_DIR/usr/share/softshell/shell" "$PKG_DIR/usr/share/softshell/src" "$PKG_DIR/usr/share/doc/$PKG_NAME" "$PKG_DIR/usr/share/lintian/overrides"
    mkdir -p "$PKG_DIR/usr/share/intentshell"

    # Edition-specific dependencies and descriptions
    case "$ED" in
        standard)
            DEPENDS="python3 (>= 3.9), bash | zsh, coreutils"
            RECOMMENDS="lsof, procps, git, python3-pyside6 | python3-tk, python3-psutil"
            SUGGESTS="python3-pyside6, python3-tk, python3-psutil, python3-pip"
            DESCRIPTION="SoftShell — Hard commands. Soft landing.
 SoftShell understands intent, corrects common command mistakes,
 diagnoses failures, and safely resolves problems inside Bash and Zsh.
 It provides deterministic corrections, contextual inspection, optional
 local AI reasoning, natural-language commands, and adaptive learning.
 Full edition: mascots, artwork, companion, personality, entrance animations.
 .
 Formerly IntentShell. Works inside existing terminal emulators without
 paid APIs. Terminal problems making you crabby?"
            ;;
        plain)
            DEPENDS="python3 (>= 3.9), bash | zsh, coreutils"
            RECOMMENDS="lsof, procps, git"
            SUGGESTS="python3-pip"
            DESCRIPTION="SoftShell (Plain Edition) — Core corrections & ShellSpeak only.
 This edition provides deterministic corrections, contextual inspection,
 optional local AI reasoning, natural-language commands, and adaptive learning.
 No mascots, artwork, companion, personality, or entrance animations.
 .
 Works inside existing terminal emulators without paid APIs."
            ;;
        headless)
            DEPENDS="python3 (>= 3.9), bash | zsh, coreutils"
            RECOMMENDS="lsof, procps, git"
            SUGGESTS="python3-pip"
            DESCRIPTION="SoftShell (Headless Edition) — CLI only, no GUI.
 This edition provides deterministic corrections, contextual inspection,
 optional local AI reasoning, natural-language commands, and adaptive learning.
 No mascots, artwork, companion, personality, entrance animations, or GUI.
 Optimized for servers and headless environments.
 .
 Works inside existing terminal emulators without paid APIs."
            ;;
    esac

    cat > "$PKG_DIR/DEBIAN/control" <<EOF
Package: $PKG_NAME
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Maintainer: SoftShell <hello@softshell.example>
Depends: $DEPENDS
Recommends: $RECOMMENDS
Suggests: $SUGGESTS
Conflicts: intentshell
Replaces: intentshell
Provides: intentshell
Description: $DESCRIPTION
Homepage: https://github.com/softshell/softshell
EOF

    # Copy payload
    cp -r "$PROJECT_ROOT/src" "$PKG_DIR/usr/share/softshell/"
    cp -r "$PROJECT_ROOT/shell" "$PKG_DIR/usr/share/softshell/"
    cp -r "$PROJECT_ROOT/docs" "$PKG_DIR/usr/share/softshell/" 2>/dev/null || true
    [[ -f "$PROJECT_ROOT/README.md" ]] && cp "$PROJECT_ROOT/README.md" "$PKG_DIR/usr/share/softshell/" || true
    [[ -f "$PROJECT_ROOT/pyproject.toml" ]] && cp "$PROJECT_ROOT/pyproject.toml" "$PKG_DIR/usr/share/softshell/" || true
    [[ -f "$PROJECT_ROOT/LICENSE" ]] && cp "$PROJECT_ROOT/LICENSE" "$PKG_DIR/usr/share/softshell/" || true

    # Legacy symlink for backward compat
    ln -s softshell "$PKG_DIR/usr/share/intentshell-legacy-link" 2>/dev/null || true
    mkdir -p "$PKG_DIR/usr/share/intentshell/shell"
    ln -snf ../softshell/src "$PKG_DIR/usr/share/intentshell/src"
    for f in intentshell.bash intentshell.zsh setup-shell.sh teardown-shell.sh; do
      if [[ -f "$PROJECT_ROOT/shell/$f" ]]; then
        cp "$PROJECT_ROOT/shell/$f" "$PKG_DIR/usr/share/intentshell/shell/$f"
      fi
    done

    # Wrappers: both /usr/bin/intent and /usr/bin/softshell (and edition-specific)
    for bin in intent softshell; do
        if [[ "$ED" != "standard" ]]; then
            BIN_NAME="${bin}-${ED}"
        else
            BIN_NAME="${bin}"
        fi
    cat > "$PKG_DIR/usr/bin/$BIN_NAME" <<'PYEOF'
#!/usr/bin/env bash
# SoftShell Debian package launcher — pins validated /usr/bin/python3 + /usr/share/softshell/src
set -euo pipefail

if [[ -d "/usr/share/softshell/src" ]]; then
  _SS_SRC="/usr/share/softshell/src"
elif [[ -d "/usr/share/intentshell/src" ]]; then
  _SS_SRC="/usr/share/intentshell/src"
else
  echo "SoftShell error: package source directory (/usr/share/softshell/src) is missing. Reinstall the softshell package." >&2
  exit 1
fi

_SS_PY=""
if [[ -n "${SOFTSHELL_PYTHON:-}" ]]; then
  if [[ -x "${SOFTSHELL_PYTHON}" ]] && PYTHONPATH="$_SS_SRC" "${SOFTSHELL_PYTHON}" -c 'import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
    _SS_PY="${SOFTSHELL_PYTHON}"
  else
    echo "SoftShell error: SOFTSHELL_PYTHON=${SOFTSHELL_PYTHON} failed validation (requires Python >= 3.9 and importable SoftShell)." >&2
    exit 1
  fi
else
  for _cand in /usr/bin/python3 /usr/bin/python3.15 /usr/bin/python3.14 /usr/bin/python3.13 /usr/bin/python3.12 /usr/bin/python3.11 /usr/bin/python3.10 /usr/bin/python3.9; do
    if [[ -x "$_cand" ]] && PYTHONPATH="$_SS_SRC" "$_cand" -c 'import sys, intentshell; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' >/dev/null 2>&1; then
      _SS_PY="$_cand"
      break
    fi
  done
fi

if [[ -z "$_SS_PY" ]]; then
  echo "SoftShell error: no compatible Debian system Python (/usr/bin/python3 >= 3.9) is available." >&2
  echo "Install system Python 3 with: sudo apt install python3" >&2
  exit 1
fi

export PYTHONPATH="${_SS_SRC}${PYTHONPATH:+:$PYTHONPATH}"
if [[ "$_SS_PY" == "/usr/bin/python3" ]]; then
  exec /usr/bin/python3 -m intentshell "$@"
else
  exec "$_SS_PY" -m intentshell "$@"
fi
PYEOF
      chmod 755 "$PKG_DIR/usr/bin/$BIN_NAME"
    done

    # Create symlinks for standard edition (softshell -> softshell-standard, etc.)
    if [[ "$ED" != "standard" ]]; then
        ln -sf "softshell-${ED}" "$PKG_DIR/usr/bin/softshell"
        ln -sf "intent-${ED}" "$PKG_DIR/usr/bin/intent"
    fi

    # Remove the temp link artifact if present
    rm -f "$PKG_DIR/usr/share/intentshell-legacy-link" 2>/dev/null || true

    # Cleanup __pycache__ from package
    find "$PKG_DIR/usr/share" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find "$PKG_DIR/usr/share" -name "*.pyc" -delete 2>/dev/null || true

    # Docs
    cp "$PROJECT_ROOT/README.md" "$PKG_DIR/usr/share/doc/$PKG_NAME/README.md" 2>/dev/null || true
    cat > "$PKG_DIR/usr/share/doc/$PKG_NAME/changelog.Debian" <<EOF
$PKG_NAME ($VERSION) stable; urgency=medium

  * SoftShell ${ED} edition: Hard commands. Soft landing.
  * Phase 2 validation pass: 59/59 checks, tar flag fix, typo bias,
    startup +2ms, archive canonical flags, LIMITATIONS documented.
  * Backward compat: intent CLI and /usr/share/intentshell path kept.

 -- SoftShell <hello@softshell.example>  $(date -R)
EOF
    gzip -9n "$PKG_DIR/usr/share/doc/$PKG_NAME/changelog.Debian" 2>/dev/null || true
    cat > "$PKG_DIR/usr/share/doc/$PKG_NAME/copyright" <<'EOF'
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Source: https://github.com/softshell/softshell

Files: *
Copyright: 2026 SoftShell (formerly IntentShell)
License: MIT
 Permission is hereby granted, free of charge, to any person obtaining a copy
 of this software and associated documentation files (the "Software"), to deal
 in the Software without restriction, including without limitation the rights
 to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 copies of the Software, and to permit persons to whom the Software is
 furnished to do so, subject to the following conditions:
 .
 The above copyright notice and this permission notice shall be included in
 all copies or substantial portions of the Software.
 .
 THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
 THE SOFTWARE.
EOF

    # postinst: install shell hooks for the installing user
    cat > "$PKG_DIR/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ -x /usr/share/softshell/shell/setup-shell.sh ]; then
  /usr/share/softshell/shell/setup-shell.sh 2>&1 || true
elif [ -x /usr/share/intentshell/shell/setup-shell.sh ]; then
  /usr/share/intentshell/shell/setup-shell.sh 2>&1 || true
fi
echo "SoftShell installed. Hard commands. Soft landing. 🦀"
echo "Restart your shell or run: source ~/.bashrc"
echo "Check: intent status  |  softshell status  |  intent doctor"
exit 0
EOF

    cat > "$PKG_DIR/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
case "${1:-}" in
  remove|purge|deconfigure)
    if [ -x /usr/share/softshell/shell/teardown-shell.sh ]; then
      /usr/share/softshell/shell/teardown-shell.sh 2>&1 || true
    elif [ -x /usr/share/intentshell/shell/teardown-shell.sh ]; then
      /usr/share/intentshell/shell/teardown-shell.sh 2>&1 || true
    fi
    ;;
esac
exit 0
EOF

    cat > "$PKG_DIR/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = "purge" ]; then
  rm -rf /usr/share/softshell 2>/dev/null || true
  rm -rf /usr/share/intentshell 2>/dev/null || true
fi
exit 0
EOF

    chmod 755 "$PKG_DIR/DEBIAN/postinst" "$PKG_DIR/DEBIAN/prerm" "$PKG_DIR/DEBIAN/postrm"

    cat > "$PKG_DIR/usr/share/lintian/overrides/$PKG_NAME" <<'EOF'
softshell: extra-license-file
softshell: no-manual-page
EOF

    dpkg-deb --build --root-owner-group "$PKG_DIR" 2>&1
    echo "Built $PKG_DIR.deb"
    ls -lh "$DIST_DIR"/*.deb 2>/dev/null | tail -5
done

# Also build legacy-transitional dummy for upgrade path (standard edition only)
LEGACY_PKG="intentshell"
LEGACY_DIR="$DIST_DIR/${LEGACY_PKG}_${VERSION}_${ARCH}"
rm -rf "$LEGACY_DIR"
mkdir -p "$LEGACY_DIR/DEBIAN"
cat > "$LEGACY_DIR/DEBIAN/control" <<EOF
Package: $LEGACY_PKG
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Maintainer: SoftShell <hello@softshell.example>
Depends: softshell (= $VERSION)
Description: Transitional package — IntentShell is now SoftShell
 This is a transitional dummy package. Install softshell instead.
Homepage: https://github.com/softshell/softshell
EOF
printf "#!/bin/sh\nexit 0\n" > "$LEGACY_DIR/DEBIAN/postinst"
chmod 755 "$LEGACY_DIR/DEBIAN/postinst"
dpkg-deb --build --root-owner-group "$LEGACY_DIR" 2>&1
echo "Built $LEGACY_DIR.deb"
ls -lh "$DIST_DIR"/*.deb 2>/dev/null | tail -10

echo ""
echo "=== All editions built ==="
ls -lh "$DIST_DIR"/*.deb