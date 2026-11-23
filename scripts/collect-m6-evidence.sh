#!/usr/bin/env bash
# Create a portable M6 evidence intake package. This script only runs the
# read-only acceptance preflight and copies explicitly selected evidence.
set -euo pipefail
umask 077
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
OUT=""
REPORT=""
ATTACHMENTS=()
usage() {
  cat <<'EOF'
Usage: scripts/collect-m6-evidence.sh --output NEW_DIRECTORY [--report HARNESS.json] [--attachment FILE ...]

Without --report, runs the existing acceptance harness in --skip-tests mode.
No project tests, installer, package manager, repair, service mutation, or notification is run.
Output directory must not already exist. Attachments are copied by basename and never executed.
EOF
}
while (($#)); do
  case "$1" in
    --output) (($# >= 2)) || { usage >&2; exit 2; }; OUT="$2"; shift 2 ;;
    --report) (($# >= 2)) || { usage >&2; exit 2; }; REPORT="$2"; shift 2 ;;
    --attachment) (($# >= 2)) || { usage >&2; exit 2; }; ATTACHMENTS+=("$2"); shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done
[[ -n "$OUT" ]] || { echo '--output is required' >&2; usage >&2; exit 2; }
[[ ! -e "$OUT" && ! -L "$OUT" ]] || { echo 'Refusing to overwrite an existing output path' >&2; exit 2; }
parent="$(dirname -- "$OUT")"
[[ -d "$parent" ]] || { echo 'Output parent directory must already exist' >&2; exit 2; }
mkdir -- "$OUT"
OUT="$(cd -- "$OUT" && pwd)"
mkdir -- "$OUT/attachments"

copy_input() {
  local input="$1" base="$2"
  [[ -f "$input" && ! -L "$input" ]] || { echo "Input must be a regular, non-symlink file: $input" >&2; return 1; }
  [[ "$base" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$ ]] || { echo "Unsafe evidence filename: $base" >&2; return 1; }
  [[ ! -e "$OUT/attachments/$base" ]] || { echo "Duplicate evidence filename: $base" >&2; return 1; }
  cp -- "$input" "$OUT/attachments/$base"
}

if [[ -n "$REPORT" ]]; then
  [[ -f "$REPORT" && ! -L "$REPORT" ]] || { echo 'Report must be a regular, non-symlink JSON file' >&2; exit 2; }
  cp -- "$REPORT" "$OUT/acceptance.json"
else
  if ! bash "$ROOT/scripts/m6-native-acceptance.sh" --skip-tests --output "$OUT/acceptance.json"; then
    printf '%s\n' 'Preflight did not complete; this package is incomplete and must not be used as acceptance evidence.' > "$OUT/PACKAGE_INCOMPLETE.txt"
    exit 1
  fi
fi
for input in "${ATTACHMENTS[@]}"; do
  base="$(basename -- "$input")"
  copy_input "$input" "$base"
done
cp -- "$ROOT/src/intentshell/acceptance_reconcile.py" "$OUT/acceptance_reconcile.py"
cp -- "$ROOT/docs/M6_ACCEPTANCE_MATRIX.md" "$OUT/M6_ACCEPTANCE_MATRIX.md"
cp -- "$ROOT/docs/M6_NATIVE_ACCEPTANCE_CHECKLIST.md" "$OUT/M6_NATIVE_ACCEPTANCE_CHECKLIST.md"
cp -- "$ROOT/docs/ACCEPTANCE_EVIDENCE_RECONCILER.md" "$OUT/ACCEPTANCE_EVIDENCE_RECONCILER.md"
cat > "$OUT/evidence-template.json" <<'EOF'
{
  "schema_version": 1,
  "evidence": []
}
EOF
cat > "$OUT/COLLECTION_README.md" <<'EOF'
# SoftShell M6 Evidence Package

This package was assembled offline by the read-only evidence collector. It contains one native acceptance preflight JSON report, the reconciler, the matrix/checklist, a sidecar template, any explicitly supplied attachments, and `SHA256SUMS`.

1. Verify package bytes: `sha256sum -c SHA256SUMS`.
2. Inspect `acceptance.json`. It records preflight observations only; it is not GUI, founder or physical GPU acceptance.
3. Copy `evidence-template.json` to `review.json`, add requirement-specific human review records, and copy reviewed files into `attachments/`. Keep references relative to this directory (for example `attachments/screen.png`) and include their hashes. Preserve the original manifest unchanged. After the sidecar is complete, create a new package manifest:
   `find . -type f ! -name SHA256SUMS ! -name SHA256SUMS.review -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS.review`
4. Reconcile offline:
   `python3 acceptance_reconcile.py --report acceptance.json --evidence review.json --manifest SHA256SUMS.review --review-sidecar-sha256 "$(sha256sum review.json | cut -d ' ' -f1)" --out-dir reconciliation`
   The explicit digest flag records that a human reviewed that exact sidecar; it does not authenticate the reviewer. Preserve the original collection and manifests unchanged.
5. Review provenance fields. A hash proves content consistency only. Host identity, manual approval, visual review and hardware claims remain reported/self-asserted unless independently verified outside this tool.

No imported attachment is executed. Do not include credentials, tokens, private unrelated files, or unredacted personal data. Do not install packages, modify configuration, induce incidents, send notifications, approve repairs, or run Rescue execution/rollback during acceptance.
EOF
# Manifest excludes itself, so it can verify every collected payload deterministically.
(
  cd -- "$OUT"
  find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS
)
printf 'Portable evidence package created: %s\n' "$OUT"
printf 'Verify with: (cd %q && sha256sum -c SHA256SUMS)\n' "$OUT"
