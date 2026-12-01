"""Base OS Adapter — Abstract interface for platform-specific functionality."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional
from pathlib import Path


class PackageManagerType(str, Enum):
    """Supported package manager types."""
    APT = "apt"
    DNF = "dnf"
    PACMAN = "pacman"
    ZYPPER = "zypper"
    BREW = "brew"
    WINGET = "winget"
    CHOCO = "choco"
    SCOOP = "scoop"
    PORT = "port"
    PIP = "pip"
    NPM = "npm"
    CARGO = "cargo"
    GO = "go"


class ServiceManagerType(str, Enum):
    """Supported service manager types."""
    SYSTEMD = "systemd"
    LAUNCHD = "launchd"
    WINDOWS_SERVICE = "windows_service"
    OPENRC = "openrc"
    SYSVINIT = "sysvinit"


@dataclass
class OSCapabilities:
    """Capabilities of the current OS/platform."""
    platform: str
    architecture: str
    kernel_version: str
    distribution: str = ""
    distribution_version: str = ""
    package_managers: list[PackageManagerType] = field(default_factory=list)
    service_manager: Optional[ServiceManagerType] = None
    has_systemd: bool = False
    has_launchd: bool = False
    has_windows_services: bool = False
    supports_docker: bool = False
    supports_podman: bool = False
    supports_snap: bool = False
    supports_flatpak: bool = False
    supports_nix: bool = False
    gpu_vendors: list[str] = field(default_factory=list)
    cpu_info: dict = field(default_factory=dict)
    memory_total_gb: float = 0.0
    disk_partitions: list[dict] = field(default_factory=list)
    network_interfaces: list[dict] = field(default_factory=list)


@dataclass
class PackageInfo:
    """Information about a package."""
    name: str
    version: str = ""
    installed: bool = False
    available_version: str = ""
    manager: PackageManagerType = PackageManagerType.APT
    description: str = ""
    dependencies: list[str] = field(default_factory=list)


@dataclass
class ServiceInfo:
    """Information about a system service."""
    name: str
    display_name: str = ""
    status: str = "unknown"  # running, stopped, failed, unknown
    enabled: bool = False
    type: str = ""  # service, socket, timer, etc.
    pid: int = 0
    memory_mb: float = 0.0
    cpu_percent: float = 0.0
    description: str = ""


@dataclass
class ProcessInfo:
    """Information about a running process."""
    pid: int
    name: str
    cmdline: list[str] = field(default_factory=list)
    cpu_percent: float = 0.0
    memory_mb: float = 0.0
    user: str = ""
    start_time: float = 0.0
    parent_pid: int = 0


class PackageManager(ABC):
    """Abstract package manager interface."""

    @property
    @abstractmethod
    def type(self) -> PackageManagerType:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this package manager is available on the system."""
        pass

    @abstractmethod
    def list_installed(self) -> list[PackageInfo]:
        """List all installed packages."""
        pass

    @abstractmethod
    def search(self, query: str) -> list[PackageInfo]:
        """Search for packages."""
        pass

    @abstractmethod
    def get_package_info(self, name: str) -> Optional[PackageInfo]:
        """Get detailed info about a package."""
        pass

    @abstractmethod
    def install(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        """Install packages. Returns (success, output)."""
        pass

    @abstractmethod
    def remove(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        """Remove packages. Returns (success, output)."""
        pass

    @abstractmethod
    def update(self, packages: list[str] | None = None) -> tuple[bool, str]:
        """Update packages. Returns (success, output)."""
        pass

    @abstractmethod
    def upgrade(self) -> tuple[bool, str]:
        """Upgrade all packages. Returns (success, output)."""
        pass


class ServiceManager(ABC):
    """Abstract service manager interface."""

    @property
    @abstractmethod
    def type(self) -> ServiceManagerType:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this service manager is available."""
        pass

    @abstractmethod
    def list_services(self, pattern: str = "") -> list[ServiceInfo]:
        """List services matching pattern."""
        pass

    @abstractmethod
    def get_service(self, name: str) -> Optional[ServiceInfo]:
        """Get service by name."""
        pass

    @abstractmethod
    def start(self, name: str) -> tuple[bool, str]:
        """Start a service. Returns (success, output)."""
        pass

    @abstractmethod
    def stop(self, name: str) -> tuple[bool, str]:
        """Stop a service. Returns (success, output)."""
        pass

    @abstractmethod
    def restart(self, name: str) -> tuple[bool, str]:
        """Restart a service. Returns (success, output)."""
        pass

    @abstractmethod
    def enable(self, name: str) -> tuple[bool, str]:
        """Enable service at boot. Returns (success, output)."""
        pass

    @abstractmethod
    def disable(self, name: str) -> tuple[bool, str]:
        """Disable service at boot. Returns (success, output)."""
        pass

    @abstractmethod
    def status(self, name: str) -> tuple[bool, str]:
        """Get service status. Returns (success, output)."""
        pass

    @abstractmethod
    def logs(self, name: str, lines: int = 50) -> tuple[bool, str]:
        """Get service logs. Returns (success, output)."""
        pass


class OSAdapter(ABC):
    """Abstract OS adapter interface."""

    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Normalized platform name (linux, windows, macos)."""
        pass

    @abstractmethod
    def get_capabilities(self) -> OSCapabilities:
        """Get platform capabilities."""
        pass

    @abstractmethod
    def get_package_managers(self) -> list[PackageManager]:
        """Get available package managers."""
        pass

    @abstractmethod
    def get_service_managers(self) -> list[ServiceManager]:
        """Get available service managers."""
        pass

    @abstractmethod
    def get_primary_package_manager(self) -> Optional[PackageManager]:
        """Get the primary/default package manager."""
        pass

    @abstractmethod
    def get_primary_service_manager(self) -> Optional[ServiceManager]:
        """Get the primary/default service manager."""
        pass

    @abstractmethod
    def list_processes(self, pattern: str = "") -> list[ProcessInfo]:
        """List running processes matching pattern."""
        pass

    @abstractmethod
    def get_process(self, pid: int) -> Optional[ProcessInfo]:
        """Get process by PID."""
        pass

    @abstractmethod
    def kill_process(self, pid: int, signal: int = 15) -> tuple[bool, str]:
        """Kill a process. Returns (success, output)."""
        pass

    @abstractmethod
    def get_port_owner(self, port: int) -> Optional[ProcessInfo]:
        """Get process owning a port."""
        pass

    @abstractmethod
    def get_disk_usage(self, path: str = "/") -> tuple[bool, dict]:
        """Get disk usage for path. Returns (success, info_dict)."""
        pass

    @abstractmethod
    def get_memory_info(self) -> tuple[bool, dict]:
        """Get memory info. Returns (success, info_dict)."""
        pass

    @abstractmethod
    def get_cpu_info(self) -> tuple[bool, dict]:
        """Get CPU info. Returns (success, info_dict)."""
        pass

    @abstractmethod
    def get_gpu_info(self) -> tuple[bool, dict]:
        """Get GPU info. Returns (success, info_dict)."""
        pass

    @abstractmethod
    def get_network_interfaces(self) -> list[dict]:
        """Get network interfaces."""
        pass

    @abstractmethod
    def check_command_exists(self, command: str) -> bool:
        """Check if a command exists in PATH."""
        pass

    @abstractmethod
    def get_shell_paths(self) -> dict[str, str]:
        """Get available shell paths (bash, zsh, powershell, etc.)."""
        pass

    @abstractmethod
    def get_editor_path(self) -> Optional[str]:
        """Get default editor path."""
        pass

    @abstractmethod
    def get_temp_dir(self) -> Path:
        """Get temporary directory."""
        pass

    @abstractmethod
    def get_home_dir(self) -> Path:
        """Get user home directory."""
        pass

    @abstractmethod
    def get_config_dir(self, app_name: str = "softshell") -> Path:
        """Get config directory for app."""
        pass

    @abstractmethod
    def get_data_dir(self, app_name: str = "softshell") -> Path:
        """Get data directory for app."""
        pass

    @abstractmethod
    def get_log_dir(self, app_name: str = "softshell") -> Path:
        """Get log directory for app."""
        pass

    @abstractmethod
    def run_command(self, cmd: list[str], **kwargs) -> tuple[int, str, str]:
        """Run a command. Returns (exit_code, stdout, stderr)."""
        pass

    @abstractmethod
    def run_command_async(self, cmd: list[str], **kwargs) -> "subprocess.Popen":
        """Run a command asynchronously."""
        pass

    @abstractmethod
    def which(self, command: str) -> Optional[str]:
        """Find executable in PATH."""
        pass

    @abstractmethod
    def get_env(self, key: str, default: str = "") -> str:
        """Get environment variable."""
        pass

    @abstractmethod
    def set_env(self, key: str, value: str) -> None:
        """Set environment variable."""
        pass

    @abstractmethod
    def is_root(self) -> bool:
        """Check if running as root/admin."""
        pass

    @abstractmethod
    def get_user_name(self) -> str:
        """Get current user name."""
        pass

    @abstractmethod
    def get_host_name(self) -> str:
        """Get hostname."""
        pass

    @abstractmethod
    def get_uptime(self) -> float:
        """Get system uptime in seconds."""
        pass

    @abstractmethod
    def get_load_average(self) -> tuple[float, float, float]:
        """Get load average (1, 5, 15 min)."""
        pass