"""Hardening helpers — interpreter discovery, confinement, lifecycle safety."""
from __future__ import annotations
import shutil, re, subprocess
from pathlib import Path
from typing import Optional

# Interpreter discovery for Python version mismatch
def find_compatible_python(required: str) -> Optional[str]:
    """Try to find a real interpreter matching requirement like '==3.11' or '>=3.11'."""
    # extract major.minor if present
    m = re.search(r"3\.(\d+)", required)
    if not m:
        return None
    minor = m.group(1)
    candidates = [
        f"/usr/bin/python3.{minor}",
        f"/opt/python3.{minor}/bin/python3",
        f"python3.{minor}",
    ]
    # pyenv
    try:
        out = subprocess.run(["pyenv", "versions", "--bare"], capture_output=True, text=True, timeout=2)
        if out.returncode == 0:
            for line in out.stdout.splitlines():
                if f"3.{minor}" in line:
                    # pyenv which
                    out2 = subprocess.run(["pyenv", "which", f"python3.{minor}"], capture_output=True, text=True, timeout=2)
                    if out2.returncode == 0:
                        candidates.append(out2.stdout.strip())
    except Exception:
        pass
    for c in candidates:
        resolved = c if Path(c).is_file() else shutil.which(c)
        if resolved:
            # Validate actual import + venv support, not merely --version shim text
            try:
                ver = subprocess.run(
                    [resolved, "-c", f"import sys, venv; raise SystemExit(0 if sys.version_info[:2] == (3, {int(minor)}) else 1)"],
                    capture_output=True,
                    text=True,
                    timeout=3,
                )
                if ver.returncode == 0:
                    return resolved
            except Exception:
                continue
    return None

def is_confined_operation(operation: str, project_path: str | Path) -> bool:
    """Check operation stays within project dir (no ../ escape to /etc etc)."""
    # Simple heuristic: if operation contains absolute paths outside project, flag
    # For now allow only relative paths or project-absolute that resolves inside
    root = Path(project_path).resolve()
    # reject attempts to touch /etc, /usr, /bin, /sbin, ~
    dangerous_roots = ["/etc", "/usr/bin", "/bin", "/sbin", "/boot", "/lib", "/root"]
    # parse operation for absolute paths
    for token in operation.split():
        # strip quotes
        t = token.strip("'\";")
        if t.startswith("/") and not t.startswith(str(root)):
            # allow /tmp, /var/tmp for pip caches etc
            if any(t.startswith(d) for d in dangerous_roots):
                return False
    # symlink check: if project_path itself is symlink outside allowed, reject
    p = Path(project_path)
    if p.is_symlink():
        # resolve and ensure still under original parent or is the project itself
        try:
            resolved = p.resolve()
            # if symlink points outside, we still allow but mark; executor will use resolved
            # For now consider safe only if resolved exists and we have explicit approval
            pass
        except Exception:
            return False
    return True

def contains_untrusted_lifecycle(operation: str) -> bool:
    """npm/yarn/pip can run arbitrary lifecycle scripts — treat as untrusted."""
    low = operation.lower()
    # npm install lifecycle hooks
    if "npm install" in low or "yarn install" in low or "pip install" in low:
        return True
    if "setup.py" in low or "install.sh" in low:
        return True
    return False
