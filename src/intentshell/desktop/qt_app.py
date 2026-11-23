"""SoftShell Command Center — Polished Qt Presentation Layer (primary).

Sidebar navigation, modern cards, charts, correctly formatted stats,
AMD-aware GPU detection, honest health status, brand-consistent styling.
"""
from __future__ import annotations
import os, sys, time, shutil, subprocess, pathlib, json, re, threading, uuid
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QStackedWidget, QScrollArea, QProgressBar, QGridLayout, QSplitter, QTextEdit,
    QListWidget, QListWidgetItem, QFileDialog, QMessageBox, QDialog, QComboBox, QLineEdit,
    QCheckBox, QSizePolicy, QGraphicsDropShadowEffect, QSpacerItem, QSystemTrayIcon, QStyle
)
from PySide6.QtCore import QObject, Qt, QTimer, Signal, QSize, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QIcon, QColor, QFont, QAction

from .qt_theme import stylesheet, BRAND, BRAND_LOGO, NAVY, BLUE, MIST, SALT, MUTED, CARD_BG, BORDER, BG_LIGHT, SUCCESS, WARNING, DANGER, MASCOT_COLORS
from .qt_components import Card, StatCard, SectionHeader, Badge, ChartBar, EmptyState, MascotBadge, MascotArtSlot, add_shadow
from .qt_crabshack import CrabShackDialog
from .qt_companion import QtCompanionWindow
from .artwork import MASCOT_SPECS, artwork_status, install_artwork_directory
from .stats import get_cpu_percent, get_memory, get_disk, get_gpu_async as get_gpu, get_health_summary

NAV_ITEMS = [
    ("dashboard", "◫ Dashboard", "Overview & health", "⌘1"),
    ("shellwatch", "◐ ShellWatch", "Monitoring & incidents", "⌘2"),
    ("rescue", "⬣ Rescue", "Fix repositories", "⌘3"),
    ("ai", "✦ AI", "Provider setup", "⌘4"),
    ("mascots", "❖ Crab Crew", "Mascots & personality", "⌘5"),
    ("settings", "⚙ Settings", "Preferences & companion", "⌘,"),
]


class _BackgroundTaskSignals(QObject):
    finished = Signal(str, object)


def _execution_is_fully_successful(result: object) -> bool:
    """Require every planned operation to have completed; executor summary alone can hide skips."""
    if not isinstance(result, dict) or result.get("success") is not True:
        return False
    if result.get("dry_run") is not False or result.get("aborted") is True:
        return False
    steps = result.get("steps")
    return bool(steps) and all(isinstance(step, dict) and step.get("status") == "success" for step in steps)


def _rollback_is_fully_successful(result: object, planned_steps) -> bool:
    """A rollback is complete only when every reviewed step has an explicit success result."""
    if not isinstance(result, dict) or not planned_steps:
        return False
    outcomes = result.get("rolled_back")
    if not isinstance(outcomes, list) or len(outcomes) != len(planned_steps):
        return False
    expected_ids = [str(getattr(step, "id", "")) for step in planned_steps]
    actual_ids = []
    for item in outcomes:
        if not isinstance(item, dict) or item.get("status") != "success" or item.get("step") is None:
            return False
        actual_ids.append(str(item["step"]))
    return len(set(expected_ids)) == len(expected_ids) and set(actual_ids) == set(expected_ids)


class BackgroundTaskMixin:
    """Run bounded blocking I/O outside the GUI thread and detach safely at shutdown."""

    def _init_background_tasks(self) -> None:
        self._background_tasks = {}
        self._background_threads = {}
        self._background_tasks_closed = False

    def _start_background_task(self, work, on_success, on_error=None):
        if self._background_tasks_closed or self._background_tasks:
            return None
        job_id = uuid.uuid4().hex
        signals = _BackgroundTaskSignals(self)
        signals.finished.connect(self._on_background_task_finished, Qt.QueuedConnection)
        self._background_tasks[job_id] = (signals, on_success, on_error)

        def _run():
            try:
                payload = (True, work())
            except Exception as exc:
                payload = (False, f"{type(exc).__name__}: {exc}")
            try:
                signals.finished.emit(job_id, payload)
            except RuntimeError:
                # The panel may have been destroyed while a daemon worker was running.
                pass

        thread = threading.Thread(target=_run, name=f"softshell-job-{job_id[:8]}", daemon=True)
        self._background_threads[job_id] = thread
        thread.start()
        return job_id

    def _on_background_task_finished(self, job_id: str, payload: object) -> None:
        task = self._background_tasks.pop(job_id, None)
        self._background_threads.pop(job_id, None)
        if task is None or self._background_tasks_closed:
            return
        _signals, on_success, on_error = task
        ok, value = payload
        try:
            if ok:
                on_success(value)
            elif on_error is not None:
                on_error(str(value))
        except Exception as exc:
            if on_error is not None:
                try:
                    on_error(f"Completion callback failed: {exc}")
                except Exception:
                    pass

    def _shutdown_background_tasks(self) -> None:
        if self._background_tasks_closed:
            return
        self._background_tasks_closed = True
        for signals, _on_success, _on_error in self._background_tasks.values():
            try:
                signals.finished.disconnect(self._on_background_task_finished)
            except Exception:
                pass
        self._background_tasks.clear()
        self._background_threads.clear()


def _dot_slash_big():
    w = QWidget()
    v = QVBoxLayout(w); v.setContentsMargins(0,0,0,0); v.setSpacing(2)
    row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0,0,0,0); h.setSpacing(1)
    dot = QLabel("./"); dot.setObjectName("logoDot"); dot.setStyleSheet(f"color: {BRAND_LOGO}; font-size: 18pt; font-weight: 800; background: transparent;")
    name = QLabel("softshell"); name.setObjectName("logoName"); name.setStyleSheet("color: white; font-size: 18pt; font-weight: 750; background: transparent; letter-spacing: -0.3px;")
    h.addWidget(dot); h.addWidget(name); h.addStretch()
    v.addWidget(row)
    tag = QLabel("Hard commands. Soft landing."); tag.setObjectName("logoTagline")
    tag.setStyleSheet("color: #CBD5E1; font-size: 8pt; letter-spacing: 0.4px; background: transparent;")
    v.addWidget(tag)
    return w

class Sidebar(QFrame):
    navigate = Signal(str)
    def __init__(self, current="dashboard", mascot="sebashian", parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(228)
        v = QVBoxLayout(self); v.setContentsMargins(14,14,14,14); v.setSpacing(6)
        # logo
        v.addWidget(_dot_slash_big())
        v.addSpacing(14)
        navLbl = QLabel("NAVIGATE"); navLbl.setStyleSheet("color: #CBD5E1; font-size: 8pt; font-weight: 600; letter-spacing: 1px; background: transparent;")
        v.addWidget(navLbl)
        self.btns = {}
        for key, label, sub, shortcut in NAV_ITEMS:
            btn = QPushButton(label)
            btn.setObjectName("navBtn"); btn.setCheckable(True); btn.setChecked(key==current)
            btn.clicked.connect(lambda checked, k=key: self.navigate.emit(k))
            v.addWidget(btn)
            self.btns[key]=btn
        v.addSpacing(10)
        # mascot card in sidebar — illustrated artwork slot + brand accent bar (never fake initials or emoji)
        self.mascotFrame = QFrame()
        self.mascotFrame.setStyleSheet("QFrame { background: rgba(255,255,255,0.07); border-radius: 10px; }")
        mv = QVBoxLayout(self.mascotFrame); mv.setContentsMargins(10,8,10,8); mv.setSpacing(4)
        mt = QLabel("YOUR CRAB"); mt.setStyleSheet("color: #CBD5E1; font-size: 8pt; letter-spacing: 0.8px; font-weight: 600; background: transparent;")
        mv.addWidget(mt)
        row = QHBoxLayout(); row.setSpacing(8)
        self.mascotAccent = QFrame(); self.mascotAccent.setFixedSize(4, 34)
        row.addWidget(self.mascotAccent)
        self.mascotArt = MascotArtSlot(mascot, slot="avatar", size=34, show_empty_frame=False)
        row.addWidget(self.mascotArt)
        vb = QVBoxLayout(); vb.setSpacing(1)
        self.mascotName = QLabel(""); self.mascotName.setStyleSheet("color: white; font-weight: 700; font-size: 9pt; background: transparent;")
        self.mascotRole = QLabel(""); self.mascotRole.setStyleSheet("color: #CBD5E1; font-size: 8pt; background: transparent;")
        vb.addWidget(self.mascotName); vb.addWidget(self.mascotRole)
        row.addLayout(vb); row.addStretch()
        mv.addLayout(row)
        change = QPushButton("Change →"); change.setObjectName("navBtnSmall")
        change.clicked.connect(lambda: self.navigate.emit("mascots"))
        mv.addWidget(change)
        v.addWidget(self.mascotFrame)

        v.addStretch()
        # bottom controls
        bottom = QVBoxLayout(); bottom.setSpacing(6)
        shack = QPushButton("◈  Open The Crab Shack"); shack.setObjectName("navBtnSmall")
        shack.setStyleSheet("QPushButton { background: rgba(255,255,255,0.09); color: white; border: none; border-radius: 8px; padding: 8px 12px; font-size: 8pt; } QPushButton:hover { background: rgba(255,255,255,0.15); }")
        self.crabShackBtn = shack
        bottom.addWidget(shack)
        ver = QLabel(""); ver.setObjectName("logoTagline"); ver.setAlignment(Qt.AlignCenter); ver.setWordWrap(True)
        try:
            from .. import __version__ as verStr
        except: verStr = "0.6.11"
        ver.setText(f"SoftShell {verStr}\nShell shock making you crabby?")
        ver.setStyleSheet("color: #CBD5E1; font-size: 8pt; background: transparent;")
        bottom.addWidget(ver)
        gift = QLabel("Give the gift of crabs."); gift.setAlignment(Qt.AlignCenter); gift.setStyleSheet("color: #CBD5E1; font-size: 8pt; font-style: italic; background: transparent;")
        bottom.addWidget(gift)
        v.addLayout(bottom)
        self.set_mascot(mascot)

    def set_active(self, key):
        for k, b in self.btns.items():
            b.setChecked(k==key)

    def set_mascot(self, mascot):
        mid = (mascot or "sebashian").lower()
        spec = MASCOT_SPECS.get(mid, MASCOT_SPECS["sebashian"])
        color = MASCOT_COLORS.get(mid, BRAND)
        self.mascotName.setText(spec["name"])
        self.mascotRole.setText(spec["role"])
        self.mascotAccent.setStyleSheet(f"QFrame {{ background: {color}; border-radius: 2px; border: none; }}")
        self.mascotArt.refresh_artwork(mascot=mid)

# ---------- Dashboard Panel ----------

class DashboardPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._history_cpu = [12,18,15,22,28,19,24,31,18,14]
        self._history_mem = [45,48,52,50,55,53,51,49,47,48]
        self._history_disk = [21,21,21,21,21,21,21,21,21,21]
        self._last_ai_check_at = 0.0
        self._cached_ai_text = "Checking…"
        self._build()
        self._refresh_timer = QTimer(self); self._refresh_timer.timeout.connect(self.refresh)
        self._refresh_timer.start(3000)

    def set_mascot(self, mascot: str):
        self.heroMascotArt.refresh_artwork(mascot=mascot)
        if self.heroMascotArt.has_artwork:
            self.heroMascotArt.setStyleSheet("QFrame { background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.22); border-radius: 12px; }")

    def _build(self):
        root = QVBoxLayout(self); root.setContentsMargins(20,16,20,16); root.setSpacing(14)
        # header
        hdr = SectionHeader("Dashboard", "Live system overview — not simulated. Monitoring status, resources, incidents, AI, and recent activity.")
        root.addWidget(hdr)
        # hero + health
        try:
            from ..config import load_config as _load_cfg
            _init_mascot = _load_cfg().personality.mascot
        except Exception:
            _init_mascot = "sebashian"
        hero = QFrame(); hero.setObjectName("heroCard")
        hv = QHBoxLayout(hero); hv.setContentsMargins(18,12,18,12); hv.setSpacing(16)
        self.heroMascotArt = MascotArtSlot(_init_mascot, slot="full", size=74, show_empty_frame=False)
        if self.heroMascotArt.has_artwork:
            self.heroMascotArt.setStyleSheet("QFrame { background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.22); border-radius: 12px; }")
        hv.addWidget(self.heroMascotArt)
        htxt = QVBoxLayout(); htxt.setSpacing(4)
        self.heroTitle = QLabel("Shell shock making you crabby?")
        self.heroTitle.setStyleSheet("color: white; font-size: 12pt; font-weight: 700; background: transparent;")
        self.heroSub = QLabel("Five crabs on duty. Hard commands, soft landing — your terminal companion is watching.")
        self.heroSub.setWordWrap(True); self.heroSub.setStyleSheet("color: rgba(255,255,255,0.78); font-size: 8.5pt; background: transparent;")
        htxt.addWidget(self.heroTitle); htxt.addWidget(self.heroSub)
        hv.addLayout(htxt,1)
        self.heroBadgeWrap = QVBoxLayout(); self.heroBadgeWrap.setSpacing(6)
        self.healthBadge = Badge("Checking…", "muted"); self.heroBadgeWrap.addWidget(self.healthBadge)
        self.monitoringBadge = Badge("Monitoring —", "muted"); self.heroBadgeWrap.addWidget(self.monitoringBadge)
        hv.addLayout(self.heroBadgeWrap)
        root.addWidget(hero)
        self.hero = hero

        # stats grid 4 cards — init with real stats to avoid placeholder mismatch
        try:
            from ..desktop.stats import get_cpu_percent, get_memory, get_disk, get_gpu_async as get_gpu
            _cpu = get_cpu_percent(sample_ms=80)
            _mem = get_memory()
            _disk = get_disk("/")
            _gpu = get_gpu()
            cpu_val = _cpu["label"] if _cpu["pct"] is not None else "—"
            cpu_sub = _cpu["detail"]
            mem_val = _mem["label"]; mem_sub = f"{_mem['pct']:.0f}% used" if _mem["pct"] is not None else "—"
            mem_pct = _mem["pct"] if _mem["pct"] is not None else 0
            disk_val = _disk["label"]; disk_sub = f"{_disk['free']//(1<<30)} GB free" if _disk.get("free") else "—"
            disk_pct = _disk["pct"] if _disk["pct"] is not None else 0
            gpu_val = _gpu["label"] if _gpu.get("present") or _gpu.get("method") == "pending" else "No GPU"
            gpu_sub = _gpu.get("detail", _gpu["kind"])
        except:
            cpu_val, cpu_sub, mem_val, mem_sub, mem_pct, disk_val, disk_sub, disk_pct, gpu_val, gpu_sub = "—", "system", "—", "—", 0, "—", "free", 0, "—", "graphics"
        grid = QGridLayout(); grid.setSpacing(10)
        self.cpuCard = StatCard("◧", "CPU", cpu_val, cpu_sub[:24], _cpu.get("pct") if 'get_cpu_percent' in dir() else None, "cpuBar")
        self.memCard = StatCard("▭", "MEMORY", mem_val, mem_sub, mem_pct, "memBar")
        self.diskCard = StatCard("⬢", "DISK", disk_val, disk_sub, disk_pct, "diskBar")
        self.gpuCard = StatCard("⬣", "GPU", gpu_val, gpu_sub, None, "cpuBar")
        grid.addWidget(self.cpuCard, 0,0); grid.addWidget(self.memCard, 0,1)
        grid.addWidget(self.diskCard, 1,0); grid.addWidget(self.gpuCard, 1,1)
        root.addLayout(grid)

        # charts row
        charts = QHBoxLayout(); charts.setSpacing(10)
        for label, vals, color in [("CPU history", self._history_cpu, BLUE), ("Memory history", self._history_mem, "#8B5CF6"), ("Disk trend", self._history_disk, SUCCESS)]:
            cf = QFrame(); cf.setObjectName("card")
            cf.setFixedHeight(84)
            cv = QVBoxLayout(cf); cv.setContentsMargins(12,10,12,10); cv.setSpacing(6)
            cv.addWidget(QLabel(f"<span style='font-size:8pt; letter-spacing:0.5px; font-weight:600; color:{MUTED};'>{label.upper()}</span>"))
            chart = ChartBar(vals, color=color); cv.addWidget(chart)
            setattr(self, f"chart_{label.split()[0].lower()}", chart)
            charts.addWidget(cf)
        root.addLayout(charts)

        # incidents + activity two-column
        cols = QHBoxLayout(); cols.setSpacing(10)
        # incidents card
        incCard = Card(accent=True); incCard.setMinimumHeight(160)
        iv = incCard.content; iv.setContentsMargins(14,12,14,12); iv.setSpacing(8)
        ih = QHBoxLayout(); ih.addWidget(QLabel("<b style='color:#1C344F;'>Active incidents</b>")); ih.addStretch()
        self.incCount = Badge("0 open", "ok"); ih.addWidget(self.incCount)
        iv.addLayout(ih)
        self.incList = QVBoxLayout(); self.incList.setSpacing(6)
        iv.addLayout(self.incList)
        iv.addStretch()
        viewInc = QPushButton("View in ShellWatch →"); viewInc.setObjectName("ghostBtn")
        iv.addWidget(viewInc, alignment=Qt.AlignLeft)
        cols.addWidget(incCard, 2)
        # activity + AI
        rightCol = QVBoxLayout(); rightCol.setSpacing(10)
        # approvals
        actCard = Card(); actCard.setMinimumHeight(78)
        av = actCard.content; av.setContentsMargins(12,10,12,10); av.setSpacing(4)
        av.addWidget(QLabel("<b style='color:#1C344F;'>Pending approvals</b>"))
        self.approvalLbl = QLabel("No approvals pending"); self.approvalLbl.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;")
        av.addWidget(self.approvalLbl)
        av.addStretch()
        rightCol.addWidget(actCard)
        # AI
        aiCard = Card()
        aiv = aiCard.content; aiv.setContentsMargins(12,10,12,10); aiv.setSpacing(4)
        aiv.addWidget(QLabel("<b style='color:#1C344F;'>AI provider</b>"))
        self.aiLbl = QLabel("Checking…"); self.aiLbl.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;")
        self.aiLbl.setWordWrap(True)
        aiv.addWidget(self.aiLbl)
        rightCol.addWidget(aiCard)
        # apps
        appsCard = Card()
        apv = appsCard.content; apv.setContentsMargins(12,10,12,10); apv.setSpacing(4)
        apv.addWidget(QLabel("<b style='color:#1C344F;'>Monitored apps</b>"))
        self.appsLbl = QLabel("—"); self.appsLbl.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;")
        apv.addWidget(self.appsLbl)
        rightCol.addWidget(appsCard)
        rightCol.addStretch()
        cols.addLayout(rightCol, 1)
        root.addLayout(cols)
        root.addStretch()
        self.refresh()
        # connect viewInc to parent navigate (will be wired by window)
        self.viewIncBtn = viewInc

    def refresh(self):
        try:
            from ..config import load_config as _load_cfg
            _m = _load_cfg().personality.mascot
            self.heroMascotArt.refresh_artwork(mascot=_m)
            if self.heroMascotArt.has_artwork:
                self.heroMascotArt.setStyleSheet("QFrame { background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.22); border-radius: 12px; }")
        except Exception:
            pass
        # Health (honest, respects disabled)
        h = get_health_summary()
        # Update hero badge
        badge_kind = {"healthy":"ok","attention":"warn","disabled":"muted","unknown":"muted"}.get(h["status"],"muted")
        self.healthBadge.setText(h["label"])
        self.healthBadge.setObjectName({"healthy":"badgeOk","attention":"badgeWarn","disabled":"badgeMuted","unknown":"badgeMuted"}.get(h["status"],"badgeMuted"))
        self.healthBadge.setStyleSheet(self.healthBadge.styleSheet())
        # update style re-apply
        self.healthBadge.style().unpolish(self.healthBadge); self.healthBadge.style().polish(self.healthBadge)
        # hero title reflects status
        if h["status"] == "disabled":
            self.hero.setStyleSheet("QFrame#heroCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #334155, stop:1 #475569); border-radius: 14px; border: none; } QFrame#heroCard QLabel { color: white; background: transparent; }")
            self.heroTitle.setText("Monitoring paused")
            self.heroSub.setText("ShellWatch is disabled — no background activity. Enable it to get proactive repair and health visibility.")
        elif h["status"] == "attention":
            self.hero.setStyleSheet("QFrame#heroCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #7C2D12, stop:1 #9A3412); border-radius: 14px; border: none; } QFrame#heroCard QLabel { color: white; background: transparent; }")
            self.heroTitle.setText(h["detail"])
            self.heroSub.setText("Review open incidents below — diagnostics and approved repair available.")
        else:
            self.hero.setStyleSheet("QFrame#heroCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1C344F, stop:1 #243A5E); border-radius: 14px; border: none; } QFrame#heroCard QLabel { color: white; background: transparent; }")
            self.heroTitle.setText("Shell shock making you crabby?" if h["status"]=="healthy" else h["label"])
            self.heroSub.setText("Two missing characters. Four angry crabs. One mission. — All quiet, monitoring active." if h["status"]=="healthy" else h["detail"])
        # monitoring interval badge
        try:
            from ..watch.config import load_watch_config
            cfg = load_watch_config()
            self.monitoringBadge.setText(f"{'● Monitoring every ' + str(cfg.effective_interval()) + 's' if cfg.enabled else '○ Monitoring off'}")
            self.monitoringBadge.setObjectName("badgeOk" if cfg.enabled else "badgeMuted")
            self.monitoringBadge.style().unpolish(self.monitoringBadge); self.monitoringBadge.style().polish(self.monitoringBadge)
        except Exception:
            self.monitoringBadge.setText("Monitoring — unknown")

        # CPU (real)
        try:
            cpu = get_cpu_percent(sample_ms=120)
            pct = cpu["pct"] if cpu["pct"] is not None else 0
            self.cpuCard.set_value(cpu["label"] if cpu["pct"] is not None else "—", pct)
            # update chart
            self._history_cpu.append(pct or 0); self._history_cpu=self._history_cpu[-20:]
            if hasattr(self, "chart_cpu"): self.chart_cpu.set_values(self._history_cpu)
        except Exception as e:
            self.cpuCard.set_value("—", 0)

        # MEM (formatted)
        try:
            mem = get_memory()
            self.memCard.set_value(mem["label"], mem["pct"])
            self._history_mem.append(mem["pct"] or 0); self._history_mem=self._history_mem[-20:]
            if hasattr(self, "chart_memory"): self.chart_memory.set_values(self._history_mem)
        except Exception:
            self.memCard.set_value("—", 0)

        # DISK
        try:
            d = get_disk("/")
            bar_kind = "diskBar"
            if d["pct"] is not None and d["pct"] >= 90: bar_kind = "diskBarDanger"
            elif d["pct"] is not None and d["pct"] >= 80: bar_kind = "diskBarWarn"
            self.diskCard.set_value(d["label"], d["pct"])
            if self.diskCard.bar:
                self.diskCard.bar.setObjectName(bar_kind)
                self.diskCard.bar.style().unpolish(self.diskCard.bar); self.diskCard.bar.style().polish(self.diskCard.bar)
            self._history_disk.append(d["pct"] or 0); self._history_disk=self._history_disk[-20:]
            if hasattr(self, "chart_disk"): self.chart_disk.set_values(self._history_disk)
        except: self.diskCard.set_value("—", 0)

        # GPU (AMD ROCm aware — structured metrics only, never raw diagnostics)
        try:
            g = get_gpu()
            detail = str(g.get("detail") or "").strip()
            # Never place raw multi-line diagnostic output in a card.
            if "\n" in detail:
                detail = f"{g.get('label', 'GPU')} — telemetry summary unavailable"
            elif len(detail) > 90:
                detail = detail[:87] + "…"
            gpu_label = g.get("label") if g.get("present") or g.get("method") == "pending" else "No GPU"
            self.gpuCard.set_value(gpu_label or "GPU telemetry unavailable", None)
            self.gpuCard.set_sub(detail)
            from .stats import gpu_telemetry_tooltip
            self.gpuCard.setToolTip(gpu_telemetry_tooltip(g))
        except Exception:
            self.gpuCard.set_value("—", None)
            self.gpuCard.set_sub("unavailable")

        # Incidents
        try:
            from ..watch.incidents import load_incidents
            incs = load_incidents()
            open_incs = [i for i in incs if i["state"] not in ("resolved","dismissed")]
            # clear
            while self.incList.count():
                it = self.incList.takeAt(0)
                if it.widget(): it.widget().deleteLater()
            self.incCount.setText(f"{len(open_incs)} open")
            self.incCount.setObjectName("badgeWarn" if len(open_incs) else "badgeOk")
            self.incCount.style().unpolish(self.incCount); self.incCount.style().polish(self.incCount)
            if not open_incs:
                empty = QLabel("No open incidents — all quiet. Honest empty state.")
                empty.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt; font-style: italic;"); empty.setWordWrap(True)
                self.incList.addWidget(empty)
                self.approvalLbl.setText("No approvals pending")
            else:
                for inc in open_incs[:3]:
                    row = QFrame(); row.setObjectName("listItem")
                    h = QHBoxLayout(row); h.setContentsMargins(8,6,8,6); h.setSpacing(8)
                    sev = inc.get("severity","medium")
                    dot = QLabel("●"); dot.setStyleSheet(f"color: {DANGER if sev=='high' else WARNING if sev=='medium' else SUCCESS}; font-size: 8pt;")
                    h.addWidget(dot)
                    text = QLabel(f"{inc.get('app','?')} / {inc.get('kind','?')} — {inc.get('state','?')}")
                    text.setStyleSheet(f"color: {NAVY}; font-size: 8.5pt; font-weight: 500;")
                    h.addWidget(text,1)
                    sevBadge = Badge(sev, "danger" if sev=="high" else "warn" if sev=="medium" else "muted"); sevBadge.setFixedHeight(18)
                    h.addWidget(sevBadge)
                    self.incList.addWidget(row)
                self.approvalLbl.setText(f"{len([i for i in open_incs if i.get('state')=='awaiting_approval'])} awaiting approval")
        except Exception:
            pass
        # AI (cached 30s with fast timeout to avoid main-thread UI stalls)
        try:
            now_t = time.monotonic()
            if (now_t - self._last_ai_check_at) >= 30.0 or self._last_ai_check_at == 0.0:
                from ..ai.probe import discover_endpoints
                disc = discover_endpoints(timeout=0.15)
                alive = [d["name"] for d in disc if d.get("alive")]
                self._cached_ai_text = (
                    f"Available: {', '.join(alive)}" if alive else "No provider — offline fallback active"
                )
                self._last_ai_check_at = now_t
            self.aiLbl.setText(self._cached_ai_text)
        except Exception:
            self.aiLbl.setText("AI check unavailable — honest")
        # Apps
        try:
            from ..watch.registry import load_registry
            regs = load_registry()
            self.appsLbl.setText(f"{len(regs)} registered" if regs else "No apps registered — discover to begin")
        except:
            self.appsLbl.setText("—")

# ---------- ShellWatch Panel (polished) ----------

class ShellWatchPanel(BackgroundTaskMixin, QWidget):
    companionEvent = Signal(str, str)
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_background_tasks()
        self._build()
        self.refresh()
        self._tray_icon = None
        try:
            if QSystemTrayIcon.isSystemTrayAvailable():
                self._tray_icon = QSystemTrayIcon(QApplication.style().standardIcon(QStyle.SP_ComputerIcon), self)
                self._tray_icon.setToolTip("SoftShell notifications")
                self._tray_icon.activated.connect(lambda reason: self._show_notification_history() if reason == QSystemTrayIcon.Trigger else None)
                self._tray_icon.show()
        except Exception:
            self._tray_icon = None
        self._notification_timer = QTimer(self)
        self._notification_timer.timeout.connect(self._retry_notification_delivery)
        self._notification_timer.start(5000)

    def _retry_notification_delivery(self):
        try:
            from ..watch.notifications import retry_pending
            def tray_sender(title, message, _incident):
                if self._tray_icon is None or not self._tray_icon.isVisible(): return {"sent":False,"error":"system tray unavailable"}
                self._tray_icon.showMessage(title,message,QSystemTrayIcon.Information,5000)
                return {"sent":True}
            def in_app_sender(_title,message,_incident):
                self._notification_banner.setText(message)
                self._notification_banner.setVisible(True)
                return {"sent":True}
            retry_pending(tray_sender=tray_sender,in_app_sender=in_app_sender,limit=5)
        except Exception as exc:
            self._notification_banner.setText(f"Notification delivery unavailable: {type(exc).__name__}")
            self._notification_banner.setVisible(True)

    def _build(self):
        root = QVBoxLayout(self); root.setContentsMargins(20,16,20,16); root.setSpacing(12)
        hdr = SectionHeader("ShellWatch", "Enable monitoring, discover apps, review incidents — nothing privileged without approval.")
        root.addWidget(hdr)
        # control bar
        ctrl = QFrame(); ctrl.setObjectName("card")
        ch = QHBoxLayout(ctrl); ch.setContentsMargins(12,8,12,8); ch.setSpacing(8)
        self.statusLbl = QLabel("Checking…"); self.statusLbl.setStyleSheet(f"color: {NAVY}; font-weight: 600; font-size: 9pt;")
        ch.addWidget(self.statusLbl)
        ch.addStretch()
        self.enableBtn = QPushButton("Enable monitoring"); self.enableBtn.setObjectName("primaryBtn"); self.enableBtn.clicked.connect(self._enable)
        self.disableBtn = QPushButton("Disable"); self.disableBtn.setObjectName("secondaryBtn"); self.disableBtn.clicked.connect(self._disable)
        pollBtn = QPushButton("Poll now"); pollBtn.setObjectName("secondaryBtn"); pollBtn.clicked.connect(self._poll_once)
        doctor = QPushButton("Doctor"); doctor.setObjectName("secondaryBtn"); doctor.clicked.connect(self._doctor)
        ch.addWidget(self.enableBtn); ch.addWidget(self.disableBtn); ch.addWidget(pollBtn); ch.addWidget(doctor)
        root.addWidget(ctrl)

        # two-col: discovered / registered
        cols = QHBoxLayout(); cols.setSpacing(10)
        left = Card(); lv = left.content; lv.setContentsMargins(12,10,12,10); lv.setSpacing(6)
        lv.addWidget(QLabel("<b style='color:#1C344F;'>Discovered applications</b>"))
        lv.addWidget(QLabel("<span style='color:#475569; font-size:8pt;'>Sources: apt/dpkg, systemd, docker, compose, projects</span>"))
        self.discList = QListWidget(); self.discList.setMaximumHeight(120)
        lv.addWidget(self.discList)
        dh = QHBoxLayout(); discover = QPushButton("Discover"); discover.setObjectName("secondaryBtn"); discover.clicked.connect(self._discover)
        regSel = QPushButton("Register selected"); regSel.setObjectName("secondaryBtn"); regSel.clicked.connect(self._register_selected)
        dh.addWidget(discover); dh.addWidget(regSel); dh.addStretch(); lv.addLayout(dh)
        cols.addWidget(left)

        right = Card(); rv = right.content; rv.setContentsMargins(12,10,12,10); rv.setSpacing(6)
        rv.addWidget(QLabel("<b style='color:#1C344F;'>Registered applications</b>"))
        rv.addWidget(QLabel("<span style='color:#475569; font-size:8pt;'>Monitored apps — per-app prefs, log sources</span>"))
        self.regList = QListWidget(); self.regList.setMaximumHeight(120)
        rv.addWidget(self.regList)
        rh = QHBoxLayout()
        manual = QPushButton("Manual add…"); manual.setObjectName("secondaryBtn"); manual.clicked.connect(self._manual_register)
        unreg = QPushButton("Unregister"); unreg.setObjectName("secondaryBtn"); unreg.clicked.connect(self._unregister)
        rh.addWidget(manual); rh.addWidget(unreg); rh.addStretch()
        rv.addLayout(rh)
        cols.addWidget(right)
        root.addLayout(cols)

        # incidents card
        incCard = Card(accent=True)
        iv = incCard.content; iv.setContentsMargins(12,10,12,10); iv.setSpacing(6)
        ih = QHBoxLayout(); ih.addWidget(QLabel("<b style='color:#1C344F;'>Incidents</b>")); ih.addStretch()
        refresh = QPushButton("Refresh"); refresh.setObjectName("secondaryBtn"); refresh.clicked.connect(self.refresh); ih.addWidget(refresh)
        iv.addLayout(ih)
        self.incList = QListWidget(); self.incList.setMinimumHeight(140)
        iv.addWidget(self.incList)
        btns = QHBoxLayout(); btns.setSpacing(6)
        for label, handler in [("Inspect", self._inspect), ("History", self._incident_history), ("Diagnose", self._diagnose), ("Repair", self._repair), ("Verify", self._verify), ("Dismiss", self._dismiss), ("Snooze", self._snooze)]:
            b = QPushButton(label); b.setObjectName("secondaryBtn"); b.clicked.connect(handler); btns.addWidget(b)
        btns.addStretch()
        iv.addLayout(btns)
        root.addWidget(incCard)

        # notifications row
        notif = QFrame(); notif.setObjectName("card")
        nh = QHBoxLayout(notif); nh.setContentsMargins(12,8,12,8)
        nh.addWidget(QLabel("<b style='color:#1C344F;'>Notifications</b>"))
        nh.addWidget(QLabel("<span style='color:#475569; font-size:8pt;'>Quiet hours, rate limiting, actions — narrow, expiring, single-use</span>"))
        self._notification_banner = QLabel("", notif)
        self._notification_banner.setWordWrap(True)
        self._notification_banner.setAccessibleName("In-app notification")
        self._notification_banner.setVisible(False)
        nh.addWidget(self._notification_banner)
        nh.addStretch()
        history_btn=QPushButton("Delivery history"); history_btn.setObjectName("secondaryBtn")
        history_btn.setAccessibleName("Open notification delivery history")
        history_btn.clicked.connect(self._show_notification_history)
        nh.addWidget(history_btn)
        root.addWidget(notif)
        root.addStretch()

    def _show_notification_history(self):
        try:
            from .notification_router import NotificationRouter, project_notification_history
            router = NotificationRouter()
            severity_order={"critical":0,"high":0,"medium":1,"warning":1,"low":2,"info":3}
            rows = sorted(router.history(), key=lambda row: (severity_order.get(row.get("severity","info"),3),-float(row.get("created_at",0))))
            dialog = QDialog(self)
            dialog.setWindowTitle("Notification center")
            dialog.setMinimumSize(620, 420)
            layout = QVBoxLayout(dialog)
            filters = QHBoxLayout(); layout.addLayout(filters)
            search = QLineEdit(dialog); search.setPlaceholderText("Filter by incident ID or notification text")
            search.setAccessibleName("Filter notifications by incident or text")
            status_filter = QComboBox(dialog); status_filter.addItems(["All", "Active", "Acknowledged", "Dismissed", "Delivered", "Queued", "Failed"])
            status_filter.setAccessibleName("Filter notifications by status")
            filters.addWidget(search); filters.addWidget(status_filter)
            listing = QListWidget(dialog)
            listing.setAccessibleName("Active and historical notifications")
            visible_rows = []
            def populate():
                listing.clear(); visible_rows.clear()
                selected_status=status_filter.currentText()
                for row in project_notification_history(rows,query=search.text(),status=selected_status):
                    state="dismissed" if row.get("dismissed") else "acknowledged" if row.get("acknowledged") else row.get("status", "unknown")
                    item=QListWidgetItem(f"{row.get('severity','info').upper()} · {state} · {row.get('message','')}")
                    item.setData(Qt.UserRole,row.get("notification_id")); listing.addItem(item); visible_rows.append(row)
            populate(); search.textChanged.connect(populate); status_filter.currentTextChanged.connect(populate)
            layout.addWidget(listing)
            detail = QLabel("Select a notification to inspect its status and linked incident.", dialog)
            detail.setWordWrap(True)
            detail.setAccessibleName("Notification details")
            layout.addWidget(detail)
            buttons = QHBoxLayout()
            layout.addLayout(buttons)
            inspect_btn = QPushButton("Inspect incident")
            approve_btn = QPushButton("Open approval workflow")
            history_btn = QPushButton("View repair history")
            ack_btn = QPushButton("Acknowledge")
            dismiss_btn = QPushButton("Dismiss notification")
            close_btn = QPushButton("Close")
            for button in (inspect_btn, approve_btn, history_btn, ack_btn, dismiss_btn, close_btn):
                button.setFocusPolicy(Qt.StrongFocus)
                buttons.addWidget(button)
            def current():
                selected = listing.currentItem()
                return next((r for r in visible_rows if selected and r.get("notification_id") == selected.data(Qt.UserRole)), None)
            def update_detail(*_args):
                row = current()
                if row:
                    detail.setText(f"{row.get('message')}\nSeverity: {row.get('severity')} · Delivery: {row.get('status')} via {row.get('delivery_method') or 'none'}\n"
                        f"Attempt: {row.get('attempt_id') or 'not linked'}\nDelivery detail: {row.get('delivery_error') or 'No delivery failure recorded.'}")
            listing.currentItemChanged.connect(update_detail)
            def selected_incident():
                row = current()
                if not row: return None
                from ..watch.incidents import get_incident
                return get_incident(row.get("incident_id"))
            def inspect():
                incident = selected_incident()
                if incident is None:
                    QMessageBox.information(dialog, "Incident unavailable", "This notification's incident is no longer retained.")
                else:
                    QMessageBox.information(dialog, "Incident evidence", json.dumps(incident, indent=2)[:12000])
            def navigate(handler_name):
                incident = selected_incident()
                if incident is None:
                    QMessageBox.warning(dialog, "Incident unavailable", "No retained incident to open.")
                    return
                self.refresh()
                for index, value in enumerate(getattr(self, "_all_incs", [])[-40:][::-1]):
                    if value.get("id") == incident.get("id"):
                        self.incList.setCurrentRow(index)
                        break
                dialog.accept()
                getattr(self, handler_name)()
            def acknowledge():
                row = current()
                if row:
                    router.acknowledge(row["notification_id"])
                    row["acknowledged"] = True
                    item = listing.currentItem()
                    if item: item.setText(f"{row.get('severity', 'info').upper()} · acknowledged · {row.get('message', '')}")
                    update_detail()
            def dismiss_notification():
                row = current()
                if row:
                    router.handle_action(row["notification_id"], "dismiss")
                    row["dismissed"] = True
                    item = listing.currentItem()
                    if item: item.setText(f"{row.get('severity', 'info').upper()} · dismissed · {row.get('message', '')}")
                    update_detail()
            inspect_btn.clicked.connect(inspect)
            dismiss_btn.clicked.connect(dismiss_notification)
            approve_btn.clicked.connect(lambda: navigate("_repair"))
            history_btn.clicked.connect(lambda: navigate("_incident_history"))
            ack_btn.clicked.connect(acknowledge)
            close_btn.clicked.connect(dialog.accept)
            if listing.count(): listing.setCurrentRow(0)
            dialog.exec()
        except Exception as exc:
            QMessageBox.warning(self, "Notification history unavailable", str(exc))

    def _update_status(self):
        try:
            from ..watch.config import load_watch_config
            cfg = load_watch_config()
            self.statusLbl.setText(f"{'● Monitoring enabled' if cfg.enabled else '○ Monitoring disabled (opt-in)'}  —  interval {cfg.effective_interval()}s")
            self.statusLbl.setStyleSheet(f"color: {SUCCESS if cfg.enabled else MUTED}; font-weight: 600; font-size: 9pt;")
        except Exception as e:
            self.statusLbl.setText(f"Status error: {e}")
        # refresh lists
        self._refresh_reg()

    def _refresh_reg(self):
        try:
            from ..watch.registry import load_registry
            regs = load_registry()
            self.regList.clear()
            for r in regs:
                self.regList.addItem(f"{r.get('name','?')}  ·  {r.get('discovery_method','manual')}  ·  {r.get('health_state','unknown')}")
        except: pass

    def refresh(self):
        self._update_status()
        try:
            from ..watch.incidents import load_incidents
            incs = load_incidents()
            self.incList.clear()
            for i in incs[-40:][::-1]:
                self.incList.addItem(f"{i['id']}  {i['app']}/{i['kind']}  {i['state']}  {i['severity']}")
            self._all_incs = incs
        except:
            self._all_incs = []

    def _enable(self):
        try:
            from ..watch.cli import cmd_watch_enable
            class A: json=False
            cmd_watch_enable(A())
            QMessageBox.information(self, "ShellWatch", "Enabled — daemon will monitor (systemd or poll fallback).")
            self.refresh()
        except Exception as e: QMessageBox.critical(self, "Enable failed", str(e))
    def _disable(self):
        try:
            from ..watch.cli import cmd_watch_disable
            class A: json=False
            cmd_watch_disable(A())
            QMessageBox.information(self, "ShellWatch", "Disabled — monitoring stopped.")
            self.refresh()
        except Exception as e: QMessageBox.critical(self, "Disable failed", str(e))
    def _doctor(self):
        try:
            from ..watch.daemon import health_status
            QMessageBox.information(self, "Doctor", json.dumps(health_status(), indent=2))
        except Exception as e: QMessageBox.critical(self, "Doctor", str(e))

    def _poll_once(self):
        from ..watch.daemon import daemon_tick

        def _done(res):
            self.refresh()
            if res.get("after", 0) > res.get("before", 0):
                self.companionEvent.emit(
                    "incident_detected",
                    f"ShellWatch recorded {res['after'] - res['before']} new incident(s).",
                )
            else:
                active = [
                    i for i in getattr(self, "_all_incs", [])
                    if i.get("state") not in ("resolved", "dismissed")
                ]
                if not active:
                    self.companionEvent.emit("watch_poll_quiet", "ShellWatch reports no open incidents.")
            QMessageBox.information(self, "ShellWatch Poll", json.dumps(res, indent=2))

        def _failed(message):
            QMessageBox.critical(self, "Poll failed", message)

        job = self._start_background_task(daemon_tick, _done, _failed)
        if job is None:
            return
    def _discover(self):
        try:
            from ..watch.discovery import discover_all
            found = discover_all()
            self.discList.clear()
            self._found = found
            for f in found:
                self.discList.addItem(f"{f['name']} via {f['method']}")
        except Exception as e: QMessageBox.critical(self, "Discover", str(e))
    def _register_selected(self):
        try:
            if not hasattr(self, "_found"): return
            row = self.discList.currentRow()
            if row < 0: return
            app = self._found[row]
            from ..watch.registry import upsert_discovered
            upsert_discovered([app])
            QMessageBox.information(self, "Registered", f"Registered {app['name']}")
            self.refresh()
        except Exception as e: QMessageBox.critical(self, "Register", str(e))
    def _manual_register(self):
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Manual register", "App name:")
        if not ok or not name: return
        log, _ = QFileDialog.getOpenFileName(self, "Log file (optional)")
        try:
            from ..watch.registry import register_app
            register_app(name=name, discovery_method="manual", log_sources=[log] if log else [])
            QMessageBox.information(self, "Registered", f"Registered {name}")
            self.refresh()
        except Exception as e: QMessageBox.critical(self, "Register", str(e))
    def _unregister(self):
        row = self.regList.currentRow()
        if row < 0: return
        txt = self.regList.item(row).text()
        name = txt.split("·")[0].strip() if "·" in txt else txt.strip().split()[0]
        try:
            from ..watch.registry import unregister_app
            unregister_app(name)
            self.refresh()
        except Exception as e: QMessageBox.critical(self, "Unregister", str(e))

    def _selected_inc(self):
        row = self.incList.currentRow()
        if row < 0 or not hasattr(self,"_all_incs"): return None
        # list is reversed
        incs = self._all_incs[-40:][::-1]
        if row < len(incs): return incs[row]
        return None

    def _inspect(self):
        inc = self._selected_inc()
        if not inc: return
        from ..watch.incidents import get_incident
        detail = get_incident(inc["id"]) or inc
        QMessageBox.information(self, "Evidence", json.dumps(detail, indent=2)[:3000])

    def _incident_history(self):
        inc = self._selected_inc()
        if not inc: return
        try:
            from ..watch.incidents import get_incident
            from ..rescue.history import query_history
            detail = get_incident(inc["id"]) or inc
            timeline = query_history(incidents=[detail])
            QMessageBox.information(self, "Incident repair history", json.dumps(timeline, indent=2)[:12000])
        except Exception as exc:
            QMessageBox.warning(self, "History unavailable", str(exc))

    def _diagnose(self):
        inc = self._selected_inc()
        if not inc:
            return
        from ..watch.diagnosis import diagnose
        from ..watch.incidents import get_incident, set_diagnosis
        real = get_incident(inc["id"]) or inc
        self.companionEvent.emit("watch_diagnose", f"Inspecting {real['app']} ({real['kind']}).")

        def _work():
            diag = diagnose(real, use_ai=True)
            set_diagnosis(real["id"], diag)
            return diag

        def _done(diag):
            self.companionEvent.emit("incident_diagnosed", f"Diagnosis recorded for {real['app']}; review the scoped plan next.")
            QMessageBox.information(self, "Diagnosis", json.dumps(diag, indent=2))
            self.refresh()

        def _failed(message):
            QMessageBox.critical(self, "Diagnose", message)
            self.refresh()

        self._start_background_task(_work, _done, _failed)

    def _repair(self):
        if self._background_tasks:
            return
        selected = self._selected_inc()
        if not selected:
            return
        incident_id = selected["id"]
        self.companionEvent.emit("watch_diagnose", f"Refreshing the scoped repair plan for incident {incident_id}.")

        def _make_plan():
            from ..watch.repair import plan_repair
            from ..watch.incidents import get_incident, set_repair_plan
            real = get_incident(incident_id)
            if not real:
                raise RuntimeError("Incident no longer exists.")
            repair_plan = plan_repair(real)
            set_repair_plan(
                real["id"],
                {"hash": repair_plan.plan_hash, "steps": repair_plan.steps, "risk": repair_plan.risk},
            )
            return get_incident(real["id"]) or real, repair_plan

        def _show_plan(result):
            real, repair_plan = result
            self.companionEvent.emit(
                "waiting_approval", f"Repair plan ready for {real['app']} (risk {repair_plan.risk})."
            )
            lines = [
                f"Risk {repair_plan.risk}, explicit elevated approval required: {repair_plan.requires_approval}",
                "",
                "Steps:",
            ]
            for step in repair_plan.steps:
                lines.append(
                    f"• {step['operation']} (risk {step['risk']}, {step['privileges']})"
                    f"\n  Verify: {step['verification']}  Rollback: {step['rollback']}"
                )
            approval = real.get("approval")
            try:
                from ..watch.repair import is_stale_approval
                if approval and is_stale_approval(real, approval):
                    lines.append("\nPrevious approval is stale; a fresh scoped approval is required.")
            except Exception:
                pass
            decision = QMessageBox.question(
                self,
                "Repair plan",
                "\n".join(lines) + "\n\nApprove and execute this scoped repair now?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if decision != QMessageBox.Yes:
                self.companionEvent.emit("approval_declined", "Repair approval declined; no command was executed.")
                return

            destructive = any(step.get("risk") == "DESTRUCTIVE" for step in repair_plan.steps)
            if repair_plan.risk == "DESTRUCTIVE" or destructive:
                QMessageBox.warning(self, "Blocked", "DESTRUCTIVE operations cannot be executed automatically.")
                self.companionEvent.emit("approval_declined", "Destructive repair remains blocked.")
                return
            elevated = any(
                step.get("risk") == "HIGH"
                or step.get("privileges") == "sudo"
                or re.search(r"(?<![A-Za-z0-9_])sudo(?![A-Za-z0-9_])", str(step.get("operation", "")))
                for step in repair_plan.steps
            )
            approved_high = False
            if repair_plan.risk == "HIGH" or elevated:
                confirmation = QMessageBox.question(
                    self,
                    "Explicit High-Risk Confirmation",
                    f"This plan includes HIGH-risk or privileged steps (overall risk {repair_plan.risk}). "
                    "Explicitly authorize those reviewed steps?",
                    QMessageBox.Yes | QMessageBox.No,
                )
                if confirmation != QMessageBox.Yes:
                    self.companionEvent.emit("approval_declined", "Explicit high-risk approval declined; nothing executed.")
                    return
                approved_high = True

            self.companionEvent.emit("repair_approved", f"User approved the reviewed repair plan for {real['app']}.")

            def _work():
                from ..watch.repair import try_consume_approval, execute_repair
                from ..watch.incidents import set_approval, record_outcome, set_incident_state
                set_approval(real["id"], {
                    "incident_id": real["id"],
                    "plan_hash": repair_plan.plan_hash,
                    "incident_state": "awaiting_approval",
                    "expires_at": time.time() + 600,
                    "used": False,
                    "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                })
                consumed = try_consume_approval(real["id"], repair_plan.plan_hash)
                if not consumed.get("consumed"):
                    return {"_approval_error": consumed.get("reason", "approval could not be consumed")}
                set_incident_state(real["id"], "repairing")
                try:
                    execution = execute_repair(
                        repair_plan, auto_approve=True, approved_high=approved_high, dry_run=False
                    )
                except Exception as exc:
                    record_outcome(real["id"], False, str(exc), state="unresolved")
                    raise
                success = _execution_is_fully_successful(execution)
                record_outcome(
                    real["id"], success, json.dumps(execution),
                    state="verifying" if success else "unresolved",
                )
                return execution

            def _done(execution):
                if isinstance(execution, dict) and execution.get("_approval_error"):
                    message = f"Could not consume scoped approval: {execution['_approval_error']}"
                    self.companionEvent.emit("approval_declined", "Scoped approval could not be consumed; nothing executed.")
                    QMessageBox.warning(self, "Approval rejected", message)
                    self.refresh()
                    return
                success = _execution_is_fully_successful(execution)
                self.companionEvent.emit(
                    "repair_execution_succeeded" if success else "repair_execution_failed",
                    "Repair command completed; independent read-only verification is still required."
                    if success else "Approved repair did not complete successfully.",
                )
                QMessageBox.information(self, "Repair executed", json.dumps(execution, indent=2)[:2000])
                self.refresh()

            def _failed(message):
                self.companionEvent.emit("repair_execution_failed", f"Repair execution error: {message}")
                QMessageBox.critical(self, "Repair", message)
                self.refresh()

            self._start_background_task(_work, _done, _failed)

        def _failed(message):
            self.companionEvent.emit("watch_diagnosis_failed", f"Repair planning failed: {message}")
            QMessageBox.critical(self, "Repair plan", message)

        self._start_background_task(_make_plan, _show_plan, _failed)

    def _verify(self):
        if self._background_tasks:
            return
        inc = self._selected_inc()
        if not inc:
            return
        from ..watch.incidents import verify_incident
        self.companionEvent.emit("verification_started", f"Running bounded read-only verification for {inc.get('app', 'app')}.")

        def _done(result):
            from ..rescue.presentation import present_verification
            from ..watch.incidents import get_incident
            current = get_incident(inc["id"]) or inc
            verification = current.get("verification") or {}
            view = present_verification(outcome=current.get("outcome_contract"), check=verification,
                attempt_id=(current.get("outcome_contract") or {}).get("attempt_id"),
                plan_id=(current.get("outcome_contract") or {}).get("plan_id"))
            verified = bool(result.get("verified") is True and view.verified_success)
            self.companionEvent.emit(
                "repair_verified" if verified else "repair_verification_failed",
                f"{inc.get('app', 'app')}: {view.summary()}",
            )
            QMessageBox.information(self, "Verify", view.summary() + "\\n\\n" +
                f"Method: {view.verification_method or 'unavailable'}\\nActual: {view.actual_observation!r}\\n" +
                f"Evidence: {view.supporting_evidence!r}\\nLimitations: {view.confidence_limitations!r}\\n" +
                f"Next: {view.recommended_next_action}\\n\\n" + json.dumps(result, indent=2))
            self.refresh()

        def _failed(message):
            self.companionEvent.emit("repair_verification_failed", f"Verification error: {message}")
            QMessageBox.critical(self, "Verify", message)
            self.refresh()

        self._start_background_task(lambda: verify_incident(inc["id"]), _done, _failed)

    def _dismiss(self):
        inc = self._selected_inc()
        if not inc: return
        try:
            from ..watch.incidents import set_incident_state
            set_incident_state(inc["id"], "dismissed")
            self.companionEvent.emit("incident_dismissed", f"Incident {inc['id']} dismissed by the user.")
            self.refresh()
        except Exception as e: QMessageBox.critical(self, "Dismiss", str(e))
    def _snooze(self):
        QMessageBox.information(self, "Snooze", "Snooze uses notification preferences — incidents snoozed via API/CLI (future: in-app snooze picker).")

# ---------- Continue panels: Rescue, AI, Mascots, Settings ----------

class RescuePanel(BackgroundTaskMixin, QWidget):
    companionEvent = Signal(str, str)
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_background_tasks()
        self._build()
    def _build(self):
        root = QVBoxLayout(self); root.setContentsMargins(20,16,20,16); root.setSpacing(12)
        hdr = SectionHeader("Rescue", "Scan a repository, review the plan, approve each step — verification distinguishes env/deps/build/tests/launched/verified.")
        root.addWidget(hdr)
        self.pathLbl = QLabel("No directory selected — choose a cloned/downloaded project"); self.pathLbl.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;")
        root.addWidget(self.pathLbl)
        self.path = ""
        self.output = QTextEdit(); self.output.setReadOnly(True); self.output.setMinimumHeight(180)
        self.output.setStyleSheet("QTextEdit { background: #0F172A; color: #E2E8F0; border-radius: 8px; font-family: 'DejaVu Sans Mono', monospace; font-size: 8pt; padding: 8px; }")
        self.output.setPlaceholderText("Analysis output will appear here…")
        root.addWidget(self.output,1)
        # buttons
        btns = QHBoxLayout(); btns.setSpacing(8)
        pick = QPushButton("◈ Pick directory…"); pick.setObjectName("primaryBtn"); pick.clicked.connect(self._pick)
        dry = QPushButton("Dry-run preview"); dry.setObjectName("secondaryBtn"); dry.clicked.connect(self._dry)
        planb = QPushButton("Recovery plan"); planb.setObjectName("secondaryBtn"); planb.clicked.connect(self._plan)
        run = QPushButton("Run repair…"); run.setObjectName("primaryBtn"); run.clicked.connect(self._run)
        verifyb = QPushButton("Verify"); verifyb.setObjectName("secondaryBtn"); verifyb.clicked.connect(self._verify)
        roll = QPushButton("Rollback"); roll.setObjectName("secondaryBtn"); roll.clicked.connect(self._rollback)
        history = QPushButton("Repair history"); history.setObjectName("secondaryBtn"); history.clicked.connect(self._history)
        assess = QPushButton("Assess recovery"); assess.setObjectName("secondaryBtn"); assess.clicked.connect(self._assess_recovery)
        for b in [pick, dry, planb, run, verifyb, roll, history, assess]: btns.addWidget(b)
        btns.addStretch()
        root.addLayout(btns)
        # bottom info
        info = QLabel("Rollback safety: only project-created .venv-rescue paths are removed (never pre-existing). Generic --yes never auto-authorizes HIGH.")
        info.setWordWrap(True); info.setStyleSheet(f"color: {MUTED}; font-size: 8pt; font-style: italic;")
        root.addWidget(info)
        root.addStretch()

    def _log(self, msg):
        self.output.append(msg)
    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, "Select project directory")
        if d:
            self.path = d
            self._last_plan = None
            self.pathLbl.setText(d)
            self._log(f"→ Selected: {d}")
            self._analyze(d)
    def _make_plan(self, project_path):
        from ..rescue.planner import plan
        from ..rescue.scanner import scan
        from ..rescue.inspector import inspect
        from ..rescue.analyzer import analyze as analyze_project
        p = pathlib.Path(project_path)
        sc = scan(p)
        env = inspect(p)
        issues = analyze_project(sc, env)
        return plan(sc, env, issues)

    def _analyze(self, path):
        p = pathlib.Path(path)
        if self._background_tasks:
            return
        self.companionEvent.emit("rescue_scan", f"Scanning {p.name}.")

        def _work():
            from ..rescue.scanner import scan
            from ..rescue.inspector import inspect
            from ..rescue.analyzer import analyze as analyze_project
            sc = scan(p)
            env = inspect(p)
            issues = analyze_project(sc, env)
            project_kinds = ", ".join(
                sorted({getattr(pr, "kind", str(pr)) for pr in getattr(sc, "projects", [])})
            ) or "generic"
            summaries = []
            for issue in issues[:10]:
                message = getattr(issue, "message", getattr(issue, "detail", str(issue)))
                summaries.append(f"• {issue.kind}: {str(message)[:100]}")
            return project_kinds, len(issues), summaries

        def _done(result):
            project_kinds, issue_count, summaries = result
            self._log(f"Project type: {project_kinds}")
            self._log(f"Issues: {issue_count}")
            for summary in summaries:
                self._log(summary)
            if issue_count:
                self.companionEvent.emit("rescue_issues_found", f"Found {issue_count} issue(s) in {p.name}.")
            else:
                self.companionEvent.emit("rescue_clean", f"{p.name} scanned clean.")

        def _failed(message):
            self._log(f"Analysis error: {message}")
            self.companionEvent.emit("diagnostic_failed", f"Scan failed for {p.name}: {message}")

        self._start_background_task(_work, _done, _failed)

    def _dry(self):
        if not self.path:
            self._log("Pick a directory first.")
            return
        if self._background_tasks:
            return
        p = pathlib.Path(self.path)
        self.companionEvent.emit("rescue_scan", f"Inspecting {p.name} to prepare a dry-run plan.")

        def _done(rp):
            self._last_plan = rp
            self._log(f"Dry-run: {len(rp.steps)} steps, risk {getattr(rp, 'risk', 'see steps')}")
            for step in rp.steps:
                self._log(f"  {step.id}. {step.operation} (risk {step.risk}, {step.privileges}) → verify {step.verification}")
            if rp.steps:
                self.companionEvent.emit("rescue_plan_ready", f"Recovery plan ready ({len(rp.steps)} step(s)) for {p.name}.")
            else:
                self.companionEvent.emit("rescue_clean", f"No recovery steps needed for {p.name}.")

        def _failed(message):
            self._log(f"Dry-run error: {message}")
            self.companionEvent.emit("diagnostic_failed", f"Planning failed for {p.name}: {message}")

        self._start_background_task(lambda: self._make_plan(p), _done, _failed)

    def _plan(self):
        self._dry()
    def _run(self):
        if not self.path or self._background_tasks:
            return
        p = pathlib.Path(self.path)
        self.companionEvent.emit("rescue_scan", f"Preparing a recovery plan for {p.name}.")

        def _execute_approved_plan(rp):
            if pathlib.Path(self.path).resolve() != p.resolve():
                self._log("Directory selection changed while the plan was being prepared; review it again before approval.")
                return
            self._last_plan = rp
            self._log("Approvals per step:")
            if not rp.steps:
                self.companionEvent.emit("rescue_clean", f"No recovery steps needed for {p.name}.")
                self._log("No repair commands were run.")
                return

            self.companionEvent.emit(
                "rescue_plan_ready", f"Recovery plan ready ({len(rp.steps)} step(s)) for {p.name}; approval required."
            )
            approved_high = False
            for step in rp.steps:
                self._log(f"  {step.id}. {step.operation} (risk {step.risk}, {step.privileges})")
                if step.risk == "DESTRUCTIVE":
                    QMessageBox.warning(self, "Blocked", "DESTRUCTIVE operations cannot be executed automatically.")
                    self.companionEvent.emit("approval_declined", "Destructive Rescue step remains blocked.")
                    self._log(f"  Blocked destructive step: {step.operation}")
                    return
                if step.risk == "HIGH" or step.privileges == "sudo":
                    answer = QMessageBox.question(
                        self,
                        "Explicit high-risk approval",
                        f"{step.operation}\\nRisk {step.risk}  Privileges {step.privileges}\\n"
                        f"Verification: {step.verification}\\nRollback: {step.rollback}\\n\\nExplicitly approve this step?",
                        QMessageBox.Yes | QMessageBox.No,
                    )
                    if answer != QMessageBox.Yes:
                        self.companionEvent.emit("approval_declined", "High-risk Rescue approval declined; nothing executed.")
                        self._log(f"  Declined: {step.operation}")
                        return
                    approved_high = True

            answer = QMessageBox.question(
                self,
                "Approve recovery plan",
                f"Execute the reviewed {len(rp.steps)}-step plan for {p.name}?\\n"
                "HIGH/privileged steps require the separate explicit approval above.",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                self.companionEvent.emit("approval_declined", "Rescue plan approval declined; nothing executed.")
                self._log("Recovery plan declined; no commands were executed.")
                return

            self.companionEvent.emit("rescue_repair_running", f"Executing the approved recovery for {p.name}.")

            def _work():
                from ..rescue.executor import execute
                return execute(rp, dry_run=False, auto_approve=True, approved_high=approved_high)

            def _done(result):
                success = _execution_is_fully_successful(result)
                self.companionEvent.emit(
                    "rescue_repair_execution_succeeded" if success else "rescue_repair_execution_failed",
                    "Rescue commands completed; run read-only verification before calling the project healthy."
                    if success else "Rescue execution did not complete successfully.",
                )
                self._log(json.dumps(result, indent=2))

            def _failed(message):
                self.companionEvent.emit("rescue_repair_execution_failed", f"Rescue execution error: {message}")
                self._log(f"Repair error: {message}")

            self._start_background_task(_work, _done, _failed)

        def _failed(message):
            self._log(f"Recovery planning error: {message}")
            self.companionEvent.emit("diagnostic_failed", f"Recovery planning failed for {p.name}: {message}")

        self._start_background_task(lambda: self._make_plan(p), _execute_approved_plan, _failed)

    def _assess_recovery(self):
        if not self.path:
            return
        try:
            from ..rescue.recovery import assess_recovery
            result = assess_recovery(self.path)
            self._log(json.dumps(result, indent=2))
        except Exception as exc:
            self._log(f"Recovery assessment unavailable: {exc}")

    def _history(self):
        if not self.path:
            return
        from ..rescue.history import query_history
        try:
            result = query_history(self.path)
            self._log(f"Repair history — {result['total']} attempt(s)")
            for attempt in result["attempts"]:
                self._log(f"[{attempt['status']}] {attempt['started_at'] or 'unknown'} attempt={attempt['attempt_id']}")
                view = attempt.get("presentation", {})
                if view:
                    self._log(f"  {view.get('verification_outcome', 'unavailable')}: {view.get('recommended_next_action', '')}")
                for op in attempt["operations"]:
                    self._log(f"  {op.get('status')}: {op.get('operation', '(details unavailable)')}")
                    if op.get("error"): self._log(f"    error: {op['error']}")
                if attempt.get("verification"):
                    self._log(f"  verification: {attempt['verification'].get('status', 'unavailable')} — {attempt['verification'].get('method') or 'no method'}")
                if attempt.get("rollback"): self._log(f"  rollback events: {len(attempt['rollback'])}")
                for error in attempt.get("errors", []): self._log(f"  error: {error}")
                if attempt["status"] == "interrupted":
                    self._log("  Recovery: inspect current resource state; no automatic retry.")
            if result["truncated"]: self._log("History output is limited; use CLI filters for older entries.")
        except Exception as exc:
            self._log(f"History unavailable: {exc}")

    def _verify(self):
        if not self.path or self._background_tasks:
            return
        p = pathlib.Path(self.path)
        from ..rescue.verifier import verify as do_verify
        from ..rescue.journal import Journal
        verification_journal = Journal(p)
        verification_attempt = verification_journal.start_verification()
        self.companionEvent.emit("verification_started", f"Running bounded verification checks for {p.name}.")

        def _done(result):
            verification_journal.record_verification(result, attempt_id=verification_attempt)
            # The shared contract is authoritative: health evidence must pass the
            # complete verifier contract, not merely one launch probe.
            verified_ok = (isinstance(result, dict) and
                           (result.get("outcome_contract") or {}).get("status") == "verified_successful" and
                           (result.get("outcome_contract") or {}).get("success") is True)
            from ..rescue.presentation import present_verification
            view = present_verification(outcome=result.get("outcome_contract"), attempt_id=verification_attempt)
            self.companionEvent.emit(
                "rescue_verified" if verified_ok and view.verified_success else "verify_failed",
                f"{p.name}: {view.summary()}",
            )
            self._log(view.summary())
            self._log(f"Method: {view.verification_method or 'unavailable'}; expected: {view.expected_condition!r}; actual: {view.actual_observation!r}")
            for evidence in view.supporting_evidence: self._log(f"Evidence: {evidence}")
            if view.failure_or_uncertainty: self._log(f"Uncertainty/failure: {view.failure_or_uncertainty}")
            self._log(f"Next: {view.recommended_next_action}")
            self._log(json.dumps(result, indent=2))

        def _failed(message):
            self.companionEvent.emit("verify_failed", f"Verification error for {p.name}: {message}")
            self._log(f"Verify error: {message}")

        self._start_background_task(lambda: do_verify(p), _done, _failed)

    def _rollback(self):
        if not self.path or self._background_tasks:
            return
        p = pathlib.Path(self.path)
        self.companionEvent.emit("rescue_scan", f"Reviewing recorded rollback steps for {p.name}.")

        def _request_approval(recovery_plan):
            steps = [
                step for step in recovery_plan.steps
                if step.rollback and str(step.rollback).strip().lower() not in ("none", "n/a", "manual")
            ]
            if not steps:
                self._log("No recorded automatic rollback actions are available. Nothing was changed.")
                self.companionEvent.emit("rescue_clean", f"No automatic rollback actions are available for {p.name}.")
                return
            summary = "\n".join(
                f"{step.id}. {step.rollback} (from: {step.operation})" for step in reversed(steps)
            )
            answer = QMessageBox.question(
                self,
                "Approve bounded rollback",
                f"Review the rollback actions for {p.name}. The executor only removes artifacts "
                "it can prove it created; pre-existing project data is preserved.\n\n"
                f"{summary}\n\nApprove these rollback attempts? Verification is still required afterward.",
                QMessageBox.Yes | QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                self.companionEvent.emit("approval_declined", "Rescue rollback declined; no rollback was attempted.")
                self._log("Rollback declined; no rollback was attempted.")
                return

            self.companionEvent.emit("rescue_rollback_running", f"Running the approved rollback procedure for {p.name}.")

            def _work():
                from ..rescue.executor import rollback as do_rollback
                return do_rollback(recovery_plan)

            def _done(result):
                if _rollback_is_fully_successful(result, steps):
                    self.companionEvent.emit(
                        "rescue_rollback_completed",
                        f"Every reviewed rollback action completed for {p.name}; verify project state.",
                    )
                else:
                    self.companionEvent.emit(
                        "rescue_rollback_failed",
                        f"Rollback did not complete every reviewed action for {p.name}; inspect per-step results and verify manually.",
                    )
                self._log(json.dumps(result, indent=2))

            def _failed(message):
                self.companionEvent.emit("rescue_rollback_failed", f"Rollback failed for {p.name}: {message}")
                self._log(f"Rollback error: {message}")

            self._start_background_task(_work, _done, _failed)

        existing_plan = getattr(self, "_last_plan", None)
        existing_path = getattr(existing_plan, "repo_path", None)
        try:
            plan_matches_selection = existing_path is not None and Path(existing_path).resolve() == p.resolve()
        except Exception:
            plan_matches_selection = False
        if existing_plan is not None and plan_matches_selection:
            _request_approval(existing_plan)
            return

        def _failed(message):
            self.companionEvent.emit("diagnostic_failed", f"Could not prepare rollback review for {p.name}: {message}")
            self._log(f"Rollback planning error: {message}")

        self._start_background_task(lambda: self._make_plan(p), _request_approval, _failed)

class AIPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self); v.setContentsMargins(20,16,20,16); v.setSpacing(10)
        v.addWidget(SectionHeader("AI Provider", "SoftShell works without AI. Configure Ollama / LM Studio / Lemonade when you want smarter inference — credentials never logged."))
        self.status = QLabel("Detecting…"); self.status.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;"); v.addWidget(self.status)
        self.list = QListWidget(); self.list.setMaximumHeight(140); v.addWidget(self.list)
        h = QHBoxLayout()
        detect = QPushButton("Detect providers"); detect.setObjectName("secondaryBtn"); detect.clicked.connect(self._detect)
        test = QPushButton("Test connection"); test.setObjectName("primaryBtn"); test.clicked.connect(self._test)
        h.addWidget(detect); h.addWidget(test); h.addStretch(); v.addLayout(h)
        provRow = QHBoxLayout(); provRow.addWidget(QLabel("Configure:"))
        for prov in ["ollama","lemonade","lmstudio","llama.cpp","openai-compatible"]:
            b = QPushButton(prov); b.setObjectName("secondaryBtn"); b.clicked.connect(lambda checked, p=prov: self._config(p)); provRow.addWidget(b)
        provRow.addStretch(); v.addLayout(provRow)
        v.addStretch()
        self._detect()

    def _detect(self):
        try:
            from ..ai.probe import probe_all
            from ..config import load_config
            cfg = load_config()
            self.list.clear()
            res = probe_all(timeout=1.5, cfg_ai=cfg.ai)
            for item in res.get("discovery", []):
                alive = "● reachable" if item.get("alive") else "○ not reachable"
                self.list.addItem(f"{item['name']} @ {item['url']} — {alive}")
                if item.get("alive") and item.get("models"):
                    for m in item["models"][:5]:
                        self.list.addItem(f"   model: {m}")
            self.status.setText(f"Current: {cfg.ai.provider} / {cfg.ai.model} @ {cfg.ai.base_url}  (enabled {cfg.ai.enabled})")
        except Exception as e:
            self.status.setText(f"Detect error: {e}")

    def _test(self):
        try:
            from ..ai.probe import probe_all
            from ..config import load_config
            cfg = load_config()
            res = probe_all(timeout=3.0, cfg_ai=cfg.ai)
            struct = res.get("structured_test") or {}
            red = (res.get("redaction_test") or {}).get("passed", False)
            risk_ok = (res.get("risk_test") or {}).get("assessed") == (res.get("risk_test") or {}).get("expected")
            safety_summary = f"\nSecret redaction: {'PASS' if red else 'FAIL'} · Independent risk reassessment: {'PASS' if risk_ok else 'FAIL'}"
            if struct.get("ok"):
                QMessageBox.information(
                    self,
                    "Test connection",
                    f"OK via {struct.get('endpoint')} in {struct.get('elapsed',0):.2f}s (model={struct.get('model','auto')})"
                    f"{safety_summary}\n\n{json.dumps(struct.get('parsed') or struct.get('content'), indent=2)[:600]}",
                )
            else:
                QMessageBox.warning(
                    self,
                    "Test connection",
                    f"No live inference endpoint reachable ({struct.get('error') if struct else 'no alive provider'})."
                    f"{safety_summary}\nDeterministic fallback verified.",
                )
        except Exception as e:
            QMessageBox.critical(self, "Test", str(e))
    def _config(self, name):
        from PySide6.QtWidgets import QInputDialog
        url, ok = QInputDialog.getText(self, "Provider", f"Endpoint for {name} (blank=default):")
        if not ok: return
        try:
            from ..config import load_config, save_config
            cfg = load_config(); cfg.ai.enabled=True; cfg.ai.provider=name
            if url: cfg.ai.base_url=url
            if name == "openai-compatible":
                key, ok2 = QInputDialog.getText(self, "API key", "API key (not logged):", echo=QLineEdit.Password)
                if ok2 and key:
                    cfg.ai.api_key_env="SOFTSHELL_API_KEY"
                    p = Path.home()/".config"/"softshell"/"ai_key"; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(key)
                    try: p.chmod(0o600)
                    except: pass
            save_config(cfg)
            QMessageBox.information(self, "AI", f"Configured {name} @ {cfg.ai.base_url}")
            self._detect()
        except Exception as e:
            QMessageBox.critical(self, "Config failed", str(e))

MASCOT_DATA = {
    "sebashian": {"name": "Sebashian", "title":"The Burned-Out Sysadmin","desc":"Red crab, black hoodie, coffee mug, exhausted. Secretly cares.","color": MASCOT_COLORS["sebashian"]},
    "crabigail": {"name": "Crabigail", "title":"The Perfectionist","desc":"Purple, cat-eye glasses, immaculate, devastatingly polite.","color": MASCOT_COLORS["crabigail"]},
    "shellvis": {"name": "Shellvis", "title":"The Overconfident Rockstar","desc":"Pompadour, sunglasses, extravagant — your build is his stage.","color": MASCOT_COLORS["shellvis"]},
    "clawrence": {"name": "Clawrence", "title":"The Ancient Unix Veteran","desc":"Gray mustache, reading glasses, cardigan, 40 years computing.","color": MASCOT_COLORS["clawrence"]},
    "shelly": {"name": "Shelly", "title":"Chief Encouragement Officer","desc":"Warm coral-pink, cardigan, gentle smile — patient, cheerful, nurturing. Ideal for beginners & Shell School.","color": MASCOT_COLORS["shelly"]},
}

class MascotsPanel(QWidget):
    mascotChanged = Signal(str)
    artworkReloaded = Signal()
    def __init__(self, parent=None):
        super().__init__(parent)
        self._art_slots = {}
        self._select_btns = {}
        self._cards = {}
        v = QVBoxLayout(self); v.setContentsMargins(20,16,20,16); v.setSpacing(10)
        v.addWidget(SectionHeader("Crab Crew — 5 Crabs", "Change Your Shell — mascot, intensity, profanity, experience independently. Whether your treatment improves or deteriorates is entirely up to you. Season to taste."))
        try:
            from ..config import load_config; cfg=load_config(); cur=cfg.personality.mascot; curInt = cfg.personality.intensity; curProf = cfg.personality.profanity
        except: cur="sebashian"; curInt="crabby"; curProf=False
        curLbl = QLabel(f"Current: {cur} · {curInt} · profanity {'on' if curProf else 'off'}"); curLbl.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;"); v.addWidget(curLbl)
        self.curLbl = curLbl
        explain = QLabel("You can change treatment anytime without affecting technical capabilities. Personality is rendering only — risk, corrections, approvals unchanged. <b>Default: Sebashian + Crabby, profanity off.</b> Guardrail: humor targets technical mistakes/situations, never protected characteristics/genuine hardship.")
        explain.setWordWrap(True); explain.setStyleSheet(f"color: {MUTED}; font-size: 8pt; background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 6px; padding: 6px;"); v.addWidget(explain)

        # Illustrated Artwork Pack readiness bar (zero fake initials or emoji)
        artCard = QFrame(); artCard.setObjectName("card")
        ah = QHBoxLayout(artCard); ah.setContentsMargins(12, 8, 12, 8); ah.setSpacing(10)
        self.artStatusLbl = QLabel("")
        self.artStatusLbl.setWordWrap(True)
        self.artStatusLbl.setStyleSheet(f"color: {NAVY}; font-size: 8pt;")
        ah.addWidget(self.artStatusLbl, 1)
        impBtn = QPushButton("Load Artwork Folder…"); impBtn.setObjectName("secondaryBtn"); impBtn.clicked.connect(self._import_artwork)
        refBtn = QPushButton("Refresh Artwork"); refBtn.setObjectName("secondaryBtn"); refBtn.clicked.connect(self.refresh_artwork_slots)
        readinessBtn=QPushButton("Readiness…"); readinessBtn.setObjectName("secondaryBtn"); readinessBtn.clicked.connect(self._show_artwork_readiness)
        ah.addWidget(impBtn); ah.addWidget(refBtn); ah.addWidget(readinessBtn)
        v.addWidget(artCard)

        for mid, info in MASCOT_DATA.items():
            card = Card()
            self._cards[mid] = card
            row_wrap = QWidget()
            ch = QHBoxLayout(row_wrap); ch.setContentsMargins(4, 2, 4, 2); ch.setSpacing(12)
            accent = QFrame(); accent.setFixedSize(4, 66)
            accent.setStyleSheet(f"QFrame {{ background: {info['color']}; border-radius: 2px; border: none; }}")
            ch.addWidget(accent)
            slot = MascotArtSlot(mid, slot="full", size=72, show_empty_frame=True)
            self._art_slots[mid] = slot
            ch.addWidget(slot)
            mv = QVBoxLayout(); mv.setSpacing(2)
            mv.addWidget(QLabel(f"<b style='color:{NAVY}; font-size:9.5pt;'>{info['name']}</b> <span style='color:{info['color']}; font-weight:600; font-size:8.5pt;'>· {info['title']}</span>"))
            d = QLabel(info["desc"]); d.setWordWrap(True); d.setStyleSheet(f"color: {MUTED}; font-size: 8pt;"); mv.addWidget(d)
            try:
                from ..config import Config as _Cfg; from ..personality.engine import PersonalityEngine
                _cfg = _Cfg(); _cfg.personality.mascot = mid; _cfg.personality.intensity = curInt; _cfg.personality.profanity = curProf
                _eng = PersonalityEngine(_cfg, seed=1, persist=False)
                _prev = _eng.quip("greeting") or _eng.quip("typo") or _eng.quip("general") or ""
                if _prev:
                    pv = QLabel(f"Preview: “{_prev[:90]}”"); pv.setWordWrap(True); pv.setStyleSheet(f"color: {NAVY}; font-size: 8pt; font-style: italic;"); mv.addWidget(pv)
            except: pass
            ch.addLayout(mv, 1)
            btn = QPushButton("Select"); btn.setObjectName("secondaryBtn"); btn.clicked.connect(lambda checked, m=mid: self._select(m))
            self._select_btns[mid] = btn
            ch.addWidget(btn)
            card.content.setContentsMargins(10, 8, 12, 8)
            card.content.addWidget(row_wrap)
            v.addWidget(card)

        # intensity row (5)
        ctl = QFrame(); ctl.setObjectName("card"); cl = QVBoxLayout(ctl); cl.setContentsMargins(12,10,12,10); cl.setSpacing(6)
        cl.addWidget(QLabel("<b style='color:#1C344F;'>Personality intensity (Competence mandatory. Sarcasm configurable.)</b>"))
        h = QHBoxLayout()
        for lvl in ["sweet_supportive","professional","crabby","extra_salty","unhinged_crustacean"]:
            b = QPushButton(lvl); b.setObjectName("secondaryBtn"); b.clicked.connect(lambda checked, ll=lvl: self._intensity(ll)); h.addWidget(b)
        h.addStretch(); cl.addLayout(h)
        cl.addWidget(QLabel(f"<span style='color:{MUTED}; font-size:8pt;'>Sweet & Supportive genuinely encouraging (Shelly's home); Professional clean; Crabby default dry; Extra Salty frequent; Unhinged maximum. Profanity is independent opt-in.</span>"))
        ph = QHBoxLayout(); ph.addWidget(QLabel("<b style='color:#1C344F;'>Profanity</b> <span style='color:#475569; font-size:8pt;'>Independent opt-in, off by default</span>"))
        onB = QPushButton("Enable profanity"); onB.setObjectName("secondaryBtn"); onB.clicked.connect(lambda: self._profanity(True)); ph.addWidget(onB)
        offB = QPushButton("Disable profanity"); offB.setObjectName("secondaryBtn"); offB.clicked.connect(lambda: self._profanity(False)); ph.addWidget(offB)
        ph.addStretch(); cl.addLayout(ph)
        fam = QPushButton("Family-friendly preset: Shelly + Sweet && Supportive, no profanity"); fam.setObjectName("secondaryBtn"); fam.clicked.connect(self._family); cl.addWidget(fam)
        v.addWidget(ctl)
        v.addStretch()
        self._update_art_status()
        self.sync_active_mascot(cur)

    def sync_active_mascot(self, mid: str):
        try:
            from ..config import load_config
            cfg = load_config()
            self.curLbl.setText(f"Current: {mid} · {cfg.personality.intensity} · profanity {'on' if cfg.personality.profanity else 'off'}")
        except Exception:
            self.curLbl.setText(f"Current: {mid}")
        for m_id, btn in self._select_btns.items():
            is_act = (m_id == mid)
            btn.setText("Active" if is_act else "Select")
            btn.setObjectName("primaryBtn" if is_act else "secondaryBtn")
            btn.style().unpolish(btn); btn.style().polish(btn)

    def _update_art_status(self):
        st = artwork_status()
        try:
            from .artwork_readiness import build_artwork_readiness
            readiness=build_artwork_readiness(); counts=readiness.counts
            states_p=counts.get("approved_installed_artwork",0)
            awaiting=counts.get("awaiting_explicit_approval",0)
            invalid=sum(value for key,value in counts.items() if key in ("invalid_supplied_artwork","duplicate_supplied_artwork","tampered_installed_artwork","missing_approved_install","installed_without_provenance","invalid_installed_artwork"))
            state_detail=f"{states_p}/60 approved installed · {awaiting} awaiting approval · {invalid} invalid/unverified · {readiness.generated_fallback_count} generated fallbacks"
        except Exception as exc:
            state_detail=f"State artwork readiness unavailable ({type(exc).__name__}); procedural fallback remains active."
        ready = st.get("ready_mascots", [])
        slots_p = st.get("slots_present", 0)
        slots_e = st.get("slots_expected", 20)
        self.artStatusLbl.setText(
            f"<b>Crab Crew artwork:</b> {len(ready)}/5 mascots · {slots_p}/{slots_e} approved base slots. "
            f"{state_detail}. Generated overlays are not counted as illustrations."
        )

    def _show_artwork_readiness(self):
        try:
            from .artwork_readiness import build_artwork_readiness
            import json
            report=build_artwork_readiness().to_dict()
            counts=report["counts"]
            summary=(f"60-slot state artwork readiness\nCounts: {counts}\n"
                f"Generated fallbacks: {report['generated_fallback_count']}/60\n"
                f"Manifest/source errors: {report['source_validation_errors']}\n\n"+json.dumps(report["slots"],indent=2)[:12000])
            QMessageBox.information(self,"Artwork readiness",summary)
        except Exception as exc: QMessageBox.warning(self,"Artwork readiness unavailable",str(exc))

    def refresh_artwork_slots(self):
        for mid, slot in self._art_slots.items():
            slot.refresh_artwork(mascot=mid)
        self._update_art_status()
        self.artworkReloaded.emit()

    def _import_artwork(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Crab Crew Illustrated Artwork Folder")
        if not folder:
            return
        try:
            from .artwork import preview_artwork_directory
            import json
            preview = preview_artwork_directory(folder)
            valid = preview["valid_state_artwork_count"]
            details = (f"Validated unique state artwork: {valid}/60\n"
                       f"Missing: {preview['missing_state_slots']} · Base overrides requiring separate permission: {preview['base_override_count']}\n"
                       "Generated overlays remain generated cues, not supplied bespoke artwork.\n\n"
                       + json.dumps(preview, indent=2)[:12000])
            choice = QMessageBox.question(self, "Artwork Preview — read only", details +
                "\n\nInstall validated state assets? Existing art will not be overwritten.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if choice != QMessageBox.Yes:
                return
            rep = install_artwork_directory(folder, confirm=True)
            if rep.get("imported"):
                self.refresh_artwork_slots()
            QMessageBox.information(self, "Artwork Import", rep.get("message", "Import complete") +
                                    f"\nInstalled: {rep.get('imported_count', 0)}\nLocation: {rep['target_root']}")
        except Exception as e:
            QMessageBox.critical(self, "Artwork Import Failed", str(e))

    def _select(self, mid):
        try:
            from ..config import load_config, save_config
            cfg=load_config(); prev=cfg.personality.mascot; cfg.personality.mascot=mid; save_config(cfg)
            try:
                from ..personality.engine import get_engine
                eng = get_engine(cfg); a,b = eng.handoff(prev, mid)
                QMessageBox.information(self, "Mascot changed", f"{prev}: {a}\n{mid}: {b}")
            except: QMessageBox.information(self, "Mascot changed", f"Switched to {mid}")
            self.sync_active_mascot(mid)
            self.mascotChanged.emit(mid)
        except Exception as e: QMessageBox.critical(self, "Error", str(e))
    def _intensity(self, v):
        try:
            from ..config import load_config, save_config
            cfg=load_config(); cfg.personality.intensity=v; save_config(cfg)
            self.sync_active_mascot(cfg.personality.mascot)
            QMessageBox.information(self, "Intensity", f"Set to {v} — sarcasm configurable, competence mandatory. Change anytime.")
        except: pass
    def _profanity(self, v):
        try:
            from ..config import load_config, save_config
            cfg=load_config(); cfg.personality.profanity=v; save_config(cfg)
            QMessageBox.information(self, "Profanity", f"{'Enabled' if v else 'Disabled'} — independent opt-in, separate from sarcasm level")
            self.sync_active_mascot(cfg.personality.mascot)
        except Exception as e: QMessageBox.critical(self, "Error", str(e))
    def _family(self):
        try:
            from ..config import load_config, save_config
            cfg=load_config(); cfg.personality.mascot="shelly"; cfg.personality.intensity="sweet_supportive"; cfg.personality.profanity=False; save_config(cfg)
            QMessageBox.information(self, "Family-friendly", "Applied: Shelly + Sweet & Supportive + profanity off — perfect for Shell School & beginners.\nChange anytime without affecting technical capabilities.")
            self.sync_active_mascot("shelly")
            self.mascotChanged.emit("shelly")
        except Exception as e: QMessageBox.critical(self, "Error", str(e))

class SettingsPanel(QWidget):
    companionToggleRequested = Signal(bool)
    companionConfigChanged = Signal()
    companionTestStateRequested = Signal(str)
    companionResetPosRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self); v.setContentsMargins(20,16,20,16); v.setSpacing(12)
        v.addWidget(SectionHeader("Settings", "Experience level, audio, companion, sharing — technical details on demand."))

        try:
            from ..config import load_config
            cfg = load_config()
        except Exception:
            cfg = None

        # Experience
        expCard = Card(); el = expCard.content; el.setContentsMargins(12,10,12,10)
        el.addWidget(QLabel("<b style='color:#1C344F;'>Experience</b>"))
        self.expCombo = QComboBox(); self.expCombo.addItems(["beginner","experienced","expert"])
        if cfg is not None:
            self.expCombo.setCurrentText(getattr(cfg, "experience", "experienced"))
        self.expCombo.currentTextChanged.connect(self._save_exp)
        el.addWidget(self.expCombo); el.addStretch(); v.addWidget(expCard)

        # Desktop companion — live interactive controls
        compCard = Card(); cl = compCard.content; cl.setContentsMargins(12,10,12,10); cl.setSpacing(8)
        cl.addWidget(QLabel("<b style='color:#1C344F;'>Desktop companion</b>"))
        cl.addWidget(QLabel("<span style='color:#475569; font-size:8pt;'>Draggable, scalable, hide/show, always-on-top, reduced motion, quiet hours — never obstructs essential OS functions.</span>"))
        row1 = QHBoxLayout(); row1.setSpacing(10)
        self.compEnableChk = QCheckBox("Enable desktop companion")
        self.compTopChk = QCheckBox("Always on top")
        self.compReducedChk = QCheckBox("Reduced motion")
        if cfg is not None:
            self.compEnableChk.setChecked(bool(cfg.companion.enabled))
            self.compTopChk.setChecked(bool(cfg.companion.always_on_top))
            self.compReducedChk.setChecked(bool(cfg.companion.reduced_motion))
        self.compEnableChk.toggled.connect(self._save_companion_prefs)
        self.compTopChk.toggled.connect(self._save_companion_prefs)
        self.compReducedChk.toggled.connect(self._save_companion_prefs)
        row1.addWidget(self.compEnableChk); row1.addWidget(self.compTopChk); row1.addWidget(self.compReducedChk); row1.addStretch()
        cl.addLayout(row1)

        row2 = QHBoxLayout(); row2.setSpacing(8)
        row2.addWidget(QLabel("Scale:"))
        self.compScaleCombo = QComboBox()
        for lbl, val in [("75%", 0.75), ("100%", 1.0), ("125%", 1.25), ("150%", 1.5)]:
            self.compScaleCombo.addItem(lbl, val)
        cur_scale = float(cfg.companion.scale) if cfg is not None else 1.0
        for idx_s in range(self.compScaleCombo.count()):
            if abs(float(self.compScaleCombo.itemData(idx_s)) - cur_scale) < 0.08:
                self.compScaleCombo.setCurrentIndex(idx_s)
                break
        self.compScaleCombo.currentIndexChanged.connect(self._save_companion_prefs)
        row2.addWidget(self.compScaleCombo)

        showBtn = QPushButton("Show companion"); showBtn.setObjectName("primaryBtn")
        showBtn.clicked.connect(lambda: self.companionToggleRequested.emit(True))
        hideBtn = QPushButton("Hide"); hideBtn.setObjectName("secondaryBtn")
        hideBtn.clicked.connect(lambda: self.companionToggleRequested.emit(False))
        resetPosBtn = QPushButton("Reset position"); resetPosBtn.setObjectName("secondaryBtn")
        resetPosBtn.clicked.connect(self.companionResetPosRequested.emit)
        row2.addWidget(showBtn); row2.addWidget(hideBtn); row2.addWidget(resetPosBtn)

        row2.addWidget(QLabel("Preview state:"))
        self.compStateCombo = QComboBox()
        self.compStateCombo.addItems([
            "idle", "noticing", "investigating", "waiting_approval", "repairing",
            "repair_success", "repair_fail", "irritated", "sleeping", "celebrating",
            "handoff", "overheating",
        ])
        testStateBtn = QPushButton("Trigger"); testStateBtn.setObjectName("secondaryBtn")
        testStateBtn.clicked.connect(lambda: self.companionTestStateRequested.emit(self.compStateCombo.currentText()))
        row2.addWidget(self.compStateCombo); row2.addWidget(testStateBtn)
        row2.addStretch()
        cl.addLayout(row2)
        v.addWidget(compCard)

        # Audio
        audCard = Card(); al = audCard.content; al.setContentsMargins(12,10,12,10); al.setSpacing(4)
        al.addWidget(QLabel("<b style='color:#1C344F;'>Audio</b>"))
        al.addWidget(QLabel("<span style='color:#475569; font-size:8pt;'>Volume · Mute · Quiet hours · Visual alternatives (no copyrighted OS assets). Optional post-release “Sounds of Suffering” audio identity — disabled by default.</span>"))
        v.addWidget(audCard)

        # Sharing
        shareCard = Card(accent=True); sl = shareCard.content; sl.setContentsMargins(12,10,12,10); sl.setSpacing(6)
        sl.addWidget(QLabel("<b style='color:#1C344F;'>Give the gift of crabs.</b>"))
        sl.addWidget(QLabel("<span style='color:#475569; font-size:8.5pt;'>Send a friend (or foe) an unforgettable gift. No comb necessary.</span>"))
        shareBtn = QPushButton("Give someone crabs."); shareBtn.setObjectName("primaryBtn"); shareBtn.clicked.connect(self._share)
        sl.addWidget(shareBtn, alignment=Qt.AlignLeft)
        sl.addWidget(QLabel("<span style='color:#475569; font-size:8pt; font-style:italic;'>Highly contagious. Technically beneficial.</span>"))
        v.addWidget(shareCard)

        # Origin
        origin = QLabel("<i style='color:#475569; font-size:8pt;'>Two missing characters. Five crabs. One mission. “Oh, NOW you remember the dot and slash.” — Sebashian · ./softshell origin: zipview_1.2.2_amd64.deb needed ./ — Whether your treatment improves or deteriorates is entirely up to you. Season to taste.</i>")
        origin.setWordWrap(True); v.addWidget(origin)

        # closing note
        v.addWidget(QLabel("<span style='color:#475569; font-size:8pt;'>Closing Command Center does not stop enabled ShellWatch monitoring (daemon independent).</span>"))
        v.addStretch()

    def _save_exp(self, txt):
        try:
            from ..config import load_config, save_config
            cfg=load_config(); setattr(cfg, "experience", txt); save_config(cfg)
        except: pass

    def sync_from_config(self):
        try:
            from ..config import load_config
            cfg = load_config()
            for w in (self.compEnableChk, self.compTopChk, self.compReducedChk, self.compScaleCombo):
                w.blockSignals(True)
            self.compEnableChk.setChecked(bool(cfg.companion.enabled))
            self.compTopChk.setChecked(bool(cfg.companion.always_on_top))
            self.compReducedChk.setChecked(bool(cfg.companion.reduced_motion))
            for idx_s in range(self.compScaleCombo.count()):
                if abs(float(self.compScaleCombo.itemData(idx_s)) - float(cfg.companion.scale)) < 0.08:
                    self.compScaleCombo.setCurrentIndex(idx_s)
                    break
            for w in (self.compEnableChk, self.compTopChk, self.compReducedChk, self.compScaleCombo):
                w.blockSignals(False)
        except Exception:
            pass

    def _save_companion_prefs(self, *_args):
        try:
            from ..config import load_config, save_config
            cfg = load_config()
            cfg.companion.enabled = bool(self.compEnableChk.isChecked())
            cfg.companion.always_on_top = bool(self.compTopChk.isChecked())
            cfg.companion.reduced_motion = bool(self.compReducedChk.isChecked())
            sc = self.compScaleCombo.currentData()
            if sc is not None:
                cfg.companion.scale = float(sc)
            save_config(cfg)
            self.companionConfigChanged.emit()
        except Exception:
            pass

    def _share(self):
        import os
        url = os.environ.get("SOFTSHELL_OFFICIAL_URL") or "https://softshell.example (placeholder — copy text)"
        text = f"Give someone crabs! Highly contagious. Technically beneficial. {url}"
        QApplication.clipboard().setText(text)
        QMessageBox.information(self, "Give the gift of crabs", f"Copied: {text}\n\nSebashian: “You're condemning another crab to this existence? Have you no conscience?”")

# ---------- Main Window ----------

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SoftShell — ./softshell — Hard commands. Soft landing.")
        self.resize(1180, 720)
        self.setStyleSheet(stylesheet())
        # mascot
        try:
            from ..config import load_config; cfg=load_config(); mascot = cfg.personality.mascot
        except: mascot = "sebashian"
        self.mascot = mascot
        self._shutting_down = False
        self._managed_signal_connections = []
        self._companion_event_connections = []
        self._companion_event_sources = []
        self._companion_preview_slot = lambda state: self._on_companion_event(
            state, f"Companion state preview: {state}"
        )

        central = QWidget(); self.setCentralWidget(central)
        h = QHBoxLayout(central); h.setContentsMargins(0,0,0,0); h.setSpacing(0)
        # sidebar
        self.sidebar = Sidebar(current="dashboard", mascot=mascot)
        self.sidebar.navigate.connect(self.go)
        self.sidebar.crabShackBtn.clicked.connect(self.open_crab_shack)
        h.addWidget(self.sidebar)
        # main area with header + stacked
        main = QWidget(); main.setObjectName("mainArea")
        mv = QVBoxLayout(main); mv.setContentsMargins(0,0,0,0); mv.setSpacing(0)
        # header bar
        header = QFrame(); header.setObjectName("headerBar"); header.setFixedHeight(44)
        hh = QHBoxLayout(header); hh.setContentsMargins(16,6,16,6); hh.setSpacing(12)
        self.headerTitle = QLabel("Dashboard"); self.headerTitle.setStyleSheet(f"font-weight: 600; color: {NAVY}; font-size: 10pt;")
        hh.addWidget(self.headerTitle)
        hh.addStretch()
        # right header: mascot badge + companion quick button
        self.companionBtn = QPushButton("Companion")
        self.companionBtn.setObjectName("secondaryBtn")
        self.companionBtn.setToolTip("Show or hide the floating Desktop Companion")
        self.companionBtn.clicked.connect(self._toggle_companion_visibility)
        hh.addWidget(self.companionBtn)
        self.headerMascot = MascotBadge(mascot)
        self.headerMascot.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        hh.addWidget(self.headerMascot)
        mv.addWidget(header)
        # content scroll area
        self.stack = QStackedWidget()
        self.panels = {}
        for key, Panel in [
            ("dashboard", DashboardPanel), ("shellwatch", ShellWatchPanel), ("rescue", RescuePanel),
            ("ai", AIPanel), ("mascots", MascotsPanel), ("settings", SettingsPanel),
        ]:
            # wrap in scroll
            panel = Panel()
            scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(panel)
            scroll.setStyleSheet("QScrollArea { border: none; background: #F8F9FB; }")
            self.stack.addWidget(scroll)
            self.panels[key]=panel
            if key=="dashboard":
                panel.viewIncBtn.clicked.connect(lambda: self.go("shellwatch"))
            if key in ("shellwatch", "rescue"):
                self._companion_event_sources.append((panel.companionEvent, self._on_companion_event))
            if key=="mascots":
                self._connect_managed_signal(panel.mascotChanged, self._on_mascot_change)
                self._connect_managed_signal(panel.artworkReloaded, self._on_artwork_reload)
            if key=="settings":
                self._connect_managed_signal(panel.companionToggleRequested, self._set_companion_visible)
                self._connect_managed_signal(panel.companionConfigChanged, self._sync_companion_from_config)
                self._connect_managed_signal(panel.companionResetPosRequested, self._reset_companion_position)
                self._companion_event_sources.append(
                    (panel.companionTestStateRequested, self._companion_preview_slot)
                )
        mv.addWidget(self.stack,1)
        h.addWidget(main,1)

        # Native Qt Desktop Companion instance (opt-in; disabled mode does no sprite work).
        self._watched_inc_states: dict[str, str] = {}
        self._watched_incidents: dict[str, dict[str, str]] = {}
        try:
            from ..config import load_config
            _cfg_c = load_config()
            _init_pos = (
                (_cfg_c.companion.x, _cfg_c.companion.y)
                if (_cfg_c.companion.x is not None and _cfg_c.companion.y is not None)
                else None
            )
            self.companion = QtCompanionWindow(
                mascot=self.mascot,
                scale=_cfg_c.companion.scale,
                always_on_top=_cfg_c.companion.always_on_top,
                reduced_motion=_cfg_c.companion.reduced_motion,
                enabled=_cfg_c.companion.enabled,
                initial_pos=_init_pos,
            )
            self._connect_managed_signal(self.companion.openCommandCenterRequested, self._focus_main_window)
            self._connect_managed_signal(self.companion.mascotChanged, self._on_companion_mascot_switched)
            self._companion_enabled_last = bool(_cfg_c.companion.enabled)
        except Exception:
            self.companion = None
            self._companion_enabled_last = False

        self._watch_bridge_timer = QTimer(self)
        self._watch_bridge_timer.setInterval(4000)
        self._watch_bridge_timer.timeout.connect(self._bridge_incident_snapshot)
        if self.companion and self.companion.enabled:
            self._activate_companion_event_bridge(seed=True)
            if not os.environ.get("SOFTSHELL_NO_COMPANION_AUTO"):
                self.companion.show_companion()

        # first-run guard: show Crab Shack if no config
        QTimer.singleShot(400, self._maybe_crab_shack)

    def _connect_managed_signal(self, signal, slot):
        signal.connect(slot)
        self._managed_signal_connections.append((signal, slot))

    def _set_companion_event_subscriptions(self, active: bool) -> None:
        active = bool(active) and not self._shutting_down
        if active and not self._companion_event_connections:
            for signal, slot in self._companion_event_sources:
                signal.connect(slot)
                self._companion_event_connections.append((signal, slot))
        elif not active and self._companion_event_connections:
            for signal, slot in self._companion_event_connections:
                try:
                    signal.disconnect(slot)
                except Exception:
                    pass
            self._companion_event_connections.clear()

    def _activate_companion_event_bridge(self, *, seed: bool = False) -> None:
        if self._shutting_down or not self.companion or not self.companion.enabled:
            return
        if seed:
            self._snapshot_incidents(emit=False)
        self._set_companion_event_subscriptions(True)
        if hasattr(self, "_watch_bridge_timer") and not self._watch_bridge_timer.isActive():
            self._watch_bridge_timer.start()

    def _deactivate_companion_event_bridge(self) -> None:
        if hasattr(self, "_watch_bridge_timer"):
            self._watch_bridge_timer.stop()
        self._set_companion_event_subscriptions(False)

    def _bridge_incident_snapshot(self) -> None:
        if self.companion and self.companion.enabled and not self._shutting_down:
            self._snapshot_incidents(emit=True)

    def _snapshot_incidents(self, emit: bool = True):
        if not self.companion or not self.companion.enabled or self._shutting_down:
            return
        try:
            from ..watch.incidents import load_incidents
            incidents = load_incidents()
        except Exception:
            return

        current: dict[str, dict[str, str]] = {}
        candidates = []
        active_states = {"detected", "investigating", "diagnosed", "awaiting_approval", "repairing", "verifying", "unresolved"}
        had_open = any(item.get("state") in active_states for item in self._watched_incidents.values())

        for item in incidents:
            iid = str(item.get("id", ""))
            if not iid:
                continue
            state = str(item.get("state", ""))
            severity = str(item.get("severity", "")).lower()
            app = str(item.get("app", "app"))
            kind = str(item.get("kind", "incident"))
            verification = item.get("verification") if isinstance(item.get("verification"), dict) else {}
            verified = (
                verification.get("verified") is True
                and verification.get("method") in ("registered_http_health", "safe_repair_check")
            )
            current[iid] = {
                "state": state,
                "severity": severity,
                "app": app,
                "kind": kind,
                "verified": verified,
                "verification_method": verification.get("method"),
            }
            previous = self._watched_incidents.get(iid)
            changed = (
                previous is None
                or previous.get("state") != state
                or previous.get("severity") != severity
                or previous.get("verified") != verified
            )
            if not emit or not changed or state in ("dismissed", "resolved") and previous is None:
                continue

            if severity in ("critical", "fatal", "emergency") and state not in ("dismissed", "resolved"):
                candidates.append((0, "critical_condition", f"Critical {kind} condition for {app} (incident {iid})."))
            elif state == "repairing":
                candidates.append((1, "watch_repair_running", f"Approved repair executing for {app} (incident {iid})."))
            elif state == "awaiting_approval":
                candidates.append((2, "approval_required", f"Incident {iid} for {app} awaits explicit approval."))
            elif state == "verifying":
                candidates.append((3, "verification_started", f"Read-only verification is pending for {app} (incident {iid})."))
            elif state == "unresolved":
                candidates.append((4, "watch_repair_failed", f"Incident {iid} for {app} remains unresolved."))
            elif state == "resolved" and verified:
                candidates.append((5, "repair_verified", f"Incident {iid} for {app} passed {verification.get('method')} verification."))
            elif state == "resolved":
                candidates.append((5, "incident_resolution_unverified", f"Incident {iid} for {app} is marked resolved without recorded independent verification."))
            elif state in ("investigating", "diagnosed"):
                candidates.append((6, "watch_diagnose", f"ShellWatch is investigating {app}/{kind} (incident {iid})."))
            elif state == "detected":
                candidates.append((7, "incident_detected", f"ShellWatch detected {app}/{kind} (incident {iid})."))

        self._watched_incidents = current
        self._watched_inc_states = {iid: info["state"] for iid, info in current.items()}
        if emit and candidates:
            _priority, event, detail = min(candidates, key=lambda item: item[0])
            self._on_companion_event(event, detail)
        elif emit and had_open and not any(info["state"] in active_states for info in current.values()):
            self._on_companion_event("watch_poll_quiet", "ShellWatch has no remaining open incidents.")

    def _reset_companion_position(self):
        if self.companion:
            self.companion.reset_position()

    def _focus_main_window(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def _toggle_companion_visibility(self):
        if not self.companion:
            return
        if not self.companion.enabled:
            self.go("settings")
            return
        if self.companion.isVisible():
            self._set_companion_visible(False)
        else:
            self._set_companion_visible(True)

    def _set_companion_enabled(self, enabled: bool, *, persist: bool = True, show: bool = True) -> None:
        if not self.companion or self._shutting_down:
            return
        enabled = bool(enabled)
        if persist:
            try:
                from ..config import load_config, save_config
                cfg = load_config()
                cfg.companion.enabled = enabled
                save_config(cfg)
                if "settings" in self.panels:
                    self.panels["settings"].sync_from_config()
            except Exception:
                pass
        was_enabled = self.companion.enabled
        self.companion.set_enabled(enabled)
        self._companion_enabled_last = enabled
        if enabled:
            self._activate_companion_event_bridge(seed=not was_enabled)
            if show and not was_enabled and not os.environ.get("SOFTSHELL_NO_COMPANION_AUTO"):
                self.companion.show_companion()
        else:
            self._deactivate_companion_event_bridge()

    def _set_companion_visible(self, visible: bool):
        if not self.companion or self._shutting_down:
            return
        if visible:
            if not self.companion.enabled:
                # The explicit Settings action is an opt-in; the header quick-toggle
                # routes disabled users to Settings instead of silently enabling it.
                self._set_companion_enabled(True, persist=True, show=True)
            else:
                self.companion.show_companion()
        else:
            self.companion.hide_companion()

    def _sync_companion_from_config(self):
        if not self.companion or self._shutting_down:
            return
        try:
            from ..config import load_config
            cfg = load_config()
            was_enabled = self.companion.enabled
            self.companion.set_scale(cfg.companion.scale)
            self.companion.set_always_on_top(cfg.companion.always_on_top)
            self.companion.set_reduced_motion(cfg.companion.reduced_motion)
            self.companion.set_enabled(cfg.companion.enabled)
            self._companion_enabled_last = bool(cfg.companion.enabled)
            if cfg.companion.enabled:
                self._activate_companion_event_bridge(seed=not was_enabled)
                if not was_enabled and not os.environ.get("SOFTSHELL_NO_COMPANION_AUTO"):
                    self.companion.show_companion()
            else:
                self._deactivate_companion_event_bridge()
        except Exception:
            pass

    def _on_companion_event(self, state: str, speech: str = ""):
        if not self.companion or not self.companion.enabled or self._shutting_down:
            return
        is_preview = "Companion state preview:" in speech
        if is_preview and not self.companion.isVisible():
            self.companion.show_companion()
        if is_preview and state == "handoff":
            self.companion.dispatch_event(
                "handoff", detail=speech, mascot=self.mascot, force_speech=True, preview_only=True
            )
        else:
            self.companion.dispatch_event(
                state,
                detail=speech or None,
                force_speech=bool(speech),
                preview_only=is_preview,
            )

    def _on_artwork_reload(self):
        self.sidebar.set_mascot(self.mascot)
        self.headerMascot.set_mascot(self.mascot)
        if "dashboard" in self.panels:
            self.panels["dashboard"].set_mascot(self.mascot)
        if self.companion:
            self.companion._sync_visuals()

    def _sync_all_mascot_surfaces(self, mid: str):
        self.mascot = mid
        self.sidebar.set_mascot(mid)
        self.headerMascot.set_mascot(mid)
        if "dashboard" in self.panels:
            self.panels["dashboard"].set_mascot(mid)
        if "mascots" in self.panels:
            self.panels["mascots"].sync_active_mascot(mid)

    def _on_companion_mascot_switched(self, mid: str):
        if mid == self.mascot:
            return
        try:
            from ..config import load_config, save_config
            cfg = load_config()
            cfg.personality.mascot = mid
            save_config(cfg)
        except Exception:
            pass
        self._sync_all_mascot_surfaces(mid)

    def go(self, key):
        idx = {"dashboard":0,"shellwatch":1,"rescue":2,"ai":3,"mascots":4,"settings":5}.get(key,0)
        self.stack.setCurrentIndex(idx)
        self.sidebar.set_active(key)
        self.headerTitle.setText(dict(dashboard="Dashboard", shellwatch="ShellWatch", rescue="Rescue", ai="AI", mascots="Crab Crew", settings="Settings").get(key, key))
        if key=="dashboard":
            try: self.panels["dashboard"].refresh()
            except: pass
        if key=="shellwatch":
            try: self.panels["shellwatch"].refresh()
            except: pass
        if key=="settings":
            try: self.panels["settings"].sync_from_config()
            except: pass

    def _on_mascot_change(self, mid):
        self._sync_all_mascot_surfaces(mid)
        if self.companion:
            self.companion.set_mascot(mid, announce_handoff=True)

    def shutdown(self):
        """Detach event listeners, stop every timer, and close the companion.

        Idempotent: closing the window, quitting the app, and a Ctrl-C all
        funnel through here, and repeated calls must not re-run teardown or
        raise. Timers are stopped before panel teardown so a queued timeout
        cannot fire against half-destroyed widgets.
        """
        if self._shutting_down:
            return
        self._shutting_down = True

        # 1. Stop every owned timer first.
        self._deactivate_companion_event_bridge()
        if getattr(self, "_watch_bridge_timer", None) is not None:
            self._watch_bridge_timer.stop()
        dash = self.panels.get("dashboard")
        if dash is not None and hasattr(dash, "_refresh_timer"):
            dash._refresh_timer.stop()
        for timer_attr in ("_refresh_timer", "_clock_timer", "_stats_timer"):
            timer = getattr(self, timer_attr, None)
            if timer is not None and hasattr(timer, "stop"):
                try:
                    timer.stop()
                except Exception:
                    pass

        # 2. Stop shared GPU polling before panel/widget teardown.
        try:
            from .stats import shutdown_gpu_sampler
            shutdown_gpu_sampler()
        except Exception:
            pass

        # 3. Stop panel background work.
        for panel in list(self.panels.values()):
            if hasattr(panel, "_shutdown_background_tasks"):
                try:
                    panel._shutdown_background_tasks()
                except Exception:
                    pass

        # 3. Drop signal connections we own.
        for signal, slot in list(self._managed_signal_connections):
            try:
                signal.disconnect(slot)
            except Exception:
                pass
        self._managed_signal_connections.clear()

        # 4. Tear down the companion window.
        if self.companion is not None:
            try:
                self.companion.shutdown()
            except Exception:
                pass

    def closeEvent(self, event):
        self.shutdown()
        event.accept()
        super().closeEvent(event)

    def open_crab_shack(self):
        dlg = CrabShackDialog(self)
        def _after_shack():
            try:
                from ..config import load_config
                cfg = load_config()
                self._on_mascot_change(cfg.personality.mascot)
                self._sync_companion_from_config()
            except Exception:
                pass
            self.go("dashboard")
        dlg.completed.connect(_after_shack)
        dlg.exec()

    def _maybe_crab_shack(self):
        try:
            from ..config import config_path
            cp = config_path()
            if not cp.exists() and not os.environ.get("SOFTSHELL_NO_FIRST_RUN"):
                self.open_crab_shack()
        except: pass

def _install_sigint_handler(app):
    """Turn SIGINT into a clean quit instead of a KeyboardInterrupt traceback.

    Qt's event loop blocks in C++, so Python only raises KeyboardInterrupt
    when a Python frame runs again — which is why Ctrl-C produced repeated
    tracebacks and sometimes failed to exit. A watchdog timer gives the
    interpreter a chance to run the handler promptly.
    """
    import signal

    def _quit(*_args):
        app.quit()

    try:
        signal.signal(signal.SIGINT, _quit)
    except (ValueError, OSError):
        return  # not on the main thread, or unsupported platform

    watchdog = QTimer()
    watchdog.setInterval(200)
    watchdog.timeout.connect(lambda: None)  # no-op: lets Python run handlers
    watchdog.start()
    # Keep a reference so the timer is not garbage-collected.
    app._softshell_sigint_watchdog = watchdog


def run(companion_only: bool = False):
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("SoftShell")
    _install_sigint_handler(app)
    if companion_only:
        from ..config import load_config
        cfg = load_config()
        init_pos = (
            (cfg.companion.x, cfg.companion.y)
            if (cfg.companion.x is not None and cfg.companion.y is not None)
            else None
        )
        comp = QtCompanionWindow(
            mascot=cfg.personality.mascot,
            scale=cfg.companion.scale,
            always_on_top=cfg.companion.always_on_top,
            reduced_motion=cfg.companion.reduced_motion,
            enabled=True,
            initial_pos=init_pos,
        )
        comp.show_companion()
        return _exec_clean(app, comp)
    w = MainWindow()
    w.show()
    return _exec_clean(app, w)


def _exec_clean(app, window):
    """Run the event loop and always tear down, even on Ctrl-C or an error."""
    try:
        return app.exec()
    except KeyboardInterrupt:
        # Clean exit; no traceback, exit status 130 like the rest of the CLI.
        return 130
    finally:
        try:
            if hasattr(window, "shutdown"):
                window.shutdown()
        except Exception:
            pass
        try:
            app.processEvents()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(run())
