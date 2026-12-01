#!/usr/bin/env python3
"""Cross-platform validation script for SoftShell M11.

Tests OS adapters (Linux, Windows, macOS) and edition configurations
(standard, plain, headless) to validate cross-platform compatibility.
"""
from __future__ import annotations

import json
import platform
import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from intentshell.config import Config, load_config, EDITIONS
from intentshell.os_adapters.linux import LinuxAdapter
from intentshell.os_adapters.windows import WindowsAdapter
from intentshell.os_adapters.macos import MacOSAdapter


def test_os_adapter(adapter, name: str) -> dict:
    """Test an OS adapter and return results."""
    results = {
        "name": name,
        "platform_name": adapter.platform_name,
        "tests": {}
    }

    # Test get_capabilities
    try:
        caps = adapter.get_capabilities()
        results["tests"]["get_capabilities"] = {
            "passed": True,
            "platform": caps.platform,
            "architecture": caps.architecture,
            "kernel_version": caps.kernel_version,
            "package_managers": [pm.value for pm in caps.package_managers],
            "service_manager": caps.service_manager.value if caps.service_manager else None,
        }
    except Exception as e:
        results["tests"]["get_capabilities"] = {"passed": False, "error": str(e)}

    # Test get_package_managers
    try:
        managers = adapter.get_package_managers()
        results["tests"]["get_package_managers"] = {
            "passed": True,
            "count": len(managers),
            "types": [m.type.value for m in managers],
        }
    except Exception as e:
        results["tests"]["get_package_managers"] = {"passed": False, "error": str(e)}

    # Test get_service_managers
    try:
        managers = adapter.get_service_managers()
        results["tests"]["get_service_managers"] = {
            "passed": True,
            "count": len(managers),
            "types": [m.type.value for m in managers],
        }
    except Exception as e:
        results["tests"]["get_service_managers"] = {"passed": False, "error": str(e)}

    # Test list_processes
    try:
        processes = adapter.list_processes()
        results["tests"]["list_processes"] = {
            "passed": True,
            "count": len(processes),
        }
    except Exception as e:
        results["tests"]["list_processes"] = {"passed": False, "error": str(e)}

    # Test get_disk_usage
    try:
        success, info = adapter.get_disk_usage("/")
        results["tests"]["get_disk_usage"] = {
            "passed": success,
            "has_total": "total" in info if success else False,
        }
    except Exception as e:
        results["tests"]["get_disk_usage"] = {"passed": False, "error": str(e)}

    # Test get_memory_info
    try:
        success, info = adapter.get_memory_info()
        # On non-native platforms, these may return False (expected)
        is_native = (name == "Linux" and platform.system() == "Linux") or \
                    (name == "Windows" and platform.system() == "Windows") or \
                    (name == "macOS" and platform.system() == "Darwin")
        results["tests"]["get_memory_info"] = {
            "passed": success or not is_native,
            "success": success,
            "native_platform": is_native,
        }
    except Exception as e:
        results["tests"]["get_memory_info"] = {"passed": False, "error": str(e)}

    # Test get_cpu_info
    try:
        success, info = adapter.get_cpu_info()
        is_native = (name == "Linux" and platform.system() == "Linux") or \
                    (name == "Windows" and platform.system() == "Windows") or \
                    (name == "macOS" and platform.system() == "Darwin")
        results["tests"]["get_cpu_info"] = {
            "passed": success or not is_native,
            "success": success,
            "native_platform": is_native,
        }
    except Exception as e:
        results["tests"]["get_cpu_info"] = {"passed": False, "error": str(e)}

    # Test get_shell_paths
    try:
        shells = adapter.get_shell_paths()
        results["tests"]["get_shell_paths"] = {
            "passed": True,
            "shells": list(shells.keys()),
        }
    except Exception as e:
        results["tests"]["get_shell_paths"] = {"passed": False, "error": str(e)}

    # Test get_config_dir
    try:
        config_dir = adapter.get_config_dir("testapp")
        results["tests"]["get_config_dir"] = {
            "passed": True,
            "path": str(config_dir),
        }
    except Exception as e:
        results["tests"]["get_config_dir"] = {"passed": False, "error": str(e)}

    # Test check_command_exists
    try:
        exists = adapter.check_command_exists("bash")
        results["tests"]["check_command_exists"] = {
            "passed": True,
            "bash_exists": exists,
        }
    except Exception as e:
        results["tests"]["check_command_exists"] = {"passed": False, "error": str(e)}

    # Test run_command
    try:
        code, stdout, stderr = adapter.run_command(["echo", "hello"])
        results["tests"]["run_command"] = {
            "passed": code == 0 and "hello" in stdout,
            "code": code,
        }
    except Exception as e:
        results["tests"]["run_command"] = {"passed": False, "error": str(e)}

    return results


def test_edition_config(edition: str) -> dict:
    """Test edition configuration."""
    results = {
        "edition": edition,
        "tests": {}
    }

    # Test config loading with edition
    try:
        os.environ["SOFTSHELL_EDITION"] = edition
        cfg = load_config()
        results["tests"]["load_config"] = {
            "passed": True,
            "edition": cfg.edition.edition,
        }

        # Test edition methods
        results["tests"]["is_standard"] = {
            "passed": cfg.is_standard_edition() == (edition == "standard"),
            "value": cfg.is_standard_edition(),
        }
        results["tests"]["is_plain"] = {
            "passed": cfg.is_plain_edition() == (edition == "plain"),
            "value": cfg.is_plain_edition(),
        }
        results["tests"]["is_headless"] = {
            "passed": cfg.is_headless_edition() == (edition == "headless"),
            "value": cfg.is_headless_edition(),
        }
        results["tests"]["disables_mascots"] = {
            "passed": cfg.edition_disables_mascots() == (edition in ("plain", "headless")),
            "value": cfg.edition_disables_mascots(),
        }
        results["tests"]["disables_gui"] = {
            "passed": cfg.edition_disables_gui() == (edition == "headless"),
            "value": cfg.edition_disables_gui(),
        }

    except Exception as e:
        results["tests"]["load_config"] = {"passed": False, "error": str(e)}
    finally:
        os.environ.pop("SOFTSHELL_EDITION", None)

    return results


def test_edition_cli() -> dict:
    """Test edition CLI commands."""
    results = {"tests": {}}

    # Test edition show command via CLI
    try:
        from intentshell.cli import cmd_edition
        import argparse

        # Create mock args for show
        class MockArgs:
            edition_action = "show"
            edition_value = None

        # This would need a proper test setup, just verify import works
        results["tests"]["cli_import"] = {"passed": True}
    except Exception as e:
        results["tests"]["cli_import"] = {"passed": False, "error": str(e)}

    return results


def main():
    print("=" * 60)
    print("SoftShell M11 Cross-Platform Validation")
    print("=" * 60)
    print(f"Host Platform: {platform.system()} {platform.release()}")
    print(f"Architecture: {platform.machine()}")
    print(f"Python: {platform.python_version()}")
    print()

    all_results = {
        "host": {
            "platform": platform.system(),
            "release": platform.release(),
            "architecture": platform.machine(),
            "python": platform.python_version(),
        },
        "os_adapters": [],
        "editions": [],
        "summary": {"passed": 0, "failed": 0}
    }

    # Test OS Adapters
    print("Testing OS Adapters...")
    adapters = [
        (LinuxAdapter(), "Linux"),
        (WindowsAdapter(), "Windows"),
        (MacOSAdapter(), "macOS"),
    ]

    for adapter, name in adapters:
        print(f"  Testing {name} adapter...")
        result = test_os_adapter(adapter, name)
        all_results["os_adapters"].append(result)

        # Print summary
        passed = sum(1 for t in result["tests"].values() if t.get("passed", False))
        total = len(result["tests"])
        print(f"    {passed}/{total} tests passed")

    # Test Editions
    print("\nTesting Edition Configurations...")
    for edition in EDITIONS:
        print(f"  Testing {edition} edition...")
        result = test_edition_config(edition)
        all_results["editions"].append(result)

        passed = sum(1 for t in result["tests"].values() if t.get("passed", False))
        total = len(result["tests"])
        print(f"    {passed}/{total} tests passed")

    # Test CLI
    print("\nTesting Edition CLI...")
    cli_result = test_edition_cli()
    passed = sum(1 for t in cli_result["tests"].values() if t.get("passed", False))
    total = len(cli_result["tests"])
    print(f"    {passed}/{total} tests passed")

    # Calculate totals
    for adapter_result in all_results["os_adapters"]:
        for test_result in adapter_result["tests"].values():
            if test_result.get("passed", False):
                all_results["summary"]["passed"] += 1
            else:
                all_results["summary"]["failed"] += 1

    for edition_result in all_results["editions"]:
        for test_result in edition_result["tests"].values():
            if test_result.get("passed", False):
                all_results["summary"]["passed"] += 1
            else:
                all_results["summary"]["failed"] += 1

    for test_result in cli_result["tests"].values():
        if test_result.get("passed", False):
            all_results["summary"]["passed"] += 1
        else:
            all_results["summary"]["failed"] += 1

    # Save results
    output_path = Path(__file__).parent.parent / "cross_platform_validation.json"
    with open(output_path, "w") as f:
        json.dump(all_results, f, indent=2)

    print("\n" + "=" * 60)
    print("VALIDATION SUMMARY")
    print("=" * 60)
    print(f"Total Tests: {all_results['summary']['passed'] + all_results['summary']['failed']}")
    print(f"Passed: {all_results['summary']['passed']}")
    print(f"Failed: {all_results['summary']['failed']}")
    print(f"Results saved to: {output_path}")

    if all_results["summary"]["failed"] > 0:
        print("\n❌ Some tests failed!")
        sys.exit(1)
    else:
        print("\n✅ All tests passed!")
        sys.exit(0)


if __name__ == "__main__":
    main()