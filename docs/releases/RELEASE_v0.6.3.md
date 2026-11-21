# SoftShell v0.6.3 — M6.3 Desktop Experience Redesign (2026-11-20)

**Tag:** `v0.6.3` @ pending
**Version triple verified:** __init__ 0.6.3 == pyproject 0.6.3 == `softshell --version 0.6.3`
**Tests:** 181+ preserved (lock/stats new)
**Artifacts:** dist/SHA256SUMS authoritative, screenshots authentic offscreen

## What changed
- **Polished presentation layer:** migrated to PySide6 Qt primary (evaluation in M6.3_PYSIDE6_EVALUATION.md) — sidebar navigation, modern cards, progress bars, spark charts, responsive layouts, brand #F54747/#1C344F/#3A90E2/#A8C2E0/#FFFDED shadows, initials instead of emoji for reliability.
- **Dashboard stats fixed:** CPU via psutil//proc/stat (not PID1), MEM formatted `MB/GB (pct)` (not raw free -h), GPU AMD-aware (nvidia→rocm→lspci→drm→glxinfo), Disk honest.
- **Health honesty:** monitoring disabled → "Monitoring paused" muted hero, not false "Healthy".
- **The Crab Shack redesigned:** beautiful 8-step onboarding (Welcome hero, Mascot choice cards, Experience, Intensity, ShellWatch/AI/Companion toggles, Ready) with progress bar, dots, Skip → Command Center, persists choices.
- **Locking + atomic approval:** fcntl + atomic rename + fsync; consume_approval_atomically single-use replay block.
- **Entrance non-interference verified:** gated, backgrounded to /dev/tty, disowned, non-TTY/no-env skip, no prompt corruption.
- **Tk preserved:** tk_app.py fallback (degraded, honest banner).

## Screenshots
docs/screenshots/01-dashboard.png … 11-crab-shack-ready.png (1180×720, offscreen, authentic)

## Docs
M6.3_PYSIDE6_EVALUATION.md, M6.3_VERIFICATION.md, RELEASE_v0.6.3.md, PRODUCT_BIBLE 8.9-8.12 preserved, ROADMAP M6.3, TRACKER 0.6.3

## Install
sudo dpkg -i softshell_0.6.3_all.deb && sudo apt install -f  # pulls python3-pyside6|tk
softshell desktop          # polished Qt
softshell desktop --toolkit tk  # legacy
