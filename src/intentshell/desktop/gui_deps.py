"""GUI toolkit detection for the desktop Command Center.

Distinguishes three states unambiguously so the launcher never falls back
silently and never prints a misleading "install Tk" hint when the real
problem is a missing or broken PySide6.

States
------
``pyside6``  PySide6 imports cleanly, including the platform plugin libs.
``tk``       PySide6 unavailable but Tkinter works (degraded, needs consent).
``none``     Neither works; the caller must print installation guidance.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

# Exact, verified install commands per distribution. Rendered by
# gui_dependency_help() so we never print a command we have not checked.
PYTHON_APT_PACKAGE = "python3-pyside6.qtwidgets"
PIP_PACKAGE = "PySide6"

# Shared libraries that PySide6.QtWidgets needs at import time on Linux.
# A missing one produces "ImportError: libGL.so.1: cannot open shared object
# file", which is NOT a missing-PySide6 problem and must not be reported as one.
PYSIDE6_SYSTEM_LIBS = {
    "libGL.so.1": "libgl1",
    "libEGL.so.1": "libegl1",
    "libxkbcommon.so.0": "libxkbcommon0",
    "libdbus-1.so.3": "libdbus-1-3",
}


@dataclass
class ToolkitStatus:
    """Result of probing the GUI toolkits."""

    pyside6: bool = False
    pyside6_version: Optional[str] = None
    pyside6_error: Optional[str] = None
    pyside6_missing_lib: Optional[str] = None
    tk: bool = False
    tk_error: Optional[str] = None

    @property
    def pyside6_state(self) -> str:
        if self.pyside6:
            return "available"
        if self.pyside6_missing_lib:
            return "missing_library"
        if self.pyside6_error and ("No module named 'PySide6'" in self.pyside6_error or 'No module named "PySide6"' in self.pyside6_error):
            return "missing_module"
        return "unavailable"

    @property
    def tk_state(self) -> str:
        if self.tk:
            return "available"
        if self.tk_error and ("No module named 'tkinter'" in self.tk_error or 'No module named "tkinter"' in self.tk_error):
            return "missing_module"
        return "unavailable"

    @property
    def best(self) -> str:
        if self.pyside6:
            return "pyside6"
        if self.tk:
            return "tk"
        return "none"

    @property
    def summary(self) -> str:
        if self.pyside6:
            return f"PySide6 {self.pyside6_version} available"
        if self.tk:
            return "PySide6 unavailable — Tkinter fallback available"
        return "No GUI toolkit available"


def _missing_shared_lib(error: str) -> Optional[str]:
    """Extract a `libX.so.N` name from an ImportError message."""
    for lib in PYSIDE6_SYSTEM_LIBS:
        if lib in error:
            return lib
    # Also catch a bare "libFoo.so.1: cannot open shared object file".
    marker = "cannot open shared object file"
    if marker in error:
        head = error.split(marker)[0].strip()
        token = head.split()[-1] if head.split() else ""
        if token.endswith(".so.1") or ".so." in token:
            return token.strip(":")
    return None


def probe_gui_toolkits() -> ToolkitStatus:
    """Probe PySide6 and Tkinter without raising.

    Importing is the only reliable test: a package can be installed in one
    interpreter and absent in another, which is exactly the Homebrew/Conda
    shadowing case this project already has to defend against.
    """
    status = ToolkitStatus()

    try:
        import PySide6  # noqa: F401
        from PySide6.QtWidgets import QApplication  # noqa: F401

        status.pyside6 = True
        status.pyside6_version = getattr(PySide6, "__version__", "unknown")
    except Exception as exc:  # ImportError, OSError for missing .so, etc.
        msg = str(exc)
        status.pyside6_error = msg
        status.pyside6_missing_lib = _missing_shared_lib(msg)

    try:
        import tkinter  # noqa: F401

        status.tk = True
    except Exception as exc:
        status.tk_error = str(exc)

    return status


def gui_dependency_help(status: ToolkitStatus) -> str:
    """Human-readable, exact repair instructions for the observed state."""
    lines = []

    if status.pyside6:
        return f"PySide6 {status.pyside6_version} is installed and importable."

    if status.pyside6_missing_lib:
        lib = status.pyside6_missing_lib
        pkg = PYSIDE6_SYSTEM_LIBS.get(lib, "the matching -dev/runtime package")
        lines.append(
            f"PySide6 is installed but a required system library is missing: {lib}"
        )
        lines.append("")
        lines.append("This is a system-library problem, not a missing PySide6 package.")
        lines.append("Fix it with:")
        lines.append(f"    sudo apt update && sudo apt install {pkg}")
        missing = [
            f"    sudo apt install {p}"
            for p in PYSIDE6_SYSTEM_LIBS.values()
            if p != pkg
        ]
        if missing:
            lines.append("If more than one is missing, install them together:")
            lines.append("    sudo apt install " + " ".join(PYSIDE6_SYSTEM_LIBS.values()))
        lines.append("")
        lines.append("Verify with:")
        lines.append('    python3 -c "from PySide6.QtWidgets import QApplication"')
        if status.tk:
            lines.append("")
            lines.append("Tkinter is available, but SoftShell will not switch toolkits silently.")
            lines.append("To explicitly use the reduced interface, run: softshell desktop --toolkit tk")
        else:
            lines.append("")
            lines.append("Tkinter is also unavailable, so no GUI can start.")
            lines.append("For the reduced Tk interface on Ubuntu / Debian, install:")
            lines.append("    sudo apt install python3-tk")
        return "\n".join(lines)

    lines.append("PySide6 is not installed for this Python interpreter.")
    if status.pyside6_error:
        lines.append(f"  Import error: {status.pyside6_error}")
    lines.append("")
    lines.append("Install it with ONE of the following:")
    lines.append("")
    lines.append("  Ubuntu / Debian (recommended — matches the system interpreter):")
    lines.append(f"    sudo apt update && sudo apt install {PYTHON_APT_PACKAGE}")
    lines.append("    # the full Qt desktop stack, if you also want accessories:")
    lines.append("    sudo apt install python3-pyside6.qtwidgets python3-pyside6.qtgui")
    lines.append("")
    lines.append("  pip (any distribution — installs into the active interpreter):")
    lines.append(f"    python3 -m pip install {PIP_PACKAGE}")
    lines.append("    # in a virtualenv, omit --user; system-wide, prefer apt")
    lines.append("")
    lines.append("  Fedora:")
    lines.append("    sudo dnf install python3-pyside6")
    lines.append("")
    lines.append("Verify with:")
    lines.append('    python3 -c "import PySide6; print(PySide6.__version__)"')
    lines.append("")
    if status.tk:
        lines.append("Tkinter IS available. You can run the reduced fallback UI with:")
        lines.append("    softshell desktop --toolkit tk")
        lines.append("The Tk fallback omits the Qt Command Center and floating companion;")
        lines.append("it is not a substitute for the PySide6 interface.")
    else:
        lines.append("Tkinter is also unavailable, so no GUI can start.")
        lines.append("For the reduced Tk fallback on Ubuntu / Debian, install:")
        lines.append("    sudo apt install python3-tk")
        lines.append("Use the package matching the exact Python interpreter running SoftShell.")
        lines.append("`softshell status` and `softshell doctor` still work without a GUI.")
    return "\n".join(lines)
