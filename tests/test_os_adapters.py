"""Tests for OS Adapters (Linux, Windows, macOS)."""

from __future__ import annotations

import platform
import sys

import pytest

from intentshell.os_adapters.base import (
    OSCapabilities,
    PackageManagerType,
    ServiceManagerType,
    PackageInfo,
    ServiceInfo,
    ProcessInfo,
)
from intentshell.os_adapters.linux import LinuxAdapter
from intentshell.os_adapters.windows import WindowsAdapter
from intentshell.os_adapters.macos import MacOSAdapter


class TestLinuxAdapter:
    """Tests for Linux OS Adapter."""

    def setup_method(self):
        self.adapter = LinuxAdapter()

    def test_platform_name(self):
        assert self.adapter.platform_name == "linux"

    def test_get_capabilities(self):
        caps = self.adapter.get_capabilities()
        assert isinstance(caps, OSCapabilities)
        assert caps.platform == "linux"
        assert caps.architecture == platform.machine()
        assert caps.kernel_version == platform.release()
        assert caps.service_manager == ServiceManagerType.SYSTEMD
        assert caps.has_systemd is True

    def test_get_package_managers(self):
        managers = self.adapter.get_package_managers()
        assert isinstance(managers, list)
        # At least pip should be available
        pm_types = [m.type for m in managers]
        assert PackageManagerType.PIP in pm_types

    def test_get_primary_package_manager(self):
        pm = self.adapter.get_primary_package_manager()
        assert pm is not None
        assert pm.is_available()

    def test_get_service_managers(self):
        managers = self.adapter.get_service_managers()
        assert isinstance(managers, list)
        assert len(managers) >= 1
        assert managers[0].type == ServiceManagerType.SYSTEMD

    def test_get_primary_service_manager(self):
        sm = self.adapter.get_primary_service_manager()
        assert sm is not None
        assert sm.is_available()

    def test_list_processes(self):
        processes = self.adapter.list_processes()
        assert isinstance(processes, list)
        # Should at least find the current process
        assert len(processes) > 0
        for p in processes:
            assert isinstance(p, ProcessInfo)
            assert p.pid > 0
            assert p.name

    def test_get_process(self):
        current_pid = sys.os.getpid() if hasattr(sys, 'os') else __import__('os').getpid()
        process = self.adapter.get_process(current_pid)
        assert process is not None
        assert process.pid == current_pid

    def test_get_disk_usage(self):
        success, info = self.adapter.get_disk_usage("/")
        assert success is True
        assert "total" in info
        assert "used" in info
        assert "free" in info
        assert "percent" in info
        assert info["total"] > 0

    def test_get_memory_info(self):
        success, info = self.adapter.get_memory_info()
        assert success is True
        assert "total_physical_mb" in info or "total" in info

    def test_get_cpu_info(self):
        success, info = self.adapter.get_cpu_info()
        assert success is True
        assert "name" in info or "model" in info

    def test_get_shell_paths(self):
        shells = self.adapter.get_shell_paths()
        assert isinstance(shells, dict)
        # At least bash should be available on Linux
        assert "bash" in shells or "sh" in shells

    def test_get_config_dir(self):
        config_dir = self.adapter.get_config_dir("testapp")
        assert "testapp" in str(config_dir)

    def test_get_data_dir(self):
        data_dir = self.adapter.get_data_dir("testapp")
        assert "testapp" in str(data_dir)

    def test_get_log_dir(self):
        log_dir = self.adapter.get_log_dir("testapp")
        assert "testapp" in str(log_dir)
        # Linux adapter uses XDG_STATE_HOME (~/.local/state) or ~/.local/state
        assert "state" in str(log_dir) or "logs" in str(log_dir)

    def test_get_home_dir(self):
        home = self.adapter.get_home_dir()
        assert home == __import__('pathlib').Path.home()

    def test_get_temp_dir(self):
        temp = self.adapter.get_temp_dir()
        assert temp.exists()

    def test_check_command_exists(self):
        assert self.adapter.check_command_exists("bash") is True
        assert self.adapter.check_command_exists("nonexistent_command_xyz_123") is False

    def test_get_user_name(self):
        user = self.adapter.get_user_name()
        assert isinstance(user, str)
        assert len(user) > 0

    def test_get_host_name(self):
        host = self.adapter.get_host_name()
        assert isinstance(host, str)
        assert len(host) > 0

    def test_is_root(self):
        result = self.adapter.is_root()
        assert isinstance(result, bool)


class TestWindowsAdapter:
    """Tests for Windows OS Adapter."""

    def setup_method(self):
        self.adapter = WindowsAdapter()

    def test_platform_name(self):
        assert self.adapter.platform_name == "windows"

    def test_get_capabilities(self):
        caps = self.adapter.get_capabilities()
        assert isinstance(caps, OSCapabilities)
        assert caps.platform == "windows"
        assert caps.architecture == platform.machine()
        assert caps.service_manager == ServiceManagerType.WINDOWS_SERVICE
        assert caps.has_windows_services is True

    def test_get_package_managers(self):
        managers = self.adapter.get_package_managers()
        assert isinstance(managers, list)
        # On Linux, none of these will be available, but the structure should work
        for m in managers:
            assert hasattr(m, 'type')
            assert hasattr(m, 'name')
            assert hasattr(m, 'is_available')

    def test_get_service_managers(self):
        managers = self.adapter.get_service_managers()
        assert isinstance(managers, list)
        assert len(managers) >= 1
        assert managers[0].type == ServiceManagerType.WINDOWS_SERVICE

    def test_get_primary_package_manager(self):
        pm = self.adapter.get_primary_package_manager()
        # On Linux, this should be None since Windows package managers aren't available
        assert pm is None or pm.is_available() is False

    def test_get_primary_service_manager(self):
        sm = self.adapter.get_primary_service_manager()
        # On Linux, sc command might not be available
        assert sm is None or sm.is_available() is False

    def test_list_processes(self):
        processes = self.adapter.list_processes()
        assert isinstance(processes, list)
        # On Linux, tasklist won't work, so empty list is expected
        for p in processes:
            assert isinstance(p, ProcessInfo)
            assert p.pid > 0

    def test_get_process(self):
        process = self.adapter.get_process(1)
        # On Linux, PID 1 might not be queryable via tasklist
        assert process is None or isinstance(process, ProcessInfo)

    def test_get_disk_usage(self):
        # Use a path that works on Linux for testing
        success, info = self.adapter.get_disk_usage("/")
        assert success is True
        assert "total" in info
        assert info["total"] > 0

    def test_get_memory_info(self):
        success, info = self.adapter.get_memory_info()
        # On Linux, wmic won't work
        assert isinstance(success, bool)

    def test_get_cpu_info(self):
        success, info = self.adapter.get_cpu_info()
        assert isinstance(success, bool)

    def test_get_gpu_info(self):
        success, info = self.adapter.get_gpu_info()
        assert isinstance(success, bool)

    def test_get_network_interfaces(self):
        interfaces = self.adapter.get_network_interfaces()
        assert isinstance(interfaces, list)

    def test_check_command_exists(self):
        # On Linux, "where" might not work the same way
        result = self.adapter.check_command_exists("bash")
        assert isinstance(result, bool)

    def test_get_shell_paths(self):
        shells = self.adapter.get_shell_paths()
        assert isinstance(shells, dict)

    def test_get_editor_path(self):
        editor = self.adapter.get_editor_path()
        # On Linux, this might find code/vim
        assert editor is None or isinstance(editor, str)

    def test_get_config_dir(self):
        config_dir = self.adapter.get_config_dir("testapp")
        assert "testapp" in str(config_dir)
        # Should use APPDATA on Windows, but on Linux falls back to home
        assert str(config_dir).startswith("/")

    def test_get_data_dir(self):
        data_dir = self.adapter.get_data_dir("testapp")
        assert "testapp" in str(data_dir)

    def test_get_log_dir(self):
        log_dir = self.adapter.get_log_dir("testapp")
        assert "testapp" in str(log_dir)
        assert "logs" in str(log_dir)

    def test_get_home_dir(self):
        home = self.adapter.get_home_dir()
        assert home == __import__('pathlib').Path.home()

    def test_get_temp_dir(self):
        temp = self.adapter.get_temp_dir()
        assert isinstance(temp, __import__('pathlib').Path)

    def test_run_command(self):
        code, stdout, stderr = self.adapter.run_command(["echo", "hello"])
        assert code == 0
        assert "hello" in stdout

    def test_which(self):
        result = self.adapter.which("bash")
        assert result is not None
        assert "bash" in result

    def test_get_env(self):
        value = self.adapter.get_env("HOME")
        assert value == __import__('os').environ.get("HOME", "")

    def test_set_env(self):
        self.adapter.set_env("TEST_VAR", "test_value")
        assert __import__('os').environ.get("TEST_VAR") == "test_value"

    def test_get_user_name(self):
        user = self.adapter.get_user_name()
        assert isinstance(user, str)

    def test_get_host_name(self):
        host = self.adapter.get_host_name()
        assert isinstance(host, str)

    def test_get_uptime(self):
        uptime = self.adapter.get_uptime()
        assert isinstance(uptime, float)
        assert uptime >= 0

    def test_get_load_average(self):
        load = self.adapter.get_load_average()
        assert isinstance(load, tuple)
        assert len(load) == 3
        for v in load:
            assert isinstance(v, float)
            assert v >= 0


class TestMacOSAdapter:
    """Tests for macOS OS Adapter."""

    def setup_method(self):
        self.adapter = MacOSAdapter()

    def test_platform_name(self):
        assert self.adapter.platform_name == "macos"

    def test_get_capabilities(self):
        caps = self.adapter.get_capabilities()
        assert isinstance(caps, OSCapabilities)
        assert caps.platform == "macos"
        assert caps.architecture == platform.machine()
        assert caps.service_manager == ServiceManagerType.LAUNCHD
        assert caps.has_launchd is True

    def test_get_package_managers(self):
        managers = self.adapter.get_package_managers()
        assert isinstance(managers, list)
        for m in managers:
            assert hasattr(m, 'type')
            assert hasattr(m, 'name')
            assert hasattr(m, 'is_available')

    def test_get_service_managers(self):
        managers = self.adapter.get_service_managers()
        assert isinstance(managers, list)
        assert len(managers) >= 1
        assert managers[0].type == ServiceManagerType.LAUNCHD

    def test_get_primary_package_manager(self):
        pm = self.adapter.get_primary_package_manager()
        # On Linux, macOS package managers typically aren't available, but Linuxbrew might exist
        # Just verify the interface works
        if pm is not None:
            assert hasattr(pm, 'is_available')
            assert hasattr(pm, 'type')
            assert hasattr(pm, 'name')

    def test_get_primary_service_manager(self):
        sm = self.adapter.get_primary_service_manager()
        assert sm is None or sm.is_available() is False

    def test_list_processes(self):
        processes = self.adapter.list_processes()
        assert isinstance(processes, list)
        for p in processes:
            assert isinstance(p, ProcessInfo)
            assert p.pid > 0

    def test_get_process(self):
        current_pid = __import__('os').getpid()
        process = self.adapter.get_process(current_pid)
        assert process is not None
        assert process.pid == current_pid

    def test_get_disk_usage(self):
        success, info = self.adapter.get_disk_usage("/")
        assert success is True
        assert "total" in info
        assert info["total"] > 0

    def test_get_memory_info(self):
        success, info = self.adapter.get_memory_info()
        assert isinstance(success, bool)

    def test_get_cpu_info(self):
        success, info = self.adapter.get_cpu_info()
        assert isinstance(success, bool)

    def test_get_gpu_info(self):
        success, info = self.adapter.get_gpu_info()
        assert isinstance(success, bool)

    def test_get_network_interfaces(self):
        interfaces = self.adapter.get_network_interfaces()
        assert isinstance(interfaces, list)

    def test_check_command_exists(self):
        result = self.adapter.check_command_exists("bash")
        assert isinstance(result, bool)

    def test_get_shell_paths(self):
        shells = self.adapter.get_shell_paths()
        assert isinstance(shells, dict)
        assert "bash" in shells or "zsh" in shells or "sh" in shells

    def test_get_editor_path(self):
        editor = self.adapter.get_editor_path()
        assert editor is None or isinstance(editor, str)

    def test_get_config_dir(self):
        config_dir = self.adapter.get_config_dir("testapp")
        assert "testapp" in str(config_dir)
        assert "Application Support" in str(config_dir)

    def test_get_data_dir(self):
        data_dir = self.adapter.get_data_dir("testapp")
        assert "testapp" in str(data_dir)
        assert "Application Support" in str(data_dir)

    def test_get_log_dir(self):
        log_dir = self.adapter.get_log_dir("testapp")
        assert "testapp" in str(log_dir)
        assert "Logs" in str(log_dir)

    def test_get_home_dir(self):
        home = self.adapter.get_home_dir()
        assert home == __import__('pathlib').Path.home()

    def test_get_temp_dir(self):
        temp = self.adapter.get_temp_dir()
        assert isinstance(temp, __import__('pathlib').Path)

    def test_run_command(self):
        code, stdout, stderr = self.adapter.run_command(["echo", "hello"])
        assert code == 0
        assert "hello" in stdout

    def test_which(self):
        result = self.adapter.which("bash")
        assert result is not None
        assert "bash" in result

    def test_get_env(self):
        value = self.adapter.get_env("HOME")
        assert value == __import__('os').environ.get("HOME", "")

    def test_set_env(self):
        self.adapter.set_env("TEST_VAR", "test_value")
        assert __import__('os').environ.get("TEST_VAR") == "test_value"

    def test_get_user_name(self):
        user = self.adapter.get_user_name()
        assert isinstance(user, str)

    def test_get_host_name(self):
        host = self.adapter.get_host_name()
        assert isinstance(host, str)

    def test_is_root(self):
        result = self.adapter.is_root()
        assert isinstance(result, bool)

    def test_get_uptime(self):
        uptime = self.adapter.get_uptime()
        assert isinstance(uptime, float)
        assert uptime >= 0

    def test_get_load_average(self):
        load = self.adapter.get_load_average()
        assert isinstance(load, tuple)
        assert len(load) == 3
        for v in load:
            assert isinstance(v, float)
            assert v >= 0


class TestOSAdapterBase:
    """Tests for OSAdapter base class interface."""

    def test_capabilities_structure(self):
        from intentshell.os_adapters.base import OSCapabilities
        caps = OSCapabilities(platform="test", architecture="x86_64", kernel_version="1.0")
        assert caps.platform == "test"
        assert caps.package_managers == []
        assert caps.service_manager is None

    def test_package_info_structure(self):
        info = PackageInfo(name="test", version="1.0", installed=True, manager=PackageManagerType.PIP)
        assert info.name == "test"
        assert info.version == "1.0"
        assert info.installed is True
        assert info.manager == PackageManagerType.PIP

    def test_service_info_structure(self):
        info = ServiceInfo(name="test", status="running", pid=123)
        assert info.name == "test"
        assert info.status == "running"
        assert info.pid == 123

    def test_process_info_structure(self):
        info = ProcessInfo(pid=123, name="test", cpu_percent=50.0, memory_mb=100.0, user="testuser")
        assert info.pid == 123
        assert info.name == "test"
        assert info.cpu_percent == 50.0
        assert info.memory_mb == 100.0
        assert info.user == "testuser"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])