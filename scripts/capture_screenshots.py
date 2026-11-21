#!/usr/bin/env python3
"""Capture polished Qt desktop screenshots for M6.3 visual approval."""
import os, sys, pathlib
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["XDG_CONFIG_HOME"] = "/tmp/softshell_capture_cfg"
os.environ["XDG_DATA_HOME"] = "/tmp/softshell_capture_data"
# ensure isolated
import sys
sys.path.insert(0, "src")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from intentshell.desktop.qt_app import MainWindow
from intentshell.desktop.qt_crabshack import CrabShackDialog
import tempfile, shutil

outdir = pathlib.Path("docs/screenshots")
outdir.mkdir(parents=True, exist_ok=True)

app = QApplication(sys.argv)
w = MainWindow()
w.resize(1180, 720)
w.show()

def grab(name):
    pix = w.grab()
    path = outdir / f"{name}.png"
    pix.save(str(path), "PNG")
    print(f"saved {path} {pix.width()}x{pix.height()}")

# Schedule captures after event loop starts
def capture_all():
    # Dashboard (default)
    w.go("dashboard")
    w.repaint()
    QApplication.processEvents()
    grab("01-dashboard")
    # ShellWatch
    w.go("shellwatch")
    w.repaint(); QApplication.processEvents()
    grab("02-shellwatch")
    # Rescue
    w.go("rescue")
    w.repaint(); QApplication.processEvents()
    grab("03-rescue")
    # AI
    w.go("ai")
    w.repaint(); QApplication.processEvents()
    grab("04-ai")
    # Mascots
    w.go("mascots")
    w.repaint(); QApplication.processEvents()
    grab("05-mascots")
    # Settings
    w.go("settings")
    w.repaint(); QApplication.processEvents()
    grab("06-settings")
    # Back to dashboard for final
    w.go("dashboard")
    w.repaint(); QApplication.processEvents()
    grab("07-dashboard-final")

    # Crab Shack dialog
    dlg = CrabShackDialog(w)
    dlg.resize(760, 520)
    dlg.show()
    dlg.repaint(); QApplication.processEvents()
    pix = dlg.grab()
    pix.save(str(outdir / "08-crab-shack-welcome.png"), "PNG")
    print(f"saved 08-crab-shack-welcome")
    # pick mascot view
    dlg.idx = 1
    dlg._refresh()
    dlg.repaint(); QApplication.processEvents()
    pix = dlg.grab()
    pix.save(str(outdir / "09-crab-shack-mascot.png"), "PNG")
    print(f"saved 09-crab-shack-mascot")
    # intensity
    dlg.idx = 3
    dlg._refresh()
    dlg.repaint(); QApplication.processEvents()
    pix = dlg.grab()
    pix.save(str(outdir / "10-crab-shack-intensity.png"), "PNG")
    print(f"saved 10-crab-shack-intensity")
    # final page
    dlg.idx = 7
    dlg._refresh()
    dlg.repaint(); QApplication.processEvents()
    pix = dlg.grab()
    pix.save(str(outdir / "11-crab-shack-ready.png"), "PNG")
    print(f"saved 11-crab-shack-ready")
    dlg.close()

    print("All screenshots done")
    app.quit()

QTimer.singleShot(800, capture_all)
app.exec()
print(f"Done — check {outdir}")
for f in sorted(outdir.glob("*.png")):
    print(f, f.stat().st_size)
