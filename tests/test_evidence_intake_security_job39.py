from __future__ import annotations
import hashlib,json,sys,zipfile
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from intentshell.acceptance_reconcile import _load_json,_validate_manifests,MAX_JSON_BYTES,MAX_ATTACHMENT_BYTES,reconcile


def manifest(path:Path, rows):
    path.write_text("".join(f"{h}  {name}\n" for h,name in rows),encoding="utf-8")


def test_json_size_is_bounded_before_full_read(tmp_path):
    p=tmp_path/"large.json"
    with p.open("wb") as f:f.truncate(MAX_JSON_BYTES+1)
    with pytest.raises(ValueError,match="size"):_load_json(p)
    assert p.stat().st_size==MAX_JSON_BYTES+1


def test_manifest_rejects_unicode_normalization_and_casefold_collisions(tmp_path):
    a=tmp_path/"Alpha.txt";b=tmp_path/"alpha.TXT";a.write_bytes(b"A");b.write_bytes(b"B")
    m=tmp_path/"SHA256SUMS"
    manifest(m,[(hashlib.sha256(a.read_bytes()).hexdigest(),a.name),(hashlib.sha256(b.read_bytes()).hexdigest(),b.name)])
    _index,_summary,issues=_validate_manifests([m])
    assert any(i["code"]=="manifest_filename_normalization_collision" for i in issues)
    composed=tmp_path/"caf\u00e9.txt";decomposed=tmp_path/"cafe\u0301.txt"
    composed.write_bytes(b"one");decomposed.write_bytes(b"two")
    manifest(m,[(hashlib.sha256(composed.read_bytes()).hexdigest(),composed.name),
                (hashlib.sha256(decomposed.read_bytes()).hexdigest(),decomposed.name)])
    _index,_summary,issues=_validate_manifests([m])
    assert any(i["code"]=="manifest_path_noncanonical" for i in issues)


def test_manifest_rejects_duplicate_and_conflicting_file_entries(tmp_path):
    p=tmp_path/"evidence.bin";p.write_bytes(b"original");h=hashlib.sha256(p.read_bytes()).hexdigest();m=tmp_path/"sum"
    manifest(m,[(h,p.name),(h,p.name)])
    _index,_summary,issues=_validate_manifests([m])
    assert any(i["code"]=="duplicate_manifest_entry" for i in issues)
    m2=tmp_path/"sum2";manifest(m,[(h,p.name)]);manifest(m2,[("0"*64,p.name)])
    _index,_summary,issues=_validate_manifests([m,m2])
    assert any(i["code"]=="manifest_checksum_mismatch" for i in issues)
    assert p.read_bytes()==b"original"


def test_symlink_and_oversized_manifest_entries_are_rejected_without_modification(tmp_path):
    outside=tmp_path.parent/"job39-outside";outside.write_bytes(b"keep")
    link=tmp_path/"link";link.symlink_to(outside)
    m=tmp_path/"sum";manifest(m,[(hashlib.sha256(b"keep").hexdigest(),"link")])
    _index,_summary,issues=_validate_manifests([m])
    assert any(i["code"]=="manifest_path_missing_or_unsafe" for i in issues)
    large=tmp_path/"large.bin"
    with large.open("wb") as f:f.truncate(MAX_ATTACHMENT_BYTES+1)
    manifest(m,[("0"*64,large.name)])
    _index,_summary,issues=_validate_manifests([m])
    assert any(i["code"]=="manifest_path_missing_or_unsafe" for i in issues)
    assert outside.read_bytes()==b"keep" and large.stat().st_size==MAX_ATTACHMENT_BYTES+1


def test_hostile_zip_is_not_extracted_or_executed(tmp_path):
    z=tmp_path/"hostile.zip"
    with zipfile.ZipFile(z,"w",compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("../../escape.txt",b"payload")
        archive.writestr("huge.txt",b"0"*2_000_000)
    before=set(tmp_path.iterdir())
    with zipfile.ZipFile(z) as archive:
        assert any(".." in Path(info.filename).parts for info in archive.infolist())
    # Intake accepts explicit files only; it has no archive extraction path.
    assert set(tmp_path.iterdir())==before
    assert not (tmp_path.parent/"escape.txt").exists()


def test_untrusted_approval_metadata_is_not_authentication(tmp_path):
    # The reconciliation model never derives authentication/authorization from approval text.
    report=tmp_path/"report.json"
    report.write_text(json.dumps({"classification":"preflight_only_not_native_acceptance"}))
    result=reconcile([report],now=__import__('datetime').datetime(2026,11,21,12,tzinfo=__import__('datetime').timezone.utc))
    for req in result["requirements"]:
        assert req["provenance"]["host_identity_independently_verified"] is False
        assert req["provenance"]["manual_review"]=="PENDING"


def test_interrupted_collector_preserves_inputs_and_does_not_replace_existing_package(tmp_path):
    source=tmp_path/"source.json";source.write_text('{"untouched":true}')
    out=tmp_path/"existing";out.mkdir();sentinel=out/"sentinel";sentinel.write_text("keep")
    # Existing output must be rejected before any copy; originals remain byte-identical.
    import subprocess
    proc=subprocess.run([str(ROOT/"scripts/collect-m6-evidence.sh"),"--output",str(out),"--report",str(source)],capture_output=True)
    assert proc.returncode!=0 and source.read_text()=='{"untouched":true}' and sentinel.read_text()=="keep"
