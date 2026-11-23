"""Read-only M6 native acceptance preflight and evidence report.

No package installation, service mutation, repair, or GUI interaction is performed.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _run(command: list[str], *, timeout: int = 30, env: Optional[dict[str, str]] = None) -> dict[str, Any]:
    started = _now()
    try:
        result = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=timeout, check=False, env=env)
        output = result.stdout[-4000:]
        return {"command": command, "started_at": started, "finished_at": _now(),
                "exit_code": result.returncode, "status": "available" if result.returncode == 0 else "failed",
                "output": output}
    except FileNotFoundError as exc:
        return {"command": command, "started_at": started, "finished_at": _now(),
                "exit_code": None, "status": "missing_dependency", "output": str(exc)}
    except subprocess.TimeoutExpired as exc:
        return {"command": command, "started_at": started, "finished_at": _now(),
                "exit_code": None, "status": "timeout", "output": str(exc)[:1000]}
    except Exception as exc:
        return {"command": command, "started_at": started, "finished_at": _now(),
                "exit_code": None, "status": "error", "output": f"{type(exc).__name__}: {exc}"}


def _command(name: str) -> dict[str, Any]:
    path = shutil.which(name)
    return {"available": path is not None, "path": path}


def _check(result_status: str, detail: str, **extra: Any) -> dict[str, Any]:
    return {"status": result_status, "detail": detail, **extra}


def collect_report(*, run_tests: bool = True, test_args: Optional[list[str]] = None) -> dict[str, Any]:
    """Collect a bounded, privacy-conscious report. Never requests or stores env vars."""
    try:
        from .desktop.gui_deps import probe_gui_toolkits
        toolkit = probe_gui_toolkits()
        gui = {"pyside6": {"status": "PASS" if toolkit.pyside6 else "BLOCKED",
                            "version": toolkit.pyside6_version, "error": toolkit.pyside6_error,
                            "missing_library": toolkit.pyside6_missing_lib},
               "tkinter": {"status": "PASS" if toolkit.tk else "BLOCKED", "error": toolkit.tk_error}}
    except Exception as exc:
        gui = {"pyside6": {"status": "BLOCKED", "error": f"probe failed: {type(exc).__name__}"},
               "tkinter": {"status": "BLOCKED", "error": f"probe failed: {type(exc).__name__}"}}
    distro: dict[str, str] = {}
    try:
        for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines():
            key, sep, val = line.partition("=")
            if sep and key in {"ID", "ID_LIKE", "VERSION_ID", "PRETTY_NAME"}:
                distro[key.lower()] = val.strip().strip('"')
    except OSError:
        pass
    commands = {name: _command(name) for name in ("python3", "pytest", "notify-send", "systemctl", "journalctl", "docker", "rocminfo", "rocm-smi", "sensors", "lspci", "ldconfig")}
    libraries = {}
    ldconfig = _run(["ldconfig", "-p"], timeout=8) if commands.get("ldconfig", {}).get("available") else None
    for lib in ("libGL.so.1", "libEGL.so.1", "libxkbcommon.so.0", "libdbus-1.so.3"):
        if ldconfig is None or ldconfig.get("exit_code") != 0:
            libraries[lib] = "unknown (ldconfig unavailable/failed)"
        else:
            libraries[lib] = "available" if lib in ldconfig["output"] else "not found"
    # Session addresses are represented only as booleans; never serialize potentially sensitive values.
    gui_session = {"x11": bool(os.environ.get("DISPLAY")), "wayland": bool(os.environ.get("WAYLAND_DISPLAY"))}
    gui_session["available"] = gui_session["x11"] or gui_session["wayland"]
    # GTK/Qt DBus availability is optional delivery capability; never send a test notification.
    notification = {"notify_send": commands["notify-send"]["available"],
                    "dbus_session": bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS")),
                    "status": "PASS" if commands["notify-send"]["available"] and os.environ.get("DBUS_SESSION_BUS_ADDRESS") else "BLOCKED"}
    gpu_probes = {}
    for name in ("rocminfo", "rocm-smi", "sensors", "lspci"):
        executable = shutil.which(name)
        gpu_probes[name] = _run([executable, "--version"] if name in ("rocminfo", "rocm-smi") else [executable, "-nn" if name == "lspci" else "-n"], timeout=10) if executable else {"status": "missing_dependency", "exit_code": None, "command": [name]}
    # Packaged artwork inventory is static and limited to shipped assets; it never
    # scans user artwork, paths, provenance, or approval state.
    asset_root=Path(__file__).resolve().parent/"desktop"/"assets"/"mascots"
    base_files=[]
    for mascot_dir in sorted(asset_root.iterdir()) if asset_root.is_dir() else []:
        if mascot_dir.is_dir() and mascot_dir.name!="states":
            base_files.extend(p for p in mascot_dir.glob("*.png") if p.is_file() and not p.is_symlink())
    state_files=[p for p in asset_root.glob("*/states/*.png") if p.is_file() and not p.is_symlink()] if asset_root.is_dir() else []
    try:
        manifest=json.loads((asset_root.parent/"manifest.json").read_text(encoding="utf-8"))
        expected_state_slots=int(manifest.get("expression_states_expected",60))
    except (OSError,ValueError,TypeError): expected_state_slots=60
    artwork_inventory={"status":"NOT TESTED","packaged_base_png_count":len(base_files),
        "expected_base_png_count":20,"custom_state_png_count":len(state_files),
        "expected_custom_state_slots":expected_state_slots,
        "visual_approval":"NOT TESTED","note":"Static packaged-file inventory only; does not inspect user artwork or infer approval."}
    # Static integration inventory is evidence of available code/tests only; it is
    # never represented as runtime or native acceptance.
    repo_root=Path(__file__).resolve().parents[2]
    integration_inventory={
        "companion":{"status":"NOT TESTED","modules":{name:(repo_root/name).is_file() for name in ("src/intentshell/desktop/companion.py","src/intentshell/desktop/qt_companion.py","src/intentshell/desktop/companion_visuals.py")},"tests":[name for name in ("tests/test_companion_visuals_job16.py","tests/test_companion_art_runtime_job28.py","tests/test_m612_job4_companion.py") if (repo_root/name).is_file()],"native_requirement":"Interactive state transitions, mascot changes and close/animation teardown"},
        "tray_notifications":{"status":"NOT TESTED","prerequisites":{"notify_send":commands["notify-send"]["available"],"session_bus":bool(os.environ.get("DBUS_SESSION_BUS_ADDRESS")),"gui_session":gui_session["available"]},"tests":[name for name in ("tests/test_notification_router_job29.py","tests/test_m630_notifications.py") if (repo_root/name).is_file()],"native_requirement":"Observe existing safe sample delivery and fallback; do not emit a test notification"},
        "shellwatch":{"status":"NOT TESTED","prerequisites":{"systemctl":commands["systemctl"]["available"],"journalctl":commands["journalctl"]["available"],"docker":commands["docker"]["available"]},"tests":[name for name in ("tests/test_watch_daemon_recovery.py","tests/test_notification_router_job29.py") if (repo_root/name).is_file()],"native_requirement":"Read-only inspect existing monitoring and safe sample incident navigation"},
        "repository_rescue":{"status":"NOT TESTED","modules":{name:(repo_root/name).is_file() for name in ("src/intentshell/rescue/executor.py","src/intentshell/rescue/verifier.py","src/intentshell/rescue/journal.py")},"tests":[name for name in ("tests/test_verification_lifecycle_job27.py","tests/test_recovery_assessment_job22.py","tests/test_job35_integration.py") if (repo_root/name).is_file()],"native_requirement":"Review history and assessment only; no repair, approval or rollback during acceptance"},
        "application_shutdown":{"status":"NOT TESTED","tests":[name for name in ("tests/test_m613_readability_gpu_deps_shutdown.py","tests/test_job35_integration.py") if (repo_root/name).is_file()],"native_requirement":"Close Qt and Tk normally; verify worker/timer cleanup and absence of orphan processes"},
    }
    try:
        from .desktop.gpu_telemetry import collect_amd_telemetry
        gpu_inventory = collect_amd_telemetry()
        gpu_inventory_error = None
    except Exception as exc:
        gpu_inventory = {"devices": [], "device_count": 0, "amd_device_count": 0}
        gpu_inventory_error = f"{type(exc).__name__}: {exc}"
    tests = []
    if run_tests:
        pytest_args = list(test_args or ["-q"])
        # Avoid repeating known collection failures when a module's direct import prerequisite is absent.
        if not importlib.util.find_spec("PySide6"):
            pytest_args.extend(["--ignore=tests/test_caffeinated_crustacean.py", "--ignore=tests/test_m610_hardening.py",
                                "--ignore=tests/test_desktop.py", "--ignore=tests/test_m612_job4_companion.py",
                                "--ignore=tests/test_m613_readability_gpu_deps_shutdown.py"])
        if not importlib.util.find_spec("numpy"):
            pytest_args.append("--ignore=tests/test_m611_artwork_and_companion.py")
        tests = [_run([sys.executable, "-m", "pytest", *pytest_args], timeout=300)]
    cli = [_run([sys.executable, "-m", "intentshell", "--help"], timeout=20),
           _run([sys.executable, "-m", "intentshell", "doctor", "--help"], timeout=20)]
    checks = {
        "ubuntu_target": _check("PASS" if distro.get("id") == "ubuntu" and distro.get("version_id") == "26.10" else "BLOCKED",
                                 "Host is Ubuntu 26.10" if distro.get("id") == "ubuntu" and distro.get("version_id") == "26.10" else "Target is Ubuntu 26.10; sandbox/other OS is not native acceptance", observed=distro),
        "qt": _check(gui["pyside6"]["status"], "PySide6 import and QtWidgets probe", **gui["pyside6"]),
        "tk": _check(gui["tkinter"]["status"], "Tkinter import probe", **gui["tkinter"]),
        "gui_session": _check("PASS" if gui_session["available"] else "BLOCKED", "X11/Wayland session address presence only", **gui_session),
        "numpy": _check("PASS" if importlib.util.find_spec("numpy") else "BLOCKED", "NumPy import availability"),
        "gpu_telemetry": _check("NOT TESTED", "Inventory and interfaces are read-only; physical telemetry accuracy requires RX 7900 XTX comparison", interfaces=gpu_probes, inventory=gpu_inventory, collection_error=gpu_inventory_error),
        "notifications": _check(notification["status"], "Backend binary and session-bus environment only; no notification sent", **notification),
        "systemd": _check("PASS" if commands["systemctl"]["available"] else "BLOCKED", "systemctl executable presence is only a prerequisite", **commands["systemctl"]),
        "journal": _check("PASS" if commands["journalctl"]["available"] else "BLOCKED", "journalctl executable presence is only a prerequisite", **commands["journalctl"]),
        "docker": _check("PASS" if commands["docker"]["available"] else "BLOCKED", "Docker CLI presence only; daemon/access not probed", **commands["docker"]),
        "tray": _check("NOT TESTED", "Tray behavior requires interactive desktop session and manual visual evidence", **integration_inventory["tray_notifications"]),
        "shellwatch": _check("NOT TESTED", "No incident is created; inspect systemd/journal/docker prerequisites above", **integration_inventory["shellwatch"]),
        "companion_lifecycle": _check("NOT TESTED", "Module/test presence is not interactive lifecycle evidence", **integration_inventory["companion"]),
        "repository_rescue": _check("NOT TESTED", "No plan is executed; native acceptance must inspect history/assessment read-only", **integration_inventory["repository_rescue"]),
        "application_shutdown": _check("NOT TESTED", "Automated tests do not replace interactive native shutdown observation", **integration_inventory["application_shutdown"]),
        "artwork_inventory": _check("NOT TESTED", "Shipped-file counts only; no visual approval or user-art scan", **artwork_inventory),
        "headless_tests": _check("NOT TESTED" if not tests else ("PASS" if tests[0].get("exit_code") == 0 else "FAIL"),
                                  "Regression suite result; GUI-only modules are skipped when their direct toolkit dependency is absent",
                                  runs=tests),
    }
    remediation = []
    if distro.get("id") == "ubuntu" and distro.get("version_id") == "26.10":
        if not toolkit.pyside6:
            remediation.append({"blocker":"Qt / PySide6", "classification":"BLOCKED", "guidance":"On Ubuntu 26.10, inspect the project's documented optional GUI dependencies and repository candidates with `apt-cache policy python3-pyside6.qtwidgets python3-pyside6.qtgui python3-pyside6.qtcore`. Review package origin/version and installation policy before any administrator-approved change; do not install as part of preflight."})
        if not toolkit.tk:
            remediation.append({"blocker":"Tkinter", "classification":"BLOCKED", "guidance":"Check `apt-cache policy python3-tk` on Ubuntu 26.10 and confirm the package matches the active Python interpreter. Do not install as part of preflight."})
        missing_libraries=[name for name,status in libraries.items() if status=="not found"]
        if missing_libraries:
            remediation.append({"blocker":"Qt runtime libraries", "classification":"BLOCKED", "missing":missing_libraries, "guidance":"Use `apt-file search` or the Ubuntu 26.10 package index to identify the owning runtime packages for the exact missing SONAMEs; review candidates with `apt-cache policy` before any administrator-approved installation. No package changes are performed here."})
    else:
        remediation.append({"blocker":"native acceptance host", "classification":"BLOCKED", "guidance":"Run this read-only preflight on Ubuntu 26.10. Do not interpret sandbox results as native acceptance."})
    manual = ["Qt and Tk startup", "Command Center readability", "Crab Shack controls", "Keyboard navigation and visible focus",
        "All 12 companion states", "Mascot switching", "Artwork readiness and preview", "Explicit artwork import confirmation",
        "Procedural artwork fallback", "Reduced-motion behavior", "Notification center interactions", "Native notifications and tray fallback",
        "Rescue history and recovery review", "ShellWatch incident navigation", "Clean shutdown and resource cleanup", "AMD GPU telemetry accuracy"]
    return {"schema_version": 1, "generated_at": _now(), "classification": "preflight_only_not_native_acceptance",
            "host": {"system": platform.system(), "release": platform.release(), "machine": platform.machine(),
                     "python": sys.version.split()[0], "distribution": distro},
            "capabilities": {"commands": commands, "qt_libraries": libraries, "gui": gui,
                "notification": notification, "gui_session": gui_session, "gpu_interfaces": gpu_probes,
                "integration_inventory": integration_inventory, "artwork_inventory": artwork_inventory,
                "system_services": {"systemd": commands["systemctl"], "journal": commands["journalctl"], "docker": commands["docker"]}},
            "checks": checks, "remediation_guidance": remediation, "cli_routes": cli, "test_runs": tests,
            "manual_acceptance": [{"item": item, "status": "NOT TESTED", "evidence_reference": None} for item in manual],
            "blockers": ["Run on the target Ubuntu workstation with real display, tray/session bus and RX 7900 XTX; complete manual visual checklist."]}


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only SoftShell M6 native acceptance preflight")
    parser.add_argument("--output", type=Path, help="Write JSON report to this path (default: stdout)")
    parser.add_argument("--skip-tests", action="store_true", help="Skip regression tests")
    parser.add_argument("--test-arg", action="append", help="Argument passed to pytest; repeatable")
    args = parser.parse_args(argv)
    report = collect_report(run_tests=not args.skip_tests, test_args=args.test_arg)
    encoded = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
        counts = {}
        for item in report["checks"].values(): counts[item["status"]] = counts.get(item["status"], 0) + 1
        print(f"M6 acceptance preflight: {report['classification']}\n"
              f"Host: {report['host']['distribution'].get('pretty_name', report['host'].get('system', 'unknown'))}; Python {report['host']['python']}\n"
              f"Checks: " + ", ".join(f"{key}={value}" for key,value in sorted(counts.items())) +
              f"\nManual visual/hardware checks: NOT TESTED\nJSON report: {args.output}")
    else:
        print(encoded)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
