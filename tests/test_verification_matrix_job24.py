"""Typed, non-mutating verification contracts using project-local fixtures."""
from __future__ import annotations
import hashlib, json, os, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from intentshell.rescue.verification_matrix import verify_repair, VERIFIED, FAILED, UNAVAILABLE
from intentshell.rescue.verifier import verify


def make_venv(root):
    env=root/".venv-rescue"; (env/"bin").mkdir(parents=True)
    (env/"pyvenv.cfg").write_text("home = host python\n")
    executable=env/"bin/python"
    try: executable.symlink_to(Path(sys.executable).resolve())
    except OSError: executable.write_bytes(Path(sys.executable).read_bytes()); executable.chmod(0o755)
    return env


def test_python_venv_usable_and_broken_are_distinguished(tmp_path):
    make_venv(tmp_path)
    result=verify_repair(tmp_path,"python_venv")
    assert result["status"] == VERIFIED, result
    assert result["actual"]["python_version"]
    broken=tmp_path/"broken"; (broken/"bin").mkdir(parents=True); (broken/"pyvenv.cfg").write_text("bad")
    assert verify_repair(tmp_path,"python_venv",resource="broken")["status"] == FAILED


def test_python_dependency_metadata_missing_and_mismatched(tmp_path):
    env=make_venv(tmp_path)
    (tmp_path/"requirements.txt").write_text("demo_pkg==2.0\n")
    site=env/"lib"/"python3.12"/"site-packages"/"demo_pkg-1.0.dist-info"
    site.mkdir(parents=True); (site/"METADATA").write_text("Name: demo-pkg\nVersion: 1.0\n")
    result=verify_repair(tmp_path,"python_dependencies")
    assert result["status"] == FAILED and "does not satisfy" in result["failure_detail"]
    (site/"METADATA").write_text("Name: demo-pkg\nVersion: 2.0\n")
    assert verify_repair(tmp_path,"python_dependencies")["status"] == VERIFIED


def test_node_lock_and_installed_metadata_must_agree(tmp_path):
    (tmp_path/"package.json").write_text(json.dumps({"dependencies":{"alpha":"^1.0.0"}}))
    (tmp_path/"package-lock.json").write_text(json.dumps({"lockfileVersion":3,"packages":{"":{"dependencies":{"alpha":"^1.0.0"}},"node_modules/alpha":{"version":"1.2.0"}}}))
    installed=tmp_path/"node_modules/alpha"; installed.mkdir(parents=True)
    package=installed/"package.json"; package.write_text(json.dumps({"name":"alpha","version":"1.2.0"}))
    before=package.read_bytes()
    assert verify_repair(tmp_path,"node_dependencies")["status"] == VERIFIED
    package.write_text(json.dumps({"name":"alpha","version":"2.0.0"}))
    assert verify_repair(tmp_path,"node_dependencies")["status"] == FAILED
    assert package.read_bytes() != before


def test_build_syntax_permission_and_config_redaction(tmp_path):
    (tmp_path/"module.py").write_text("x = 1\n")
    result=verify_repair(tmp_path,"python_build")
    assert result["status"] == VERIFIED
    (tmp_path/"module.py").write_text("def broken(:\n")
    assert verify_repair(tmp_path,"python_build")["status"] == FAILED
    script=tmp_path/"run.sh"; script.write_text("#!/bin/sh\ntrue\n"); script.chmod(0o644)
    assert verify_repair(tmp_path,"executable_permission",resource="run.sh")["status"] == FAILED
    script.chmod(0o755)
    assert verify_repair(tmp_path,"executable_permission",resource="run.sh")["status"] == VERIFIED
    cfg=tmp_path/"settings.json"; cfg.write_text('{"TOKEN":"super-secret"}')
    parsed=verify_repair(tmp_path,"configuration",resource="settings.json")
    assert parsed["status"] == VERIFIED and "super-secret" not in json.dumps(parsed)
    cfg.write_text('{invalid "TOKEN":"super-secret"}')
    broken=verify_repair(tmp_path,"configuration",resource="settings.json")
    assert broken["status"] == FAILED and "super-secret" not in json.dumps(broken)


def test_git_read_only_probe_and_unknown_contract(tmp_path):
    import shutil, subprocess
    git=shutil.which("git")
    if not git: pytest.skip("git unavailable")
    subprocess.run([git,"init",str(tmp_path)],capture_output=True,check=True)
    before=sorted(path.name for path in tmp_path.iterdir())
    result=verify_repair(tmp_path,"git_worktree",expected="clean")
    assert result["status"] == VERIFIED, result
    assert sorted(path.name for path in tmp_path.iterdir()) == before
    assert verify_repair(tmp_path,"unknown_custom")["status"] == UNAVAILABLE


def test_missing_tools_timeout_and_nonexecution_of_project_scripts(tmp_path, monkeypatch):
    make_venv(tmp_path)
    (tmp_path/"requirements.txt").write_text("demo==1\n")
    monkeypatch.setattr("intentshell.rescue.verification_matrix.shutil.which", lambda _name: None)
    assert verify_repair(tmp_path,"git_worktree",expected="clean")["status"] == UNAVAILABLE
    def timeout(*args, **kwargs): raise __import__("subprocess").TimeoutExpired(args[0],kwargs.get("timeout",1))
    monkeypatch.setattr("intentshell.rescue.verification_matrix.subprocess.run",timeout)
    assert verify_repair(tmp_path,"python_venv")["status"] == UNAVAILABLE
    (tmp_path/"app.py").write_text("open('SHOULD_NOT_EXIST','w').write('ran')\n")
    calls=[]
    import subprocess
    monkeypatch.setattr(subprocess,"Popen",lambda *a,**k:calls.append(a))
    result=verify(tmp_path)
    assert result["application_verified"] is False and calls == []
    assert not (tmp_path/"SHOULD_NOT_EXIST").exists()


def test_file_digest_symlink_boundary_and_timeout_read_only(tmp_path):
    expected=tmp_path/"sample.txt"; expected.write_text("approved\n")
    digest=hashlib.sha256(expected.read_bytes()).hexdigest()
    before=expected.stat().st_mtime_ns
    assert verify_repair(tmp_path,"project_file",resource="sample.txt",expected_sha256=digest)["status"] == VERIFIED
    assert verify_repair(tmp_path,"project_file",resource="sample.txt",expected_sha256="0"*64)["status"] == FAILED
    outside=tmp_path.parent/"outside-job24"; outside.write_text("private")
    link=tmp_path/"escape"; link.symlink_to(outside)
    result=verify_repair(tmp_path,"project_file",resource="escape",expected_sha256="0"*64)
    assert result["status"] == FAILED
    assert expected.stat().st_mtime_ns == before and expected.read_text() == "approved\n"
    outside.unlink()


def test_cli_typed_verification_emits_durable_structured_result(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace
    from intentshell import config
    from intentshell.cli import cmd_rescue
    store=tmp_path/"store"
    monkeypatch.setattr(config,"data_dir",lambda:store)
    target=tmp_path/"project"; target.mkdir()
    script=target/"run.sh"; script.write_text("#!/bin/sh\ntrue\n"); script.chmod(0o755)
    args=SimpleNamespace(target=str(target), verification_type="executable_permission", resource="run.sh",
                         expected=None, expected_sha256=None, json=True, rescue_action="verify")
    cmd_rescue(args)
    output=json.loads(capsys.readouterr().out)
    assert output["checks"]["executable_permission"]["status"] == VERIFIED
    from intentshell.rescue.journal import Journal
    assert any(row.get("event_type") == "verification_completed" for row in Journal(target).entries)
