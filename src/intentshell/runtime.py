"""Unified interpreter & source-location resolver for SoftShell.

Guarantees consistent, validated Python resolution across:
  - Debian/Ubuntu package installations (/usr/share/softshell/src + /usr/bin/python3)
  - Dedicated virtual environments (/usr/share/softshell/venv, project .venv, active venv)
  - Source / prefix installations (install.sh -> <share>/src + recorded .python_interpreter)
  - Subprocess launchers (CLI, ShellWatch systemd unit, Desktop Command Center, Rescue)

Hard rules:
  1. Validate imports (`sys.version_info >= (3, 9)` and `import intentshell`) before selecting.
  2. For Debian /usr/share/softshell installs, pin to package-managed system Python
     (/usr/bin/python3) and /usr/share/softshell/src — never silently fall back to
     Homebrew, Conda, pyenv shims, or unrelated active virtualenvs on PATH.
  3. Detect temporary user-level workarounds (e.g. ~/.local/bin/{softshell,intent}
     wrappers or custom __intentshell_python() overrides in ~/.bashrc / ~/.zshrc)
     and provide safe, non-destructive migration instructions.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Dict, List, Optional, Tuple


MIN_PYTHON = (3, 9)

DEB_SHARE_DIRS = (
    "/usr/share/softshell",
    "/usr/share/intentshell",
)

SYSTEM_PYTHONS = (
    "/usr/bin/python3",
    "/usr/bin/python3.15",
    "/usr/bin/python3.14",
    "/usr/bin/python3.13",
    "/usr/bin/python3.12",
    "/usr/bin/python3.11",
    "/usr/bin/python3.10",
    "/usr/bin/python3.9",
)


@dataclass
class WorkaroundFinding:
    kind: str          # "user_wrapper" | "rc_function_override" | "rc_pythonpath" | "rc_alias"
    location: str      # file path (and optional :line)
    summary: str
    migration_cmd: str


@dataclass
class RuntimeResolution:
    python: Optional[str]
    src_dir: Optional[str]
    install_kind: str  # "deb" | "venv" | "source" | "editable" | "override" | "unavailable"
    ok: bool
    reason: str
    python_version: Optional[str] = None
    workarounds: List[WorkaroundFinding] = field(default_factory=list)

    def env(self, base_env: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        env = dict(os.environ if base_env is None else base_env)
        if self.src_dir:
            existing = env.get("PYTHONPATH", "")
            parts = [p for p in existing.split(":") if p]
            if self.src_dir not in parts:
                env["PYTHONPATH"] = f"{self.src_dir}:{existing}" if existing else self.src_dir
        return env

    def command(self, *args: str) -> List[str]:
        if not self.ok or not self.python:
            raise RuntimeError(f"No valid SoftShell Python interpreter available: {self.reason}")
        return [self.python, *args]


def _abspath_preserve_symlink(path: str | Path) -> str:
    """Return absolute path WITHOUT resolving final symlink (preserves venv pyvenv.cfg)."""
    return os.path.abspath(os.fspath(path))


def _current_package_src_dir() -> Optional[str]:
    """Locate the `src` parent directory containing `intentshell/`, if running from a source tree."""
    try:
        pkg_init = Path(__file__).resolve()
        # .../src/intentshell/runtime.py -> .../src
        cand_src = pkg_init.parent.parent
        if (cand_src / "intentshell" / "__init__.py").is_file():
            # Check if this is standard site-packages / dist-packages vs standalone src tree
            if cand_src.name not in ("site-packages", "dist-packages"):
                return str(cand_src)
    except Exception:
        pass
    return None


def _is_homebrew_or_conda(py_path: str) -> bool:
    low = py_path.lower()
    markers = ("linuxbrew", "/homebrew/", "/conda", "/miniconda", "/miniforge", "/mambaforge", "/anaconda")
    return any(m in low for m in markers)


def validate_interpreter(
    py_bin: str,
    src_dir: Optional[str] = None,
    require_gui: bool = False,
    timeout: float = 3.0,
) -> Tuple[bool, Optional[str], str]:
    """Validate that `py_bin` is executable, Python >= 3.9, and cleanly imports `intentshell`.

    Returns `(ok, version_str, detail)`.
    """
    if not py_bin:
        return False, None, "empty interpreter path"

    # Resolve bare command name via PATH only when caller passed a bare name
    if os.sep not in py_bin:
        found = shutil.which(py_bin)
        if not found:
            return False, None, f"{py_bin!r} not found on PATH"
        py_exec = _abspath_preserve_symlink(found)
    else:
        py_exec = _abspath_preserve_symlink(py_bin)

    if not (os.path.isfile(py_exec) and os.access(py_exec, os.X_OK)):
        return False, None, f"{py_exec} is missing or not executable"

    env = dict(os.environ)
    if src_dir:
        env["PYTHONPATH"] = src_dir
    else:
        env.pop("PYTHONPATH", None)

    probe_code = (
        "import json, os, sys; "
        "ok_ver = sys.version_info >= (3, 9); "
        "import intentshell; "
        "gui_ok = True\n"
        "if os.environ.get('_SS_REQ_GUI') == '1':\n"
        "    gui_ok = False\n"
        "    for _m in ('PySide6.QtWidgets', 'tkinter'):\n"
        "        try:\n"
        "            __import__(_m); gui_ok = True; break\n"
        "        except Exception:\n"
        "            pass\n"
        "print(json.dumps({"
        "'ok_ver': ok_ver, "
        "'ver': '.'.join(map(str, sys.version_info[:3])), "
        "'file': os.path.abspath(intentshell.__file__), "
        "'gui_ok': gui_ok"
        "}))"
    )
    if require_gui:
        env["_SS_REQ_GUI"] = "1"
    else:
        env.pop("_SS_REQ_GUI", None)

    try:
        proc = subprocess.run(
            [py_exec, "-c", probe_code],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return False, None, f"{py_exec} timed out during import validation"
    except OSError as e:
        return False, None, f"{py_exec} failed to execute: {e}"

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        tail = err[-1] if err else f"exit {proc.returncode}"
        return False, None, f"{py_exec} failed validation: {tail}"

    try:
        lines = [ln for ln in proc.stdout.splitlines() if ln.strip().startswith("{")]
        info = json.loads(lines[-1])
    except Exception:
        return False, None, f"{py_exec} emitted unreadable validation output"

    if not info.get("ok_ver"):
        return False, info.get("ver"), f"{py_exec} is Python {info.get('ver')} (< 3.9)"

    if src_dir:
        loaded_file = os.path.realpath(info.get("file", ""))
        expected_prefix = os.path.realpath(src_dir) + os.sep
        if not loaded_file.startswith(expected_prefix):
            return False, info.get("ver"), f"{py_exec} loaded intentshell from {loaded_file} instead of {src_dir}"

    if require_gui and not info.get("gui_ok"):
        return False, info.get("ver"), f"{py_exec} lacks both PySide6 and tkinter GUI bindings"

    return True, info.get("ver"), "validated"


def resolve_runtime(
    prefer_gui: bool = False,
    explicit_share_dir: Optional[str] = None,
) -> RuntimeResolution:
    """Resolve and validate the canonical Python interpreter + PYTHONPATH for this installation."""
    pkg_src = _current_package_src_dir()

    # Determine active share_dir / src_dir context
    deb_src: Optional[str] = None
    for d in DEB_SHARE_DIRS:
        if os.path.isfile(os.path.join(d, "src", "intentshell", "__init__.py")):
            deb_src = os.path.join(d, "src")
            break

    active_src: Optional[str] = None
    is_deb_install = False

    if explicit_share_dir:
        cand = os.path.join(explicit_share_dir, "src")
        if os.path.isfile(os.path.join(cand, "intentshell", "__init__.py")):
            active_src = cand
        if os.path.abspath(explicit_share_dir).startswith(DEB_SHARE_DIRS):
            is_deb_install = True
    elif pkg_src:
        active_src = pkg_src
        if any(os.path.abspath(pkg_src).startswith(d + os.sep) for d in DEB_SHARE_DIRS):
            is_deb_install = True
    elif deb_src:
        active_src = deb_src
        is_deb_install = True

    workarounds = detect_user_workarounds()

    # 1. Explicit user/admin override: SOFTSHELL_PYTHON / INTENTSHELL_PYTHON
    override_py = os.environ.get("SOFTSHELL_PYTHON") or os.environ.get("INTENTSHELL_PYTHON")
    if override_py:
        ok, ver, detail = validate_interpreter(override_py, src_dir=active_src, require_gui=prefer_gui)
        if ok:
            py_abs = _abspath_preserve_symlink(shutil.which(override_py) or override_py) if os.sep not in override_py else _abspath_preserve_symlink(override_py)
            return RuntimeResolution(
                python=py_abs,
                src_dir=active_src,
                install_kind="override",
                ok=True,
                reason=f"Explicit SOFTSHELL_PYTHON override ({detail})",
                python_version=ver,
                workarounds=workarounds,
            )
        return RuntimeResolution(
            python=None,
            src_dir=active_src,
            install_kind="unavailable",
            ok=False,
            reason=f"Explicit SOFTSHELL_PYTHON={override_py!r} is invalid ({detail}); refusing silent fallback",
            workarounds=workarounds,
        )

    # 2. Dedicated SoftShell managed virtualenvs
    venv_candidates = [
        "/usr/share/softshell/venv/bin/python3",
        "/usr/share/intentshell/venv/bin/python3",
        "/usr/local/share/softshell/venv/bin/python3",
        "/usr/local/share/intentshell/venv/bin/python3",
        str(Path.home() / ".local/share/softshell/venv/bin/python3"),
        str(Path.home() / ".local/share/intentshell/venv/bin/python3"),
    ]
    for vpy in venv_candidates:
        if os.path.isfile(vpy) and os.access(vpy, os.X_OK):
            ok, ver, detail = validate_interpreter(vpy, src_dir=active_src, require_gui=prefer_gui)
            if ok:
                return RuntimeResolution(
                    python=_abspath_preserve_symlink(vpy),
                    src_dir=active_src,
                    install_kind="venv",
                    ok=True,
                    reason="Dedicated SoftShell virtual environment",
                    python_version=ver,
                    workarounds=workarounds,
                )

    # 3. Debian package installation (/usr/share/softshell/src) -> ALWAYS pin to system Python!
    if is_deb_install and active_src:
        last_err = "no system Python found under /usr/bin"
        for sys_py in SYSTEM_PYTHONS:
            if os.path.isfile(sys_py) and os.access(sys_py, os.X_OK):
                ok, ver, detail = validate_interpreter(sys_py, src_dir=active_src, require_gui=prefer_gui)
                if ok:
                    return RuntimeResolution(
                        python=sys_py,
                        src_dir=active_src,
                        install_kind="deb",
                        ok=True,
                        reason=f"Debian package-managed system Python ({sys_py} + {active_src})",
                        python_version=ver,
                        workarounds=workarounds,
                    )
                last_err = detail
        return RuntimeResolution(
            python=None,
            src_dir=active_src,
            install_kind="unavailable",
            ok=False,
            reason=f"Debian installation requires valid /usr/bin/python3 ({last_err}); refusing PATH fallback",
            workarounds=workarounds,
        )

    # 4. Source / install.sh installation with recorded .python_interpreter
    if active_src:
        share_root = Path(active_src).parent
        recorded = share_root / ".python_interpreter"
        if recorded.is_file():
            try:
                rec_py = recorded.read_text(encoding="utf-8").strip().splitlines()[0].strip()
            except OSError:
                rec_py = ""
            if rec_py:
                ok, ver, detail = validate_interpreter(rec_py, src_dir=active_src, require_gui=prefer_gui)
                if ok:
                    return RuntimeResolution(
                        python=_abspath_preserve_symlink(rec_py),
                        src_dir=active_src,
                        install_kind="source",
                        ok=True,
                        reason=f"Recorded source-install interpreter ({rec_py})",
                        python_version=ver,
                        workarounds=workarounds,
                    )

        # Check repo-local virtualenvs (.venv / venv)
        for repo_venv in (share_root / ".venv" / "bin" / "python3", share_root / "venv" / "bin" / "python3"):
            if repo_venv.is_file() and os.access(repo_venv, os.X_OK):
                ok, ver, detail = validate_interpreter(str(repo_venv), src_dir=active_src, require_gui=prefer_gui)
                if ok:
                    return RuntimeResolution(
                        python=_abspath_preserve_symlink(repo_venv),
                        src_dir=active_src,
                        install_kind="venv",
                        ok=True,
                        reason=f"Project virtual environment ({repo_venv})",
                        python_version=ver,
                        workarounds=workarounds,
                    )

    # 5. Current interpreter (e.g. pip editable/venv install) — unless prefer_gui needs system Python
    cur_py = _abspath_preserve_symlink(sys.executable) if sys.executable else ""
    candidates: List[Tuple[str, Optional[str], str]] = []

    if cur_py and not (prefer_gui and _is_homebrew_or_conda(cur_py)):
        candidates.append((cur_py, active_src, "editable" if active_src else "venv"))

    # System Pythons (preferred over unvalidated Homebrew/Conda when running from a source tree)
    for sys_py in SYSTEM_PYTHONS:
        if sys_py != cur_py and os.path.isfile(sys_py) and os.access(sys_py, os.X_OK):
            candidates.append((sys_py, active_src, "source"))

    if cur_py and (cur_py, active_src, "editable" if active_src else "venv") not in candidates:
        candidates.append((cur_py, active_src, "editable" if active_src else "venv"))

    last_detail = "no Python >= 3.9 interpreter found"
    for cand_py, cand_src, kind in candidates:
        ok, ver, detail = validate_interpreter(cand_py, src_dir=cand_src, require_gui=prefer_gui)
        if ok:
            return RuntimeResolution(
                python=cand_py,
                src_dir=cand_src,
                install_kind=kind,
                ok=True,
                reason=f"Validated {kind} interpreter ({cand_py})",
                python_version=ver,
                workarounds=workarounds,
            )
        last_detail = detail

    return RuntimeResolution(
        python=None,
        src_dir=active_src,
        install_kind="unavailable",
        ok=False,
        reason=f"No compatible SoftShell Python interpreter passed validation ({last_detail})",
        workarounds=workarounds,
    )


# ---------------------------------------------------------------------------
# Temporary user workaround detection & safe migration guidance
# ---------------------------------------------------------------------------

_MARKER_START = "# IntentShell >>>"
_MARKER_END = "# IntentShell <<<"


def _strip_managed_block(lines: List[str]) -> List[Tuple[int, str]]:
    """Return `[(1_based_lineno, line), ...]` outside SoftShell's managed marker block."""
    out: List[Tuple[int, str]] = []
    in_block = False
    for idx, raw in enumerate(lines, start=1):
        s = raw.strip()
        if s == _MARKER_START:
            in_block = True
            continue
        if s == _MARKER_END:
            in_block = False
            continue
        if not in_block:
            out.append((idx, raw))
    return out


def detect_user_workarounds(home: Optional[Path] = None) -> List[WorkaroundFinding]:
    """Detect temporary user-level wrappers or shell rc overrides safely (read-only)."""
    findings: List[WorkaroundFinding] = []
    h = home or Path.home()

    deb_installed = (
        os.path.isfile("/usr/bin/softshell")
        or os.path.isfile("/usr/share/softshell/src/intentshell/__init__.py")
    )

    # 1. User-level wrapper scripts in ~/.local/bin or ~/bin shadowing /usr/bin/{softshell,intent}
    for rel_dir in (".local/bin", "bin"):
        bdir = h / rel_dir
        for bin_name in ("softshell", "intent"):
            cand = bdir / bin_name
            if not (cand.is_file() or cand.is_symlink()):
                continue
            try:
                txt = cand.read_text(encoding="utf-8", errors="replace") if cand.is_file() else ""
            except OSError:
                txt = ""
            # Flag if package-managed /usr/bin install exists OR wrapper explicitly patches /usr/share/softshell/src
            is_deb_workaround = (
                "/usr/share/softshell/src" in txt
                or ("/usr/bin/python3" in txt and "intentshell" in txt and "IntentShell launcher" not in txt)
                or (deb_installed and "IntentShell launcher" not in txt)
            )
            if is_deb_workaround:
                findings.append(
                    WorkaroundFinding(
                        kind="user_wrapper",
                        location=str(cand),
                        summary=f"Temporary user-level `{bin_name}` wrapper shadows /usr/bin/{bin_name}",
                        migration_cmd=f"mv {cand} {cand}.bak && hash -r",
                    )
                )

    # 2. Shell rc function overrides, aliases, or manual PYTHONPATH hacks outside managed block
    rc_names = (".bashrc", ".bash_aliases", ".bash_profile", ".profile", ".zshrc")
    fn_override_re = re.compile(r"^\s*(?:function\s+)?__intentshell_python\s*(?:\(\s*\))?\s*\{?")
    cli_fn_re = re.compile(r"^\s*(?:function\s+)?(softshell|intent)\s*\(\s*\)\s*\{?")
    alias_re = re.compile(r"^\s*alias\s+(softshell|intent)=")
    pypath_re = re.compile(r"PYTHONPATH=.*(/usr/share/(?:softshell|intentshell)/src)")

    for rc_name in rc_names:
        rc_path = h / rc_name
        if not rc_path.is_file():
            continue
        try:
            raw_lines = rc_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue

        for lineno, raw in _strip_managed_block(raw_lines):
            stripped = raw.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if fn_override_re.search(raw):
                findings.append(
                    WorkaroundFinding(
                        kind="rc_function_override",
                        location=f"{rc_path}:{lineno}",
                        summary="Temporary `__intentshell_python()` function override detected",
                        migration_cmd=(
                            f"Edit {rc_path} around line {lineno} to remove the custom "
                            f"`__intentshell_python` override, then run `unset -f __intentshell_python && source {rc_path}`."
                        ),
                    )
                )
            elif cli_fn_re.search(raw) and ("python" in raw or "/usr/share/softshell" in raw or "/usr/bin/" in raw or "{" in raw):
                findings.append(
                    WorkaroundFinding(
                        kind="rc_function_override",
                        location=f"{rc_path}:{lineno}",
                        summary="Custom `softshell()` / `intent()` shell function override detected",
                        migration_cmd=(
                            f"Edit {rc_path} around line {lineno} to remove the temporary function wrapper, "
                            f"then run `unset -f softshell intent && hash -r`."
                        ),
                    )
                )
            elif alias_re.search(raw):
                findings.append(
                    WorkaroundFinding(
                        kind="rc_alias",
                        location=f"{rc_path}:{lineno}",
                        summary="Temporary `softshell` / `intent` alias override detected",
                        migration_cmd=(
                            f"Remove the temporary alias at {rc_path}:{lineno}, then run `unalias softshell intent 2>/dev/null; hash -r`."
                        ),
                    )
                )
            elif pypath_re.search(raw):
                findings.append(
                    WorkaroundFinding(
                        kind="rc_pythonpath",
                        location=f"{rc_path}:{lineno}",
                        summary="Manual `PYTHONPATH` export for `/usr/share/softshell/src` detected",
                        migration_cmd=(
                            f"Remove the manual SoftShell `PYTHONPATH` export at {rc_path}:{lineno} "
                            f"(SoftShell now scopes PYTHONPATH internally so your own Python envs stay clean)."
                        ),
                    )
                )

    return findings


def migrate_user_workarounds(
    home: Optional[Path] = None,
    *,
    dry_run: bool = False,
) -> List[Dict[str, str]]:
    """Safely retire temporary user-level workarounds with timestamped backups.

    Refuses to modify anything unless `resolve_runtime()` confirms the canonical
    SoftShell runtime is healthy. Never deletes files: user wrappers are moved to
    `*.softshell-migrated.bak` and shell rc overrides are commented out in-place
    only after writing a timestamped backup copy of the rc file.
    """
    from datetime import datetime, timezone
    import shutil

    rt = resolve_runtime()
    if not rt.ok or not rt.python:
        return [
            {
                "status": "aborted",
                "location": "",
                "detail": f"Canonical runtime not ready ({rt.reason}); keeping existing workarounds untouched.",
            }
        ]

    h = home or Path.home()
    findings = detect_user_workarounds(home=h)
    actions: List[Dict[str, str]] = []
    if not findings:
        return []

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    # 1. Handle user wrapper binaries
    for f in findings:
        if f.kind == "user_wrapper":
            src = Path(f.location)
            bak = Path(f"{f.location}.softshell-migrated-{stamp}.bak")
            if dry_run:
                actions.append(
                    {
                        "status": "dry_run",
                        "location": str(src),
                        "backup": str(bak),
                        "detail": f"Would move temporary wrapper {src} -> {bak}",
                    }
                )
            elif src.exists() or src.is_symlink():
                src.rename(bak)
                actions.append(
                    {
                        "status": "migrated",
                        "location": str(src),
                        "backup": str(bak),
                        "detail": f"Moved temporary wrapper to {bak}",
                    }
                )

    # 2. Group rc line overrides by file so each file gets a single clean backup
    rc_targets: Dict[Path, List[int]] = {}
    for f in findings:
        if f.kind in ("rc_function_override", "rc_alias", "rc_pythonpath") and ":" in f.location:
            path_part, _, line_part = f.location.rpartition(":")
            try:
                rc_targets.setdefault(Path(path_part), []).append(int(line_part))
            except ValueError:
                pass

    for rc_path, start_lines in rc_targets.items():
        if not rc_path.is_file():
            continue
        bak_path = rc_path.with_name(f"{rc_path.name}.softshell-backup-{stamp}")
        if dry_run:
            actions.append(
                {
                    "status": "dry_run",
                    "location": str(rc_path),
                    "backup": str(bak_path),
                    "detail": f"Would back up {rc_path} to {bak_path} and comment temporary override at line(s) {sorted(set(start_lines))}",
                }
            )
            continue

        raw_text = rc_path.read_text(encoding="utf-8", errors="replace")
        shutil.copy2(rc_path, bak_path)
        lines = raw_text.splitlines(keepends=True)
        to_comment: set[int] = set()
        for sl in set(start_lines):
            idx0 = sl - 1
            if idx0 < 0 or idx0 >= len(lines):
                continue
            # Expand multi-line shell function definitions with balanced braces (bounded to <=15 lines)
            brace_depth = lines[idx0].count("{") - lines[idx0].count("}")
            to_comment.add(idx0)
            j = idx0 + 1
            while brace_depth > 0 and j < len(lines) and (j - idx0) <= 15:
                to_comment.add(j)
                brace_depth += lines[j].count("{") - lines[j].count("}")
                j += 1

        new_lines: List[str] = []
        for i, line in enumerate(lines):
            if i in to_comment and not line.lstrip().startswith("#"):
                new_lines.append(f"# [retired by softshell migrate {stamp}] {line}")
            else:
                new_lines.append(line)
        rc_path.write_text("".join(new_lines), encoding="utf-8")
        actions.append(
            {
                "status": "migrated",
                "location": str(rc_path),
                "backup": str(bak_path),
                "detail": f"Backed up to {bak_path} and commented retired workaround line(s) {sorted(i + 1 for i in to_comment)}",
            }
        )

    return actions


def restore_user_workarounds(
    home: Optional[Path] = None,
    *,
    dry_run: bool = False,
) -> List[Dict[str, str]]:
    """Restore the most recent `.softshell-backup-*` rc backups and `.softshell-migrated-*.bak` wrappers."""
    h = home or Path.home()
    restored: List[Dict[str, str]] = []

    # 1. Restore user wrapper binaries if any *.softshell-migrated-*.bak exist
    for rel_dir in (".local/bin", "bin"):
        bdir = h / rel_dir
        if not bdir.is_dir():
            continue
        for bin_name in ("softshell", "intent"):
            baks = sorted(bdir.glob(f"{bin_name}.softshell-migrated-*.bak"))
            if not baks:
                continue
            latest = baks[-1]
            target = bdir / bin_name
            if dry_run:
                restored.append(
                    {
                        "status": "dry_run",
                        "location": str(target),
                        "backup": str(latest),
                        "detail": f"Would restore {latest} -> {target}",
                    }
                )
            else:
                latest.rename(target)
                restored.append(
                    {
                        "status": "restored",
                        "location": str(target),
                        "backup": str(latest),
                        "detail": f"Restored wrapper {target} from {latest}",
                    }
                )

    # 2. Restore rc backups
    for rc_name in (".bashrc", ".bash_aliases", ".bash_profile", ".profile", ".zshrc"):
        baks = sorted(h.glob(f"{rc_name}.softshell-backup-*"))
        if not baks:
            continue
        latest = baks[-1]
        target = h / rc_name
        if dry_run:
            restored.append(
                {
                    "status": "dry_run",
                    "location": str(target),
                    "backup": str(latest),
                    "detail": f"Would restore {target} from backup {latest}",
                }
            )
        else:
            shutil.copy2(latest, target)
            restored.append(
                {
                    "status": "restored",
                    "location": str(target),
                    "backup": str(latest),
                    "detail": f"Restored {target} from backup {latest}",
                }
            )

    return restored


def _find_shell_hook_script(shell_name: str) -> Optional[Path]:
    ext = "zsh" if shell_name == "zsh" else "bash"
    candidates = []
    pkg_src = _current_package_src_dir()
    if pkg_src:
        candidates.append(Path(pkg_src).parent / "shell" / f"intentshell.{ext}")
    candidates.extend([
        Path(f"/usr/share/softshell/shell/intentshell.{ext}"),
        Path(f"/usr/share/intentshell/shell/intentshell.{ext}"),
        Path(f"/usr/local/share/softshell/shell/intentshell.{ext}"),
        Path.home() / f".local/share/softshell/shell/intentshell.{ext}",
    ])
    for c in candidates:
        if c.is_file():
            return c
    return None


def verify_shell_hooks_live(home: Optional[Path] = None) -> Dict[str, object]:
    """Verify permanent interpreter resolution & PATH-shadow immunity in real Bash/Zsh subshells."""
    import tempfile

    rt = resolve_runtime()
    h = home or Path.home()
    workarounds = detect_user_workarounds(home=h)
    checks: Dict[str, Dict[str, object]] = {}

    with tempfile.TemporaryDirectory(prefix="softshell-hook-verify-") as tmpdir:
        shadow_bin = Path(tmpdir) / "fake-linuxbrew" / "bin"
        shadow_bin.mkdir(parents=True, exist_ok=True)
        # Create a hostile shadowed `python3` shim that fails `import intentshell`
        fake_py = shadow_bin / "python3"
        fake_py.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        fake_py.chmod(0o755)

        for sh_name in ("bash", "zsh"):
            sh_bin = shutil.which(sh_name)
            hook = _find_shell_hook_script(sh_name)
            if not sh_bin or not hook:
                checks[sh_name] = {"available": False, "passed": True, "detail": f"{sh_name} or hook not installed"}
                continue

            env = dict(os.environ)
            env["HOME"] = str(h)
            env["SOFTSHELL_NO_ENTRANCE"] = "1"
            env["PATH"] = f"{shadow_bin}:{env.get('PATH', '/usr/bin:/bin')}"
            env.pop("PYTHONPATH", None)
            env.pop("SOFTSHELL_PYTHON", None)
            env.pop("INTENTSHELL_PYTHON", None)

            probe_script = (
                f'source "{hook}" >/dev/null 2>&1 || exit 2\n'
                '__softshell_run_py -c "import intentshell, sys; print(\'IMPORT_OK:\' + intentshell.__version__)" || exit 3\n'
                'echo "RESOLVED_PY=${__SOFTSHELL_PY_BIN:-none}"\n'
                'echo "AMBIENT_PYPATH=${PYTHONPATH:-}"\n'
            )
            cmd = [sh_bin, "--noprofile", "--norc", "-c", probe_script] if sh_name == "bash" else [sh_bin, "--no-rcs", "-c", probe_script]
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=6.0, env=env)
                out = proc.stdout or ""
                resolved_py = ""
                ambient_pypath = ""
                import_ok = False
                for ln in out.splitlines():
                    if ln.startswith("RESOLVED_PY="):
                        resolved_py = ln.split("=", 1)[1].strip()
                    elif ln.startswith("AMBIENT_PYPATH="):
                        ambient_pypath = ln.split("=", 1)[1].strip()
                    elif ln.startswith("IMPORT_OK:"):
                        import_ok = True
                not_shadowed = bool(resolved_py) and (str(shadow_bin) not in resolved_py)
                ambient_clean = ambient_pypath == ""
                passed = proc.returncode == 0 and import_ok and not_shadowed and ambient_clean
                checks[sh_name] = {
                    "available": True,
                    "passed": passed,
                    "resolved_python": resolved_py,
                    "not_shadowed_by_fake_brew": not_shadowed,
                    "ambient_pythonpath_clean": ambient_clean,
                    "import_ok": import_ok,
                    "hook": str(hook),
                }
            except Exception as e:
                checks[sh_name] = {"available": True, "passed": False, "detail": str(e)}

    all_passed = bool(rt.ok) and all(bool(v.get("passed")) for v in checks.values())
    return {
        "ok": all_passed,
        "runtime_python": rt.python,
        "install_kind": rt.install_kind,
        "src_dir": rt.src_dir,
        "active_workarounds": [
            {"kind": w.kind, "location": w.location, "summary": w.summary}
            for w in workarounds
        ],
        "shell_checks": checks,
    }

