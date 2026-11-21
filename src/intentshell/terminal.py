"""Terminal output, prompts and one-key approval.

All human-facing output goes to stderr so stdout stays clean for the
shell-integration contract (the analyzer prints the final command line
on stdout; notices on stderr).
"""
from __future__ import annotations

import os
import sys

__all__ = ["use_colors", "notice", "correction_notice", "error_notice",
           "prompt_choice", "confirm", "read_keypress", "print_options"]

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_CYAN = "\033[36m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_RED = "\033[31m"
_MAGENTA = "\033[35m"


def use_colors() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("INTENTSHELL_NO_COLOR"):
        return False
    try:
        return sys.stderr.isatty()
    except Exception:
        return False


def _c(code: str, text: str) -> str:
    return f"{code}{text}{_RESET}" if use_colors() else text


def notice(message: str) -> None:
    print(f"{_c(_MAGENTA, '⚡')} SoftShell: {message}", file=sys.stderr)


def correction_notice(original: str, corrected: str, explanation: str,
                      risk_label: str | None = None) -> None:
    lines = [
        f"{_c(_MAGENTA, '⚡')} SoftShell: {explanation}",
        f"   {_c(_DIM, 'Corrected →')} {_c(_BOLD, corrected)}",
    ]
    if risk_label:
        lines.append(f"   {_c(_DIM, 'Risk:')} {risk_label}")
    print("\n".join(lines), file=sys.stderr)


def error_notice(message: str) -> None:
    print(f"{_c(_RED, '⚡')} SoftShell: {message}", file=sys.stderr)


def print_options(options: list[str]) -> None:
    lines = ["Options:"]
    for i, opt in enumerate(options, 1):
        lines.append(f"  {i}. {opt}")
    print("\n".join(lines), file=sys.stderr)


def read_keypress(valid: str = "", timeout: float | None = None) -> str:
    """Read a single keypress from /dev/tty without waiting for Enter.

    Returns the character pressed, or "" on EOF / no tty / timeout.
    """
    try:
        import termios
        import tty
        fd = os.open("/dev/tty", os.O_RDONLY)
    except Exception:
        return ""
    try:
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            if timeout is not None:
                import select
                r, _, _ = select.select([fd], [], [], timeout)
                if not r:
                    return ""
            data = os.read(fd, 1)
            if not data:
                return ""
            ch = data.decode(errors="replace")
            if ch == "\x1b":  # escape sequence: read rest, treat as Esc
                try:
                    import select
                    if select.select([fd], [], [], 0.05)[0]:
                        os.read(fd, 2)
                except Exception:
                    pass
                return "\x1b"
            return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
    except Exception:
        return ""
    finally:
        try:
            os.close(fd)
        except Exception:
            pass


def prompt_choice(options: list[str], default: int = 0) -> int:
    """Show numbered options; return the 1-based choice (0 = dismissed)."""
    print_options(options)
    print(f"{_c(_DIM, 'Choose [1-{len(options)}], Enter for option 1, Esc/q to ignore: ')}",
          end="", file=sys.stderr, flush=True)
    ch = read_keypress()
    if ch in ("\x1b", "q", "Q", ""):
        print(file=sys.stderr)
        return 0
    if ch in ("\r", "\n"):
        print(file=sys.stderr)
        return default + 1 if default < len(options) else 1
    if ch.isdigit() and 1 <= int(ch) <= len(options):
        print(ch, file=sys.stderr)
        return int(ch)
    print(file=sys.stderr)
    return 0


def confirm(question: str, default: bool = False) -> bool:
    suffix = " [y/N] " if not default else " [Y/n] "
    print(f"{_c(_MAGENTA, '⚡')} SoftShell: {question}{_c(_DIM, suffix)}",
          end="", file=sys.stderr, flush=True)
    ch = read_keypress()
    if ch in ("y", "Y"):
        print("y", file=sys.stderr)
        return True
    if ch in ("n", "N", "\x1b", ""):
        print("n", file=sys.stderr)
        return False
    if ch in ("\r", "\n"):
        print(file=sys.stderr)
        return default
    print(file=sys.stderr)
    return False
