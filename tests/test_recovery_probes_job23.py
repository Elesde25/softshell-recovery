"""Capability-gated read-only recovery probes."""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from intentshell.rescue.probes import inspect_resource


def test_python_venv_checks_structure_without_execution_or_claiming_success(tmp_path):
    root = tmp_path / "project"; env = root / ".venv-rescue"
    (env / "bin").mkdir(parents=True)
    (env / "pyvenv.cfg").write_text("home = /usr/bin\n")
    (env / "bin" / "python").write_text("not executed")
    result = inspect_resource(root, "python -m venv .venv-rescue", "isolated environment")
    assert result[0]["status"] == "structurally_present"
    assert result[0]["confidence"] == "medium" and result[0]["read_only"]


def test_node_dependencies_require_consistency_evidence_and_detect_missing(tmp_path):
    root = tmp_path / "project"; modules = root / "node_modules"
    modules.mkdir(parents=True)
    (root / "package.json").write_text(json.dumps({"dependencies":{"alpha":"1"}}))
    (root / "package-lock.json").write_text("{}")
    result = inspect_resource(root, "npm install", "dependencies installed")
    assert result[0]["status"] == "changed"
    (modules / "alpha").mkdir()
    assert inspect_resource(root, "npm install")[0]["status"] == "unverifiable"
    (modules / ".package-lock.json").write_text("{}")
    assert inspect_resource(root, "npm install")[0]["status"] == "structurally_present"


def test_permission_denied_is_distinct_from_missing(tmp_path, monkeypatch):
    root = tmp_path / "project"; cfg = root / ".venv-rescue" / "pyvenv.cfg"
    cfg.parent.mkdir(parents=True); cfg.write_text("home=/usr/bin")
    (cfg.parent / "bin").mkdir(); (cfg.parent / "bin" / "python").touch()
    original = Path.read_text
    def deny(path, *args, **kwargs):
        if path == cfg: raise PermissionError("fixture denied")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, "read_text", deny)
    result = inspect_resource(root, "create .venv-rescue")
    assert result[0]["status"] == "inaccessible"


def test_symlink_escape_is_not_followed_and_unknown_process_probe_is_unsupported(tmp_path):
    root = tmp_path / "project"; root.mkdir()
    outside = tmp_path / "outside"; outside.mkdir()
    (root / ".venv-rescue").symlink_to(outside, target_is_directory=True)
    result = inspect_resource(root, "create .venv-rescue")
    assert result[0]["status"] == "outside_project"
    process = inspect_resource(root, "restart application service")
    assert process[0]["status"] == "unsupported"


def test_git_probe_is_bounded_fixed_read_only_command(tmp_path, monkeypatch):
    import subprocess
    root = tmp_path / "project"; root.mkdir()
    calls = []
    class Proc:
        returncode = 0; stdout = ""; stderr = ""
    def run(argv, **kwargs):
        calls.append((argv, kwargs)); return Proc()
    monkeypatch.setattr("intentshell.rescue.probes.shutil.which", lambda name: "/usr/bin/git" if name == "git" else None)
    monkeypatch.setattr(subprocess, "run", run)
    result = inspect_resource(root, "git status", "working tree clean")
    assert result[0]["status"] == "confirmed"
    assert calls[0][0][3:] == ["status", "--porcelain", "--untracked-files=all"]
    assert calls[0][1]["env"]["GIT_OPTIONAL_LOCKS"] == "0"


def test_expected_missing_project_file_and_unrecognized_type_stay_unverified(tmp_path):
    root = tmp_path / "project"; root.mkdir()
    env = inspect_resource(root, "copy missing .env", "configuration present")
    assert env[0]["status"] == "missing"
    unknown = inspect_resource(root, "custom proprietary repair", "fixed")
    assert unknown[0]["status"] == "unverifiable"
