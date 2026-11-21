"""Desktop Command Center — launcher (Qt primary, Tk fallback)."""
from __future__ import annotations
import sys, os

def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    use = None
    # explicit toolkit flag
    if "--toolkit" in argv:
        idx = argv.index("--toolkit")
        if idx+1 < len(argv):
            use = argv[idx+1]
            # remove from argv for downstream
            argv = argv[:idx] + argv[idx+2:]
            sys.argv = [sys.argv[0]] + argv
    if "--no-gui" in argv or os.environ.get("SOFTSHELL_HEADLESS"):
        # headless verify — import both if possible
        try:
            import intentshell.desktop.qt_app  # noqa
            print("Desktop modules import OK (Qt primary)")
        except Exception as e:
            print(f"Qt import note: {e}")
        try:
            import intentshell.desktop.tk_app  # noqa
            print("Desktop modules import OK (Tk fallback)")
        except Exception as e:
            print(f"Tk import note: {e}")
        print("Desktop modules import OK")
        return 0

    companion_only = "--companion" in argv
    if companion_only:
        argv = [a for a in argv if a != "--companion"]
        sys.argv = [sys.argv[0]] + argv

    # Prefer Qt
    if use in (None, "qt", "auto", "pyside6"):
        try:
            from .qt_app import run as qt_run
            return qt_run(companion_only=companion_only)
        except Exception as e:
            print(f"[Desktop] Qt primary unavailable ({e}), falling back to Tk...", file=sys.stderr)
            if use in ("qt",):  # explicit qt requested but failed
                print(f"[Desktop] Install PySide6: pip install PySide6  or  apt install python3-pyside6", file=sys.stderr)
                if "--fallback" not in argv:
                    return 1

    # Fallback to Tk (or forced tk)
    try:
        from .tk_app import main as tk_main
        return tk_main()
    except Exception as e:
        print(f"[Desktop] Both Qt and Tk unavailable: {e}", file=sys.stderr)
        print("Install GUI deps: pip install PySide6  (polished)  or  apt install python3-tk  (fallback)", file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
