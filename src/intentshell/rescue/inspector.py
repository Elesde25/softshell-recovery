"""Environment inspector — OS, runtimes, PMs, GPU, ports, venvs."""
from __future__ import annotations
import os, sys, platform, shutil, subprocess, re, json
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional

def _run(cmd, timeout=3) -> str | None:
    try:
        out = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return None

def _which(cmd) -> bool:
    return shutil.which(cmd) is not None

@dataclass
class RuntimeInfo:
    name: str
    version: Optional[str]
    path: Optional[str]
    available: bool

@dataclass
class EnvReport:
    os_pretty: str
    arch: str
    python: RuntimeInfo
    node: RuntimeInfo
    rust: RuntimeInfo
    go: RuntimeInfo
    java: RuntimeInfo
    make: RuntimeInfo
    cmake: RuntimeInfo
    docker: RuntimeInfo
    package_managers: List[str]
    env_managers: List[str]
    system_libs: List[str]
    compilers: List[str]
    disk_free_gb: float
    gpu: Dict
    venvs: List[str]
    port_conflicts: List[Dict]
    missing_env_vars: List[str]
    cuda_issues: List[str]

    def to_dict(self):
        return asdict(self)

def _runtime_version(cmd: str, flag="--version") -> Optional[str]:
    out = _run(f"{cmd} {flag}")
    if out:
        # extract version number
        m = re.search(r"(\d+\.\d+[\.\d]*)", out)
        return m.group(1) if m else out.splitlines()[0][:40]
    return None

def inspect(project_path: str | Path) -> EnvReport:
    root = Path(project_path).resolve()
    # OS
    try:
        import distro
        os_pretty = distro.name(pretty=True)
    except Exception:
        try:
            os_pretty = Path("/etc/os-release").read_text(errors="replace").split("PRETTY_NAME=")[1].splitlines()[0].strip().strip('"')
        except Exception:
            os_pretty = platform.system() + " " + platform.release()
    arch = platform.machine()

    # Runtimes
    py_ver = _run("python3 --version") or _run("python --version")
    if py_ver:
        # normalize
        m = re.search(r"(\d+\.\d+\.\d+)", py_ver)
        py_ver_norm = m.group(1) if m else py_ver
    else:
        py_ver_norm = None

    def ri(name, cmd, flag="--version"):
        ver = _runtime_version(cmd, flag)
        return RuntimeInfo(name=name, version=ver, path=shutil.which(cmd), available=ver is not None)

    python = RuntimeInfo(name="python", version=py_ver_norm, path=shutil.which("python3") or shutil.which("python"), available=py_ver_norm is not None)
    node = ri("node", "node")
    rust = ri("rust", "rustc")
    go = ri("go", "go", "version")
    java = ri("java", "java", "-version")
    make = ri("make", "make")
    cmake = ri("cmake", "cmake")
    docker = ri("docker", "docker")

    # Package managers
    pms = []
    for pm in ["apt", "dnf", "pacman", "zypper", "brew", "npm", "yarn", "pip", "pip3", "cargo", "go"]:
        if _which(pm):
            pms.append(pm)

    # Env managers
    env_mgrs = []
    for em in ["venv", "virtualenv", "conda", "mamba", "nvm", "pyenv", "rustup", "gvm"]:
        if _which(em) or (Path.home() / f".{em}").exists():
            env_mgrs.append(em)
    # check for existing venvs in project
    venvs = []
    for vname in [".venv", "venv", "env", ".env", "node_modules/.bin"]:
        if (root / vname).exists():
            venvs.append(vname)
    # also check for pyenv version
    if (root / ".python-version").exists():
        venvs.append(".python-version")

    # System libs (check for common build essentials)
    sys_libs = []
    for lib in ["gcc", "g++", "clang", "make", "pkg-config"]:
        if _which(lib):
            sys_libs.append(lib)

    compilers = [c for c in ["gcc", "g++", "clang"] if _which(c)]

    # Disk free
    disk_free_gb = 0
    try:
        import shutil as sh
        total, used, free = sh.disk_usage(str(root))
        disk_free_gb = round(free / (1024**3), 2)
    except Exception:
        pass

    # GPU
    gpu = {"has_nvidia": False, "cuda_version": None, "rocm": False, "issues": []}
    if _which("nvidia-smi"):
        gpu["has_nvidia"] = True
        out = _run("nvidia-smi --query-gpu=name --format=csv,noheader")
        if out:
            gpu["cuda_version"] = _run("nvcc --version")
        # check cuda mismatch: if project asks cuda but no driver
        # we will detect in analyzer
    if Path("/opt/rocm").exists():
        gpu["rocm"] = True

    # Port conflicts: check common ports mentioned in compose/docker/env
    port_conflicts = []
    common_ports = [3000, 8000, 8080, 5000, 5432, 6379]
    # Try to detect if project mentions a port
    project_ports = set()
    for fname in ["docker-compose.yml", "compose.yml", "Dockerfile", ".env.example", "package.json"]:
        fp = root / fname
        if fp.exists():
            try:
                txt = fp.read_text(errors="replace")
                for m in re.finditer(r"(\b\d{4,5}\b)", txt):
                    port = int(m.group(1))
                    if 1000 <= port <= 65535:
                        project_ports.add(port)
            except Exception:
                pass
    to_check = list(project_ports) if project_ports else common_ports
    for port in to_check[:10]:  # limit
        # check if listening
        out = _run(f"ss -tlnp 2>/dev/null | grep :{port} || netstat -tlnp 2>/dev/null | grep :{port} || lsof -i :{port} 2>/dev/null")
        if out and str(port) in out:
            port_conflicts.append({"port": port, "evidence": out[:200]})

    # Missing env vars: check .env.example vs .env
    missing_env = []
    env_example = root / ".env.example"
    env_file = root / ".env"
    if env_example.exists():
        try:
            keys = [l.split("=",1)[0].strip() for l in env_example.read_text(errors="replace").splitlines() if "=" in l and not l.strip().startswith("#")]
            if not env_file.exists():
                missing_env = keys
            else:
                env_content = env_file.read_text(errors="replace")
                for k in keys:
                    if k not in env_content:
                        missing_env.append(k)
        except Exception:
            pass

    cuda_issues = []
    # Detect CUDA requirement in project
    if project_ports == set() and any((root / f).exists() for f in ["requirements.txt", "pyproject.toml"]):
        # check for torch cuda mentions
        for fname in ["requirements.txt", "pyproject.toml", "README.md"]:
            fp = root / fname
            if fp.exists():
                try:
                    txt = fp.read_text(errors="replace").lower()
                    if "cuda" in txt or "torch" in txt:
                        if not gpu["has_nvidia"]:
                            cuda_issues.append("Project mentions CUDA but no NVIDIA GPU/driver detected")
                except Exception:
                    pass

    return EnvReport(
        os_pretty=os_pretty,
        arch=arch,
        python=python,
        node=node,
        rust=rust,
        go=go,
        java=java,
        make=make,
        cmake=cmake,
        docker=docker,
        package_managers=pms,
        env_managers=env_mgrs,
        system_libs=sys_libs,
        compilers=compilers,
        disk_free_gb=disk_free_gb,
        gpu=gpu,
        venvs=venvs,
        port_conflicts=port_conflicts,
        missing_env_vars=missing_env,
        cuda_issues=cuda_issues,
    )
