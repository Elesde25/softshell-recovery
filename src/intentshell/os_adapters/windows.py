"""Windows OS Adapter — Implementation for Windows platforms."""
from __future__ import annotations

import os
import platform
import subprocess
import shutil
import json
import re
import sys
from pathlib import Path
from typing import Optional

from .base import (
    OSAdapter, OSCapabilities, PackageManager, ServiceManager,
    PackageManagerType, ServiceManagerType,
    PackageInfo, ServiceInfo, ProcessInfo,
)


class WindowsPackageManager(PackageManager):
    """Base class for Windows package managers."""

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
        # On Windows, check both cmd and where
        return shutil.which(self._cmd) is not None


class WingetManager(WindowsPackageManager):
    """WinGet package manager."""

    def __init__(self):
        super().__init__(PackageManagerType.WINGET, "WinGet", "winget")

    def list_installed(self) -> list:
        try:
            result = subprocess.run(
                ["winget", "list", "--accept-source-agreements"],
                capture_output=True, text=True, timeout=30
            )
            # Parse winget output
            packages = []
            return packages
        except Exception:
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


class ChocoManager(WindowsPackageManager):
    """Chocolatey package manager."""

    def __init__(self):
        super().__init__(PackageManagerType.CHOCO, "Chocolatey", "choco")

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


class ScoopManager(WindowsPackageManager):
    """Scoop package manager."""

    def __init__(self):
        super().__init__(PackageManagerType.SCOOP, "Scoop", "scoop")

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


class WindowsServiceManager(ServiceManager):
    """Base class for Windows service managers."""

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


class WindowsServiceControlManager(WindowsServiceManager):
    """Windows Service Control Manager (SCM)."""

    def __init__(self):
        super().__init__(ServiceManagerType.WINDOWS_SERVICE, "Windows Services", "sc")

    def is_available(self) -> bool:
        return sys.platform == "win32" or shutil.which("sc") is not None

    def list_services(self, pattern: str = "") -> list:
        return []

    def get_service(self, name: str) -> Optional:
        return None

    def start(self, name: str) -> tuple[bool, str]:
        return False, "Not implemented"

    def stop(self, name: str) -> tuple[bool, str]:
        return False, "Not implemented"

    def restart(self, name: str) -> tuple[bool, str]:
        return False, "Not implemented"

    def enable(self, name: str) -> tuple[bool, str]:
        return False, "Not implemented"

    def disable(self, name: str) -> tuple[bool, str]:
        return False, "Not implemented"

    def status(self, name: str) -> tuple[bool, str]:
        return False, "Not implemented"

    def logs(self, name: str, lines: int = 50) -> tuple[bool, str]:
        return False, "Not implemented"


class WindowsAdapter(OSAdapter):
    """Windows OS Adapter implementation."""

    @property
    def platform_name(self) -> str:
        return "windows"

    def get_capabilities(self) -> OSCapabilities:
        caps = OSCapabilities(
            platform="windows",
            architecture=platform.machine(),
            kernel_version=platform.version(),
        )

        # Windows version
        caps.distribution = "Windows"
        caps.distribution_version = platform.release()

        # Package managers
        pm_checks = [
            ("winget", PackageManagerType.WINGET),
            ("choco", PackageManagerType.CHOCO),
            ("scoop", PackageManagerType.SCOOP),
            ("pip", PackageManagerType.PIP),
            ("npm", PackageManagerType.NPM),
            ("cargo", PackageManagerType.CARGO),
            ("go", PackageManagerType.GO),
        ]
        for cmd, pm_type in pm_checks:
            if shutil.which(cmd):
                caps.package_managers.append(pm_type)

        # Service manager
        caps.service_manager = ServiceManagerType.WINDOWS_SERVICE
        caps.has_windows_services = True

        # Docker
        caps.supports_docker = shutil.which("docker") is not None

        # Memory info via WMI would be better
        caps.memory_total_gb = 0.0

        return caps

    def get_package_managers(self) -> list[PackageManager]:
        managers = []
        if shutil.which("winget"):
            managers.append(WingetManager())
        if shutil.which("choco"):
            managers.append(ChocoManager())
        if shutil.which("scoop"):
            managers.append(ScoopManager())
        return managers

    def get_service_managers(self) -> list[ServiceManager]:
        return [WindowsServiceControlManager()]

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
        return []

    def get_process(self, pid: int) -> Optional[ProcessInfo]:
        return None

    def kill_process(self, pid: int, signal: int = 15) -> tuple[bool, str]:
        try:
            # On Windows, signal is not used the same way
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], check=True)
            return True, f"Killed PID {pid}"
        except Exception as e:
            return False, str(e)

    def get_port_owner(self, port: int) -> Optional[ProcessInfo]:
        return None

    def get_disk_usage(self, path: str = "C:\\") -> tuple[bool, dict]:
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
        return False, {}

    def get_cpu_info(self) -> tuple[bool, dict]:
        return False, {}

    def get_gpu_info(self) -> tuple[bool, dict]:
        return False, {}

    def get_network_interfaces(self) -> list[dict]:
        return []

    def check_command_exists(self, command: str) -> bool:
        # On Windows, try where command
        if sys.platform == "win32":
            result = subprocess.run(["where", command], capture_output=True)
            return result.returncode == 0
        return shutil.which(command) is not None

    def get_shell_paths(self) -> dict[str, str]:
        shells = {}
        for shell in ["powershell", "pwsh", "cmd", "bash", "wsl"]:
            path = shutil.which(shell)
            if path:
                shells[shell] = path
        return shells

    def get_editor_path(self) -> Optional[str]:
        for editor in ["code", "notepad++", "notepad", "vim"]:
            path = shutil.which(editor)
            if path:
                return path
        return None

    def get_temp_dir(self) -> Path:
        return Path(os.environ.get("TEMP", os.environ.get("TMP", "C:\\Temp")))

    def get_home_dir(self) -> Path:
        return Path.home()

    def get_config_dir(self, app_name: str = "softshell") -> Path:
        appdata = os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming"))
        return Path(appdata) / app_name

    def get_data_dir(self, app_name: str = "softshell") -> Path:
        localappdata = os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))
        return Path(localappdata) / app_name

    def get_log_dir(self, app_name: str = "softshell") -> Path:
        return self.get_data_dir(app_name) / "logs"

    def run_command(self, cmd: list[str], **kwargs) -> tuple[int, str, str]:
        try:
            # On Windows, use cmd /c for shell built-ins
            if sys.platform == "win32" and isinstance(cmd, list) and len(cmd) > 0:
                # Check if it's a shell built-in
                if cmd[0] in ("dir", "cd", "del", "copy", "move", "type"):
                    cmd = ["cmd", "/c"] + cmd
            result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
            return result.returncode, result.stdout, result.stderr
        except Exception as e:
            return -1, "", str(e)

    def run_command_async(self, cmd: list[str], **kwargs) -> subprocess.Popen:
        return subprocess.Popen(cmd, **kwargs)

    def which(self, command: str) -> Optional[str]:
        if sys.platform == "win32":
            result = subprocess.run(["where", command], capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.strip().split('\n')[0]
        return shutil.which(command)

    def get_env(self, key: str, default: str = "") -> str:
        return os.environ.get(key, default)

    def set_env(self, key: str, value: str) -> None:
        os.environ[key] = value

    def is_root(self) -> bool:
        # On Windows, check for admin
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            return False

    def get_user_name(self) -> str:
        return os.environ.get("USERNAME", os.environ.get("USER", "unknown"))

    def get_host_name(self) -> str:
        return platform.node()

    def get_uptime(self) -> float:
        return 0.0

    def get_load_average(self) -> tuple[float, float, float]:
        return (0.0, 0.0, 0.0)