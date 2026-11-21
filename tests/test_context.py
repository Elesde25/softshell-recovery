import os, tempfile
from pathlib import Path
from intentshell.context import Context

def test_cwd_files(tmp_path):
    (tmp_path / "a.txt").write_text("hi")
    (tmp_path / "b.deb").write_text("x")
    ctx = Context(cwd=str(tmp_path))
    files = ctx.cwd_files()
    assert "a.txt" in files
    assert "b.deb" in files

def test_exists():
    ctx = Context(cwd="/tmp")
    assert ctx.exists("/tmp") is True
    assert ctx.exists("/no/such/path/xyz123") is False

def test_command_exists():
    ctx = Context()
    assert ctx.command_exists("ls") is True
    assert ctx.command_exists("nonexistent_cmd_xyz_123") is False

def test_find_similar_file(tmp_path):
    (tmp_path / "MyFile.txt").write_text("x")
    ctx = Context(cwd=str(tmp_path))
    assert ctx.find_similar_file("myfile.txt") == "MyFile.txt"

def test_project_type(tmp_path):
    (tmp_path / "package.json").write_text("{}")
    ctx = Context(cwd=str(tmp_path))
    assert ctx.project_type() == "node"

def test_os_release():
    ctx = Context()
    pm = ctx.package_manager()
    assert pm in ("apt", "dnf", "pacman", "zypper", "unknown")
