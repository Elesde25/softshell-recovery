#!/usr/bin/env python3
"""Capture genuine offscreen Qt screenshots for SoftShell v0.6.11 (Job 3 verification).

Note: Offscreen renders (`QT_QPA_PLATFORM=offscreen`) verify automated rendering,
artwork alpha/legibility, multi-surface character switching, and all 12 companion
expression states. They do NOT substitute for live-host founder visual approval.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["SOFTSHELL_NO_FIRST_RUN"] = "1"
os.environ["XDG_CONFIG_HOME"] = "/tmp/softshell_m611_cap_cfg"
os.environ["XDG_DATA_HOME"] = "/tmp/softshell_m611_cap_data"

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from PIL import Image, ImageDraw
from PySide6.QtWidgets import QApplication

from intentshell.desktop.artwork import EXPRESSION_STATES
from intentshell.desktop.qt_app import MainWindow
from intentshell.desktop.qt_companion import QtCompanionWindow
from intentshell.desktop.qt_crabshack import CrabShackDialog


def build_light_dark_artwork_audit(out_path: Path) -> None:
    assets_root = REPO_ROOT / "src" / "intentshell" / "desktop" / "assets" / "mascots"
    mascots = ("sebashian", "crabigail", "shellvis", "clawrence", "shelly")
    slots = ("full.png", "portrait.png", "avatar.png", "card.png")
    cell_w, cell_h = 220, 230
    cols = len(slots) * 2  # Light + Dark pair per slot
    sheet = Image.new("RGB", (cols * cell_w + 40, len(mascots) * cell_h + 60), (24, 34, 52))
    dr = ImageDraw.Draw(sheet)
    dr.text(
        (20, 18),
        "SoftShell v0.6.11 - Extracted 20 Transparent PNGs Audit (Light #F8FAFC vs Dark #0E1626)",
        fill=(248, 250, 252),
    )
    for r, mid in enumerate(mascots):
        for s_idx, slot in enumerate(slots):
            im = Image.open(assets_root / mid / slot).convert("RGBA")
            im.thumbnail((184, 184), Image.Resampling.LANCZOS)
            for t_idx, (t_name, bg) in enumerate((("Light", (248, 250, 252)), ("Dark", (14, 22, 38)))):
                col = s_idx * 2 + t_idx
                x0 = 20 + col * cell_w
                y0 = 50 + r * cell_h
                dr.rectangle([x0 + 4, y0 + 4, x0 + cell_w - 6, y0 + cell_h - 6], fill=bg, outline=(100, 116, 139))
                px = x0 + (cell_w - im.width) // 2
                py = y0 + 26 + (cell_h - 34 - im.height) // 2
                sheet.paste(im, (px, py), im)
                fg = (15, 23, 42) if t_idx == 0 else (226, 232, 240)
                dr.text((x0 + 10, y0 + 8), f"{mid} | {slot[:-4]} ({t_name})", fill=fg)
    sheet.save(out_path, "PNG")


def grab_qimage_pil(widget, bg_rgb=(241, 245, 249)) -> Image.Image:
    pix = widget.grab()
    qimg = pix.toImage().convertToFormat(pix.toImage().Format.Format_RGBA8888)
    w, h = qimg.width(), qimg.height()
    ptr = qimg.constBits()
    raw = bytes(ptr[: qimg.sizeInBytes()])
    rgba = Image.frombytes("RGBA", (w, h), raw, "raw", "RGBA", qimg.bytesPerLine(), 1)
    canvas = Image.new("RGB", (w, h), bg_rgb)
    canvas.paste(rgba, (0, 0), rgba)
    return canvas


def main() -> None:
    for d in ("/tmp/softshell_m611_cap_cfg", "/tmp/softshell_m611_cap_data"):
        shutil.rmtree(d, ignore_errors=True)

    bundle_dir = Path("/tmp/softshell_m611_screenshots/screenshots")
    shutil.rmtree(bundle_dir.parent, ignore_errors=True)
    bundle_dir.mkdir(parents=True, exist_ok=True)
    docs_dir = REPO_ROOT / "docs" / "screenshots"
    docs_dir.mkdir(parents=True, exist_ok=True)

    # 0. Light + Dark 20-PNG audit sheet
    build_light_dark_artwork_audit(bundle_dir / "00_artwork_audit_light_and_dark.png")

    app = QApplication.instance() or QApplication(sys.argv)

    # 1. Command Center views + all 5 mascots on Dashboard
    win = MainWindow()
    win.resize(1220, 780)
    win.show()
    QApplication.processEvents()

    win.go("dashboard")
    QApplication.processEvents()
    win.grab().save(str(bundle_dir / "01_command_center_dashboard_sebashian.png"), "PNG")
    win.grab().save(str(docs_dir / "01-dashboard.png"), "PNG")

    for idx, mid in enumerate(("crabigail", "shellvis", "clawrence", "shelly"), start=2):
        win._on_mascot_change(mid)
        win.go("dashboard")
        win.repaint()
        QApplication.processEvents()
        win.grab().save(str(bundle_dir / f"01{chr(96 + idx)}_command_center_dashboard_{mid}.png"), "PNG")

    # Restore Sebashian and capture all panels
    win._on_mascot_change("sebashian")
    QApplication.processEvents()

    panel_targets = [
        ("mascots", "02_command_center_crab_crew.png", "05-mascots.png"),
        ("shellwatch", "03_command_center_shellwatch.png", "02-shellwatch.png"),
        ("rescue", "03b_command_center_rescue.png", "03-rescue.png"),
        ("ai", "04_command_center_ai.png", "04-ai.png"),
        ("settings", "05_command_center_settings_12_states.png", "06-settings.png"),
    ]
    for key, b_name, d_name in panel_targets:
        win.go(key)
        win.repaint()
        QApplication.processEvents()
        win.grab().save(str(bundle_dir / b_name), "PNG")
        win.grab().save(str(docs_dir / d_name), "PNG")

    win.go("dashboard")
    win.repaint()
    QApplication.processEvents()
    win.grab().save(str(docs_dir / "07-dashboard-final.png"), "PNG")

    # 2. Crab Shack Onboarding wizard views
    dlg = CrabShackDialog(win)
    dlg.resize(780, 560)
    dlg.show()
    dlg.repaint()
    QApplication.processEvents()
    dlg.grab().save(str(bundle_dir / "06_onboarding_step1_welcome.png"), "PNG")
    dlg.grab().save(str(docs_dir / "08-crab-shack-welcome.png"), "PNG")

    dlg.idx = 1
    dlg._refresh()
    dlg.repaint()
    QApplication.processEvents()
    dlg.grab().save(str(bundle_dir / "07_onboarding_step2_mascots.png"), "PNG")
    dlg.grab().save(str(docs_dir / "09-crab-shack-mascot.png"), "PNG")

    dlg._pick("mascot", "shelly")
    dlg._pick("intensity", "sweet_supportive")
    dlg.idx = 3
    dlg._refresh()
    dlg.repaint()
    QApplication.processEvents()
    dlg.grab().save(str(docs_dir / "10-crab-shack-intensity.png"), "PNG")

    dlg.idx = 6
    dlg._refresh()
    dlg.repaint()
    QApplication.processEvents()
    dlg.grab().save(str(bundle_dir / "08_onboarding_step7_companion_shelly.png"), "PNG")

    dlg.idx = 7
    dlg._refresh()
    dlg.repaint()
    QApplication.processEvents()
    dlg.grab().save(str(bundle_dir / "09_onboarding_step8_ready_shelly.png"), "PNG")
    dlg.grab().save(str(docs_dir / "11-crab-shack-ready.png"), "PNG")
    dlg.close()
    win.close()

    # 3. QtCompanionWindow: all 5 mascots strip
    mascots = ("sebashian", "crabigail", "shellvis", "clawrence", "shelly")
    comp = QtCompanionWindow(mascot="sebashian", scale=1.15, reduced_motion=False, enabled=True)
    comp.show_companion()
    QApplication.processEvents()

    mascot_cards = []
    for mid in mascots:
        comp.set_mascot(mid, announce_handoff=False)
        comp.set_state("celebrating" if mid == "shelly" else "noticing")
        comp._tick_motion()
        comp.repaint()
        QApplication.processEvents()
        mascot_cards.append((mid, grab_qimage_pil(comp, bg_rgb=(15, 23, 42))))

    cw, ch = mascot_cards[0][1].size
    strip = Image.new("RGB", (cw * 5 + 72, ch + 64), (15, 23, 42))
    sdr = ImageDraw.Draw(strip)
    sdr.text((20, 16), "QtCompanionWindow - All 5 Mascots (Offscreen Verification)", fill=(248, 250, 252))
    for i, (mid, card_im) in enumerate(mascot_cards):
        x = 12 + i * (cw + 12)
        strip.paste(card_im, (x, 48))
        sdr.text((x + 8, 32), mid, fill=(148, 163, 184))
    strip.save(bundle_dir / "10_desktop_companion_all_5_mascots.png", "PNG")

    # 4. QtCompanionWindow: Sebashian across all 12 expression states (4x3 grid)
    comp.set_mascot("sebashian", announce_handoff=False)
    seb_cells = []
    for st in EXPRESSION_STATES:
        comp.set_state(st)
        comp.artSlot.advance_phase(4)
        comp.repaint()
        QApplication.processEvents()
        seb_cells.append((st, grab_qimage_pil(comp, bg_rgb=(15, 23, 42))))

    g_cols, g_rows = 4, 3
    grid12 = Image.new("RGB", (g_cols * (cw + 16) + 24, g_rows * (ch + 36) + 56), (15, 23, 42))
    gdr = ImageDraw.Draw(grid12)
    gdr.text((20, 16), "QtCompanionWindow - Sebashian Across All 12 Documented Expression States", fill=(248, 250, 252))
    for idx, (st, cim) in enumerate(seb_cells):
        r, c = divmod(idx, g_cols)
        x = 16 + c * (cw + 16)
        y = 48 + r * (ch + 36)
        gdr.text((x + 4, y), f"{idx + 1:02d}. {st}", fill=(226, 232, 240))
        grid12.paste(cim, (x, y + 18))
    grid12.save(bundle_dir / "11_companion_sebashian_all_12_states.png", "PNG")

    # 5. Full 5 mascots x 12 expression states stage matrix (60 distinct procedural state renders)
    stg_w, stg_h = comp.artSlot.width(), comp.artSlot.height()
    matrix = Image.new("RGB", (12 * (stg_w + 8) + 120, 5 * (stg_h + 26) + 64), (15, 23, 42))
    mdr = ImageDraw.Draw(matrix)
    mdr.text(
        (20, 14),
        "SoftShell v0.6.11 - Complete 5 Mascots x 12 Expression States Stage Matrix (Procedural Pose + Prop Overlays)",
        fill=(248, 250, 252),
    )
    for c_idx, st in enumerate(EXPRESSION_STATES):
        x = 110 + c_idx * (stg_w + 8)
        mdr.text((x + 4, 40), st[:13], fill=(148, 163, 184))
    for r_idx, mid in enumerate(mascots):
        comp.set_mascot(mid, announce_handoff=False)
        y = 60 + r_idx * (stg_h + 26)
        mdr.text((16, y + stg_h // 2 - 6), mid.upper(), fill=(248, 250, 252))
        for c_idx, st in enumerate(EXPRESSION_STATES):
            comp.set_state(st)
            comp.artSlot.advance_phase(4)
            comp.repaint()
            QApplication.processEvents()
            stg_im = grab_qimage_pil(comp.artSlot, bg_rgb=(24, 36, 56))
            x = 110 + c_idx * (stg_w + 8)
            matrix.paste(stg_im, (x, y))
    matrix.save(bundle_dir / "12_companion_5x12_all_60_mascot_states_matrix.png", "PNG")
    comp.shutdown()

    # 6. Neutral missing/corrupt-artwork fallback verification render (zero fake initials, zero emoji)
    empty_art = Path("/tmp/softshell_m611_empty_art")
    shutil.rmtree(empty_art, ignore_errors=True)
    (empty_art / "sebashian").mkdir(parents=True, exist_ok=True)
    (empty_art / "sebashian" / "full.png").write_bytes(b"corrupt")
    os.environ["SOFTSHELL_ARTWORK_DIR"] = str(empty_art)
    os.environ["SOFTSHELL_PLAIN_UI"] = "1"
    try:
        fb_comp = QtCompanionWindow(mascot="sebashian", scale=1.2, enabled=True, persist_config=False)
        fb_comp.show_companion()
        fb_comp.set_state("investigating", "Safe neutral fallback when artwork is unavailable.")
        fb_comp.repaint()
        QApplication.processEvents()
        fb_im = grab_qimage_pil(fb_comp, bg_rgb=(15, 23, 42))
        fb_im.save(bundle_dir / "13_companion_neutral_fallback_no_initials.png", "PNG")
        fb_comp.shutdown()
    finally:
        os.environ.pop("SOFTSHELL_ARTWORK_DIR", None)
        os.environ.pop("SOFTSHELL_PLAIN_UI", None)

    print(f"Captured {len(list(bundle_dir.glob('*.png')))} screenshots in {bundle_dir}:")
    for p in sorted(bundle_dir.glob("*.png")):
        print(f"  - {p.name} ({p.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
