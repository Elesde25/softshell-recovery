"""Local context collection (Layer 2 intelligence).

Everything here is read-only inspection of the user's own system: files,
PATH, ports, git state, interpreters, project markers.  Results are cached
per analyzer invocation.  Nothing here executes the user's command or
modifies the system.
"""
from __future__ import annotations

import difflib
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

__all__ = ["Context", "SHELL_BUILTINS"]

SHELL_BUILTINS = frozenset("""
alias bg bind break builtin caller cd command compgen complete compopt
continue declare dirs disown echo enable eval exec exit export false fc fg
getopts hash help history if jobs kill let local logout mapfile popd printf
pushd pwd read readarray readonly return select set shift shopt source
suspend test times trap true type typeset ulimit umask unalias unset until
wait while { } [[ ]] (( )) function time coproc
""".split())

_KNOWN_EXTS = (
    ".sh", ".bash", ".zsh", ".py", ".pl", ".rb", ".js", ".ts", ".php",
    ".deb", ".rpm", ".zip", ".tar.gz", ".tgz", ".tar.bz2", ".tbz2",
    ".tar.xz", ".txz", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar",
    ".jar", ".whl", ".exe", ".msi", ".dmg", ".AppImage", ".run",
    ".txt", ".md", ".json", ".toml", ".yaml", ".yml", ".cfg", ".ini",
    ".conf", ".log", ".sql", ".csv", ".html", ".css", ".xml",
)


def looks_like_file(value: str) -> bool:
    if "/" in value:
        return True
    low = value.lower()
    return any(low.endswith(ext) for ext in _KNOWN_EXTS)


class Context:
    """Per-invocation snapshot of local system context."""

    def __init__(self, cwd: str | None = None, env: dict | None = None):
        self.cwd = cwd or os.getcwd()
        self.env = env if env is not None else dict(os.environ)
        self._cwd_files: list[str] | None = None
        self._path_index: set[str] | None = None
        self._os_release: dict | None = None
        self._git: dict | None = None
        self._mounts_noexec: set[str] | None = None

    # -- files ------------------------------------------------------------
    def cwd_files(self) -> list[str]:
        if self._cwd_files is None:
            try:
                self._cwd_files = sorted(os.listdir(self.cwd))
            except OSError:
                self._cwd_files = []
        return self._cwd_files

    def exists(self, path: str) -> bool:
        if not path:
            return False
        if os.path.isabs(path):
            return os.path.exists(path)
        return os.path.exists(os.path.join(self.cwd, path))

    def is_dir(self, path: str) -> bool:
        p = path if os.path.isabs(path) else os.path.join(self.cwd, path)
        return os.path.isdir(p)

    def is_file(self, path: str) -> bool:
        p = path if os.path.isabs(path) else os.path.join(self.cwd, path)
        return os.path.isfile(p)

    def is_executable(self, path: str) -> bool:
        p = path if os.path.isabs(path) else os.path.join(self.cwd, path)
        return os.path.isfile(p) and os.access(p, os.X_OK)

    def owned_by_user(self, path: str) -> bool:
        p = path if os.path.isabs(path) else os.path.join(self.cwd, path)
        try:
            return os.stat(p).st_uid == os.getuid()
        except OSError:
            return False

    def is_noexec_mount(self, path: str) -> bool:
        """True if `path` lives on a noexec mount (chmod +x won't help)."""
        if self._mounts_noexec is None:
            self._mounts_noexec = set()
            try:
                for line in Path("/proc/mounts").read_text().splitlines():
                    parts = line.split()
                    if len(parts) >= 4 and "noexec" in parts[3].split(","):
                        self._mounts_noexec.add(parts[1])
            except OSError:
                pass
        p = os.path.abspath(path if os.path.isabs(path) else os.path.join(self.cwd, path))
        best = ""
        for m in self._mounts_noexec:
            if p == m or p.startswith(m.rstrip("/") + "/"):
                if len(m) > len(best):
                    best = m
        return bool(best)

    def find_similar_file(self, name: str, cutoff: float = 0.75) -> str | None:
        """Unique close match for `name` among cwd files (case-insensitive first)."""
        files = self.cwd_files()
        if not files or not name:
            return None
        base = os.path.basename(name)
        # exact case-insensitive match
        ci = [f for f in files if f.lower() == base.lower() and f != base]
        if len(ci) == 1:
            return ci[0]
        if len(ci) > 1:
            return None
        close = difflib.get_close_matches(base, files, n=2, cutoff=cutoff)
        if len(close) == 1:
            return close[0]
        return None

    def find_file_in_subdirs(self, name: str, max_depth: int = 2,
                             max_entries: int = 400) -> str | None:
        """Find a unique file named `name` within max_depth subdirectories."""
        base = os.path.basename(name)
        matches: list[str] = []
        seen = 0
        for root, dirs, files in os.walk(self.cwd):
            depth = root[len(self.cwd):].count(os.sep)
            if depth >= max_depth:
                dirs[:] = []
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            seen += len(files)
            if seen > max_entries:
                break
            if base in files:
                rel = os.path.relpath(os.path.join(root, base), self.cwd)
                matches.append(rel)
                if len(matches) > 1:
                    return None
        return matches[0] if matches else None

    # -- executables --------------------------------------------------------
    def path_executables(self) -> set[str]:
        if self._path_index is None:
            idx: set[str] = set()
            for d in self.env.get("PATH", "").split(os.pathsep):
                if not d:
                    continue
                try:
                    for entry in os.listdir(d):
                        p = os.path.join(d, entry)
                        if os.path.isfile(p) and os.access(p, os.X_OK):
                            idx.add(entry)
                except OSError:
                    continue
            self._path_index = idx
        return self._path_index

    def which(self, cmd: str) -> str | None:
        if not cmd or "/" in cmd:
            return None
        if cmd in SHELL_BUILTINS:
            return "builtin"
        found = shutil.which(cmd, path=self.env.get("PATH"))
        return found

    def command_exists(self, cmd: str) -> bool:
        return self.which(cmd) is not None

    def close_command(self, cmd: str, cutoff: float = 0.6) -> str | None:
        """Best typo correction for a command name, or None."""
        if not cmd or "/" in cmd:
            return None
        candidates = self.path_executables() | set(SHELL_BUILTINS)
        # Get more matches to find common commands that might be ranked lower alphabetically
        close = difflib.get_close_matches(cmd, candidates, n=10, cutoff=cutoff)
        if not close:
            return None
        
        # Common command bias - prefer well-known commands when similarity is close
        _COMMON = {"git", "ls", "cat", "cd", "cp", "mv", "rm", "mkdir",
                   "chmod", "chown", "docker", "npm", "yarn", "python3",
                   "python", "pip", "pip3", "node", "make", "cargo",
                   "go", "apt", "apt-get", "sudo", "ssh", "grep", "awk",
                   "sed", "find", "curl", "wget", "vim", "nano", "code"}
        
        # Score each match: primary by similarity, secondary by common-ness
        scored = []
        for match in close:
            ratio = difflib.SequenceMatcher(None, cmd, match).ratio()
            common_bonus = 0.05 if match in _COMMON else 0.0
            scored.append((ratio + common_bonus, ratio, match))
        
        # Sort by adjusted score descending, then by original ratio descending
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        
        best = scored[0][2]
        best_ratio = scored[0][1]
        
        # If top match is not clearly better than second, be conservative
        if len(scored) > 1:
            second_ratio = scored[1][1]
            if best_ratio - second_ratio < 0.08:
                # Both obscure - don't guess
                if scored[0][2] not in _COMMON and scored[1][2] not in _COMMON:
                    return None
                # One is common, prefer the common one (already sorted)
        return best

    def interpreters(self) -> dict[str, str]:
        out = {}
        for name in ("python3", "python", "python2", "node", "nodejs", "ruby",
                     "perl", "php", "lua", "Rscript", "bash", "zsh", "sh",
                     "java", "go", "cargo", "rustc", "gcc", "g++"):
            p = self.which(name)
            if p:
                out[name] = p
        return out

    # -- OS / package manager ----------------------------------------------
    def os_release(self) -> dict:
        if self._os_release is None:
            data: dict = {}
            try:
                for line in Path("/etc/os-release").read_text().splitlines():
                    if "=" in line:
                        k, _, v = line.partition("=")
                        data[k.strip()] = v.strip().strip('"')
            except OSError:
                pass
            self._os_release = data
        return self._os_release

    def package_manager(self) -> str:
        osr = self.os_release()
        id_ = (osr.get("ID") or "").lower()
        like = (osr.get("ID_LIKE") or "").lower()
        if id_ in ("ubuntu", "debian", "linuxmint", "pop", "elementary",
                    "kali", "raspbian", "mx", "zorin") or "debian" in like:
            return "apt"
        if id_ in ("fedora", "rhel", "centos", "rocky", "almalinux") or "fedora" in like:
            return "dnf"
        if id_ in ("arch", "manjaro", "endeavouros"):
            return "pacman"
        if id_ in ("opensuse", "opensuse-leap", "suse") or "suse" in like:
            return "zypper"
        if self.command_exists("apt-get"):
            return "apt"
        if self.command_exists("dnf"):
            return "dnf"
        if self.command_exists("pacman"):
            return "pacman"
        return "unknown"

    # -- git -----------------------------------------------------------------
    def git_info(self) -> dict:
        if self._git is None:
            info = {"is_repo": False, "branch": None, "upstream": None,
                    "remotes": []}
            try:
                r = subprocess.run(
                    ["git", "rev-parse", "--is-inside-work-tree"],
                    cwd=self.cwd, capture_output=True, text=True, timeout=3)
                if r.returncode == 0 and r.stdout.strip() == "true":
                    info["is_repo"] = True
                    b = subprocess.run(["git", "branch", "--show-current"],
                                       cwd=self.cwd, capture_output=True,
                                       text=True, timeout=3)
                    info["branch"] = b.stdout.strip() or None
                    u = subprocess.run(
                        ["git", "rev-parse", "--abbrev-ref",
                         "@{upstream}"],
                        cwd=self.cwd, capture_output=True, text=True, timeout=3)
                    info["upstream"] = u.stdout.strip() or None
                    rem = subprocess.run(["git", "remote"],
                                         cwd=self.cwd, capture_output=True,
                                         text=True, timeout=3)
                    info["remotes"] = [x for x in rem.stdout.splitlines() if x]
            except Exception:
                pass
            self._git = info
        return self._git

    # -- ports ---------------------------------------------------------------
    def port_owner(self, port: int) -> dict | None:
        """Return {'pid': int, 'process': str} owning `port`, or None."""
        # 1) ss
        try:
            r = subprocess.run(["ss", "-tlnp"], capture_output=True,
                               text=True, timeout=3)
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    if f":{port}" in line and ("LISTEN" in line):
                        m = re.search(r"pid=(\d+)[^,]*,comm=\"([^\"]+)\"", line)
                        if m:
                            return {"pid": int(m.group(1)), "process": m.group(2)}
                        m = re.search(r"pid=(\d+)", line)
                        if m:
                            return {"pid": int(m.group(1)), "process": "unknown"}
        except Exception:
            pass
        # 2) lsof
        try:
            r = subprocess.run(["lsof", "-i", f":{port}", "-sTCP:LISTEN", "-t", "-P", "-n"],
                               capture_output=True, text=True, timeout=3)
            if r.returncode == 0 and r.stdout.strip():
                pid = int(r.stdout.split()[0])
                name = self._process_name(pid)
                return {"pid": pid, "process": name or "unknown"}
        except Exception:
            pass
        # 3) fuser
        try:
            r = subprocess.run(["fuser", f"{port}/tcp"], capture_output=True,
                               text=True, timeout=3)
            out = (r.stdout + r.stderr).strip()
            if out:
                pid = int(out.split()[0])
                return {"pid": pid, "process": self._process_name(pid) or "unknown"}
        except Exception:
            pass
        # 4) /proc scan (works in minimal containers)
        try:
            inode = self._port_inode(port)
            if inode:
                for pid_dir in Path("/proc").glob("[0-9]*"):
                    try:
                        for fd in (pid_dir / "fd").iterdir():
                            try:
                                if os.readlink(fd) == f"socket:[{inode}]":
                                    pid = int(pid_dir.name)
                                    return {"pid": pid,
                                            "process": self._process_name(pid) or "unknown"}
                            except OSError:
                                continue
                    except OSError:
                        continue
        except Exception:
            pass
        return None

    def _port_inode(self, port: int) -> str | None:
        hexport = f"{port:04X}"
        for fname in ("/proc/net/tcp", "/proc/net/tcp6"):
            try:
                for line in Path(fname).read_text().splitlines()[1:]:
                    parts = line.split()
                    if len(parts) < 10:
                        continue
                    local = parts[1]
                    state = parts[3]
                    if state != "0A":  # LISTEN
                        continue
                    if local.rsplit(":", 1)[-1].upper() == hexport:
                        return parts[9]
            except OSError:
                continue
        return None

    def _process_name(self, pid: int) -> str | None:
        try:
            comm = Path(f"/proc/{pid}/comm").read_text().strip()
            return comm or None
        except OSError:
            return None

    def process_info(self, pid: int) -> str:
        try:
            r = subprocess.run(["ps", "-p", str(pid), "-o", "pid,ppid,user,etime,cmd"],
                               capture_output=True, text=True, timeout=3)
            if r.returncode == 0 and r.stdout.strip():
                return r.stdout.strip()
        except Exception:
            pass
        return f"PID {pid} (details unavailable)"

    # -- project / disk -------------------------------------------------------
    def project_type(self) -> str | None:
        files = set(self.cwd_files())
        if "package.json" in files:
            return "node"
        if "requirements.txt" in files or "pyproject.toml" in files or "Pipfile" in files:
            return "python"
        if "Cargo.toml" in files:
            return "rust"
        if "go.mod" in files:
            return "go"
        if "Gemfile" in files:
            return "ruby"
        if "composer.json" in files:
            return "php"
        if "Makefile" in files or "makefile" in files:
            return "make"
        if "CMakeLists.txt" in files:
            return "cmake"
        return None

    def disk_usage_root(self) -> float | None:
        """Used percentage of the filesystem containing cwd, or None."""
        try:
            r = subprocess.run(["df", "--output=pcent", self.cwd],
                               capture_output=True, text=True, timeout=3)
            if r.returncode == 0:
                for line in r.stdout.splitlines():
                    line = line.strip().rstrip("%")
                    if line.isdigit():
                        return float(line)
        except Exception:
            pass
        try:
            st = os.statvfs(self.cwd)
            total = st.f_blocks * st.f_frsize
            free = st.f_bavail * st.f_frsize
            if total:
                return 100.0 * (total - free) / total
        except OSError:
            pass
        return None


@lru_cache(maxsize=1)
def _unused():  # pragma: no cover - placeholder to keep lru_cache import used
    return None
