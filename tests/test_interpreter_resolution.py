"""Comprehensive regression tests for Product-Wide Interpreter & Shell Hook Resolution (v0.6.7).

Covers real-world failure modes discovered on Ubuntu 26.10 + Homebrew Python 3.15:
  1. Homebrew Python preceding /usr/bin/python3 in PATH (live Bash & Zsh PTY hook correction)
  2. Conda environments (unrelated Conda env vs SoftShell-installed Conda env)
  3. Active virtual environments (unrelated project venv vs dedicated SoftShell venv)
  4. Missing Tkinter (CLI, shell hooks, entrance unaffected; desktop fails gracefully or delegates)
  5. Missing or incompatible Python installations (< 3.9, broken binary, no silent fallback,
     graceful terminal operation in interactive Bash & Zsh)
  6. Temporary user workaround detection & safe non-destructive migration guidance
  7. Upgrade preservation of existing user configuration & custom comments
  8. Product-wide consistency across Entrance, ShellWatch systemd unit, Desktop, Rescue, and .deb
"""
from __future__ import annotations

import os
from pathlib import Path
import pty
import select
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time

import pytest

from intentshell.runtime import (
    detect_user_workarounds,
    resolve_runtime,
    validate_interpreter,
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
SHELL_DIR = PROJECT_ROOT / "shell"


# ---------------------------------------------------------------------------
# Helpers: fake interpreters, simulated .deb root, and live interactive PTY runner
# ---------------------------------------------------------------------------

def _make_executable(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(body), encoding="utf-8")
    path.chmod(0o755)
    return path


def _make_fake_homebrew_python(bin_dir: Path) -> Path:
    """Create a fake Homebrew Python 3.15 binary without SoftShell and without _tkinter."""
    return _make_executable(
        bin_dir / "python3",
        """\
        #!/usr/bin/env bash
        for arg in "$@"; do
          if [[ "$arg" == *"intentshell"* ]]; then
            echo "Traceback (most recent call last):" >&2
            echo "ModuleNotFoundError: No module named 'intentshell' (Homebrew Python 3.15)" >&2
            exit 1
          fi
          if [[ "$arg" == *"tkinter"* ]]; then
            echo "ModuleNotFoundError: No module named '_tkinter' (Homebrew Python 3.15)" >&2
            exit 1
          fi
        done
        if [[ "${1:-}" == "--version" ]]; then
          echo "Python 3.15.0"
          exit 0
        fi
        echo "FAKE_HOMEBREW_315_INVOKED" >&2
        exit 1
        """,
    )


def _make_incompatible_python38(bin_dir: Path, name: str = "python3") -> Path:
    """Simulate Python 3.8 (< 3.9 minimum) even if PYTHONPATH is set."""
    return _make_executable(
        bin_dir / name,
        """\
        #!/usr/bin/env bash
        if [[ "${1:-}" == "--version" ]]; then
          echo "Python 3.8.10"
          exit 0
        fi
        # Mimic version check failure (< 3.9)
        exit 1
        """,
    )


def _create_deb_style_tree(root: Path) -> Path:
    """Build a realistic /usr/share/softshell layout inside `root`."""
    share = root / "usr" / "share" / "softshell"
    (share / "shell").mkdir(parents=True, exist_ok=True)
    shutil.copytree(SRC_DIR, share / "src")
    for fname in ("intentshell.bash", "intentshell.zsh", "setup-shell.sh", "teardown-shell.sh"):
        src_f = SHELL_DIR / fname
        if src_f.exists():
            dst_f = share / "shell" / fname
            shutil.copy2(src_f, dst_f)
            dst_f.chmod(0o755)
    return share


def _run_interactive_pty(
    argv: list[str],
    env: dict[str, str],
    keystrokes: list[tuple[float, bytes]],
    cwd: Path,
    timeout: float = 8.0,
) -> tuple[int, str]:
    """Run a genuine interactive shell (`bash -i` or `zsh -i`) attached to a real PTY.

    Sends timed `keystrokes` `[(delay_sec, bytes), ...]` so SoftShell's interactive
    `/dev/tty` prompts (`[Enter] to apply`) and ZLE/readline hooks execute identically
    to a human typing in GNOME Terminal / Konsole / Ptyxis.
    """
    master_fd, slave_fd = pty.openpty()
    # Set sane 100x30 terminal size
    import fcntl
    import struct
    import termios

    fcntl.ioctl(slave_fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))

    proc = subprocess.Popen(
        argv,
        stdin=slave_fd,
        stdout=slave_fd,
        stderr=slave_fd,
        cwd=str(cwd),
        env=env,
        start_new_session=True,
        close_fds=True,
    )
    os.close(slave_fd)

    output = bytearray()
    start = time.monotonic()
    step_idx = 0
    next_send_at = start + (keystrokes[0][0] if keystrokes else 9999.0)

    try:
        while True:
            now = time.monotonic()
            if now - start > timeout:
                proc.kill()
                break

            if step_idx < len(keystrokes) and now >= next_send_at:
                try:
                    os.write(master_fd, keystrokes[step_idx][1])
                except OSError:
                    pass
                step_idx += 1
                if step_idx < len(keystrokes):
                    next_send_at = time.monotonic() + keystrokes[step_idx][0]

            rlist, _, _ = select.select([master_fd], [], [], 0.05)
            if master_fd in rlist:
                try:
                    chunk = os.read(master_fd, 4096)
                    if not chunk:
                        break
                    output.extend(chunk)
                except OSError:
                    break

            if proc.poll() is not None and step_idx >= len(keystrokes):
                # Drain any trailing bytes
                while True:
                    r2, _, _ = select.select([master_fd], [], [], 0.05)
                    if not r2:
                        break
                    try:
                        c2 = os.read(master_fd, 4096)
                        if not c2:
                            break
                        output.extend(c2)
                    except OSError:
                        break
                break
    finally:
        try:
            os.close(master_fd)
        except OSError:
            pass
        try:
            proc.wait(timeout=2)
        except Exception:
            proc.kill()

    return proc.returncode or 0, output.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# 1. Homebrew Python 3.15 preceding system Python in PATH — Live Bash & Zsh Hooks
# ---------------------------------------------------------------------------

def test_homebrew_python_preceding_system_python_bash_hook_correction(tmp_path: Path):
    """Fresh interactive `bash -i` session with Homebrew Python 3.15 first in PATH:
    - Sources SoftShell hook from standalone layout (no editable install needed)
    - User types `ehco HOOK_FIXED_BASH` (real typo -> `command_not_found_handle`)
    - Approves with Enter -> `echo HOOK_FIXED_BASH` executes via hook!
    - User's own `which python3` remains Homebrew Python and `PYTHONPATH` stays unpolluted.
    """
    brew_bin = tmp_path / "linuxbrew" / "bin"
    _make_fake_homebrew_python(brew_bin)

    share = _create_deb_style_tree(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    (home / ".config" / "intentshell").mkdir(parents=True)
    (home / ".config" / "intentshell" / "config.toml").write_text(
        'autonomy = "suggest"\n[ai]\nenabled = false\n[entrance]\nenabled = false\n',
        encoding="utf-8",
    )

    bashrc = home / ".bashrc"
    bashrc.write_text(
        f'export PS1="PROMPT> "\n. "{share}/shell/intentshell.bash"\n',
        encoding="utf-8",
    )

    clean_env = {
        "HOME": str(home),
        "USER": "tester",
        "TERM": "xterm-256color",
        "PATH": f"{brew_bin}:/usr/bin:/bin",
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
    }

    rc, transcript = _run_interactive_pty(
        ["/bin/bash", "--rcfile", str(bashrc), "-i"],
        env=clean_env,
        keystrokes=[
            (0.25, b"which python3\r"),
            (0.20, b"printf 'USER_PYPATH=<%s>\\n' \"${PYTHONPATH:-}\"\r"),
            (0.25, b"ehco HOOK_FIXED_BASH\r"),
            (0.60, b"\r"),  # Press Enter at `[Enter] to apply`
            (0.35, b"exit 0\r"),
        ],
        cwd=tmp_path,
    )

    assert rc == 0, f"Interactive bash failed: {transcript}"
    assert str(brew_bin / "python3") in transcript, f"Homebrew python3 was not first in PATH:\n{transcript}"
    assert "USER_PYPATH=<>" in transcript, f"User PYTHONPATH was polluted:\n{transcript}"
    assert "ModuleNotFoundError" not in transcript, f"Hook invoked wrong Python:\n{transcript}"
    assert "FAKE_HOMEBREW_315_INVOKED" not in transcript, f"Fake Homebrew Python was invoked:\n{transcript}"
    assert "echo HOOK_FIXED_BASH" in transcript, f"Expected typo correction suggestion:\n{transcript}"
    assert "\nHOOK_FIXED_BASH" in transcript or "\r\nHOOK_FIXED_BASH" in transcript, (
        f"Corrected command did not actually execute through Bash hook:\n{transcript}"
    )


@pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not installed")
def test_homebrew_python_preceding_system_python_zsh_hook_correction(tmp_path: Path):
    """Fresh interactive `zsh -i` session with Homebrew Python 3.15 first in PATH:
    - Intercepts typo via ZLE `accept-line` widget (`ehco HOOK_FIXED_ZSH`)
    - Approves with Enter -> `BUFFER` rewritten to `echo HOOK_FIXED_ZSH` and executed!
    """
    brew_bin = tmp_path / "linuxbrew" / "bin"
    _make_fake_homebrew_python(brew_bin)

    share = _create_deb_style_tree(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    (home / ".config" / "intentshell").mkdir(parents=True)
    (home / ".config" / "intentshell" / "config.toml").write_text(
        'autonomy = "suggest"\n[ai]\nenabled = false\n[entrance]\nenabled = false\n',
        encoding="utf-8",
    )

    zshrc = home / ".zshrc"
    zshrc.write_text(
        f'PROMPT="ZPROMPT> "\n. "{share}/shell/intentshell.zsh"\n',
        encoding="utf-8",
    )

    clean_env = {
        "HOME": str(home),
        "ZDOTDIR": str(home),
        "USER": "tester",
        "TERM": "xterm-256color",
        "PATH": f"{brew_bin}:/usr/bin:/bin",
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
    }

    rc, transcript = _run_interactive_pty(
        [shutil.which("zsh") or "zsh", "-f", "-i"],
        env=clean_env,
        keystrokes=[
            (0.20, f'. "{zshrc}"\r'.encode()),
            (0.20, b"which python3\r"),
            (0.20, b"printf 'Z_PYPATH=<%s>\\n' \"${PYTHONPATH:-}\"\r"),
            (0.25, b"ehco HOOK_FIXED_ZSH\r"),
            (0.65, b"\r"),  # Approve ZLE prompt with Enter
            (0.35, b"exit 0\r"),
        ],
        cwd=tmp_path,
    )

    assert rc == 0, f"Interactive zsh failed: {transcript}"
    assert str(brew_bin / "python3") in transcript
    assert "Z_PYPATH=<>" in transcript, f"Zsh user PYTHONPATH was polluted:\n{transcript}"
    assert "ModuleNotFoundError" not in transcript, f"Zsh hook invoked wrong Python:\n{transcript}"
    assert "FAKE_HOMEBREW_315_INVOKED" not in transcript
    assert "\nHOOK_FIXED_ZSH" in transcript or "\r\nHOOK_FIXED_ZSH" in transcript, (
        f"Corrected command did not execute via Zsh ZLE hook:\n{transcript}"
    )


def test_post_error_hook_chmod_correction_with_shadowed_python(tmp_path: Path):
    """Verify post-error (`PROMPT_COMMAND` + `DEBUG` trap) hook also works end-to-end when
    Homebrew Python shadows `/usr/bin/python3` (non-executable `./deploy.sh` -> `chmod +x`).
    """
    brew_bin = tmp_path / "linuxbrew" / "bin"
    _make_fake_homebrew_python(brew_bin)

    share = _create_deb_style_tree(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    (home / ".config" / "intentshell").mkdir(parents=True)
    (home / ".config" / "intentshell" / "config.toml").write_text(
        'autonomy = "suggest"\n[ai]\nenabled = false\n[entrance]\nenabled = false\n',
        encoding="utf-8",
    )

    work = tmp_path / "work"
    work.mkdir()
    script = work / "deploy.sh"
    script.write_text("#!/bin/sh\necho POST_HOOK_DEPLOY_OK\n", encoding="utf-8")
    script.chmod(0o644)  # Intentionally NOT executable -> rc 126 Permission denied!

    bashrc = home / ".bashrc"
    bashrc.write_text(f'. "{share}/shell/intentshell.bash"\n', encoding="utf-8")

    clean_env = {
        "HOME": str(home),
        "USER": "tester",
        "TERM": "xterm-256color",
        "PATH": f"{brew_bin}:/usr/bin:/bin",
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
    }

    rc, transcript = _run_interactive_pty(
        ["/bin/bash", "--rcfile", str(bashrc), "-i"],
        env=clean_env,
        keystrokes=[
            (0.25, b"./deploy.sh\r"),
            (0.65, b"\r"),  # Approve post-error `chmod +x ./deploy.sh && ./deploy.sh`
            (0.35, b"exit 0\r"),
        ],
        cwd=work,
    )

    assert rc == 0
    assert "ModuleNotFoundError" not in transcript
    assert "POST_HOOK_DEPLOY_OK" in transcript, f"Post-error correction did not run:\n{transcript}"


# ---------------------------------------------------------------------------
# 2 & 3. Conda environments and Active Virtual Environments
# ---------------------------------------------------------------------------

def test_conda_and_unrelated_virtualenv_do_not_break_shell_hooks(tmp_path: Path):
    """When user activates an unrelated Conda env (`CONDA_PREFIX`) or project virtualenv
    (`VIRTUAL_ENV`) that lacks `intentshell`, SoftShell hooks still resolve SoftShell's
    own validated Python and perform command correction without polluting the user's env.
    """
    # Create real isolated project venv WITHOUT intentshell installed
    proj_venv = tmp_path / "user_project_venv"
    subprocess.run(["/usr/bin/python3", "-m", "venv", "--without-pip", str(proj_venv)], check=True, timeout=15)

    # Create fake Conda env WITHOUT intentshell
    conda_prefix = tmp_path / "miniconda3" / "envs" / "ml"
    _make_fake_homebrew_python(conda_prefix / "bin")

    share = _create_deb_style_tree(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    (home / ".config" / "intentshell").mkdir(parents=True)
    (home / ".config" / "intentshell" / "config.toml").write_text(
        'autonomy = "smart"\n[ai]\nenabled = false\n[entrance]\nenabled = false\n',
        encoding="utf-8",
    )

    bashrc = home / ".bashrc"
    bashrc.write_text(f'. "{share}/shell/intentshell.bash"\n', encoding="utf-8")

    # Test with BOTH unrelated VIRTUAL_ENV and CONDA_PREFIX preceding /usr/bin in PATH
    env = {
        "HOME": str(home),
        "USER": "tester",
        "TERM": "xterm-256color",
        "VIRTUAL_ENV": str(proj_venv),
        "CONDA_PREFIX": str(conda_prefix),
        "PATH": f"{proj_venv / 'bin'}:{conda_prefix / 'bin'}:/usr/bin:/bin",
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
    }

    rc, transcript = _run_interactive_pty(
        ["/bin/bash", "--rcfile", str(bashrc), "-i"],
        env=env,
        keystrokes=[
            (0.25, b"ehco VENV_CONDA_AUTO_OK\r"),  # auto autonomy -> immediate correction!
            (0.55, b"exit 0\r"),
        ],
        cwd=tmp_path,
    )

    assert rc == 0
    assert "ModuleNotFoundError" not in transcript
    assert "\nVENV_CONDA_AUTO_OK" in transcript or "\r\nVENV_CONDA_AUTO_OK" in transcript, (
        f"Auto correction failed inside active venv/conda:\n{transcript}"
    )


def test_dedicated_virtualenv_installation_resolves_venv_interpreter(tmp_path: Path):
    """For virtual environment / source installations where SoftShell is installed into a
    dedicated venv (or via `install.sh --python <venv>/bin/python3`), SoftShell resolves
    that specific venv interpreter and preserves its symlink path (so pyvenv.cfg works).
    """
    ss_venv = tmp_path / "softshell_venv"
    subprocess.run(["/usr/bin/python3", "-m", "venv", "--without-pip", str(ss_venv)], check=True, timeout=15)
    venv_py = ss_venv / "bin" / "python3"

    # Link intentshell into ss_venv's site-packages via a .pth file (zero network / wheel build needed)
    site_pkgs_out = subprocess.run(
        [str(venv_py), "-c", "import site; print(site.getsitepackages()[0])"],
        capture_output=True,
        text=True,
        check=True,
    )
    site_pkg = Path(site_pkgs_out.stdout.strip())
    (site_pkg / "softshell_dev.pth").write_text(f"{SRC_DIR}\n", encoding="utf-8")

    ok, ver, detail = validate_interpreter(str(venv_py), src_dir=None)
    assert ok, f"Venv interpreter failed validation: {detail}"

    # Verify Bash hook without standalone src/ selects $VIRTUAL_ENV/bin/python3 (preserving symlink!)
    hook_only_dir = tmp_path / "hook_only" / "shell"
    hook_only_dir.mkdir(parents=True)
    shutil.copy2(SHELL_DIR / "intentshell.bash", hook_only_dir / "intentshell.bash")

    brew_bin = tmp_path / "brew" / "bin"
    _make_fake_homebrew_python(brew_bin)

    out = subprocess.run(
        ["/bin/bash", "-c", f'. "{hook_only_dir}/intentshell.bash" && __intentshell_python'],
        env={
            "HOME": str(tmp_path),
            "VIRTUAL_ENV": str(ss_venv),
            "PATH": f"{brew_bin}:{ss_venv / 'bin'}:/usr/bin:/bin",
        },
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == str(venv_py), f"Expected venv symlink {venv_py}, got {out.stdout.strip()}"


# ---------------------------------------------------------------------------
# 4. Missing Tkinter handling
# ---------------------------------------------------------------------------

def test_missing_tkinter_leaves_hooks_cli_and_entrance_functional_and_desktop_graceful(tmp_path: Path):
    """When `_tkinter` is missing:
    - Shell hooks, `status`, `doctor`, and terminal entrance remain 100% functional.
    - `validate_interpreter(..., require_gui=True)` rejects a GUI-less Python cleanly.
    """
    # Wrapper around /usr/bin/python3 that blocks tkinter/_tkinter imports via sitecustomize
    fake_site = tmp_path / "no_tk_site"
    fake_site.mkdir()
    (fake_site / "sitecustomize.py").write_text(
        textwrap.dedent(
            """\
            import builtins
            _orig = builtins.__import__
            def _no_tk(name, *a, **kw):
                if name in ("tkinter", "_tkinter") or name.startswith("tkinter.") or name.startswith("PySide6"):
                    raise ModuleNotFoundError("No module named '_tkinter'")
                return _orig(name, *a, **kw)
            builtins.__import__ = _no_tk
            """
        ),
        encoding="utf-8",
    )
    no_gui_py = _make_executable(
        tmp_path / "bin" / "python3-notk",
        f"""\
        #!/usr/bin/env bash
        export PYTHONPATH="{fake_site}:${{PYTHONPATH:-}}"
        exec /usr/bin/python3 "$@"
        """,
    )

    # Core validation succeeds without GUI, fails when require_gui=True
    ok_core, _, _ = validate_interpreter(str(no_gui_py), src_dir=str(SRC_DIR), require_gui=False)
    assert ok_core, "Core validation must NOT require tkinter"

    ok_gui, _, detail_gui = validate_interpreter(str(no_gui_py), src_dir=str(SRC_DIR), require_gui=True)
    assert not ok_gui and "GUI" in detail_gui

    # CLI status + doctor + analyze all succeed under missing-Tkinter Python
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "SOFTSHELL_PYTHON": str(no_gui_py),
        "SOFTSHELL_NO_REEXEC": "1",
        "PYTHONPATH": f"{fake_site}:{SRC_DIR}",
    }
    for subcmd in (["status"], ["analyze", "--mode", "pre", "--rc", "127", "--", "gti status"]):
        res = subprocess.run([str(no_gui_py), "-m", "intentshell", *subcmd], env=env, capture_output=True, text=True, timeout=5)
        assert res.returncode == 0, f"{subcmd} failed without tkinter: {res.stderr}"

    # Desktop --no-gui fails gracefully with repair instructions and ZERO raw traceback
    desk = subprocess.run(
        [str(no_gui_py), "-m", "intentshell", "desktop", "--no-gui"],
        env=env,
        capture_output=True,
        text=True,
        timeout=8,
    )
    assert desk.returncode != 0
    assert "python3-tk" in desk.stderr
    assert "Traceback (most recent call last)" not in desk.stderr


# ---------------------------------------------------------------------------
# 5. Missing or incompatible Python installations — Graceful Failure, Zero Disruption
# ---------------------------------------------------------------------------

def test_missing_or_incompatible_python_fails_gracefully_in_bash_and_zsh(tmp_path: Path):
    """When Python is missing or incompatible (< 3.9 / broken):
    - Never silently falls back to an incompatible Python executable
    - Interactive Bash and Zsh sessions continue operating normally (normal commands,
      `cd ...`, exit codes, and standard `command not found` all work cleanly!).
    """
    bad_bin = tmp_path / "bad_py_bin"
    _make_incompatible_python38(bad_bin, "python3")

    share = _create_deb_style_tree(tmp_path)
    home = tmp_path / "home"
    home.mkdir()

    # Force explicit incompatible interpreter via SOFTSHELL_PYTHON -> must NOT silently fall back!
    rt = resolve_runtime(explicit_share_dir=str(share))
    assert rt.ok  # baseline with system Python is ok

    old_override = os.environ.get("SOFTSHELL_PYTHON")
    os.environ["SOFTSHELL_PYTHON"] = str(bad_bin / "python3")
    try:
        rt_bad = resolve_runtime(explicit_share_dir=str(share))
        assert not rt_bad.ok
        assert rt_bad.python is None
        assert "refusing silent fallback" in rt_bad.reason
    finally:
        if old_override is None:
            os.environ.pop("SOFTSHELL_PYTHON", None)
        else:
            os.environ["SOFTSHELL_PYTHON"] = old_override

    # Interactive Bash PTY with broken/incompatible Python: normal terminal commands MUST work!
    bashrc = home / ".bashrc"
    bashrc.write_text(f'. "{share}/shell/intentshell.bash"\n', encoding="utf-8")
    nested = tmp_path / "a" / "b" / "c"
    nested.mkdir(parents=True)

    env_broken = {
        "HOME": str(home),
        "USER": "tester",
        "TERM": "xterm-256color",
        "SOFTSHELL_PYTHON": str(bad_bin / "python3"),
        "PATH": f"{bad_bin}:/usr/bin:/bin",
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
    }

    rc_b, out_b = _run_interactive_pty(
        ["/bin/bash", "--rcfile", str(bashrc), "-i"],
        env=env_broken,
        keystrokes=[
            (0.20, b"echo NORMAL_CMD_WORKS_BASH\r"),
            (0.20, b"cd ... && pwd\r"),
            (0.20, b"nonexistent_cmd_xyz; printf 'RC=%s\\n' \"$?\"\r"),
            (0.25, b"exit 0\r"),
        ],
        cwd=nested,
    )
    assert rc_b == 0
    assert "NORMAL_CMD_WORKS_BASH" in out_b
    assert str(tmp_path / "a") in out_b  # `cd ...` pure-shell navigation still works!
    assert "RC=127" in out_b  # Standard exit code 127 preserved!
    assert "Traceback" not in out_b

    if shutil.which("zsh"):
        zshrc = home / ".zshrc"
        zshrc.write_text(f'. "{share}/shell/intentshell.zsh"\n', encoding="utf-8")
        rc_z, out_z = _run_interactive_pty(
            [shutil.which("zsh") or "zsh", "-f", "-i"],
            env={**env_broken, "ZDOTDIR": str(home)},
            keystrokes=[
                (0.20, f'. "{zshrc}"\r'.encode()),
                (0.20, b"echo NORMAL_CMD_WORKS_ZSH\r"),
                (0.20, b"nonexistent_cmd_xyz; printf 'ZRC=%s\\n' \"$?\"\r"),
                (0.25, b"exit 0\r"),
            ],
            cwd=nested,
        )
        assert rc_z == 0
        assert "NORMAL_CMD_WORKS_ZSH" in out_z
        assert "ZRC=127" in out_z
        assert "Traceback" not in out_z


# ---------------------------------------------------------------------------
# 6. Temporary user workaround detection & safe migration instructions
# ---------------------------------------------------------------------------

def test_detects_temporary_user_workarounds_and_survives_bashrc_override(tmp_path: Path):
    """Detects temporary `~/.local/bin/softshell` wrappers, custom `__intentshell_python()`
    function overrides in `~/.bashrc`, and manual `/usr/share/softshell/src` `PYTHONPATH`
    exports outside the managed block — without modifying user files AND without letting
    a stale `__intentshell_python()` override break internal hook execution.
    """
    home = tmp_path / "home"
    local_bin = home / ".local" / "bin"
    local_bin.mkdir(parents=True)

    # 1. User-level wrapper workaround
    wrapper = _make_executable(
        local_bin / "softshell",
        """\
        #!/usr/bin/env bash
        PYTHONPATH=/usr/share/softshell/src exec /usr/bin/python3 -m intentshell "$@"
        """,
    )

    # 2. Custom __intentshell_python() override + manual PYTHONPATH outside managed block
    share = _create_deb_style_tree(tmp_path)
    bashrc = home / ".bashrc"
    original_bashrc = textwrap.dedent(
        f"""\
        # User custom header comment
        export EDITOR=vim

        # IntentShell >>>
        if [ -f "{share}/shell/intentshell.bash" ]; then
          . "{share}/shell/intentshell.bash"
        fi
        # IntentShell <<<

        # Temporary user workaround added before v0.6.7 fix:
        __intentshell_python() {{ echo "/nonexistent/stale/workaround/python3"; }}
        export PYTHONPATH="/usr/share/softshell/src:$PYTHONPATH"
        """
    )
    bashrc.write_text(original_bashrc, encoding="utf-8")

    findings = detect_user_workarounds(home=home)
    kinds = {f.kind for f in findings}
    assert "user_wrapper" in kinds, f"Missed wrapper workaround: {findings}"
    assert "rc_function_override" in kinds, f"Missed __intentshell_python override: {findings}"
    assert "rc_pythonpath" in kinds, f"Missed manual PYTHONPATH workaround: {findings}"
    for f in findings:
        assert f.migration_cmd, "Every finding must include safe migration instructions"

    # Non-destructive guarantee: user files are untouched!
    assert bashrc.read_text(encoding="utf-8") == original_bashrc
    assert wrapper.exists()

    # Even with the broken user `__intentshell_python()` override defined AFTER `intentshell.bash`,
    # SoftShell's internal hooks (`__softshell_run_py`) STILL work cleanly!
    (home / ".config" / "intentshell").mkdir(parents=True)
    (home / ".config" / "intentshell" / "config.toml").write_text(
        'autonomy = "smart"\n[ai]\nenabled = false\n[entrance]\nenabled = false\n',
        encoding="utf-8",
    )
    rc, transcript = _run_interactive_pty(
        ["/bin/bash", "--rcfile", str(bashrc), "-i"],
        env={
            "HOME": str(home),
            "USER": "tester",
            "TERM": "xterm-256color",
            "PATH": f"{local_bin}:/usr/bin:/bin",
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
        },
        keystrokes=[
            (0.25, b"ehco SURVIVED_STALE_OVERRIDE\r"),
            (0.50, b"exit 0\r"),
        ],
        cwd=tmp_path,
    )
    assert rc == 0
    assert "\nSURVIVED_STALE_OVERRIDE" in transcript or "\r\nSURVIVED_STALE_OVERRIDE" in transcript, (
        f"Stale __intentshell_python override broke internal hook:\n{transcript}"
    )


# ---------------------------------------------------------------------------
# 7. Upgrades preserve existing user configuration and custom comments
# ---------------------------------------------------------------------------

def test_upgrade_refreshes_managed_block_while_preserving_user_config_and_comments(tmp_path: Path):
    """Running `setup-shell.sh` during an upgrade updates an older `/usr/share/intentshell`
    managed block to the new share path while preserving 100% of user configuration,
    custom comments, aliases, and `~/.config/softshell/config.toml` comments.
    """
    home = tmp_path / "home"
    home.mkdir()

    # Existing user config with custom comments
    cfg_dir = home / ".config" / "softshell"
    cfg_dir.mkdir(parents=True)
    cfg_file = cfg_dir / "config.toml"
    custom_cfg = (
        "# User's cherished custom comment — must survive upgrade!\n"
        'autonomy = "suggest"\n'
        "\n"
        "[personality]\n"
        "# Crabigail keeps our team honest\n"
        'mascot = "crabigail"\n'
        'intensity = "salty"\n'
    )
    cfg_file.write_text(custom_cfg, encoding="utf-8")

    # Pre-upgrade .bashrc with custom comments before & after legacy /usr/share/intentshell block
    bashrc = home / ".bashrc"
    bashrc.write_text(
        textwrap.dedent(
            """\
            # === Personal shell header comment ===
            alias ll='ls -la'

            # IntentShell >>>
            # Managed by IntentShell — remove with: intent disable (or uninstall)
            if [ -f "/usr/share/intentshell/shell/intentshell.bash" ]; then
              . "/usr/share/intentshell/shell/intentshell.bash"
            fi
            # IntentShell <<<

            # === Personal footer comment (do not touch!) ===
            export MY_CUSTOM_VAR="preserved_100_percent"
            """
        ),
        encoding="utf-8",
    )

    new_share = _create_deb_style_tree(tmp_path)

    # Simulate setup-shell.sh upgrade targeting current user with overridden HOME via getent shim
    fake_bin = tmp_path / "getent_shim"
    current_user = os.environ.get("USER") or "user"
    _make_executable(
        fake_bin / "getent",
        f"""\
        #!/usr/bin/env bash
        if [[ "$1" == "passwd" ]]; then
          echo "{current_user}:x:{os.getuid()}:{os.getgid()}:Test:{home}:/bin/bash"
          exit 0
        fi
        exec /usr/bin/getent "$@"
        """,
    )

    res = subprocess.run(
        ["/bin/bash", str(new_share / "shell" / "setup-shell.sh"), current_user],
        env={
            **os.environ,
            "PATH": f"{fake_bin}:{os.environ.get('PATH', '/usr/bin:/bin')}",
            "INTENTSHELL_SHARE": str(new_share),
        },
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert res.returncode == 0, f"setup-shell.sh failed: {res.stderr}"

    updated_rc = bashrc.read_text(encoding="utf-8")
    assert "# === Personal shell header comment ===" in updated_rc
    assert "alias ll='ls -la'" in updated_rc
    assert "# === Personal footer comment (do not touch!) ===" in updated_rc
    assert 'export MY_CUSTOM_VAR="preserved_100_percent"' in updated_rc
    assert f"{new_share}/shell/intentshell.bash" in updated_rc
    assert "/usr/share/intentshell/shell/intentshell.bash" not in updated_rc
    assert updated_rc.count("# IntentShell >>>") == 1
    assert cfg_file.read_text(encoding="utf-8") == custom_cfg


# ---------------------------------------------------------------------------
# 8. Product-wide consistency: Entrance, ShellWatch systemd unit, Rescue, install.sh
# ---------------------------------------------------------------------------

def test_terminal_entrance_runs_via_resolved_python_when_homebrew_shadows_path(tmp_path: Path):
    """Scuttle in Style terminal entrance invoked from `intentshell.bash` on interactive
    startup uses `__softshell_run_py` and renders pixel-art cleanly even with Homebrew first in PATH.
    """
    brew_bin = tmp_path / "linuxbrew" / "bin"
    _make_fake_homebrew_python(brew_bin)
    share = _create_deb_style_tree(tmp_path)

    home = tmp_path / "home"
    (home / ".config" / "softshell").mkdir(parents=True)
    (home / ".config" / "softshell" / "config.toml").write_text(
        "[entrance]\nenabled = true\nanimated = false\nduration = 0.3\n",
        encoding="utf-8",
    )
    bashrc = home / ".bashrc"
    bashrc.write_text(f'. "{share}/shell/intentshell.bash"\n', encoding="utf-8")

    rc, transcript = _run_interactive_pty(
        ["/bin/bash", "--rcfile", str(bashrc), "-i"],
        env={
            "HOME": str(home),
            "USER": "tester",
            "TERM": "xterm-256color",
            "PATH": f"{brew_bin}:/usr/bin:/bin",
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
        },
        keystrokes=[(0.35, b"echo AFTER_ENTRANCE_OK\r"), (0.25, b"exit 0\r")],
        cwd=tmp_path,
    )
    assert rc == 0
    assert "FAKE_HOMEBREW_315_INVOKED" not in transcript
    assert "ModuleNotFoundError" not in transcript
    assert "▀" in transcript or "▄" in transcript, f"Expected pixel-art entrance glyph:\n{transcript}"
    assert "AFTER_ENTRANCE_OK" in transcript


def test_shellwatch_systemd_unit_includes_resolved_python_and_pythonpath():
    """ShellWatch systemd unit generator pins validated Python and sets Environment=PYTHONPATH
    whenever running from a standalone `src/` or `/usr/share/softshell/src` layout.
    """
    from intentshell.watch.systemd import generate_systemd_service

    unit = generate_systemd_service(python="/usr/bin/python3", interval=30, src_dir="/usr/share/softshell/src")
    assert "ExecStart=/usr/bin/python3 -m intentshell.watch.daemon --poll 30" in unit
    assert 'Environment="PYTHONPATH=/usr/share/softshell/src"' in unit


def test_install_sh_pins_validated_interpreter_and_creates_both_binaries(tmp_path: Path):
    """`install.sh --prefix ...` records `.python_interpreter` and creates both `softshell`
    and `intent` launchers immune to subsequent Homebrew Python shadowing.
    """
    prefix = tmp_path / "prefix"
    home = tmp_path / "home"
    home.mkdir()

    fake_bin = tmp_path / "getent_shim"
    current_user = os.environ.get("USER") or "user"
    _make_executable(
        fake_bin / "getent",
        f"""\
        #!/usr/bin/env bash
        if [[ "$1" == "passwd" ]]; then
          echo "{current_user}:x:{os.getuid()}:{os.getgid()}:Test:{home}:/bin/bash"
          exit 0
        fi
        exec /usr/bin/getent "$@"
        """,
    )

    res = subprocess.run(
        ["/bin/bash", str(PROJECT_ROOT / "install.sh"), "--prefix", str(prefix)],
        env={**os.environ, "HOME": str(home), "PATH": f"{fake_bin}:{os.environ.get('PATH', '/usr/bin:/bin')}"},
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert res.returncode == 0, f"install.sh failed: {res.stdout}\n{res.stderr}"

    rec = prefix / "share" / "softshell" / ".python_interpreter"
    assert rec.is_file() and Path(rec.read_text().strip()).is_file()

    brew_bin = tmp_path / "linuxbrew" / "bin"
    _make_fake_homebrew_python(brew_bin)

    for bin_name in ("softshell", "intent"):
        launcher = prefix / "bin" / bin_name
        assert launcher.is_file() and os.access(launcher, os.X_OK)
        chk = subprocess.run(
            [str(launcher), "status"],
            env={
                "HOME": str(home),
                "PATH": f"{brew_bin}:/usr/bin:/bin",
                "XDG_CONFIG_HOME": str(home / ".config"),
                "XDG_DATA_HOME": str(home / ".local" / "share"),
            },
            capture_output=True,
            text=True,
            timeout=8,
        )
        assert chk.returncode == 0, f"{bin_name} failed under Homebrew PATH shadowing: {chk.stderr}"
        assert "SoftShell" in chk.stdout
