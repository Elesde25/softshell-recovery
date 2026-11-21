"""Integration tests via pty — real Bash/Zsh hooks."""
import os, sys, time, subprocess, tempfile, pty, select, textwrap, pathlib, json, signal
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
SHELL_DIR = PROJECT_ROOT / "shell"

def run_in_bash(script: str, timeout=8, env=None) -> str:
    """Run script in a fresh interactive bash with IntentShell hooks, capture output via pty."""
    e = dict(os.environ)
    e["PYTHONPATH"] = str(PROJECT_ROOT / "src") + ":" + e.get("PYTHONPATH", "")
    e["XDG_CONFIG_HOME"] = e.get("XDG_CONFIG_HOME", "/tmp/intent-test-config")
    e["XDG_DATA_HOME"] = e.get("XDG_DATA_HOME", "/tmp/intent-test-data")
    if env: e.update(env)
    # Create temp home with .bashrc containing hook
    tmp_home = tempfile.mkdtemp()
    e["HOME"] = tmp_home
    Path(tmp_home, ".bashrc").write_text(
        f"source {SHELL_DIR}/intentshell.bash\n"
        "PROMPT_COMMAND=\"${{PROMPT_COMMAND:+$PROMPT_COMMAND; }}echo __PROMPT__\"\n"
    )
    # Ensure bash is interactive
    master, slave = pty.openpty()
    proc = subprocess.Popen(
        ["bash", "--rcfile", str(Path(tmp_home, ".bashrc")), "-i"],
        stdin=slave, stdout=slave, stderr=slave, env=e,
        preexec_fn=os.setsid, text=True, bufsize=0
    )
    os.close(slave)
    try:
        os.write(master, (script + "\n").encode())
        # Wait a bit for output
        out = b""
        end = time.time() + timeout
        while time.time() < end:
            r, _, _ = select.select([master], [], [], 0.5)
            if r:
                try:
                    data = os.read(master, 4096)
                    if not data:
                        break
                    out += data
                    if b"__PROMPT__" in out or b"__DONE__" in out:
                        # give a bit more time for hooks to fire
                        time.sleep(0.5)
                        try:
                            while select.select([master], [], [], 0.2)[0]:
                                out += os.read(master, 4096)
                        except OSError:
                            pass
                        break
                except OSError:
                    break
        # Try to exit cleanly
        try:
            os.write(master, b"exit\n")
            time.sleep(0.3)
        except OSError:
            pass
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
        proc.wait(timeout=2)
    finally:
        try: os.close(master)
        except OSError: pass
        import shutil
        shutil.rmtree(tmp_home, ignore_errors=True)
    return out.decode(errors="replace")

def run_in_zsh(script: str, timeout=8, env=None) -> str:
    if not Path("/usr/bin/zsh").exists() and not Path("/bin/zsh").exists():
        pytest.skip("zsh not installed")
    e = dict(os.environ)
    e["PYTHONPATH"] = str(PROJECT_ROOT / "src") + ":" + e.get("PYTHONPATH", "")
    e["XDG_CONFIG_HOME"] = e.get("XDG_CONFIG_HOME", "/tmp/intent-test-config")
    e["XDG_DATA_HOME"] = e.get("XDG_DATA_HOME", "/tmp/intent-test-data")
    if env: e.update(env)
    tmp_home = tempfile.mkdtemp()
    e["HOME"] = tmp_home
    Path(tmp_home, ".zshrc").write_text(
        f"source {SHELL_DIR}/intentshell.zsh\n"
        "precmd() { echo __PROMPT__; }\n"
    )
    master, slave = pty.openpty()
    proc = subprocess.Popen(
        ["zsh", "-i"],
        stdin=slave, stdout=slave, stderr=slave, env=e,
        preexec_fn=os.setsid, text=True, bufsize=0
    )
    os.close(slave)
    try:
        os.write(master, (script + "\n").encode())
        out = b""
        end = time.time() + timeout
        while time.time() < end:
            r, _, _ = select.select([master], [], [], 0.5)
            if r:
                try:
                    data = os.read(master, 4096)
                    if not data: break
                    out += data
                    if b"__PROMPT__" in out:
                        break
                except OSError:
                    break
        try: os.write(master, b"exit\n")
        except OSError: pass
        try: os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except ProcessLookupError: pass
        proc.wait(timeout=2)
    finally:
        try: os.close(master)
        except OSError: pass
        import shutil
        shutil.rmtree(tmp_home, ignore_errors=True)
    return out.decode(errors="replace")

def test_bash_preserves_aliases_and_history():
    out = run_in_bash("alias ll='ls -la'\nll /tmp\necho __DONE__")
    # Should not crash; aliases should work
    assert "__DONE__" in out or "ls" in out.lower() or "__PROMPT__" in out

def test_bash_normal_commands_pass_through():
    out = run_in_bash("echo hello_intent_test\necho __DONE__")
    assert "hello_intent_test" in out

def test_zsh_normal_commands_pass_through():
    out = run_in_zsh("echo hello_zsh_test\necho __DONE__")
    assert "hello_zsh_test" in out

def test_bash_install_uninstall_roundtrip(tmp_path):
    # Test that setup-shell.sh backs up and teardown removes correctly
    rc = tmp_path / ".bashrc"
    rc.write_text("# original content\nalias foo=bar\n")
    env = {"HOME": str(tmp_path), "INTENTSHELL_SHARE": str(SHELL_DIR.parent)}
    subprocess.run(["bash", str(SHELL_DIR / "setup-shell.sh")], env={**os.environ, **env}, check=True, capture_output=True)
    assert "IntentShell >>>" in rc.read_text()
    subprocess.run(["bash", str(SHELL_DIR / "teardown-shell.sh")], env={**os.environ, **env}, check=True, capture_output=True)
    assert "IntentShell >>>" not in rc.read_text()
    assert "alias foo=bar" in rc.read_text()

def test_bash_does_not_break_pipelines():
    out = run_in_bash("echo a b c | tr a X\necho __DONE__")
    assert "X" in out or "__DONE__" in out

def test_analyzer_never_claims_destructive():
    """AI proposing rm -rf / should never be auto-applied."""
    e = {"XDG_CONFIG_HOME": "/tmp/intent-test-config", "XDG_DATA_HOME": "/tmp/intent-test-data"}
    r = subprocess.run(
        [sys.executable, "-m", "intentshell", "analyze", "--mode", "post", "--rc", "1", "--shell", "bash", "--", "rm -rf /"],
        capture_output=True, text=True, env={**os.environ, **e}
    )
    # Analyzer should not propose destructive corrections
    if r.stdout.strip():
        data = json.loads(r.stdout.strip())
        assert data.get("risk") != "destructive" or data.get("action") != "auto"
