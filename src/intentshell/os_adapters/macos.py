"""macOS OS Adapter — Implementation for macOS platforms."""
from __future__ import annotations

import os
import platform
import subprocess
import shutil
import json
import plistlib
from pathlib import Path
from typing import Optional

from .base import (
    OSAdapter, OSCapabilities, PackageManager, ServiceManager,
    PackageManagerType, ServiceManagerType,
    PackageInfo, ServiceInfo, ProcessInfo,
)


class MacOSPackageManager(PackageManager):
    """Base class for macOS package managers."""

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


class BrewManager(MacOSPackageManager):
    """Homebrew package manager."""

    def __init__(self):
        super().__init__(PackageManagerType.BREW, "Homebrew", "brew")

    def list_installed(self) -> list:
        try:
            result = subprocess.run(
                ["brew", "list", "--versions"],
                capture_output=True, text=True, timeout=30
            )
            packages = []
            for line in result.stdout.strip().split('\n'):
                if line:
                    parts = line.split()
                    name = parts[0]
                    version = parts[1] if len(parts) > 1 else ""
                    packages.append(PackageInfo(
                        name=name, version=version, installed=True,
                        manager=PackageManagerType.BREW
                    ))
            return packages
        except Exception:
            return []

    def search(self, query: str) -> list:
        try:
            result = subprocess.run(
                ["brew", "search", query],
                capture_output=True, text=True, timeout=30
            )
            packages = []
            for line in result.stdout.strip().split('\n'):
                if line:
                    packages.append(PackageInfo(
                        name=line.strip(), manager=PackageManagerType.BREW
                    ))
            return packages
        except Exception:
            return []

    def get_package_info(self, name: str) -> Optional:
        try:
            result = subprocess.run(
                ["brew", "info", "--json=v2", name],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                data = json.loads(result.stdout)
                if data.get("formulae"):
                    f = data["formulae"][0]
                    return PackageInfo(
                        name=f.get("name", name),
                        version=f.get("versions", {}).get("stable", ""),
                        manager=PackageManagerType.BREW,
                        description=f.get("desc", ""),
                        dependencies=f.get("dependencies", []),
                    )
        except Exception:
            pass
        return None

    def install(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        try:
            cmd = ["brew", "install"] + packages
            if kwargs.get("cask"):
                cmd = ["brew", "install", "--cask"] + packages
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def remove(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        try:
            cmd = ["brew", "uninstall"] + packages
            if kwargs.get("force"):
                cmd.append("--force")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def update(self, packages: list[str] | None = None) -> tuple[bool, str]:
        try:
            result = subprocess.run(["brew", "update"], capture_output=True, text=True, timeout=60)
            if result.returncode != 0:
                return False, result.stderr
            if packages:
                return self.install(packages)
            return True, result.stdout
        except Exception as e:
            return False, str(e)

    def upgrade(self) -> tuple[bool, str]:
        try:
            result = subprocess.run(["brew", "upgrade"], capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)


class MacPortsManager(MacOSPackageManager):
    """MacPorts package manager."""

    def __init__(self):
        super().__init__(PackageManagerType.PORT, "MacPorts", "port")

    def list_installed(self) -> list:
        return []

    def search(self, query: str) -> list:
        return []

    def get_package_info(self, name: str) -> Optional:
        return None

    def install(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        return False, "Not implemented"

    def remove(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        return False, "Not implemented"

    def update(self, packages: list[str] | None = None) -> tuple[bool, str]:
        return False, "Not implemented"

    def upgrade(self) -> tuple[bool, str]:
        return False, "Not implemented"


class MacOSServiceManager(ServiceManager):
    """Base class for macOS service managers."""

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


class LaunchdManager(MacOSServiceManager):
    """launchd service manager (macOS)."""

    def __init__(self):
        super().__init__(ServiceManagerType.LAUNCHD, "launchd", "launchctl")

    def list_services(self, pattern: str = "") -> list:
        try:
            result = subprocess.run(
                ["launchctl", "list"],
                capture_output=True, text=True, timeout=10
            )
            services = []
            for line in result.stdout.strip().split('\n')[1:]:  # Skip header
                parts = line.split()
                if len(parts) >= 3:
                    pid = parts[0]
                    status = parts[1]
                    name = parts[2]
                    if not pattern or pattern in name:
                        services.append(ServiceInfo(
                            name=name,
                            status="running" if pid != "-" else "stopped",
                            pid=int(pid) if pid != "-" else 0,
                        ))
            return services
        except Exception:
            return []

    def get_service(self, name: str) -> Optional:
        return None

    def start(self, name: str) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["launchctl", "start", name],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def stop(self, name: str) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["launchctl", "stop", name],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def restart(self, name: str) -> tuple[bool, str]:
        stop = self.stop(name)
        if not stop[0]:
            return stop
        return self.start(name)

    def enable(self, name: str) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["launchctl", "enable", name],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def disable(self, name: str) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["launchctl", "disable", name],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def status(self, name: str) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["launchctl", "print", f"gui/{os.getuid()}/{name}"],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0, result.stdout
        except Exception as e:
            return False, str(e)

    def logs(self, name: str, lines: int = 50) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["log", "show", "--predicate", f'process == "{name}"', "--last", f"{lines}m"],
                capture_output=True, text=True, timeout=10
            )
            return result.returncode == 0, result.stdout
        except Exception as e:
            return False, str(e)


class MacOSAdapter(OSAdapter):
    """macOS OS Adapter implementation."""

    @property
    def platform_name(self) -> str:
        return "macos"

    def get_capabilities(self) -> OSCapabilities:
        caps = OSCapabilities(
            platform="macos",
            architecture=platform.machine(),
            kernel_version=platform.release(),
        )

        # macOS version
        caps.distribution = "macOS"
        caps.distribution_version = platform.mac_ver()[0]

        # Package managers
        pm_checks = [
            ("brew", PackageManagerType.BREW),
            ("port", PackageManagerType.PORT),
            ("pip3", PackageManagerType.PIP),
            ("npm", PackageManagerType.NPM),
            ("cargo", PackageManagerType.CARGO),
            ("go", PackageManagerType.GO),
        ]
        for cmd, pm_type in pm_checks:
            if shutil.which(cmd):
                caps.package_managers.append(pm_type)

        # Service manager
        caps.service_manager = ServiceManagerType.LAUNCHD
        caps.has_launchd = True

        # Docker
        caps.supports_docker = shutil.which("docker") is not None

        # Memory
        caps.memory_total_gb = 0.0

        return caps

    def get_package_managers(self) -> list[PackageManager]:
        managers = []
        if shutil.which("brew"):
            managers.append(BrewManager())
        if shutil.which("port"):
            managers.append(MacPortsManager())
        return managers

    def get_service_managers(self) -> list[ServiceManager]:
        return [LaunchdManager()]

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

    def list_processes(self, pattern: str = "") -> list:
        try:
            result = subprocess.run(
                ["ps", "aux"],
                capture_output=True, text=True, timeout=10
            )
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
                        memory_mb=float(parts[3]) * 1024,
                        user=parts[0],
                    ))
            return processes
        except Exception:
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
            total, used, free = shutil.disk_usage(path)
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
            result = subprocess.run(
                ["sysctl", "-n", "hw.memsize", "vm.page_free_count", "vm.page_active_count"],
                capture_output=True, text=True, timeout=5
            )
            return True, {}
        except Exception:
            return False, {}

    def get_cpu_info(self) -> tuple[bool, dict]:
        return False, {}

    def get_gpu_info(self) -> tuple[bool, dict]:
        try:
            result = subprocess.run(
                ["system_profiler", "SPDisplaysDataType", "-json"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                data = json.loads(result.stdout)
                return True, {"gpus": data}
        except Exception:
            pass
        return False, {}

    def get_network_interfaces(self) -> list[dict]:
        try:
            result = subprocess.run(
                ["networksetup", "-listallhardwareports"],
                capture_output=True, text=True, timeout=5
            )
            interfaces = []
            current = {}
            for line in result.stdout.strip().split('\n'):
                if line.startswith("Hardware Port:"):
                    if current:
                        interfaces.append(current)
                    current = {"name": line.split(": ", 1)[1]}
                elif line.startswith("Device:"):
                    current["device"] = line.split(": ", 1)[1]
                elif line.startswith("Ethernet Address:"):
                    current["mac"] = line.split(": ", 1)[1]
            if current:
                interfaces.append(current)
            return interfaces
        except Exception:
            return []

    def check_command_exists(self, command: str) -> bool:
        return shutil.which(command) is not None

    def get_shell_paths(self) -> dict[str, str]:
        shells = {}
        for shell in ["bash", "zsh", "fish", "sh", "tcsh"]:
            path = shutil.which(shell)
            if path:
                shells[shell] = path
        return shells

    def get_editor_path(self) -> Optional[str]:
        for editor in ["code", "vim", "nano", "micro", "subl"]:
            path = shutil.which(editor)
            if path:
                return path
        return os.environ.get("EDITOR") or os.environ.get("VISUAL")

    def get_temp_dir(self) -> Path:
        return Path(os.environ.get("TMPDIR", "/tmp"))

    def get_home_dir(self) -> Path:
        return Path.home()

    def get_config_dir(self, app_name: str = "softshell") -> Path:
        return Path.home() / "Library" / "Application Support" / app_name

    def get_data_dir(self, app_name: str = "softshell") -> Path:
        return Path.home() / "Library" / "Application Support" / app_name

    def get_log_dir(self, app_name: str = "softshell") -> Path:
        return Path.home() / "Library" / "Logs" / app_name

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
        return os.environ.get("USER", "unknown")

    def get_host_name(self) -> str:
        return platform.node()

    def get_uptime(self) -> float:
        try:
            result = subprocess.run(
                ["sysctl", "-n", "kern.boottime"],
                capture_output=True, text=True, timeout=5
            )
            return 0.0
        except Exception:
            return 0.0

    def get_load_average(self) -> tuple[float, float, float]:
        try:
            return os.getloadavg()
        except Exception:
            return (0.0, 0.0, 0.0)