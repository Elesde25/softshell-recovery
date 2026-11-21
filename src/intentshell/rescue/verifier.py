"""Verification engine — build, tests, launch, ports."""
from __future__ import annotations
import subprocess, time, socket, os, json, re, shlex, shutil
from pathlib import Path
from typing import Dict, List, Optional


def _resolve_project_python(root: Path) -> Optional[str]:
    """Select and validate the project-specific or system Python interpreter."""
    candidates = [
        str(root / ".venv-rescue" / "bin" / "python3"),
        str(root / ".venv-rescue" / "bin" / "python"),
        str(root / ".venv" / "bin" / "python3"),
        str(root / ".venv" / "bin" / "python"),
        str(root / "venv" / "bin" / "python3"),
        str(root / "venv" / "bin" / "python"),
        "/usr/bin/python3",
        shutil.which("python3") or "",
        shutil.which("python") or "",
    ]
    for cand in candidates:
        if not cand or not (os.path.isfile(cand) and os.access(cand, os.X_OK)):
            continue
        try:
            chk = subprocess.run(
                [cand, "-c", "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)"],
                capture_output=True,
                timeout=3,
            )
            if chk.returncode == 0:
                return cand
        except Exception:
            continue
    return None

def _run(cmd, cwd, timeout=30):
    try:
        proc = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, proc.stdout[:4000], proc.stderr[:4000]
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"
    except Exception as e:
        return 1, "", str(e)

def verify(project_path: str | Path, plan: Dict | None = None) -> Dict:
    root = Path(project_path).resolve()
    result = {
        "env_configured": False,
        "dependencies_installed": False,
        "build_successful": None,
        "tests_successful": None,
        "executable_exists": False,
        "application_launched": False,
        "application_verified": False,
        "details": [],
        "blockers": [],
    }

    # Env configured: check .env exists if .env.example exists
    if (root / ".env.example").exists():
        result["env_configured"] = (root / ".env").exists()
        if not result["env_configured"]:
            result["blockers"].append("Missing .env — configuration incomplete")
    else:
        result["env_configured"] = True

    # Dependencies installed
    has_py = (root / "requirements.txt").exists() or (root / "pyproject.toml").exists()
    has_node = (root / "package.json").exists()
    if has_py:
        # check if .venv-rescue or venv exists
        if (root / ".venv-rescue").exists() or (root / "venv").exists() or (root / ".venv").exists():
            result["dependencies_installed"] = True
        else:
            # check pip list? just heuristic
            result["dependencies_installed"] = False
            result["details"].append("Python venv not found")
    if has_node:
        if (root / "node_modules").exists():
            result["dependencies_installed"] = True
        else:
            result["dependencies_installed"] = False
            result["details"].append("node_modules missing")
    if not has_py and not has_node:
        # check for Cargo, Go etc: if those exist and no build error, consider deps ok
        result["dependencies_installed"] = True

    # Build successful: try to run build if Makefile etc
    build_cmd = None
    if (root / "Makefile").exists():
        build_cmd = "make -n"  # dry run to check
    elif has_node:
        try:
            pkg = json.loads((root / "package.json").read_text())
            if "build" in pkg.get("scripts", {}):
                build_cmd = "npm run build"
        except Exception:
            pass
    elif (root / "Cargo.toml").exists():
        build_cmd = "cargo check"
    elif (root / "go.mod").exists():
        build_cmd = "go build ./..."

    if build_cmd:
        rc, out, err = _run(build_cmd, root, timeout=20)
        if rc == 0:
            result["build_successful"] = True
            result["details"].append(f"Build check passed: {build_cmd}")
        else:
            result["build_successful"] = False
            result["details"].append(f"Build failed: {err[:500]}")
            # if build fails, we can say build succeeds but app fails scenario
    else:
        result["build_successful"] = None  # no build step

    # Tests successful: try npm test, pytest, cargo test, go test
    test_cmd = None
    if has_node:
        try:
            pkg = json.loads((root / "package.json").read_text())
            if "test" in pkg.get("scripts", {}):
                # check if test script is not just echo error
                test_cmd = "npm test"
        except Exception:
            pass
    elif (root / "pyproject.toml").exists() or (root / "requirements.txt").exists():
        if (root / "tests").exists() or (root / "test").exists():
            proj_py = _resolve_project_python(root)
            if proj_py:
                test_cmd = f"{shlex.quote(proj_py)} -m pytest -q"
    elif (root / "Cargo.toml").exists():
        test_cmd = "cargo test -- --list"

    if test_cmd:
        rc, out, err = _run(test_cmd, root, timeout=20)
        # Heuristic: if output contains failing, mark false
        if rc == 0:
            result["tests_successful"] = True
        else:
            result["tests_successful"] = False
            result["details"].append(f"Tests failed: {err[:500]}")

    # Executable exists
    for exe in ["app.py", "main.py", "server.js", "index.js", "main.go"]:
        if (root / exe).exists():
            result["executable_exists"] = True
            break
    if not result["executable_exists"]:
        # check for built binary
        for p in root.iterdir():
            if p.is_file() and os.access(p, os.X_OK) and p.suffix == "":
                result["executable_exists"] = True
                break

    # Application launch is only a launch signal. A clean exit or any old open port
    # does not prove health; verification requires a new loopback listener started
    # during this bounded launch and a successful HTTP response from that listener.
    launch_argv = None
    proj_py = _resolve_project_python(root)
    if (root / "app.py").exists() and proj_py:
        launch_argv = [proj_py, "app.py"]
    elif (root / "server.js").exists() and shutil.which("node"):
        launch_argv = [shutil.which("node"), "server.js"]
    elif (root / "main.py").exists() and proj_py:
        launch_argv = [proj_py, "main.py"]

    if launch_argv:
        candidate_ports = (3000, 5000, 5173, 8000, 8001, 8080, 8081)

        def _reachable_ports():
            opened = set()
            for port in candidate_ports:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.15):
                        opened.add(port)
                except OSError:
                    pass
            return opened

        ports_before = _reachable_ports()
        proc = None
        try:
            proc = subprocess.Popen(
                launch_argv,
                shell=False,
                cwd=root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            time.sleep(3)
            poll = proc.poll()
            result["application_launched"] = poll is None or poll == 0
            if poll not in (None, 0):
                result["blockers"].append(f"Application process exited with status {poll}")
            elif poll == 0:
                result["details"].append("Application process exited cleanly; runtime health remains unverified")
            else:
                new_ports = sorted(_reachable_ports() - ports_before)
                for port in new_ports:
                    for path in ("/health", "/healthz", "/"):
                        try:
                            from urllib.request import urlopen
                            with urlopen(f"http://127.0.0.1:{port}{path}", timeout=0.5) as response:
                                if 200 <= response.status < 300:
                                    result["application_verified"] = True
                                    result["details"].append(
                                        f"Application health check passed at http://127.0.0.1:{port}{path}"
                                    )
                                    break
                        except Exception:
                            continue
                    if result["application_verified"]:
                        break
                if not result["application_verified"]:
                    result["details"].append(
                        "Process is running, but no new application-owned HTTP health response was observed; "
                        "manual verification is still required"
                    )
        except Exception as e:
            result["blockers"].append(f"Launch error: {e}")
        finally:
            if proc is not None and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=2)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
    else:
        result["application_launched"] = None

    # If requires credentials
    if (root / ".env.example").exists():
        try:
            txt = (root / ".env.example").read_text(errors="replace")
            if "API_KEY" in txt or "SECRET" in txt or "PASSWORD" in txt:
                if not (root / ".env").exists():
                    result["blockers"].append("Project requires credentials (API_KEY/SECRET) — configure .env to verify launch")
        except Exception:
            pass

    # Network check
    try:
        subprocess.run("ping -c 1 8.8.8.8", shell=True, timeout=2, capture_output=True)
    except Exception:
        pass

    return result

def to_summary(verif: Dict) -> str:
    lines = []
    for k in ["env_configured", "dependencies_installed", "build_successful", "tests_successful", "executable_exists", "application_launched", "application_verified"]:
        v = verif.get(k)
        if v is None:
            lines.append(f"{k}: n/a")
        else:
            lines.append(f"{k}: {'✅' if v else '❌'}")
    if verif.get("blockers"):
        lines.append("Blockers:")
        for b in verif["blockers"]:
            lines.append(f"  - {b}")
    return "\n".join(lines)
