#!/usr/bin/env bash
# One-command read-only M6 preflight and evidence packaging. No installs, tests,
# configuration writes, repairs, privilege escalation, or imported-code execution.
set -euo pipefail
umask 077
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
ARCHIVE=""
EXPECTED_SHA256=""
OUT=""
usage() {
  cat <<'EOF'
Usage: scripts/m6-native-handoff.sh --source-archive VERIFIED_SOURCE.zip --source-sha256 TRUSTED_64_HEX_DIGEST --output NEW_PACKAGE_DIRECTORY

Verifies the ZIP's embedded SHA256SUMS and extracted source files, runs only the
existing Job 32 harness with --skip-tests, records bounded non-sensitive host/dependency
probes, then packages through the existing Job 38 collector. Existing output is refused.
No imported archive content is extracted or executed.
EOF
}
while (($#)); do
  case "$1" in
    --source-archive) (($# >= 2)) || { usage >&2; exit 2; }; ARCHIVE="$2"; shift 2 ;;
    --source-sha256) (($# >= 2)) || { usage >&2; exit 2; }; EXPECTED_SHA256="$2"; shift 2 ;;
    --output) (($# >= 2)) || { usage >&2; exit 2; }; OUT="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) printf 'Unknown option: %s\n' "$1" >&2; usage >&2; exit 2 ;;
  esac
done
[[ -n "$ARCHIVE" && -n "$EXPECTED_SHA256" && -n "$OUT" ]] || { usage >&2; exit 2; }
[[ "$EXPECTED_SHA256" =~ ^[0-9a-fA-F]{64}$ ]] || { echo 'Expected source SHA-256 must be exactly 64 hex characters' >&2; exit 2; }
[[ -f "$ARCHIVE" && ! -L "$ARCHIVE" ]] || { echo 'Source archive must be a regular non-symlink file' >&2; exit 2; }
[[ ! -e "$OUT" && ! -L "$OUT" ]] || { echo 'Refusing to overwrite existing output' >&2; exit 2; }
parent="$(dirname -- "$OUT")"
[[ -d "$parent" ]] || { echo 'Output parent must already exist' >&2; exit 2; }

# Standard library only; verifies archive member paths, symlink bits, duplicate and
# normalized names, resource caps, internal manifest and extracted-source equality.
if ! python3 - "$ARCHIVE" "$ROOT" "$EXPECTED_SHA256" <<'PY'
from pathlib import Path,PurePosixPath
from zipfile import ZipFile, BadZipFile
import hashlib,stat,sys,unicodedata
archive=Path(sys.argv[1]);root=Path(sys.argv[2]).resolve();expected_outer=sys.argv[3].lower()
MAX_ENTRIES=5000;MAX_MEMBER=50*1024*1024;MAX_TOTAL=512*1024*1024;MAX_RATIO=200
required=("scripts/m6-native-acceptance.sh","scripts/collect-m6-evidence.sh","scripts/m6-native-handoff.sh",
          "src/intentshell/acceptance.py","src/intentshell/acceptance_reconcile.py")
try:
 if archive.stat().st_size>256*1024*1024:raise ValueError("source_archive_compressed_size_limit_exceeded")
 h=hashlib.sha256()
 with archive.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 if h.hexdigest()!=expected_outer:raise ValueError("source_archive_outer_sha256_mismatch")
 with ZipFile(archive) as z:
  infos=z.infolist()
  if len(infos)>MAX_ENTRIES:raise ValueError("archive_entry_limit_exceeded")
  names={};normalized={};total=0
  for i in infos:
   n=i.filename
   p=PurePosixPath(n)
   mode=(i.external_attr>>16)&0xffff
   if (not n or p.is_absolute() or "\\" in n or ".." in p.parts or "\x00" in n
       or unicodedata.normalize("NFC",n)!=n or any(ord(c)<32 for c in n)):
    raise ValueError("archive_member_path_unsafe")
   if stat.S_ISLNK(mode):raise ValueError("archive_symlink_member_rejected")
   if i.is_dir():continue
   key=n.casefold()
   if key in normalized:raise ValueError("archive_duplicate_or_normalization_collision")
   normalized[key]=n
   if i.file_size>MAX_MEMBER:raise ValueError("archive_member_size_limit_exceeded")
   total+=i.file_size
   if total>MAX_TOTAL:raise ValueError("archive_total_uncompressed_limit_exceeded")
   if i.file_size and (i.compress_size==0 or i.file_size/max(1,i.compress_size)>MAX_RATIO):
    raise ValueError("archive_compression_ratio_limit_exceeded")
   names[n]=i
  manifest_info=names.get("SHA256SUMS")
  if manifest_info is None or manifest_info.file_size>10*1024*1024:raise ValueError("archive_manifest_missing_or_oversized")
  manifest=z.read(manifest_info).decode("utf-8")
  expected={}
  for line in manifest.splitlines():
   import re
   m=re.fullmatch(r"([0-9a-f]{64})  ([^\r\n]+)",line)
   if not m:raise ValueError("archive_manifest_line_invalid")
   digest,name=m.groups()
   if name in expected:raise ValueError("archive_manifest_duplicate_path")
   expected[name]=digest
  payload_names=set(names)-{"SHA256SUMS"}
  if set(expected)!=payload_names:raise ValueError("archive_manifest_membership_mismatch")
  for name,digest in expected.items():
   h=hashlib.sha256()
   with z.open(names[name]) as stream:
    while True:
     block=stream.read(1024*1024)
     if not block:break
     h.update(block)
   if h.hexdigest()!=digest:raise ValueError("archive_member_checksum_mismatch")
  for name in required:
   if name not in expected:raise ValueError("required_source_member_missing:"+name)
   source=root/name
   if not source.is_file() or source.is_symlink():raise ValueError("working_source_missing_or_symlink:"+name)
   h=hashlib.sha256(source.read_bytes()).hexdigest()
   if h!=expected[name]:raise ValueError("working_source_differs_from_verified_archive:"+name)
 print("source archive integrity verified")
except (OSError,BadZipFile,UnicodeError,ValueError,RuntimeError) as e:
 print("SOURCE_ARCHIVE_BLOCKED: "+str(e),file=sys.stderr);sys.exit(3)
PY
then
  mkdir -m 700 -- "$OUT"
  printf '{"schema_version":1,"classification":"preflight_only_not_native_acceptance","status":"BLOCKED","reason":"source_archive_verification_failed","manual_acceptance":"NOT TESTED"}\n' > "$OUT/result.json"
  (cd -- "$OUT" && sha256sum result.json > SHA256SUMS)
  exit 3
fi

if ! command -v python3 >/dev/null 2>&1; then
  mkdir -m 700 -- "$OUT"
  printf '{"schema_version":1,"classification":"preflight_only_not_native_acceptance","status":"BLOCKED","reason":"python3_unavailable","manual_acceptance":"NOT TESTED"}\n' > "$OUT/result.json"
  (cd -- "$OUT" && sha256sum result.json > SHA256SUMS)
  exit 4
fi

WORK="$(mktemp -d "${TMPDIR:-/tmp}/softshell-m6-handoff.XXXXXXXX")"
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
if ! bash "$ROOT/scripts/m6-native-acceptance.sh" --skip-tests --output "$WORK/acceptance.json" > "$WORK/harness-summary.txt" 2>&1; then
  mkdir -m 700 -- "$OUT"
  printf '{"schema_version":1,"classification":"preflight_only_not_native_acceptance","status":"BLOCKED","reason":"existing_harness_failed","manual_acceptance":"NOT TESTED"}\n' > "$OUT/result.json"
  cp -- "$WORK/harness-summary.txt" "$OUT/harness-summary.txt"
  (cd -- "$OUT" && sha256sum result.json harness-summary.txt > SHA256SUMS)
  echo "Preflight failed; bounded output retained at $OUT" >&2
  exit 5
fi

# Whitelisted observations only; never print environment values, package lists,
# user names, serials, or private command output.
{
  python3 - <<'PY'
from pathlib import Path
values={}
try:
 for line in Path('/etc/os-release').read_text(encoding='utf-8').splitlines():
  if line.startswith(('ID=','VERSION_ID=')):
   key,value=line.split('=',1);values[key]=value.strip().strip('"').strip("'")
 print('host_os='+values.get('ID','unknown')+' '+values.get('VERSION_ID','unknown'))
except (OSError,UnicodeError):print('host_os=unavailable')
PY
  printf 'architecture='; uname -m 2>/dev/null || echo unavailable
  printf 'python3='; python3 -c 'import sys;print(sys.version.split()[0])' 2>/dev/null || echo unavailable
  for module in tkinter PySide6 numpy; do
    if python3 -c "import $module" >/dev/null 2>&1; then printf '%s=AVAILABLE\n' "$module"; else printf '%s=BLOCKED_OR_UNAVAILABLE\n' "$module"; fi
  done
  for cmd in notify-send dbus-send rocm-smi rocminfo lspci; do
    if command -v "$cmd" >/dev/null 2>&1; then printf '%s=AVAILABLE\n' "$cmd"; else printf '%s=UNAVAILABLE\n' "$cmd"; fi
  done
} > "$WORK/host-dependencies.txt"

# Classify the native target conservatively without converting probe presence into PASS.
python3 - "$ROOT" "$WORK/acceptance.json" "$WORK/result.json" "$EXPECTED_SHA256" <<'PY'
import json,sys
from pathlib import Path
root=Path(sys.argv[1]);sys.path.insert(0,str(root/"src"))
report_path=Path(sys.argv[2]);report=json.loads(report_path.read_text(encoding="utf-8"))
from intentshell.acceptance_reconcile import reconcile
reconciled=reconcile([report_path])
host=report.get("host",{});dist=host.get("distribution",{})
is_target=dist.get("id")=="ubuntu" and dist.get("version_id")=="26.10"
manual=report.get("manual_acceptance",[])
result={"schema_version":1,"classification":"preflight_only_not_native_acceptance",
 "status":"NOT TESTED" if is_target else "BLOCKED",
 "source_archive_sha256":sys.argv[4].lower(),"source_archive_manifest_verified":True,
 "target_host_detected":is_target,
 "host_reported":{"os":dist.get("id"),"version":dist.get("version_id"),"machine":host.get("machine")},
 "host_identity_independently_verified":False,
 "check_statuses":{k:(v.get("status") if isinstance(v,dict) else "NOT TESTED") for k,v in report.get("checks",{}).items()},
 "requirements":[{"requirement_id":r["requirement_id"],"status":r["status"],"diagnostics":r["diagnostics"],"provenance":r["provenance"]} for r in reconciled["requirements"]],
 "manual_acceptance":"NOT TESTED" if all(x.get("status")=="NOT TESTED" for x in manual if isinstance(x,dict)) else "REVIEW_REQUIRED",
 "note":"Preflight and capability observations are not feature, visual, hardware-accuracy, identity, or approval acceptance."}
Path(sys.argv[3]).write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf-8")
PY

# Existing collector requires a new package directory and creates/checks SHA256SUMS.
bash "$ROOT/scripts/collect-m6-evidence.sh" --output "$OUT" \
  --report "$WORK/acceptance.json" \
  --attachment "$WORK/result.json" \
  --attachment "$WORK/host-dependencies.txt" \
  --attachment "$WORK/harness-summary.txt"
(cd -- "$OUT" && sha256sum -c SHA256SUMS && sha256sum attachments/result.json)
printf 'Evidence package ready: %s\n' "$OUT"
printf 'Temporary output retained (review locally, do not transmit without authorization): %s\n' "$WORK"
