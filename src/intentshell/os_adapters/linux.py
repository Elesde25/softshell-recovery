"""Linux OS Adapter — Implementation for Linux platforms."""
from __future__ import annotations

import os
import platform
import subprocess
import shutil
import json
import re
import pwd
import grp
import time
from pathlib import Path
from typing import Optional

from .base import (
    OSAdapter, OSCapabilities, PackageManager, ServiceManager,
    PackageManagerType, ServiceManagerType,
    PackageInfo, ServiceInfo, ProcessInfo,
)


class LinuxPackageManager(PackageManager):
    """Base class for Linux package managers."""

    def __init__(self, pm_type: PackageManagerType, name: str, cmd: str):
        self._type = pm_type
        self._name = name
        self._cmd = cmd

    @property
    def type(self) -> PackageManagerType:
        return self._type

    @property
    def name(self) -> str:
        return self._name

    def is_available(self) -> bool:
        return shutil.which(self._cmd) is not None


class APTManager(LinuxPackageManager):
    """APT package manager (Debian/Ubuntu)."""

    def __init__(self):
        super().__init__(PackageManagerType.APT, "APT", "apt")

    def list_installed(self) -> list:
        try:
            result = subprocess.run(
                ["apt", "list", "--installed"],
                capture_output=True, text=True, timeout=30
            )
            packages = []
            for line in result.stdout.strip().split('\n')[1:]:  # Skip header
                if '/' in line:
                    parts = line.split('/')
                    name = parts[0]
                    version = parts[1].split()[0] if len(parts) > 1 else ""
                    packages.append(PackageInfo(
                        name=name, version=version, installed=True,
                        manager=PackageManagerType.APT
                    ))
            return packages
        except Exception:
            return []

    def search(self, query: str) -> list:
        try:
            result = subprocess.run(
                ["apt-cache", "search", query],
                capture_output=True, text=True, timeout=30
            )
            packages = []
            for line in result.stdout.strip().split('\n'):
                if ' - ' in line:
                    name, desc = line.split(' - ', 1)
                    packages.append(PackageInfo(
                        name=name.strip(), description=desc.strip(),
                        manager=PackageManagerType.APT
                    ))
            return packages
        except Exception:
            return []

    def get_package_info(self, name: str) -> Optional:
        try:
            result = subprocess.run(
                ["apt-cache", "show", name],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode == 0:
                info = PackageInfo(name=name, manager=PackageManagerType.APT)
                for line in result.stdout.split('\n'):
                    if line.startswith('Version:'):
                        info.version = line.split(':', 1)[1].strip()
                    elif line.startswith('Description:'):
                        info.description = line.split(':', 1)[1].strip()
                    elif line.startswith('Depends:'):
                        info.dependencies = [d.strip() for d in line.split(':', 1)[1].split(',')]
                return info
        except Exception:
            pass
        return None

    def install(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        cmd = ["apt", "install", "-y"] + packages
        if kwargs.get("reinstall"):
            cmd = ["apt", "install", "--reinstall", "-y"] + packages
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def remove(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        cmd = ["apt", "remove", "-y"] + packages
        if kwargs.get("purge"):
            cmd = ["apt", "purge", "-y"] + packages
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def update(self, packages: list[str] | None = None) -> tuple[bool, str]:
        try:
            result = subprocess.run(["apt", "update"], capture_output=True, text=True, timeout=120)
            if result.returncode != 0:
                return False, result.stderr
            if packages:
                return self.install(packages)
            return True, result.stdout
        except Exception as e:
            return False, str(e)

    def upgrade(self) -> tuple[bool, str]:
        try:
            result = subprocess.run(["apt", "full-upgrade", "-y"], capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)


class LinuxServiceManager(ServiceManager):
    """Base class for Linux service managers."""

    def __init__(self, sm_type: ServiceManagerType, name: str, cmd: str):
        self._type = sm_type
        self._name = name
        self._cmd = cmd

    @property
    def type(self) -> ServiceManagerType:
        return self._type

    @property
    def name(self) -> str:
        return self._name

    def is_available(self) -> bool:
        return shutil.which(self._cmd) is not None


class SystemdManager(LinuxServiceManager):
    """systemd service manager."""

    def __init__(self):
        super().__init__(ServiceManagerType.SYSTEMD, "systemd", "systemctl")

    def _parse_service(self, line: str) -> Optional[ServiceInfo]:
        parts = line.split()
        if len(parts) < 4:
            return None
        return ServiceInfo(
            name=parts[0],
            status=parts[2],
            enabled=parts[3] == "enabled",
        )

    def list_services(self, pattern: str = "") -> list[ServiceInfo]:
        try:
            cmd = ["systemctl", "list-units", "--type=service", "--no-legend", "--no-pager"]
            if pattern:
                cmd.append(pattern)
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            services = []
            for line in result.stdout.strip().split('\n'):
                if line:
                    svc = self._parse_service(line)
                    if svc:
                        services.append(svc)
            return services
        except Exception:
            return []

    def get_service(self, name: str) -> Optional[ServiceInfo]:
        try:
            result = subprocess.run(
                ["systemctl", "show", name, "--property=ActiveState,SubState,UnitFileState,MainPID,Description"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                props = {}
                for line in result.stdout.strip().split('\n'):
                    if '=' in line:
                        k, v = line.split('=', 1)
                        props[k] = v
                return ServiceInfo(
                    name=name,
                    status=props.get("ActiveState", "unknown"),
                    enabled=props.get("UnitFileState") == "enabled",
                    pid=int(props.get("MainPID", 0)) if props.get("MainPID") else 0,
                    description=props.get("Description", ""),
                )
        except Exception:
            pass
        return None

    def _run_systemctl(self, action: str, name: str) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["systemctl", action, name],
                capture_output=True, text=True, timeout=30
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def start(self, name: str) -> tuple[bool, str]:
        return self._run_systemctl("start", name)

    def stop(self, name: str) -> tuple[bool, str]:
        return self._run_systemctl("stop", name)

    def restart(self, name: str) -> tuple[bool, str]:
        return self._run_systemctl("restart", name)

    def enable(self, name: str) -> tuple[bool, str]:
        return self._run_systemctl("enable", name)

    def disable(self, name: str) -> tuple[bool, str]:
        return self._run_systemctl("disable", name)

    def status(self, name: str) -> tuple[bool, str]:
        return self._run_systemctl("status", name)

    def logs(self, name: str, lines: int = 50) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["journalctl", "-u", name, "-n", str(lines), "--no-pager"],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0, result.stdout
        except Exception as e:
            return False, str(e)


class LinuxAdapter(OSAdapter):
    """Linux OS Adapter implementation."""

    @property
    def platform_name(self) -> str:
        return "linux"

    def get_capabilities(self) -> OSCapabilities:
        caps = OSCapabilities(
            platform="linux",
            architecture=platform.machine(),
            kernel_version=platform.release(),
        )

        # Distribution info
        try:
            with open("/etc/os-release") as f:
                for line in f:
                    if line.startswith("ID="):
                        caps.distribution = line.split("=", 1)[1].strip().strip('"')
                    elif line.startswith("VERSION_ID="):
                        caps.distribution_version = line.split("=", 1)[1].strip().strip('"')
        except Exception:
            pass

        # Package managers
        pm_checks = [
            ("apt", PackageManagerType.APT),
            ("dnf", PackageManagerType.DNF),
            ("pacman", PackageManagerType.PACMAN),
            ("zypper", PackageManagerType.ZYPPER),
            ("brew", PackageManagerType.BREW),
            ("pip3", PackageManagerType.PIP),
            ("npm", PackageManagerType.NPM),
            ("cargo", PackageManagerType.CARGO),
            ("go", PackageManagerType.GO),
        ]
        for cmd, pm_type in pm_checks:
            if shutil.which(cmd):
                caps.package_managers.append(pm_type)

        # Service manager
        if shutil.which("systemctl"):
            caps.service_manager = ServiceManagerType.SYSTEMD
            caps.has_systemd = True

        # Docker/Podman
        caps.supports_docker = shutil.which("docker") is not None
        caps.supports_podman = shutil.which("podman") is not None

        # Snap/Flatpak
        caps.supports_snap = shutil.which("snap") is not None
        caps.supports_flatpak = shutil.which("flatpak") is not None

        # Nix
        caps.supports_nix = shutil.which("nix") is not None

        # CPU info
        try:
            with open("/proc/cpuinfo") as f:
                for line in f:
                    if line.startswith("model name"):
                        caps.cpu_info["model"] = line.split(":", 1)[1].strip()
                        break
        except Exception:
            pass

        # Memory
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        kb = int(line.split()[1])
                        caps.memory_total_gb = kb / 1024 / 1024
                        break
        except Exception:
            pass

        # GPU
        for cmd in [["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                    ["rocm-smi", "--showproductname"]]:
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if result.returncode == 0:
                    for line in result.stdout.strip().split('\n'):
                        if line and line not in caps.gpu_vendors:
                            caps.gpu_vendors.append(line.strip())
            except Exception:
                pass

        return caps

    def get_package_managers(self) -> list[PackageManager]:
        managers = []
        if shutil.which("apt"):
            managers.append(APTManager())
        if shutil.which("pip3") or shutil.which("pip"):
            from .base import PackageManagerType
            class PipManager(LinuxPackageManager):
                def __init__(self):
                    super().__init__(PackageManagerType.PIP, "pip", "pip3" if shutil.which("pip3") else "pip")
                def list_installed(self):
                    try:
                        result = subprocess.run([self._cmd, "list", "--format=json"], capture_output=True, text=True, timeout=30)
                        packages = []
                        if result.returncode == 0:
                            import json
                            for item in json.loads(result.stdout):
                                packages.append(PackageInfo(name=item["name"], version=item["version"], installed=True, manager=PackageManagerType.PIP))
                        return packages
                    except Exception:
                        return []
                def search(self, query: str):
                    return []
                def get_package_info(self, name: str):
                    return None
                def install(self, packages, **kwargs):
                    return False, "Not implemented"
                def remove(self, packages, **kwargs):
                    return False, "Not implemented"
                def update(self, packages=None):
                    return False, "Not implemented"
                def upgrade(self):
                    return False, "Not implemented"
            managers.append(PipManager())
        return managers

    def get_service_managers(self) -> list[ServiceManager]:
        managers = []
        if shutil.which("systemctl"):
            managers.append(SystemdManager())
        return managers

    def get_primary_package_manager(self) -> Optional[PackageManager]:
        for pm in self.get_package_managers():
            if pm.is_available():
                return pm
        return None

    def get_primary_service_manager(self) -> Optional[ServiceManager]:
        for sm in self.get_service_managers():
            if sm.is_available():
                return sm
        return None

    def list_processes(self, pattern: str = "") -> list[ProcessInfo]:
        try:
            result = subprocess.run(["ps", "aux"], capture_output=True, text=True, timeout=10)
            processes = []
            for line in result.stdout.strip().split('\n')[1:]:
                parts = line.split(None, 10)
                if len(parts) >= 11:
                    if pattern and pattern not in parts[10]:
                        continue
                    processes.append(ProcessInfo(
                        pid=int(parts[1]),
                        name=parts[10].split()[0],
                        cpu_percent=float(parts[2]),
                        memory_mb=float(parts[3]) * 1024,  # %MEM * total_mem / 100
                        user=parts[0],
                    ))
            return processes
        except Exception:
            pass
        return []

    def get_process(self, pid: int) -> Optional[ProcessInfo]:
        try:
            result = subprocess.run(
                ["ps", "-p", str(pid), "-o", "pid,comm,pcpu,pmem,user,etime,ppid"],
                capture_output=True, text=True, timeout=5
            )
            lines = result.stdout.strip().split('\n')
            if len(lines) >= 2:
                parts = lines[1].split()
                return ProcessInfo(
                    pid=int(parts[0]),
                    name=parts[1],
                    cpu_percent=float(parts[2]),
                    memory_mb=float(parts[3]),
                    user=parts[4],
                )
        except Exception:
            pass
        return None

    def kill_process(self, pid: int, signal: int = 15) -> tuple[bool, str]:
        try:
            os.kill(pid, signal)
            return True, f"Sent signal {signal} to PID {pid}"
        except Exception as e:
            return False, str(e)

    def get_port_owner(self, port: int) -> Optional[ProcessInfo]:
        try:
            # Try ss first
            result = subprocess.run(
                ["ss", "-ltnp", f"sport = :{port}"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0 and result.stdout:
                for line in result.stdout.split('\n'):
                    if f":{port}" in line and "pid=" in line:
                        # Parse: users:(("process",pid=1234,fd=5))
                        import re
                        m = re.search(r'pid=(\d+)', line)
                        if m:
                            pid = int(m.group(1))
                            return self.get_process(pid)
            # Fallback to lsof
            result = subprocess.run(
                ["lsof", "-ti", f"tcp:{port}"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0 and result.stdout.strip():
                pid = int(result.stdout.strip().split('\n')[0])
                return self.get_process(pid)
        except Exception:
            pass
        return None

    def get_disk_usage(self, path: str = "/") -> tuple[bool, dict]:
        try:
            stat = os.statvfs(path)
            total = stat.f_blocks * stat.f_frsize
            free = stat.f_bfree * stat.f_frsize
            used = total - free
            return True, {
                "total": total,
                "used": used,
                "free": free,
                "percent": (used / total) * 100 if total > 0 else 0,
            }
        except Exception as e:
            return False, {"error": str(e)}

    def get_memory_info(self) -> tuple[bool, dict]:
        try:
            with open("/proc/meminfo") as f:
                info = {}
                for line in f:
                    if ':' in line:
                        k, v = line.split(':', 1)
                        info[k.strip()] = v.strip()
                total_kb = int(info.get("MemTotal", "0").split()[0])
                avail_kb = int(info.get("MemAvailable", info.get("MemFree", "0")).split()[0])
                return True, {
                    "total": total_kb * 1024,
                    "available": avail_kb * 1024,
                    "used": (total_kb - avail_kb) * 1024,
                    "percent": ((total_kb - avail_kb) / total_kb) * 100 if total_kb > 0 else 0,
                }
        except Exception as e:
            return False, {"error": str(e)}

    def get_cpu_info(self) -> tuple[bool, dict]:
        try:
            model = ""
            try:
                with open("/proc/cpuinfo") as f:
                    for line in f:
                        if line.startswith("model name"):
                            model = line.split(":", 1)[1].strip()
                            break
            except Exception:
                pass
            with open("/proc/stat") as f:
                line = f.readline()
                if line.startswith("cpu "):
                    parts = line.split()
                    result = {
                        "user": int(parts[1]),
                        "nice": int(parts[2]),
                        "system": int(parts[3]),
                        "idle": int(parts[4]),
                        "iowait": int(parts[5]),
                        "irq": int(parts[6]),
                        "softirq": int(parts[7]),
                    }
                    if model:
                        result["model"] = model
                        result["name"] = model
                    return True, result
        except Exception as e:
            return False, {"error": str(e)}

    def get_gpu_info(self) -> tuple[bool, dict]:
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                gpus = []
                for line in result.stdout.strip().split('\n'):
                    parts = [p.strip() for p in line.split(',')]
                    if len(parts) >= 5:
                        gpus.append({
                            "name": parts[0],
                            "memory_total_mb": int(parts[1]),
                            "memory_used_mb": int(parts[2]),
                            "utilization_percent": int(parts[3]),
                            "temperature_c": int(parts[4]),
                        })
                return True, {"gpus": gpus}
        except Exception:
            pass
        return False, {}

    def get_network_interfaces(self) -> list[dict]:
        interfaces = []
        try:
            result = subprocess.run(["ip", "-j", "addr", "show"], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                data = json.loads(result.stdout)
                for iface in data:
                    interfaces.append({
                        "name": iface.get("ifname", ""),
                        "flags": iface.get("flags", []),
                        "mtu": iface.get("mtu", 0),
                        "addresses": [
                            {"family": addr.get("family", ""), "address": addr.get("local", ""), "prefixlen": addr.get("prefixlen", 0)}
                            for addr in iface.get("addr_info", [])
                        ],
                    })
        except Exception:
            pass
        return interfaces

    def check_command_exists(self, command: str) -> bool:
        return shutil.which(command) is not None

    def get_shell_paths(self) -> dict[str, str]:
        shells = {}
        for shell in ["bash", "zsh", "fish", "sh"]:
            path = shutil.which(shell)
            if path:
                shells[shell] = path
        return shells

    def get_editor_path(self) -> Optional[str]:
        for editor in ["nvim", "vim", "nano", "micro", "code"]:
            path = shutil.which(editor)
            if path:
                return path
        return os.environ.get("EDITOR") or os.environ.get("VISUAL")

    def get_temp_dir(self) -> Path:
        return Path(os.environ.get("TMPDIR", "/tmp"))

    def get_home_dir(self) -> Path:
        return Path.home()

    def get_config_dir(self, app_name: str = "softshell") -> Path:
        xdg = os.environ.get("XDG_CONFIG_HOME")
        if xdg:
            return Path(xdg) / app_name
        return Path.home() / ".config" / app_name

    def get_data_dir(self, app_name: str = "softshell") -> Path:
        xdg = os.environ.get("XDG_DATA_HOME")
        if xdg:
            return Path(xdg) / app_name
        return Path.home() / ".local" / "share" / app_name

    def get_log_dir(self, app_name: str = "softshell") -> Path:
        xdg = os.environ.get("XDG_STATE_HOME")
        if xdg:
            return Path(xdg) / app_name
        return Path.home() / ".local" / "state" / app_name

    def run_command(self, cmd: list[str], **kwargs) -> tuple[int, str, str]:
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
            return result.returncode, result.stdout, result.stderr
        except Exception as e:
            return -1, "", str(e)

    def run_command_async(self, cmd: list[str], **kwargs) -> subprocess.Popen:
        return subprocess.Popen(cmd, **kwargs)

    def which(self, command: str) -> Optional[str]:
        return shutil.which(command)

    def get_env(self, key: str, default: str = "") -> str:
        return os.environ.get(key, default)

    def set_env(self, key: str, value: str) -> None:
        os.environ[key] = value

    def is_root(self) -> bool:
        return os.geteuid() == 0

    def get_user_name(self) -> str:
        return pwd.getpwuid(os.getuid()).pw_name

    def get_host_name(self) -> str:
        return platform.node()

    def get_uptime(self) -> float:
        try:
            with open("/proc/uptime") as f:
                return float(f.read().split()[0])
        except Exception:
            return 0.0

    def get_load_average(self) -> tuple[float, float, float]:
        try:
            return os.getloadavg()
        except Exception:
            return (0.0, 0.0, 0.0)