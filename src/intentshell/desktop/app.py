"""Desktop Command Center — launcher (Qt primary, Tk fallback).

Fallback policy (M6.13):
  * PySide6 present            -> launch Qt.
  * PySide6 missing but Tk OK  -> launch Tk ONLY with an explicit explanation
                                  on stderr. Never a silent downgrade.
  * --toolkit tk               -> Tk, because the user asked for it.
  * --toolkit qt               -> Qt, or fail loudly with install guidance.
  * neither usable             -> print exact installation instructions, exit 1.
"""
from __future__ import annotations
import sys, os


# Imported at module level so tests and callers can patch a single symbol.
from .gui_deps import probe_gui_toolkits, gui_dependency_help  # noqa: E402


def _headless_check(argv, requested=None):
    """Headless dependency verification; respect an explicit toolkit request."""
    status = probe_gui_toolkits()
    if status.pyside6:
        print(f"Qt toolkit available: PySide6 {status.pyside6_version}")
    else:
        print(f"Qt toolkit unavailable ({status.pyside6_state}): {status.pyside6_error or 'no importable PySide6 QtWidgets'}")
    if status.tk:
        print("Tk toolkit available: tkinter")
    else:
        print(f"Tk toolkit unavailable ({status.tk_state}): {status.tk_error or 'no importable tkinter'}")
    if requested == "qt" and not status.pyside6:
        print("Requested toolkit unavailable: PySide6/Qt cannot be used.", file=sys.stderr)
        print(gui_dependency_help(status), file=sys.stderr)
        return 1
    if requested == "tk" and not status.tk:
        print("Requested toolkit unavailable: Tkinter cannot be used.", file=sys.stderr)
        if status.tk_error:
            print(f"Tk import error: {status.tk_error}", file=sys.stderr)
        print("Ubuntu / Debian: sudo apt install python3-tk", file=sys.stderr)
        return 1
    if requested in ("qt", "tk"):
        print(f"Requested toolkit available: {requested}; no GUI was launched in headless check")
        return 0
    if status.pyside6 or status.tk:
        print("Desktop modules import OK (headless dependency check; no GUI was launched)")
        return 0
    print("Desktop dependency check complete; no usable GUI toolkit found.")
    print(gui_dependency_help(status), file=sys.stderr)
    return 1


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]

    use = None
    if "--toolkit" in argv:
        idx = argv.index("--toolkit")
        if idx + 1 < len(argv):
            use = argv[idx + 1].lower()
            argv = argv[:idx] + argv[idx + 2:]
            sys.argv = [sys.argv[0]] + argv

    if "--no-gui" in argv or os.environ.get("SOFTSHELL_HEADLESS"):
        return _headless_check(argv, requested=use)

    companion_only = "--companion" in argv
    if companion_only:
        argv = [a for a in argv if a != "--companion"]
        sys.argv = [sys.argv[0]] + argv

    status = probe_gui_toolkits()

    # --- Explicit Tk request -------------------------------------------------
    if use == "tk":
        return _launch_tk(status, explicit=True)

    # --- Explicit Qt request -------------------------------------------------
    if use == "qt":
        if not status.pyside6:
            print("PySide6 was requested but is not usable.\n", file=sys.stderr)
            print(gui_dependency_help(status), file=sys.stderr)
            return 1
        return _launch_qt(companion_only)

    # --- Auto -----------------------------------------------------------------
    if status.pyside6:
        return _launch_qt(companion_only)

    # PySide6 unusable. Explain, then decide.
    print("[Desktop] PySide6 is not available — the Command Center needs it.", file=sys.stderr)
    print("", file=sys.stderr)
    print(gui_dependency_help(status), file=sys.stderr)
    print("", file=sys.stderr)

    if status.tk:
        print("[Desktop] Falling back to the Tk interface for this run.", file=sys.stderr)
        print("[Desktop] The Tk UI does not include the Qt Command Center or the", file=sys.stderr)
        print("[Desktop] floating 12-state companion. Install PySide6 to get them.", file=sys.stderr)
        return _launch_tk(status, explicit=False)

    return 1


def _launch_qt(companion_only: bool):
    from .qt_app import run as qt_run
    return qt_run(companion_only=companion_only)


def _launch_tk(status, explicit: bool):
    if not status.tk:
        print("Tkinter is not usable either; no GUI can start.", file=sys.stderr)
        print(gui_dependency_help(status), file=sys.stderr)
        return 1
    try:
        from .tk_app import main as tk_main
        return tk_main()
    except Exception as exc:
        print(f"[Desktop] Tk interface failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
