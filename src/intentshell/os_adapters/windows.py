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

    def list_installed(self) -> list[PackageInfo]:
        try:
            result = subprocess.run(
                ["winget", "list", "--accept-source-agreements"],
                capture_output=True, text=True, timeout=60
            )
            packages = []
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                # Skip header lines (first 2-3 lines typically)
                for line in lines[2:]:
                    line = line.strip()
                    if not line:
                        continue
                    # winget list format: Name  Version  Source  Id
                    parts = line.split()
                    if len(parts) >= 2:
                        name = parts[0]
                        version = parts[1]
                        packages.append(PackageInfo(
                            name=name,
                            version=version,
                            installed=True,
                            manager=PackageManagerType.WINGET
                        ))
            return packages
        except Exception:
            return []

    def search(self, query: str) -> list[PackageInfo]:
        try:
            result = subprocess.run(
                ["winget", "search", query, "--accept-source-agreements"],
                capture_output=True, text=True, timeout=30
            )
            packages = []
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                for line in lines[2:]:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split()
                    if len(parts) >= 2:
                        name = parts[0]
                        packages.append(PackageInfo(
                            name=name,
                            manager=PackageManagerType.WINGET
                        ))
            return packages
        except Exception:
            return []

    def get_package_info(self, name: str) -> Optional[PackageInfo]:
        try:
            result = subprocess.run(
                ["winget", "show", name, "--accept-source-agreements"],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode == 0:
                info = PackageInfo(name=name, manager=PackageManagerType.WINGET)
                for line in result.stdout.split('\n'):
                    line = line.strip()
                    if ':' in line:
                        key, val = line.split(':', 1)
                        key = key.strip().lower()
                        val = val.strip()
                        if key == 'version':
                            info.version = val
                            info.installed = True
                        elif key == 'description':
                            info.description = val
                        elif key == 'id':
                            info.name = val
                return info
        except Exception:
            pass
        return None

    def install(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        cmd = ["winget", "install", "--accept-source-agreements", "--accept-package-agreements"] + packages
        if kwargs.get("source"):
            cmd.extend(["--source", kwargs["source"]])
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def remove(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        cmd = ["winget", "uninstall"] + packages
        if kwargs.get("purge"):
            cmd.append("--purge")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def update(self, packages: list[str] | None = None) -> tuple[bool, str]:
        try:
            result = subprocess.run(["winget", "upgrade", "--accept-source-agreements"], capture_output=True, text=True, timeout=120)
            if result.returncode != 0:
                return False, result.stderr
            if packages:
                return self.install(packages)
            return True, result.stdout
        except Exception as e:
            return False, str(e)

    def upgrade(self) -> tuple[bool, str]:
        try:
            result = subprocess.run(["winget", "upgrade", "--all", "--accept-source-agreements", "--accept-package-agreements"], capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)


class ChocoManager(WindowsPackageManager):
    """Chocolatey package manager."""

    def __init__(self):
        super().__init__(PackageManagerType.CHOCO, "Chocolatey", "choco")

    def list_installed(self) -> list[PackageInfo]:
        try:
            result = subprocess.run(
                ["choco", "list", "--local-only", "--limit-output"],
                capture_output=True, text=True, timeout=60
            )
            packages = []
            if result.returncode == 0:
                for line in result.stdout.strip().split('\n'):
                    line = line.strip()
                    if not line:
                        continue
                    # choco list --local-only --limit-output format: name|version
                    parts = line.split('|')
                    if len(parts) >= 2:
                        name = parts[0]
                        version = parts[1]
                        packages.append(PackageInfo(
                            name=name,
                            version=version,
                            installed=True,
                            manager=PackageManagerType.CHOCO
                        ))
            return packages
        except Exception:
            return []

    def search(self, query: str) -> list[PackageInfo]:
        try:
            result = subprocess.run(
                ["choco", "search", query, "--limit-output"],
                capture_output=True, text=True, timeout=30
            )
            packages = []
            if result.returncode == 0:
                for line in result.stdout.strip().split('\n'):
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split('|')
                    if len(parts) >= 1:
                        name = parts[0]
                        version = parts[1] if len(parts) > 1 else ""
                        packages.append(PackageInfo(
                            name=name,
                            version=version,
                            manager=PackageManagerType.CHOCO
                        ))
            return packages
        except Exception:
            return []

    def get_package_info(self, name: str) -> Optional[PackageInfo]:
        try:
            result = subprocess.run(
                ["choco", "info", name],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode == 0:
                info = PackageInfo(name=name, manager=PackageManagerType.CHOCO)
                for line in result.stdout.split('\n'):
                    if ':' in line:
                        key, val = line.split(':', 1)
                        key = key.strip().lower()
                        val = val.strip()
                        if key == 'version':
                            info.version = val
                        elif key == 'description':
                            info.description = val
                        elif key == 'id':
                            info.name = val
                return info
        except Exception:
            pass
        return None

    def install(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        cmd = ["choco", "install", "-y"] + packages
        if kwargs.get("source"):
            cmd.extend(["--source", kwargs["source"]])
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def remove(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        cmd = ["choco", "uninstall", "-y"] + packages
        if kwargs.get("force"):
            cmd.append("--force")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def update(self, packages: list[str] | None = None) -> tuple[bool, str]:
        try:
            result = subprocess.run(["choco", "upgrade", "all", "-y"], capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def upgrade(self) -> tuple[bool, str]:
        return self.update()


class ScoopManager(WindowsPackageManager):
    """Scoop package manager."""

    def __init__(self):
        super().__init__(PackageManagerType.SCOOP, "Scoop", "scoop")

    def list_installed(self) -> list[PackageInfo]:
        try:
            result = subprocess.run(
                ["scoop", "list"],
                capture_output=True, text=True, timeout=30
            )
            packages = []
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                # Skip header
                for line in lines[2:]:
                    line = line.strip()
                    if not line:
                        continue
                    # scoop list format: name  version  status
                    parts = line.split()
                    if len(parts) >= 2:
                        name = parts[0]
                        version = parts[1]
                        packages.append(PackageInfo(
                            name=name,
                            version=version,
                            installed=True,
                            manager=PackageManagerType.SCOOP
                        ))
            return packages
        except Exception:
            return []

    def search(self, query: str) -> list[PackageInfo]:
        try:
            result = subprocess.run(
                ["scoop", "search", query],
                capture_output=True, text=True, timeout=30
            )
            packages = []
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                for line in lines[1:]:
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split()
                    if len(parts) >= 1:
                        name = parts[0]
                        packages.append(PackageInfo(
                            name=name,
                            manager=PackageManagerType.SCOOP
                        ))
            return packages
        except Exception:
            return []

    def get_package_info(self, name: str) -> Optional[PackageInfo]:
        try:
            result = subprocess.run(
                ["scoop", "info", name],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode == 0:
                info = PackageInfo(name=name, manager=PackageManagerType.SCOOP)
                for line in result.stdout.split('\n'):
                    line = line.strip()
                    if ':' in line:
                        key, val = line.split(':', 1)
                        key = key.strip().lower()
                        val = val.strip()
                        if key == 'version':
                            info.version = val
                        elif key == 'description':
                            info.description = val
                return info
        except Exception:
            pass
        return None

    def install(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        cmd = ["scoop", "install"] + packages
        if kwargs.get("global"):
            cmd.append("--global")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def remove(self, packages: list[str], **kwargs) -> tuple[bool, str]:
        cmd = ["scoop", "uninstall"] + packages
        if kwargs.get("purge"):
            cmd.append("--purge")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def update(self, packages: list[str] | None = None) -> tuple[bool, str]:
        try:
            if packages:
                cmd = ["scoop", "update"] + packages
            else:
                cmd = ["scoop", "update", "*"]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def upgrade(self) -> tuple[bool, str]:
        return self.update()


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

    def _parse_sc_query(self, output: str) -> list[ServiceInfo]:
        services = []
        current = {}
        for line in output.split('\n'):
            line = line.strip()
            if line.startswith('SERVICE_NAME:'):
                if current:
                    services.append(self._make_service_info(current))
                current = {'name': line.split(':', 1)[1].strip()}
            elif line.startswith('DISPLAY_NAME:'):
                current['display_name'] = line.split(':', 1)[1].strip()
            elif line.startswith('TYPE'):
                current['type'] = line.split(':', 1)[1].strip()
            elif line.startswith('STATE'):
                # STATE: RUNNING / STOPPED
                state_part = line.split(':', 1)[1].strip()
                if 'RUNNING' in state_part:
                    current['status'] = 'running'
                elif 'STOPPED' in state_part:
                    current['status'] = 'stopped'
                else:
                    current['status'] = 'unknown'
            elif line.startswith('PID'):
                try:
                    current['pid'] = int(line.split(':', 1)[1].strip())
                except Exception:
                    pass
        if current:
            services.append(self._make_service_info(current))
        return services

    def _make_service_info(self, data: dict) -> ServiceInfo:
        return ServiceInfo(
            name=data.get('name', ''),
            display_name=data.get('display_name', ''),
            status=data.get('status', 'unknown'),
            type=data.get('type', ''),
            pid=data.get('pid', 0),
        )

    def list_services(self, pattern: str = "") -> list[ServiceInfo]:
        try:
            result = subprocess.run(
                ["sc", "query", "state=", "all"],
                capture_output=True, text=True, timeout=30
            )
            services = self._parse_sc_query(result.stdout)
            if pattern:
                services = [s for s in services if pattern.lower() in s.name.lower() or pattern.lower() in s.display_name.lower()]
            return services
        except Exception:
            return []

    def get_service(self, name: str) -> Optional[ServiceInfo]:
        try:
            result = subprocess.run(
                ["sc", "query", name],
                capture_output=True, text=True, timeout=10
            )
            services = self._parse_sc_query(result.stdout)
            return services[0] if services else None
        except Exception:
            return None

    def _run_sc(self, action: str, name: str) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["sc", action, name],
                capture_output=True, text=True, timeout=30
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def start(self, name: str) -> tuple[bool, str]:
        return self._run_sc("start", name)

    def stop(self, name: str) -> tuple[bool, str]:
        return self._run_sc("stop", name)

    def restart(self, name: str) -> tuple[bool, str]:
        stop = self.stop(name)
        if not stop[0]:
            return stop
        return self.start(name)

    def enable(self, name: str) -> tuple[bool, str]:
        # On Windows, 'config start= auto' enables at boot
        try:
            result = subprocess.run(
                ["sc", "config", name, "start=", "auto"],
                capture_output=True, text=True, timeout=30
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def disable(self, name: str) -> tuple[bool, str]:
        try:
            result = subprocess.run(
                ["sc", "config", name, "start=", "disabled"],
                capture_output=True, text=True, timeout=30
            )
            return result.returncode == 0, result.stdout + result.stderr
        except Exception as e:
            return False, str(e)

    def status(self, name: str) -> tuple[bool, str]:
        return self._run_sc("query", name)

    def logs(self, name: str, lines: int = 50) -> tuple[bool, str]:
        # Use wevtutil to query Windows Event Log for service events
        try:
            result = subprocess.run(
                ["wevtutil", "qe", "System", "/q:*[System[Provider[@Name='Service Control Manager'] and EventID=7036]]", "/c:{}".format(lines), "/rd:true", "/f:text"],
                capture_output=True, text=True, timeout=30
            )
            return result.returncode == 0, result.stdout
        except Exception as e:
            return False, str(e)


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

    def list_processes(self, pattern: str = "") -> list[ProcessInfo]:
        try:
            # Use tasklist on Windows
            result = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH"],
                capture_output=True, text=True, timeout=30
            )
            processes = []
            if result.returncode == 0:
                import csv
                from io import StringIO
                reader = csv.reader(StringIO(result.stdout))
                for row in reader:
                    if len(row) >= 5:
                        name = row[0].strip('"')
                        pid = int(row[1])
                        mem_str = row[4].strip('"').replace(',', '').replace(' K', '')
                        try:
                            memory_kb = int(mem_str)
                        except Exception:
                            memory_kb = 0
                        user = row[6].strip('"') if len(row) > 6 else ""
                        if pattern and pattern.lower() not in name.lower():
                            continue
                        processes.append(ProcessInfo(
                            pid=pid,
                            name=name,
                            cpu_percent=0.0,  # tasklist doesn't show CPU by default
                            memory_mb=memory_kb / 1024,
                            user=user,
                        ))
            return processes
        except Exception:
            return []

    def get_process(self, pid: int) -> Optional[ProcessInfo]:
        try:
            result = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0 and result.stdout.strip():
                import csv
                from io import StringIO
                reader = csv.reader(StringIO(result.stdout))
                for row in reader:
                    if len(row) >= 5:
                        name = row[0].strip('"')
                        pid_val = int(row[1])
                        mem_str = row[4].strip('"').replace(',', '').replace(' K', '')
                        memory_kb = int(mem_str) if mem_str.isdigit() else 0
                        user = row[6].strip('"') if len(row) > 6 else ""
                        return ProcessInfo(
                            pid=pid_val,
                            name=name,
                            cpu_percent=0.0,
                            memory_mb=memory_kb / 1024,
                            user=user,
                        )
        except Exception:
            pass
        return None

    def kill_process(self, pid: int, signal: int = 15) -> tuple[bool, str]:
        try:
            # On Windows, signal is not used the same way
            # /F forces termination
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], check=True)
            return True, f"Killed PID {pid}"
        except Exception as e:
            return False, str(e)

    def get_port_owner(self, port: int) -> Optional[ProcessInfo]:
        try:
            result = subprocess.run(
                ["netstat", "-ano"],
                capture_output=True, text=True, timeout=10
            )
            for line in result.stdout.split('\n'):
                if f":{port} " in line and "LISTENING" in line:
                    parts = line.split()
                    if len(parts) >= 5:
                        pid = int(parts[-1])
                        return self.get_process(pid)
        except Exception:
            pass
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
        try:
            # Use wmic to get memory info
            result = subprocess.run(
                ["wmic", "OS", "get", "TotalVisibleMemorySize,FreePhysicalMemory,TotalVirtualMemorySize,FreeVirtualMemory", "/format:csv"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                if len(lines) >= 2:
                    # CSV format: Node,FreePhysicalMemory,FreeVirtualMemory,TotalVirtualMemorySize,TotalVisibleMemorySize
                    parts = lines[1].split(',')
                    if len(parts) >= 5:
                        free_phys_kb = int(parts[1]) if parts[1].isdigit() else 0
                        total_phys_kb = int(parts[4]) if parts[4].isdigit() else 0
                        free_virt_kb = int(parts[2]) if parts[2].isdigit() else 0
                        total_virt_kb = int(parts[3]) if parts[3].isdigit() else 0
                        return True, {
                            "total_physical_mb": total_phys_kb / 1024,
                            "free_physical_mb": free_phys_kb / 1024,
                            "used_physical_mb": (total_phys_kb - free_phys_kb) / 1024,
                            "total_virtual_mb": total_virt_kb / 1024,
                            "free_virtual_mb": free_virt_kb / 1024,
                        }
        except Exception:
            pass
        return False, {}

    def get_cpu_info(self) -> tuple[bool, dict]:
        try:
            result = subprocess.run(
                ["wmic", "cpu", "get", "Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed", "/format:csv"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                if len(lines) >= 2:
                    parts = lines[1].split(',')
                    if len(parts) >= 5:
                        return True, {
                            "name": parts[1].strip(),
                            "cores": int(parts[2]) if parts[2].isdigit() else 0,
                            "logical_processors": int(parts[3]) if parts[3].isdigit() else 0,
                            "max_clock_mhz": int(parts[4]) if parts[4].isdigit() else 0,
                        }
        except Exception:
            pass
        return False, {}

    def get_gpu_info(self) -> tuple[bool, dict]:
        try:
            result = subprocess.run(
                ["wmic", "path", "win32_VideoController", "get", "Name,AdapterRAM,DriverVersion", "/format:csv"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                gpus = []
                for line in lines[1:]:
                    parts = line.split(',')
                    if len(parts) >= 4:
                        gpus.append({
                            "name": parts[1].strip(),
                            "adapter_ram_bytes": int(parts[2]) if parts[2].isdigit() else 0,
                            "driver_version": parts[3].strip(),
                        })
                return True, {"gpus": gpus}
        except Exception:
            pass
        return False, {}

    def get_network_interfaces(self) -> list[dict]:
        try:
            result = subprocess.run(
                ["ipconfig", "/all"],
                capture_output=True, text=True, timeout=10
            )
            interfaces = []
            current = {}
            for line in result.stdout.split('\n'):
                line = line.strip()
                if 'adapter' in line.lower() and ':' in line:
                    if current:
                        interfaces.append(current)
                    current = {"name": line.replace(':', '').strip()}
                elif 'IPv4 Address' in line and ':' in line:
                    current["ipv4"] = line.split(':', 1)[1].strip()
                elif 'Physical Address' in line and ':' in line:
                    current["mac"] = line.split(':', 1)[1].strip()
            if current:
                interfaces.append(current)
            return interfaces
        except Exception:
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
        try:
            # Use wmic to get boot time
            result = subprocess.run(
                ["wmic", "os", "get", "LastBootUpTime", "/format:csv"],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                if len(lines) >= 2:
                    boot_time_str = lines[1].split(',')[-1].strip()
                    # Format: 20261130171125.000000-300
                    # Parse and calculate uptime
                    import datetime
                    boot_time = datetime.datetime.strptime(boot_time_str[:14], "%Y%m%d%H%M%S")
                    return (datetime.datetime.now() - boot_time).total_seconds()
        except Exception:
            pass
        return 0.0

    def get_load_average(self) -> tuple[float, float, float]:
        # Windows doesn't have load average in the Unix sense
        # Return CPU usage percentages instead
        try:
            result = subprocess.run(
                ["wmic", "cpu", "get", "LoadPercentage", "/format:csv"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                if len(lines) >= 2:
                    load = float(lines[1].split(',')[-1]) if lines[1].split(',')[-1].isdigit() else 0.0
                    return (load / 100.0, load / 100.0, load / 100.0)
        except Exception:
            pass
        return (0.0, 0.0, 0.0)