from __future__ import annotations
import hashlib,json,os,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
COLLECTOR=ROOT/"scripts"/"collect-m6-evidence.sh"


def fake_report(path):
    doc={"schema_version":1,"generated_at":"2026-11-21T10:00:00+00:00",
        "classification":"preflight_only_not_native_acceptance",
        "host":{"distribution":{"id":"ubuntu","version_id":"26.10"},"machine":"x86_64","python":"3.11.2"},
        "checks":{"ubuntu_target":{"status":"PASS"}},"capabilities":{},"cli_routes":[],"test_runs":[],
        "manual_acceptance":[{"item":"visual","status":"NOT TESTED","evidence_reference":None}]}
    path.write_text(json.dumps(doc));return path


def test_portable_collection_package_is_manifested_and_offline_usable(tmp_path):
    report=fake_report(tmp_path/"native.json");attachment=tmp_path/"screen-shot.png";attachment.write_bytes(b"image fixture bytes")
    output=tmp_path/"package"
    proc=subprocess.run([str(COLLECTOR),"--output",str(output),"--report",str(report),"--attachment",str(attachment)],
        cwd=ROOT,capture_output=True,text=True,check=False)
    assert proc.returncode==0,proc.stderr
    assert (output/"acceptance.json").read_bytes()==report.read_bytes()
    assert (output/"attachments"/"screen-shot.png").read_bytes()==attachment.read_bytes()
    assert (output/"acceptance_reconcile.py").is_file() and (output/"M6_ACCEPTANCE_MATRIX.md").is_file()
    check=subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=output,capture_output=True,text=True)
    assert check.returncode==0 and "OK" in check.stdout
    baseline=(output/"SHA256SUMS").read_bytes()
    assert report.read_bytes() and attachment.read_bytes()==b"image fixture bytes"
    # Re-running against an existing package is refused without changing it.
    again=subprocess.run([str(COLLECTOR),"--output",str(output),"--report",str(report)],cwd=ROOT,capture_output=True)
    assert again.returncode!=0 and (output/"SHA256SUMS").read_bytes()==baseline
    # The copied standalone reconciler runs without Arena/PYTHONPATH.
    result=subprocess.run(["python3","acceptance_reconcile.py","--report","acceptance.json"],cwd=output,
        capture_output=True,text=True,check=False)
    assert result.returncode==0 and "M6-15" in result.stdout


def test_collector_rejects_symlink_attachments_and_unsafe_names(tmp_path):
    report=fake_report(tmp_path/"report.json");actual=tmp_path/"actual.txt";actual.write_text("private")
    link=tmp_path/"link.txt"
    try:link.symlink_to(actual)
    except OSError:return
    out=tmp_path/"link-package"
    proc=subprocess.run([str(COLLECTOR),"--output",str(out),"--report",str(report),"--attachment",str(link)],cwd=ROOT,capture_output=True)
    assert proc.returncode!=0
    assert actual.read_text()=="private"
    # An output path already present is never overwritten.
    prior=tmp_path/"existing";prior.mkdir();marker=prior/"keep";marker.write_text("unchanged")
    again=subprocess.run([str(COLLECTOR),"--output",str(prior),"--report",str(report)],cwd=ROOT,capture_output=True)
    assert again.returncode!=0 and marker.read_text()=="unchanged"
    unsafe=tmp_path/"unsafe name.txt";unsafe.write_text("not copied")
    badout=tmp_path/"unsafe-package"
    bad=subprocess.run([str(COLLECTOR),"--output",str(badout),"--report",str(report),"--attachment",str(unsafe)],cwd=ROOT,capture_output=True)
    assert bad.returncode!=0 and unsafe.read_text()=="not copied"
    assert not (badout/"attachments"/unsafe.name).exists()
