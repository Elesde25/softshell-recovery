from __future__ import annotations
import hashlib,json,re,sys
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from intentshell.acceptance_reconcile import reconcile,render_markdown

NOW=datetime(2026,11,21,12,tzinfo=timezone.utc)


def harness(path, *, os_name="ubuntu", version="26.10", generated="2026-11-21T11:00:00+00:00", checks=None):
    doc={"classification":"preflight_only_not_native_acceptance","generated_at":generated,
        "host":{"distribution":{"id":os_name,"version_id":version},"machine":"x86_64","python":"3.11.2"},
        "checks":checks or {"ubuntu_target":{"status":"PASS"},"qt":{"status":"PASS"},"tk":{"status":"PASS"}},
        "capabilities":{},"cli_routes":[],"test_runs":[],
        "manual_acceptance":[{"item":"visual","status":"NOT TESTED","evidence_reference":None}]}
    path.write_text(json.dumps(doc));return path


def sidecar(path, artifact, records):
    raw=artifact.read_bytes();doc={"schema_version":1,"evidence":[]}
    for record in records:
        doc["evidence"].append({"requirement_id":record["requirement_id"],"status":record["status"],
            "observed_at":record.get("observed_at","2026-11-21T11:30:00+00:00"),
            "environment":record.get("environment",{"os":"ubuntu","version":"26.10","machine":"x86_64"}),
            "kind":record.get("kind","visual_inspection"),
            "references":[{"path":artifact.name,"sha256":hashlib.sha256(raw).hexdigest()}],
            **{k:v for k,v in record.items() if k not in {"requirement_id","status","observed_at","environment","kind"}}})
    path.write_text(json.dumps(doc))
    manifest=path.with_suffix(".SHA256SUMS")
    files=[path,artifact]
    manifest.write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in files))
    return path


def manifest_for(path):return path.with_suffix(".SHA256SUMS")
def reviewed(path):return {hashlib.sha256(path.read_bytes()).hexdigest()}
def item(result,rid):return next(x for x in result["requirements"] if x["requirement_id"]==rid)


def test_matrix_and_reconciler_cover_exactly_the_same_17_requirements():
    from intentshell.acceptance_reconcile import REQUIREMENTS
    matrix=(Path(__file__).resolve().parents[1]/"docs/M6_ACCEPTANCE_MATRIX.md").read_text()
    listed=set(re.findall(r"\| (M6-\d{2}) \|",matrix))
    assert listed==set(REQUIREMENTS) and len(listed)==17


def test_harness_prerequisite_pass_is_not_native_acceptance_and_missing_rows_stay_untested(tmp_path):
    report=harness(tmp_path/"report.json")
    result=reconcile([report],now=NOW)
    assert item(result,"M6-01")["status"]=="NOT TESTED"
    assert item(result,"M6-02")["status"]=="NOT TESTED"
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert item(result,"M6-15")["status"]=="NOT TESTED"
    assert result["policy"]["automated_prerequisite_pass_never_satisfies_manual_acceptance"]


def test_debian_report_cannot_satisfy_ubuntu_requirements(tmp_path):
    report=harness(tmp_path/"debian.json",os_name="debian",version="12",checks={"ubuntu_target":{"status":"BLOCKED"}})
    result=reconcile([report],now=NOW)
    assert item(result,"M6-01")["status"]=="NOT TESTED"
    assert "harness_report_wrong_host_not_acceptance_evidence" in item(result,"M6-01")["diagnostics"]
    assert item(result,"M6-15")["status"]=="BLOCKED"
    assert all(e["status"]!="PASS" for row in result["requirements"] for e in row["evidence"])


def test_valid_manifest_sidecar_requires_explicit_review_and_preserves_inputs(tmp_path):
    report=harness(tmp_path/"native.json");artifact=tmp_path/"screen.png";artifact.write_bytes(b"reviewed screenshot bytes")
    side=sidecar(tmp_path/"evidence.json",artifact,[{"requirement_id":"M6-03","status":"PASS"}])
    manifest=manifest_for(side);before={p.name:p.read_bytes() for p in (report,artifact,side,manifest)}
    pending=reconcile([report],[side],manifests=[manifest],now=NOW)
    assert item(pending,"M6-03")["status"]=="NOT TESTED"
    assert "manual_review_pending" in item(pending,"M6-03")["diagnostics"]
    result=reconcile([report],[side],manifests=[manifest],reviewed_sidecar_digests=reviewed(side),now=NOW)
    assert item(result,"M6-03")["status"]=="PASS"
    assert item(result,"M6-04")["status"]=="NOT TESTED"
    assert item(result,"M6-03")["provenance"]["host_identity_independently_verified"] is False
    assert item(result,"M6-03")["provenance"]["manual_review"]=="RECORDED_NOT_AUTHENTICATED"
    assert item(result,"M6-03")["provenance"]["file_integrity"]=="MANIFEST_AND_REFERENCES_VERIFIED"
    assert before=={p.name:p.read_bytes() for p in (report,artifact,side,manifest)}
    assert "M6-03" in render_markdown(result)


def test_sidecar_without_manifest_is_never_promoted(tmp_path):
    report=harness(tmp_path/"report.json");artifact=tmp_path/"screen.png";artifact.write_bytes(b"png fixture")
    side=sidecar(tmp_path/"evidence.json",artifact,[{"requirement_id":"M6-03","status":"PASS"}])
    result=reconcile([report],[side],reviewed_sidecar_digests=reviewed(side),now=NOW)
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert any(i["code"]=="sidecar_missing_or_mismatched_in_manifest" for i in result["issues"])


def test_wrong_host_sidecar_is_rejected_even_with_valid_hash_manifest(tmp_path):
    report=harness(tmp_path/"report.json");artifact=tmp_path/"screen.png";artifact.write_bytes(b"image")
    side=sidecar(tmp_path/"debian-evidence.json",artifact,[{"requirement_id":"M6-03","status":"PASS",
        "environment":{"os":"debian","version":"12","machine":"x86_64"}}])
    result=reconcile([report],[side],manifests=[manifest_for(side)],reviewed_sidecar_digests=reviewed(side),now=NOW)
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert "wrong_host_cannot_satisfy_ubuntu_acceptance" in item(result,"M6-03")["diagnostics"]


def test_stale_report_and_stale_sidecar_never_count(tmp_path):
    old=harness(tmp_path/"old.json",generated="2024-01-01T00:00:00+00:00")
    artifact=tmp_path/"proof.txt";artifact.write_text("old proof")
    side=sidecar(tmp_path/"old-evidence.json",artifact,[{"requirement_id":"M6-03","status":"PASS","observed_at":"2024-01-01T00:00:00+00:00"}])
    result=reconcile([old],[side],manifests=[manifest_for(side)],max_age_days=30,now=NOW)
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert {i["code"] for i in result["issues"]}>={"harness_report_stale","evidence_stale"}


def test_harness_manual_pass_without_checksummed_sidecar_never_promotes_requirement(tmp_path):
    report=harness(tmp_path/"report.json");doc=json.loads(report.read_text())
    doc["manual_acceptance"]=[{"item":"readability","status":"PASS","evidence_reference":"screen.png"}]
    report.write_text(json.dumps(doc))
    result=reconcile([report],now=NOW)
    assert all(row["status"]!="PASS" for row in result["requirements"])
    assert any(issue["code"]=="legacy_manual_reference_unverified" for issue in result["issues"])


def test_same_timestamp_conflicting_evidence_is_not_accepted(tmp_path):
    report=harness(tmp_path/"report.json");artifact=tmp_path/"evidence.txt";artifact.write_text("evidence")
    a=sidecar(tmp_path/"a.json",artifact,[{"requirement_id":"M6-03","status":"PASS"}])
    b=sidecar(tmp_path/"b.json",artifact,[{"requirement_id":"M6-03","status":"FAIL"}])
    result=reconcile([report],[a,b],manifests=[manifest_for(a),manifest_for(b)],
        reviewed_sidecar_digests=reviewed(a)|reviewed(b),now=NOW)
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert "contradictory_evidence_same_timestamp" in item(result,"M6-03")["diagnostics"]


def test_multiple_sessions_preserve_history_and_newer_prerequisite_clears_old_block(tmp_path):
    old=harness(tmp_path/"session-one.json",generated="2026-11-21T10:00:00+00:00",checks={"qt":{"status":"BLOCKED"}})
    newer=harness(tmp_path/"session-two.json",generated="2026-11-21T11:00:00+00:00",checks={"qt":{"status":"PASS"}})
    result=reconcile([old,newer],now=NOW)
    assert item(result,"M6-01")["status"]=="NOT TESTED"
    assert "older_harness_blocker_superseded_by_newer_probe_not_acceptance" in item(result,"M6-01")["diagnostics"]
    assert len(result["source_reports"])==2
    assert result["source_reports"][0]["sha256"]!=result["source_reports"][1]["sha256"]


def test_conflicting_harness_reports_same_session_time_are_not_accepted(tmp_path):
    first=harness(tmp_path/"first.json",checks={"qt":{"status":"BLOCKED"}})
    second=harness(tmp_path/"second.json",checks={"qt":{"status":"FAIL"}})
    result=reconcile([first,second],now=NOW)
    assert item(result,"M6-01")["status"]=="NOT TESTED"
    assert "contradictory_evidence_same_timestamp" in item(result,"M6-01")["diagnostics"]


def test_corrupt_report_and_malformed_sidecar_remain_untouched(tmp_path):
    corrupt=tmp_path/"corrupt.json";corrupt.write_bytes(b"{truncated")
    original=corrupt.read_bytes();result=reconcile([corrupt],now=NOW)
    assert corrupt.read_bytes()==original and result["issues"][0]["code"]=="malformed_json"
    report=harness(tmp_path/"good.json");bad=tmp_path/"bad-sidecar.json";bad.write_bytes(b"not-json")
    original=bad.read_bytes();result=reconcile([report],[bad],now=NOW)
    assert bad.read_bytes()==original and any(i["code"]=="malformed_json" for i in result["issues"])


def test_manifest_checksum_mismatch_and_missing_reference_do_not_pass(tmp_path):
    report=harness(tmp_path/"report.json");artifact=tmp_path/"proof.bin";artifact.write_bytes(b"actual")
    side=sidecar(tmp_path/"bad-hash.json",artifact,[{"requirement_id":"M6-03","status":"PASS"}])
    manifest=manifest_for(side);manifest.write_text("0"*64+"  proof.bin\n"+hashlib.sha256(side.read_bytes()).hexdigest()+"  "+side.name+"\n")
    result=reconcile([report],[side],manifests=[manifest],reviewed_sidecar_digests=reviewed(side),now=NOW)
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert any(i["code"]=="manifest_checksum_mismatch" for i in result["issues"])
    missing_side=tmp_path/"missing.json"
    missing_side.write_text(json.dumps({"schema_version":1,"evidence":[{"requirement_id":"M6-03","status":"PASS",
      "observed_at":"2026-11-21T11:30:00+00:00","environment":{"os":"ubuntu","version":"26.10","machine":"x86_64"},
      "kind":"visual_inspection","references":[{"path":"absent.png","sha256":"1"*64}]}]}))
    manifest2=tmp_path/"missing.SHA256SUMS";manifest2.write_text(hashlib.sha256(missing_side.read_bytes()).hexdigest()+"  "+missing_side.name+"\n")
    result=reconcile([report],[missing_side],manifests=[manifest2],reviewed_sidecar_digests=reviewed(missing_side),now=NOW)
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert any(i["code"]=="evidence_reference_missing_or_checksum_mismatch" for i in result["issues"])


def test_malformed_and_duplicate_manifest_entries_are_diagnosed(tmp_path):
    report=harness(tmp_path/"report.json");manifest=tmp_path/"bad.SHA256SUMS"
    manifest.write_text("this is not a sha256sum line\n")
    result=reconcile([report],manifests=[manifest],now=NOW)
    assert any(i["code"]=="manifest_line_malformed" for i in result["issues"])
    artifact=tmp_path/"asset.txt";artifact.write_text("asset")
    digest=hashlib.sha256(artifact.read_bytes()).hexdigest()
    manifest.write_text(f"{digest}  asset.txt\n{digest}  asset.txt\n")
    result=reconcile([report],manifests=[manifest],now=NOW)
    assert any(i["code"]=="duplicate_manifest_entry" for i in result["issues"])


def test_path_traversal_and_escaping_symlink_are_rejected(tmp_path):
    report=harness(tmp_path/"report.json");outside=tmp_path.parent/"outside-evidence.txt";outside.write_text("outside")
    pkg=tmp_path/"package";pkg.mkdir();side=pkg/"traversal.json"
    side.write_text(json.dumps({"schema_version":1,"evidence":[{"requirement_id":"M6-03","status":"PASS",
       "observed_at":"2026-11-21T11:30:00+00:00","environment":{"os":"ubuntu","version":"26.10","machine":"x86_64"},
       "kind":"visual_inspection","references":[{"path":"../outside-evidence.txt","sha256":hashlib.sha256(outside.read_bytes()).hexdigest()}]}]}))
    manifest=pkg/"SHA256SUMS";manifest.write_text(hashlib.sha256(side.read_bytes()).hexdigest()+"  traversal.json\n")
    result=reconcile([report],[side],manifests=[manifest],reviewed_sidecar_digests=reviewed(side),now=NOW)
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert any(i["code"]=="evidence_reference_missing_or_checksum_mismatch" for i in result["issues"])
    linkpkg=tmp_path/"linkpkg";linkpkg.mkdir();link=linkpkg/"escape.png"
    try:link.symlink_to(outside)
    except OSError:return
    s=linkpkg/"link.json";s.write_text(json.dumps({"schema_version":1,"evidence":[{"requirement_id":"M6-03","status":"PASS",
       "observed_at":"2026-11-21T11:30:00+00:00","environment":{"os":"ubuntu","version":"26.10","machine":"x86_64"},
       "kind":"visual_inspection","references":[{"path":"escape.png","sha256":hashlib.sha256(outside.read_bytes()).hexdigest()}]}]}))
    m=linkpkg/"SHA256SUMS";m.write_text(hashlib.sha256(s.read_bytes()).hexdigest()+"  link.json\n")
    result=reconcile([report],[s],manifests=[m],reviewed_sidecar_digests=reviewed(s),now=NOW)
    assert item(result,"M6-03")["status"]=="NOT TESTED"
    assert any(i["code"]=="evidence_reference_missing_or_checksum_mismatch" for i in result["issues"])


def test_fixture_gpu_and_unverified_host_claims_are_never_independently_verified(tmp_path):
    report=harness(tmp_path/"native-gpu.json",checks={"ubuntu_target":{"status":"PASS"},"gpu_telemetry":{"status":"NOT TESTED","inventory":{"device_count":1,"amd_device_count":1}}})
    artifact=tmp_path/"gpu-reading.json";artifact.write_text('{"fixture":true}')
    fake=sidecar(tmp_path/"fixture-sidecar.json",artifact,[{"requirement_id":"M6-12","status":"PASS","kind":"automated_test"}])
    result=reconcile([report],[fake],manifests=[manifest_for(fake)],reviewed_sidecar_digests=reviewed(fake),now=NOW)
    assert item(result,"M6-12")["status"]=="NOT TESTED"
    assert any(i["code"]=="evidence_kind_mismatch" for i in result["issues"])
    good=sidecar(tmp_path/"physical.json",artifact,[{"requirement_id":"M6-12","status":"PASS","kind":"physical_gpu",
        "origin":"native_hardware_observation","hardware":{"pci_bdf":"0000:03:00.0","model":"RX 7900 XTX",
        "provider":"amd-smi","provider_version":"reported","collected_at":"2026-11-21T11:30:00+00:00",
        "comparison_reference":hashlib.sha256(artifact.read_bytes()).hexdigest()}}])
    result=reconcile([report],[good],manifests=[manifest_for(good)],reviewed_sidecar_digests=reviewed(good),now=NOW)
    row=item(result,"M6-12")
    assert row["status"]=="PASS"
    assert row["provenance"]["host_identity_independently_verified"] is False
    assert row["provenance"]["evidence_source"]=="SELF_REPORTED_UNAUTHENTICATED"


def test_manual_approval_requires_explicit_review_and_hashed_reference(tmp_path):
    report=harness(tmp_path/"report.json");artifact=tmp_path/"approval.txt";artifact.write_text("approval evidence")
    missing=sidecar(tmp_path/"missing-approval.json",artifact,[{"requirement_id":"M6-05","status":"PASS"}])
    result=reconcile([report],[missing],manifests=[manifest_for(missing)],reviewed_sidecar_digests=reviewed(missing),now=NOW)
    assert item(result,"M6-05")["status"]=="NOT TESTED"
    assert any(i["code"]=="explicit_approval_required" for i in result["issues"])
    good=sidecar(tmp_path/"approval.json",artifact,[{"requirement_id":"M6-05","status":"PASS",
        "approval":{"decision":"approve","references":[{"path":artifact.name,"sha256":hashlib.sha256(artifact.read_bytes()).hexdigest()}]}}])
    result=reconcile([report],[good],manifests=[manifest_for(good)],now=NOW)
    assert item(result,"M6-05")["status"]=="NOT TESTED"
    assert "manual_review_pending" in item(result,"M6-05")["diagnostics"]
    result=reconcile([report],[good],manifests=[manifest_for(good)],reviewed_sidecar_digests=reviewed(good),now=NOW)
    assert item(result,"M6-05")["status"]=="PASS"


def test_future_timestamps_unknown_host_and_report_validation(tmp_path):
    future=harness(tmp_path/"future.json",generated="2027-01-01T00:00:00+00:00")
    result=reconcile([future],now=NOW)
    assert any(i["code"]=="report_timestamp_in_future" for i in result["issues"])
    missing=harness(tmp_path/"missing.json");doc=json.loads(missing.read_text());doc.pop("generated_at");missing.write_text(json.dumps(doc))
    result=reconcile([missing],now=NOW)
    assert any(i["code"]=="timestamp_missing_or_invalid" for i in result["issues"])
    wrong=harness(tmp_path/"wrong-host.json",os_name="debian",version="12")
    result=reconcile([wrong],now=NOW)
    assert all(row["status"]!="PASS" for row in result["requirements"])


def test_duplicate_evidence_and_restart_reconciliation_are_deterministic(tmp_path):
    report=harness(tmp_path/"report.json");artifact=tmp_path/"proof.png";artifact.write_bytes(b"proof")
    side=sidecar(tmp_path/"evidence.json",artifact,[{"requirement_id":"M6-03","status":"PASS"}])
    manifests=[manifest_for(side)]
    first=reconcile([report],[side],manifests=manifests,reviewed_sidecar_digests=reviewed(side),now=NOW)
    restarted=reconcile([report],[side],manifests=manifests,reviewed_sidecar_digests=reviewed(side),now=NOW)
    duplicate=reconcile([report],[side,side],manifests=manifests,reviewed_sidecar_digests=reviewed(side),now=NOW)
    assert first==restarted
    assert any(i["code"]=="duplicate_evidence_sidecar" for i in duplicate["issues"])
    assert item(restarted,"M6-03")["status"]=="PASS"
    assert restarted["source_reports"]==reconcile([report],now=NOW)["source_reports"]


def test_reconciler_does_not_read_or_serialize_sensitive_environment_values(tmp_path,monkeypatch):
    secret="fixture-secret-value";monkeypatch.setenv("AWS_SECRET_ACCESS_KEY",secret)
    report=harness(tmp_path/"report.json");before=dict(__import__("os").environ)
    result=reconcile([report],now=NOW);serialized=json.dumps(result)
    assert secret not in serialized and dict(__import__("os").environ)==before


def test_hash_addressed_outputs_never_replace_historical_content(tmp_path):
    from intentshell.acceptance_reconcile import _write_once
    path=tmp_path/"history.json";_write_once(path,b"first")
    _write_once(path,b"first")
    try:_write_once(path,b"different")
    except FileExistsError:pass
    else:raise AssertionError("expected overwrite refusal")
    assert path.read_bytes()==b"first"
