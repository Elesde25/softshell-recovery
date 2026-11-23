from __future__ import annotations
import hashlib,json,os,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT/"dist/checkpoints/softshell-jobs8-41-handoff.zip"
LAUNCHER=ROOT/"scripts/m6-native-handoff.sh"


def fixture_bundle(base:Path)->Path:
    bundle=base/"job42-source-fixture.zip";entries={}
    with zipfile.ZipFile(ARCHIVE) as z:
        for info in z.infolist():
            if info.filename!="SHA256SUMS":entries[info.filename]=z.read(info.filename)
    entries["scripts/m6-native-handoff.sh"]=LAUNCHER.read_bytes()
    entries["SHA256SUMS"]="".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name,data in sorted(entries.items())).encode()
    with zipfile.ZipFile(bundle,"w",zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(entries.items()):z.writestr(name,data)
    return bundle


def extract_verified_source(base:Path,bundle:Path)->Path:
    dest=base/"source";dest.mkdir()
    # Test fixture is based on the previously checksum-verified source archive
    # plus the Job 42 launcher and a recomputed package manifest.
    with zipfile.ZipFile(bundle) as z:
        for info in z.infolist():
            target=(dest/info.filename).resolve()
            assert target.is_relative_to(dest.resolve())
            if info.is_dir():target.mkdir(parents=True,exist_ok=True)
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(z.read(info))
    target=dest/"scripts/m6-native-handoff.sh";target.write_bytes(LAUNCHER.read_bytes());target.chmod(0o755)
    return dest


def env_for(home:Path):
    (home/".config").mkdir(parents=True);(home/".local/share").mkdir(parents=True)
    return {**os.environ,"HOME":str(home),"XDG_CONFIG_HOME":str(home/".config"),"XDG_DATA_HOME":str(home/".local/share"),"SOFTSHELL_NO_FIRST_RUN":"1"}


def verify_package(path:Path):
    assert path.is_dir()
    proc=subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=path,capture_output=True,text=True)
    assert proc.returncode==0,proc.stderr
    doc=json.loads((path/"attachments/result.json").read_text())
    assert doc["classification"]=="preflight_only_not_native_acceptance"
    assert doc["manual_acceptance"]=="NOT TESTED"
    assert len(doc["requirements"])==17
    report=json.loads((path/"acceptance.json").read_text())
    assert report["classification"]=="preflight_only_not_native_acceptance" and "checks" in report
    deps=(path/"attachments/host-dependencies.txt").read_text()
    assert all(f"{name}=" in deps for name in ("tkinter","PySide6","numpy"))
    if __import__('importlib').util.find_spec("PySide6") is None:
        assert doc["check_statuses"]["qt"]=="BLOCKED"
    if __import__('importlib').util.find_spec("tkinter") is None:
        assert doc["check_statuses"]["tk"]=="BLOCKED"
    if __import__('importlib').util.find_spec("numpy") is None:
        assert doc["check_statuses"]["numpy"]=="BLOCKED"
    return doc


def test_extracted_bundle_one_command_and_repeat_preserve_previous_results(tmp_path):
    bundle=fixture_bundle(tmp_path);source=extract_verified_source(tmp_path,bundle);home=tmp_path/"home";home.mkdir();env=env_for(home)
    first=tmp_path/"package-one"
    command=[str(source/"scripts/m6-native-handoff.sh"),"--source-archive",str(bundle),"--source-sha256",hashlib.sha256(bundle.read_bytes()).hexdigest(),"--output",str(first)]
    run=subprocess.run(command,cwd=source,env=env,capture_output=True,text=True,timeout=90)
    assert run.returncode==0,run.stdout+run.stderr
    result=verify_package(first)
    # The test runner's non-Ubuntu host is explicitly BLOCKED; target visual review remains NOT TESTED.
    assert result["status"] in {"BLOCKED","NOT TESTED"}
    assert result["host_identity_independently_verified"] is False
    before={p.relative_to(first).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in first.rglob("*") if p.is_file()}
    second=tmp_path/"package-two"
    run2=subprocess.run([str(source/"scripts/m6-native-handoff.sh"),"--source-archive",str(bundle),"--source-sha256",hashlib.sha256(bundle.read_bytes()).hexdigest(),"--output",str(second)],
        cwd=source,env=env,capture_output=True,text=True,timeout=90)
    assert run2.returncode==0,run2.stdout+run2.stderr
    verify_package(second)
    after={p.relative_to(first).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in first.rglob("*") if p.is_file()}
    assert before==after
    assert not list((home/".config").iterdir()) and not list((home/".local/share").iterdir())


def test_bad_archive_yields_checksummed_blocked_result_and_preserves_source(tmp_path):
    bundle=fixture_bundle(tmp_path);source=extract_verified_source(tmp_path,bundle);home=tmp_path/"home";home.mkdir();env=env_for(home)
    corrupt=tmp_path/"corrupt.zip"
    with zipfile.ZipFile(bundle) as source_zip, zipfile.ZipFile(corrupt,"w",zipfile.ZIP_DEFLATED) as output_zip:
        for info in source_zip.infolist():
            data=source_zip.read(info.filename)
            if info.filename=="scripts/m6-native-acceptance.sh":data+=b"\\n# tampered fixture\\n"
            output_zip.writestr(info.filename,data)
    out=tmp_path/"blocked"
    proc=subprocess.run([str(source/"scripts/m6-native-handoff.sh"),"--source-archive",str(corrupt),"--source-sha256",hashlib.sha256(corrupt.read_bytes()).hexdigest(),"--output",str(out)],
        cwd=source,env=env,capture_output=True,text=True,timeout=30)
    assert proc.returncode==3
    assert json.loads((out/"result.json").read_text())["status"]=="BLOCKED"
    checked=subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=out,capture_output=True,text=True)
    assert checked.returncode==0,checked.stderr
    assert ARCHIVE.is_file() and corrupt.is_file()
    assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()=="3fa4cf8452c66e45f311439a72fe934d498686462518a0230ea169869a5c53fc"
