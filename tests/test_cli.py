import subprocess, sys, os, json, tempfile
from pathlib import Path

def run_intent(*args, env=None):
    e = dict(os.environ)
    if env: e.update(env)
    # Ensure module is found via project src when running tests (installed version also works via wrapper)
    e.setdefault("PYTHONPATH", "/home/user/intentshell/src")
    if "/home/user/intentshell/src" not in e["PYTHONPATH"]:
        e["PYTHONPATH"] = "/home/user/intentshell/src:" + e["PYTHONPATH"]
    return subprocess.run(
        [sys.executable, "-m", "intentshell"] + list(args),
        capture_output=True, text=True, env=e, cwd="/tmp"
    )

def test_version():
    r = run_intent("--version")
    assert ("IntentShell" in r.stdout or "SoftShell" in r.stdout) or r.returncode == 0

def test_status(tmp_path):
    e = {"XDG_CONFIG_HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path)}
    r = run_intent("status", env=e)
    assert r.returncode == 0
    assert ("IntentShell" in r.stdout or "SoftShell" in r.stdout)

def test_config_set_get(tmp_path):
    e = {"XDG_CONFIG_HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path)}
    r = run_intent("config", "--set", "autonomy=suggest", env=e)
    assert r.returncode == 0
    r = run_intent("config", "--get", "autonomy", env=e)
    assert "suggest" in r.stdout

def test_explain(tmp_path):
    e = {"XDG_CONFIG_HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path)}
    (tmp_path / "my.deb").write_text("x")
    r = run_intent("explain", "sudo apt install my.deb", env=e)
    assert r.returncode == 0

def test_analyze_json(tmp_path):
    (tmp_path / "my.deb").write_text("x")
    e = {"XDG_CONFIG_HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path)}
    r = subprocess.run(
        [sys.executable, "-m", "intentshell", "analyze", "--mode", "pre", "--rc", "127", "--shell", "bash", "--cwd", str(tmp_path), "--", "sudo apt install my.deb"],
        capture_output=True, text=True, env={**os.environ, **e}
    )
    # Should emit JSON on stdout
    assert r.stdout.strip() != ""
    data = json.loads(r.stdout.strip())
    assert "corrected" in data
    assert "./my.deb" in data["corrected"]

def test_analyze_no_correction(tmp_path):
    e = {"XDG_CONFIG_HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path)}
    r = subprocess.run(
        [sys.executable, "-m", "intentshell", "analyze", "--mode", "pre", "--rc", "127", "--shell", "bash", "--", "echo hello"],
        capture_output=True, text=True, env={**os.environ, **e}
    )
    assert r.stdout.strip() == ""
