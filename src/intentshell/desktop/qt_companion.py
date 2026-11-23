"""Native PySide6 Desktop Companion widget and 12-state visual renderer (M6).

Features:
- All 5 Crab Crew characters (`sebashian`, `crabigail`, `shellvis`, `clawrence`, `shelly`)
- All 12 documented expression states (`idle`, `noticing`, `investigating`,
  `waiting_approval`, `repairing`, `repair_success`, `repair_fail`, `irritated`,
  `sleeping`, `celebrating`, `handoff`, `overheating`) driven by `CompanionStateEngine`
- State-specific vector overlays & kinetic motion choreography in `CompanionStageWidget`
  paired with the approved character cutout (automatically upgrading to bespoke
  `states/<state>.png` illustrations whenever present, and falling back to a clean
  zero-initial, zero-emoji architectural frame when artwork is absent or disabled)
- Draggable floating card with persisted `(x, y)` coordinates, scalable (`0.75x`..`1.5x`),
  hide/show, always-on-top toggle, reduced-motion accessibility mode, disabled mode,
  quiet-hours suppression, and clean timer/listener shutdown.
"""
from __future__ import annotations

from datetime import datetime
import math
from typing import Dict, Optional, Tuple

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .artwork import (
    EXPRESSION_STATES,
    MASCOT_SPECS,
    resolve_mascot_asset,
    resolve_mascot_state_artwork,
)
from .companion import CompanionStateEngine, CompanionTransition
from .qt_components import _rgba, add_shadow
from .qt_theme import BORDER, BRAND, BRAND_ON, MASCOT_COLORS, MUTED, NAVY

STATE_LABELS: Dict[str, str] = {
    "idle": "Standing by",
    "attention": "Needs attention",
    "noticing": "Noticed terminal issue",
    "investigating": "Inspecting diagnostics",
    "waiting_approval": "Awaiting your approval",
    "repairing": "Applying approved fix",
    "success": "All clear · verified",
    "repair_success": "Repair verified",
    "failure": "Action blocked — check details",
    "repair_fail": "Repair unsuccessful — see details",
    "eye_roll": "Side-eye engaged",
    "irritated": "Repeated error streak",
    "sleeping": "Quiet / idle rest",
    "celebrating": "Milestone unlocked",
    "handoff": "Crew shift change",
    "overheat": "High load · steaming",
    "overheating": "Critical / thermal alert",
    "retired": "Off the clock",
}

LEGACY_STATE_CANONICAL: Dict[str, str] = {
    "attention": "noticing",
    "success": "repair_success",
    "failure": "repair_fail",
    "eye_roll": "irritated",
    "overheat": "overheating",
    "retired": "sleeping",
}

STATE_ACCENTS: Dict[str, str] = {
    "idle": "#475569",
    "noticing": "#D97706",
    "investigating": "#0284C7",
    "waiting_approval": "#B45309",
    "repairing": "#2563EB",
    "repair_success": "#059669",
    "repair_fail": "#DC2626",
    "irritated": "#E11D48",
    "sleeping": "#6366F1",
    "celebrating": "#10B981",
    "handoff": "#7C3AED",
    "overheating": "#EA580C",
}


def canonical_state(state: str) -> str:
    s = (state or "idle").strip().lower()
    if s in EXPRESSION_STATES:
        return s
    return LEGACY_STATE_CANONICAL.get(s, "idle")


def is_in_quiet_hours(
    start_hhmm: str = "22:00",
    end_hhmm: str = "07:00",
    now: Optional[datetime] = None,
) -> bool:
    """Return True if `now` falls inside `[start_hhmm, end_hhmm)` local time."""
    try:
        cur = now or datetime.now()
        sh, sm = [int(x) for x in start_hhmm.split(":", 1)]
        eh, em = [int(x) for x in end_hhmm.split(":", 1)]
        cur_m = cur.hour * 60 + cur.minute
        start_m = sh * 60 + sm
        end_m = eh * 60 + em
        if start_m == end_m:
            return False
        if start_m < end_m:
            return start_m <= cur_m < end_m
        return cur_m >= start_m or cur_m < end_m
    except Exception:
        return False


class CompanionStageWidget(QWidget):
    """Custom QPainter companion stage rendering character art + 12 distinct state visuals."""

    def __init__(
        self,
        mascot: str = "sebashian",
        *,
        size: int = 116,
        state: str = "idle",
        load_artwork: bool = True,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._mascot = (mascot or "sebashian").lower()
        self._state = state or "idle"
        self._previous_mascot: Optional[str] = None
        self._size = max(48, int(size))
        self._phase: float = 0.0
        self._reduced_motion: bool = False
        self._render_enabled = bool(load_artwork)
        self._has_art: bool = False
        self._using_bespoke_state_art: bool = False
        self._using_neutral_approved_portrait: bool = False
        self._artwork_caption = "Artwork rendering disabled"
        self._resolved_path: Optional[str] = None
        self._pixmap: QPixmap = QPixmap()

        self.setFixedSize(self._size, self._size)
        if self._render_enabled:
            self.refresh_artwork(mascot=self._mascot, state=self._state)

    @property
    def has_artwork(self) -> bool:
        return self._has_art

    @property
    def resolved_path(self) -> Optional[str]:
        return self._resolved_path

    @property
    def using_bespoke_state_art(self) -> bool:
        return self._using_bespoke_state_art

    @property
    def using_neutral_approved_portrait(self) -> bool:
        return self._using_neutral_approved_portrait

    @property
    def artwork_caption(self) -> str:
        return self._artwork_caption

    @property
    def render_enabled(self) -> bool:
        return self._render_enabled

    def set_render_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if self._render_enabled == enabled:
            if enabled and not self._has_art:
                self.refresh_artwork()
            return
        self._render_enabled = enabled
        if enabled:
            self.refresh_artwork()
        else:
            self._pixmap = QPixmap()
            self._has_art = False
            self._using_bespoke_state_art = False
            self._using_neutral_approved_portrait = False
            self._resolved_path = None
            self._artwork_caption = "Artwork rendering disabled"
            self.setAccessibleDescription("Companion rendering is disabled.")
            self.update()

    def set_reduced_motion(self, enabled: bool) -> None:
        self._reduced_motion = bool(enabled)
        if self._reduced_motion:
            self._phase = 0.0
        self.update()

    def advance_phase(self, step: float = 0.42) -> None:
        if self._reduced_motion or not self._render_enabled:
            return
        self._phase = (self._phase + step) % (2.0 * math.pi * 4.0)
        self.update()

    def _load_pixmap(self, path_str: str, target_px: int, dpr: float) -> QPixmap:
        if path_str.lower().endswith(".svg"):
            try:
                from PySide6.QtSvg import QSvgRenderer

                renderer = QSvgRenderer(path_str)
                if renderer.isValid():
                    pm = QPixmap(target_px, target_px)
                    pm.fill(Qt.transparent)
                    painter = QPainter(pm)
                    renderer.render(painter)
                    painter.end()
                    pm.setDevicePixelRatio(dpr)
                    return pm
            except Exception:
                pass
        try:
            pix = QPixmap(path_str)
            if not pix.isNull():
                scaled = pix.scaled(target_px, target_px, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                scaled.setDevicePixelRatio(dpr)
                return scaled
        except Exception:
            pass
        return QPixmap()

    def refresh_artwork(
        self,
        mascot: Optional[str] = None,
        state: Optional[str] = None,
        previous_mascot: Optional[str] = None,
    ) -> None:
        if mascot is not None:
            self._mascot = mascot.lower()
        if state is not None:
            self._state = state
        if previous_mascot is not None:
            self._previous_mascot = previous_mascot.lower()

        c_state = canonical_state(self._state)
        self.setAccessibleName(f"{self._mascot} companion stage ({c_state})")
        if not self._render_enabled:
            return

        # Only a decoded, content-unique, character-specific pose is a state illustration.
        bespoke = resolve_mascot_state_artwork(self._mascot, c_state)
        # Always retain the approved portrait as a second decode attempt. This handles
        # a file that passed inventory but fails at Qt's actual image plugin boundary.
        neutral = resolve_mascot_asset(
            self._mascot, slot="portrait", state=None, strict_slot=True
        )
        candidates = []
        if bespoke is not None:
            candidates.append((bespoke, True))
        if neutral is not None and (bespoke is None or neutral.path != bespoke.path):
            candidates.append((neutral, False))

        dpr = max(1.0, float(self.devicePixelRatioF() or 1.0))
        target_px = max(24, int(round((self._size - 12) * dpr)))
        for asset, is_bespoke in candidates:
            pm = self._load_pixmap(str(asset.path), target_px, dpr)
            if pm.isNull():
                continue
            self._pixmap = pm
            self._has_art = True
            self._using_bespoke_state_art = is_bespoke
            self._using_neutral_approved_portrait = not is_bespoke
            self._resolved_path = str(asset.path)
            self._artwork_caption = (
                "Character-specific state illustration"
                if is_bespoke
                else "Approved neutral portrait · state artwork pending"
            )
            self.setAccessibleDescription(
                f"Behavioral state: {c_state}. Artwork: {self._artwork_caption}."
            )
            self.update()
            return

        # Plain-UI, corrupt, or missing-art mode: architectural placeholder only.
        self._pixmap = QPixmap()
        self._has_art = False
        self._using_bespoke_state_art = False
        self._using_neutral_approved_portrait = False
        self._resolved_path = None
        self._artwork_caption = "Approved portrait unavailable · artwork pending"
        self.setAccessibleDescription(
            f"Behavioral state: {c_state}. Character artwork unavailable; no expression is implied."
        )
        self.update()

    def _compute_kinetic_pose(self, c_state: str) -> Tuple[float, float, float, float]:
        """Return `(dx, dy, scale_mul, opacity)` for current state and motion setting."""
        if self._reduced_motion:
            # Static posture cues only — zero oscillation or tremor
            static_dy = {
                "noticing": -2.0,
                "repair_success": -2.0,
                "celebrating": -3.0,
                "repair_fail": 2.5,
                "sleeping": 2.0,
            }.get(c_state, 0.0)
            opacity = 0.84 if c_state == "sleeping" else 1.0
            return 0.0, static_dy, 1.0, opacity

        ph = self._phase
        if c_state == "idle":
            return 0.0, math.sin(ph * 0.8) * 1.6, 1.0, 1.0
        if c_state == "noticing":
            return 0.0, -3.5 + math.sin(ph * 2.0) * 1.5, 1.02, 1.0
        if c_state == "investigating":
            return math.sin(ph * 1.4) * 3.5, -1.0, 1.0, 1.0
        if c_state == "waiting_approval":
            return 0.0, math.sin(ph * 1.2) * 1.8, 1.0, 1.0
        if c_state == "repairing":
            return math.cos(ph * 2.0) * 1.5, abs(math.sin(ph * 2.0)) * -2.8, 1.0, 1.0
        if c_state == "repair_success":
            return 0.0, -2.5 + math.sin(ph * 1.5) * 1.5, 1.02, 1.0
        if c_state == "repair_fail":
            return 0.0, 3.0, 0.98, 0.96
        if c_state == "irritated":
            return math.sin(ph * 5.0) * 2.8, -1.0, 1.01, 1.0
        if c_state == "sleeping":
            return 0.0, 2.0 + math.sin(ph * 0.5) * 1.0, 0.98, 0.82
        if c_state == "celebrating":
            return math.sin(ph * 1.5) * 1.8, -abs(math.sin(ph * 2.2)) * 6.0, 1.03, 1.0
        if c_state == "handoff":
            return math.sin(ph * 1.6) * 3.2, -1.5, 1.01, 1.0
        if c_state == "overheating":
            return math.sin(ph * 4.5) * 2.0, -2.0 + math.cos(ph * 3.0) * 1.2, 1.02, 1.0
        return 0.0, 0.0, 1.0, 1.0

    def paintEvent(self, _event) -> None:
        if not self._render_enabled:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w = float(self.width())
        h = float(self.height())
        c_state = canonical_state(self._state)
        mascot_hex = MASCOT_COLORS.get(self._mascot, BRAND)
        state_hex = STATE_ACCENTS.get(c_state, mascot_hex)
        m_col = QColor(mascot_hex)
        s_col = QColor(state_hex)

        # 1. Stage backdrop card (soft neutral cushion ensuring dark hoodies & pompadours
        #    remain crisp regardless of desktop wallpaper, plus state-coded border)
        stage_rect = QRectF(2.0, 2.0, w - 4.0, h - 4.0)
        rad = min(16.0, w * 0.16)

        if c_state == "handoff" and self._previous_mascot:
            prev_col = QColor(MASCOT_COLORS.get(self._previous_mascot, mascot_hex))
            grad = QLinearGradient(stage_rect.topLeft(), stage_rect.bottomRight())
            c1 = QColor(prev_col); c1.setAlpha(38)
            c2 = QColor(m_col); c2.setAlpha(46)
            grad.setColorAt(0.0, c1)
            grad.setColorAt(1.0, c2)
            p.setBrush(QBrush(grad))
        else:
            rg = QRadialGradient(QPointF(w * 0.5, h * 0.52), w * 0.52)
            center_c = QColor("#FAF8F5") if c_state != "sleeping" else QColor("#EEF2FF")
            center_c.setAlpha(242)
            edge_c = QColor(s_col if c_state != "idle" else m_col)
            edge_c.setAlpha(34 if c_state == "idle" else 56)
            rg.setColorAt(0.0, center_c)
            rg.setColorAt(1.0, edge_c)
            p.setBrush(QBrush(rg))

        border_col = QColor(m_col if c_state == "idle" else s_col)
        border_col.setAlpha(95 if c_state == "idle" else 165)
        p.setPen(QPen(border_col, 1.5))
        p.drawRoundedRect(stage_rect, rad, rad)

        # 2. Background state aura / kinetic rings (drawn behind mascot)
        self._draw_background_state_aura(p, w, h, c_state, s_col, m_col)

        # 3. Character sprite OR graceful neutral architectural fallback
        dx, dy, sc_mul, opacity = self._compute_kinetic_pose(c_state)
        if self._has_art and not self._pixmap.isNull():
            p.save()
            p.setOpacity(opacity)
            dpr = max(1.0, float(self._pixmap.devicePixelRatio() or 1.0))
            pw = (self._pixmap.width() / dpr) * sc_mul
            ph_px = (self._pixmap.height() / dpr) * sc_mul
            px = (w - pw) * 0.5 + dx
            py = (h - ph_px) * 0.5 + dy
            p.drawPixmap(QRectF(px, py, pw, ph_px), self._pixmap, QRectF(self._pixmap.rect()))
            p.restore()
        else:
            self._draw_neutral_fallback(p, w, h, m_col, s_col, c_state)

        # 4. Foreground vector state overlay (distinct per state, zero emoji)
        self._draw_foreground_state_overlay(p, w, h, c_state, s_col, m_col)
        p.end()

    def _draw_neutral_fallback(
        self,
        p: QPainter,
        w: float,
        h: float,
        m_col: QColor,
        s_col: QColor,
        c_state: str,
    ) -> None:
        """Zero-initial, zero-emoji architectural crest when character sprites are absent."""
        p.save()
        dash_pen = QPen(m_col, 1.2, Qt.DashLine)
        p.setPen(dash_pen)
        p.setBrush(Qt.NoBrush)
        inset = w * 0.14
        p.drawRoundedRect(QRectF(inset, inset, w - 2 * inset, h - 2 * inset), 10.0, 10.0)

        # Geometric diamond crest (never character initials or emoji)
        cx, cy = w * 0.5, h * 0.43
        r = w * 0.13
        diamond = QPainterPath()
        diamond.moveTo(cx, cy - r)
        diamond.lineTo(cx + r, cy)
        diamond.lineTo(cx, cy + r)
        diamond.lineTo(cx - r, cy)
        diamond.closeSubpath()
        fill_c = QColor(s_col if c_state != "idle" else m_col)
        fill_c.setAlpha(55)
        p.setBrush(fill_c)
        p.setPen(QPen(s_col if c_state != "idle" else m_col, 1.6))
        p.drawPath(diamond)

        f = QFont("DejaVu Sans", max(6, int(round(w * 0.068))))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(MUTED))
        p.drawText(QRectF(6.0, h * 0.62, w - 12.0, h * 0.24), Qt.AlignCenter, "Sprite slot")
        p.restore()

    def _draw_background_state_aura(
        self,
        p: QPainter,
        w: float,
        h: float,
        c_state: str,
        s_col: QColor,
        m_col: QColor,
    ) -> None:
        p.save()
        cx, cy = w * 0.5, h * 0.5
        ph = 0.0 if self._reduced_motion else self._phase

        if c_state == "noticing":
            for i in range(2):
                pulse = 0.0 if self._reduced_motion else ((ph * 0.35 + i * 0.5) % 1.0)
                r = w * (0.30 + pulse * 0.16)
                c = QColor(s_col)
                c.setAlpha(int(110 * (1.0 - pulse * 0.7)))
                p.setPen(QPen(c, 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(cx, cy), r, r)
        elif c_state == "investigating":
            # Diagnostic radar sweep arc
            p.setBrush(Qt.NoBrush)
            c = QColor(s_col); c.setAlpha(135)
            p.setPen(QPen(c, 2.0))
            arc_r = w * 0.41
            start_deg = int(((ph * 45.0) % 360.0) * 16)
            p.drawArc(QRectF(cx - arc_r, cy - arc_r, arc_r * 2, arc_r * 2), start_deg, 110 * 16)
        elif c_state == "repairing":
            # Segmented rotating gear/work ring
            c = QColor(s_col); c.setAlpha(140)
            pen = QPen(c, 2.2, Qt.CustomDashLine)
            pen.setDashPattern([3.0, 3.0])
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.translate(cx, cy)
            if not self._reduced_motion:
                p.rotate((ph * 28.0) % 360.0)
            r = w * 0.42
            p.drawEllipse(QPointF(0.0, 0.0), r, r)
        elif c_state in ("repair_success", "celebrating"):
            c = QColor(s_col); c.setAlpha(95)
            p.setPen(QPen(c, 2.0))
            p.setBrush(Qt.NoBrush)
            r = w * 0.42
            p.drawEllipse(QPointF(cx, cy), r, r)
        elif c_state in ("repair_fail", "irritated"):
            c = QColor(s_col); c.setAlpha(95)
            p.setPen(QPen(c, 1.8, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            r = w * 0.42
            p.drawEllipse(QPointF(cx, cy), r, r)
        elif c_state == "overheating":
            # Rising wavy heat shimmer lines behind top of character
            for idx, x_frac in enumerate((0.26, 0.50, 0.74)):
                path = QPainterPath()
                bx = w * x_frac
                top_y = h * 0.08
                bot_y = h * 0.34
                wave = 3.5 * math.sin(ph * 2.0 + idx) if not self._reduced_motion else 2.5
                path.moveTo(bx, bot_y)
                path.cubicTo(bx - wave, h * 0.24, bx + wave, h * 0.16, bx, top_y)
                hc = QColor("#EA580C" if idx != 1 else "#DC2626")
                hc.setAlpha(155)
                p.setPen(QPen(hc, 2.0, Qt.SolidLine, Qt.RoundCap))
                p.drawPath(path)
        elif c_state == "handoff":
            c = QColor(m_col); c.setAlpha(120)
            p.setPen(QPen(c, 1.8, Qt.DashDotLine))
            p.setBrush(Qt.NoBrush)
            r = w * 0.42
            p.drawEllipse(QPointF(cx, cy), r, r)
        p.restore()

    def _draw_badge_disc(self, p: QPainter, bx: float, by: float, br: float, col: QColor) -> None:
        bg = QColor("#FFFFFF")
        bg.setAlpha(238)
        p.setBrush(bg)
        p.setPen(QPen(col, 1.8))
        p.drawEllipse(QPointF(bx, by), br, br)

    def _draw_foreground_state_overlay(
        self,
        p: QPainter,
        w: float,
        h: float,
        c_state: str,
        s_col: QColor,
        m_col: QColor,
    ) -> None:
        """Render crisp painted vector state iconography (zero supplementary-plane emoji)."""
        if c_state == "idle":
            # Subtle calm status pip in bottom-right
            p.save()
            pip_c = QColor("#10B981")
            p.setBrush(pip_c)
            p.setPen(QPen(QColor("#FFFFFF"), 1.5))
            p.drawEllipse(QPointF(w - 12.0, h - 12.0), 4.5, 4.5)
            p.restore()
            return

        p.save()
        bx, by = w - 17.0, 17.0
        br = max(10.0, w * 0.105)
        ph = 0.0 if self._reduced_motion else self._phase

        if c_state == "noticing":
            # Vector alert '!' badge
            self._draw_badge_disc(p, bx, by, br, s_col)
            pen = QPen(s_col, 2.4, Qt.SolidLine, Qt.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(bx, by - br * 0.45), QPointF(bx, by + br * 0.08))
            p.setBrush(s_col)
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(bx, by + br * 0.42), 1.6, 1.6)

        elif c_state == "investigating":
            # Vector magnifying glass
            self._draw_badge_disc(p, bx, by, br, s_col)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(s_col, 2.0, Qt.SolidLine, Qt.RoundCap))
            lr = br * 0.36
            p.drawEllipse(QPointF(bx - 1.5, by - 1.5), lr, lr)
            p.drawLine(
                QPointF(bx - 1.5 + lr * 0.72, by - 1.5 + lr * 0.72),
                QPointF(bx + br * 0.46, by + br * 0.46),
            )

        elif c_state == "waiting_approval":
            # Vector padlock badge (explicit approval required)
            self._draw_badge_disc(p, bx, by, br, s_col)
            p.setPen(QPen(s_col, 1.8, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            shackle_w = br * 0.52
            p.drawArc(
                QRectF(bx - shackle_w * 0.5, by - br * 0.52, shackle_w, br * 0.56),
                0,
                180 * 16,
            )
            p.setBrush(s_col)
            body_w, body_h = br * 0.76, br * 0.56
            p.drawRoundedRect(
                QRectF(bx - body_w * 0.5, by - br * 0.06, body_w, body_h),
                2.0,
                2.0,
            )

        elif c_state == "repairing":
            # Vector rotating gear badge
            self._draw_badge_disc(p, bx, by, br, s_col)
            p.translate(bx, by)
            if not self._reduced_motion:
                p.rotate((ph * 40.0) % 360.0)
            p.setPen(QPen(s_col, 2.0, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            gr = br * 0.34
            p.drawEllipse(QPointF(0.0, 0.0), gr, gr)
            for k in range(6):
                ang = k * (math.pi / 3.0)
                p.drawLine(
                    QPointF(math.cos(ang) * gr, math.sin(ang) * gr),
                    QPointF(math.cos(ang) * (br * 0.56), math.sin(ang) * (br * 0.56)),
                )

        elif c_state == "repair_success":
            # Vector verified checkmark seal
            self._draw_badge_disc(p, bx, by, br, s_col)
            chk = QPainterPath()
            chk.moveTo(bx - br * 0.42, by + br * 0.02)
            chk.lineTo(bx - br * 0.10, by + br * 0.36)
            chk.lineTo(bx + br * 0.46, by - br * 0.32)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(s_col, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(chk)

        elif c_state == "repair_fail":
            # Vector crimson X badge
            self._draw_badge_disc(p, bx, by, br, s_col)
            p.setPen(QPen(s_col, 2.3, Qt.SolidLine, Qt.RoundCap))
            d = br * 0.36
            p.drawLine(QPointF(bx - d, by - d), QPointF(bx + d, by + d))
            p.drawLine(QPointF(bx - d, by + d), QPointF(bx + d, by - d))

        elif c_state == "irritated":
            # Classic comic 4-curve tension cross-vein mark
            self._draw_badge_disc(p, bx, by, br, s_col)
            p.setPen(QPen(s_col, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            d = br * 0.46
            g = br * 0.14
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                vein = QPainterPath()
                vein.moveTo(bx + sx * d, by + sy * g)
                vein.lineTo(bx + sx * g, by + sy * g)
                vein.lineTo(bx + sx * g, by + sy * d)
                p.drawPath(vein)

        elif c_state == "sleeping":
            # Three rising painted geometric 'Z' sleep glyphs (zero emoji)
            drift = 0.0 if self._reduced_motion else math.sin(ph * 0.9) * 2.5
            specs = [
                (w - 28.0, 28.0 + drift * 0.5, 5.0),
                (w - 19.0, 19.0 + drift * 0.8, 6.5),
                (w - 11.0, 10.0 + drift, 8.0),
            ]
            p.setBrush(Qt.NoBrush)
            for zx, zy, zs in specs:
                zpath = QPainterPath()
                zpath.moveTo(zx - zs * 0.5, zy - zs * 0.5)
                zpath.lineTo(zx + zs * 0.5, zy - zs * 0.5)
                zpath.lineTo(zx - zs * 0.5, zy + zs * 0.5)
                zpath.lineTo(zx + zs * 0.5, zy + zs * 0.5)
                p.setPen(QPen(QColor("#FFFFFF"), 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(zpath)
                p.setPen(QPen(s_col, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.drawPath(zpath)

        elif c_state == "celebrating":
            # Three 4-point diamond sparkle stars around upper stage
            tw = 1.0 if self._reduced_motion else (0.85 + 0.2 * math.sin(ph * 2.5))
            stars = [
                (16.0, 20.0, 7.5 * tw, QColor("#F59E0B")),
                (w - 16.0, 16.0, 8.5 * tw, QColor("#10B981")),
                (w - 26.0, 32.0, 5.5 * tw, QColor("#EC4899")),
            ]
            for sx, sy, sr, scol in stars:
                star = QPainterPath()
                star.moveTo(sx, sy - sr)
                star.quadTo(sx, sy, sx + sr, sy)
                star.quadTo(sx, sy, sx, sy + sr)
                star.quadTo(sx, sy, sx - sr, sy)
                star.quadTo(sx, sy, sx, sy - sr)
                star.closeSubpath()
                p.setBrush(scol)
                p.setPen(QPen(QColor("#FFFFFF"), 1.0))
                p.drawPath(star)

        elif c_state == "handoff":
            # Bidirectional handoff arrows badge
            self._draw_badge_disc(p, bx, by, br, m_col)
            p.setPen(QPen(m_col, 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            d = br * 0.42
            # Top right-pointing arrow
            p.drawLine(QPointF(bx - d, by - 2.5), QPointF(bx + d, by - 2.5))
            p.drawLine(QPointF(bx + d - 3.5, by - 5.5), QPointF(bx + d, by - 2.5))
            # Bottom left-pointing arrow
            p.drawLine(QPointF(bx + d, by + 2.5), QPointF(bx - d, by + 2.5))
            p.drawLine(QPointF(bx - d + 3.5, by + 5.5), QPointF(bx - d, by + 2.5))

        elif c_state == "overheating":
            # Vector thermometer gauge badge
            self._draw_badge_disc(p, bx, by, br, QColor("#DC2626"))
            p.setPen(QPen(QColor("#DC2626"), 2.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(bx, by - br * 0.48), QPointF(bx, by + br * 0.22))
            p.setBrush(QColor("#DC2626"))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(bx, by + br * 0.32), br * 0.26, br * 0.26)

        p.restore()


class QtCompanionWindow(QWidget):
    """Non-intrusive floating desktop companion widget with 12-state engine & persistence."""

    visibilityChanged = Signal(bool)
    mascotChanged = Signal(str)
    stateChanged = Signal(str)
    positionPersisted = Signal(int, int)
    openCommandCenterRequested = Signal()

    STATES = sorted(set(EXPRESSION_STATES) | set(STATE_LABELS.keys()))

    def __init__(
        self,
        mascot: str = "sebashian",
        *,
        scale: float = 1.0,
        always_on_top: bool = True,
        reduced_motion: bool = False,
        respect_quiet_hours: bool = True,
        enabled: bool = True,
        persist_config: bool = True,
        idle_sleep_seconds: float = 180.0,
        initial_pos: Optional[Tuple[int, int]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.mascot = mascot if mascot in MASCOT_SPECS else "sebashian"
        self.state = "idle"
        self.scale = max(0.75, min(1.75, float(scale)))
        self.always_on_top = bool(always_on_top)
        self.reduced_motion = bool(reduced_motion)
        self.respect_quiet_hours = bool(respect_quiet_hours)
        self.enabled = bool(enabled)
        self.persist_config = bool(persist_config)
        self._drag_offset: Optional[QPoint] = None
        self._did_drag: bool = False
        self._pulse_phase: int = 0
        self._preview_only_state = False
        self._shutdown = False

        self.engine = CompanionStateEngine(
            mascot=self.mascot,
            enabled=self.enabled,
            idle_sleep_seconds=idle_sleep_seconds,
        )

        self._apply_window_flags(show_after=False)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("SoftShell Companion")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(6)

        # Speech bubble (hidden when silent)
        self.bubbleFrame = QFrame()
        self.bubbleFrame.setStyleSheet(
            f"QFrame {{ background: #FFFDF7; border: 1px solid {BORDER}; border-radius: 10px; }}"
        )
        bl = QVBoxLayout(self.bubbleFrame)
        bl.setContentsMargins(10, 8, 10, 8)
        bl.setSpacing(2)
        self.bubbleLabel = QLabel("")
        self.bubbleLabel.setWordWrap(True)
        self.bubbleLabel.setStyleSheet(
            f"color: {NAVY}; font-size: 8.5pt; background: transparent; border: none;"
        )
        bl.addWidget(self.bubbleLabel)
        add_shadow(self.bubbleFrame, blur=12, y=2, opacity=18)
        self.bubbleFrame.hide()
        outer.addWidget(self.bubbleFrame)

        # Companion card body
        self.cardFrame = QFrame()
        cl = QVBoxLayout(self.cardFrame)
        cl.setContentsMargins(10, 8, 10, 10)
        cl.setSpacing(6)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)
        self.accentDot = QFrame()
        self.accentDot.setFixedSize(6, 14)
        top.addWidget(self.accentDot)
        self.nameLabel = QLabel("")
        top.addWidget(self.nameLabel, 1)
        self.hideBtn = QPushButton("×")
        self.hideBtn.setFixedSize(20, 20)
        self.hideBtn.setToolTip("Hide companion (re-open anytime from Command Center)")
        self.hideBtn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {MUTED}; border: none; font-weight: 700; font-size: 10pt; }}"
            f"QPushButton:hover {{ color: {BRAND_ON}; }}"
        )
        self.hideBtn.clicked.connect(self.hide_companion)
        top.addWidget(self.hideBtn)
        cl.addLayout(top)

        # 12-state visual stage (aliased as `self.artSlot` for backward compatibility)
        self.stageWidget = CompanionStageWidget(
            self.mascot,
            size=int(round(118 * self.scale)),
            state=self.state,
            load_artwork=self.enabled,
        )
        self.stageWidget.set_reduced_motion(self.reduced_motion)
        self.artSlot = self.stageWidget
        cl.addWidget(self.stageWidget, alignment=Qt.AlignCenter)

        self.artworkStatusLabel = QLabel("")
        self.artworkStatusLabel.setAlignment(Qt.AlignCenter)
        self.artworkStatusLabel.setWordWrap(True)
        self.artworkStatusLabel.setStyleSheet(
            f"color: {MUTED}; font-size: 8pt; background: transparent; border: none;"
        )
        cl.addWidget(self.artworkStatusLabel)

        self.roleLabel = QLabel("")
        self.roleLabel.setAlignment(Qt.AlignCenter)
        self.roleLabel.setWordWrap(True)
        cl.addWidget(self.roleLabel)

        self.statePill = QLabel("")
        self.statePill.setAlignment(Qt.AlignCenter)
        cl.addWidget(self.statePill)

        add_shadow(self.cardFrame, blur=16, y=3, opacity=22)
        outer.addWidget(self.cardFrame)

        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(self.dismiss_speech)

        self._motion_timer = QTimer(self)
        self._motion_timer.setInterval(120)
        self._motion_timer.timeout.connect(self._tick_motion)

        self._idle_timer = QTimer(self)
        self._idle_timer.setInterval(5000)
        self._idle_timer.timeout.connect(self._check_idle_sleep)
        # Hidden companions do not run idle bookkeeping; show_companion starts this timer.

        self._sync_visuals()
        self._restore_or_place_position(initial_pos=initial_pos)

    def _apply_window_flags(self, show_after: bool = False) -> None:
        was_visible = self.isVisible()
        flags = Qt.Tool | Qt.FramelessWindowHint
        if self.always_on_top:
            flags |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        if show_after or was_visible:
            self.show()

    def _clamp_to_screen(self, x: int, y: int) -> QPoint:
        try:
            pt = QPoint(int(x), int(y))
            screen = QApplication.screenAt(pt) or QApplication.primaryScreen()
            if screen:
                avail = screen.availableGeometry()
                w = max(120, self.width() or int(round(208 * self.scale)))
                h = max(140, self.height() or int(round(230 * self.scale)))
                cx = max(avail.left(), min(int(x), avail.right() - w))
                cy = max(avail.top(), min(int(y), avail.bottom() - h))
                return QPoint(cx, cy)
        except Exception:
            pass
        return QPoint(int(x), int(y))

    def _restore_or_place_position(self, initial_pos: Optional[Tuple[int, int]] = None) -> None:
        if initial_pos is not None and initial_pos[0] is not None and initial_pos[1] is not None:
            self.move(self._clamp_to_screen(initial_pos[0], initial_pos[1]))
            return
        try:
            from ..config import load_config

            cfg = load_config()
            if cfg.companion.x is not None and cfg.companion.y is not None:
                self.move(self._clamp_to_screen(cfg.companion.x, cfg.companion.y))
                return
        except Exception:
            pass
        self._place_default_corner()

    def _place_default_corner(self) -> None:
        try:
            screen = QApplication.primaryScreen()
            if screen:
                avail = screen.availableGeometry()
                w = int(round(210 * self.scale))
                h = int(round(230 * self.scale))
                x = max(avail.left() + 16, avail.right() - w - 28)
                y = max(avail.top() + 32, avail.bottom() - h - 36)
                self.move(x, y)
        except Exception:
            pass

    def save_position(self, x: Optional[int] = None, y: Optional[int] = None) -> Tuple[int, int]:
        """Persist current or provided companion coordinates to config.toml."""
        px = int(self.x() if x is None else x)
        py = int(self.y() if y is None else y)
        clamped = self._clamp_to_screen(px, py)
        self.move(clamped)
        if self.persist_config:
            try:
                from ..config import load_config, save_config

                cfg = load_config()
                cfg.companion.x = int(clamped.x())
                cfg.companion.y = int(clamped.y())
                save_config(cfg)
            except Exception:
                pass
        self.positionPersisted.emit(int(clamped.x()), int(clamped.y()))
        return int(clamped.x()), int(clamped.y())

    def reset_position(self) -> None:
        """Clear persisted `(x, y)` coordinates and return companion to default corner."""
        if self.persist_config:
            try:
                from ..config import load_config, save_config

                cfg = load_config()
                cfg.companion.x = None
                cfg.companion.y = None
                save_config(cfg)
            except Exception:
                pass
        self._place_default_corner()

    def _sync_visuals(self) -> None:
        if not self.enabled:
            # Disabled means no sprite lookup, painting, speech, or motion work.
            self.stageWidget.set_render_enabled(False)
            return
        spec = MASCOT_SPECS.get(self.mascot, MASCOT_SPECS["sebashian"])
        m_color = MASCOT_COLORS.get(self.mascot, BRAND)
        c_state = canonical_state(self.state)
        pill_color = m_color if c_state == "idle" else STATE_ACCENTS.get(c_state, m_color)

        w = int(round(212 * self.scale))
        self.setFixedWidth(w)
        art_px = int(round(118 * self.scale))
        self.stageWidget._size = art_px
        self.stageWidget.setFixedSize(art_px, art_px)
        self.stageWidget.set_reduced_motion(self.reduced_motion)
        self.stageWidget.refresh_artwork(
            mascot=self.mascot,
            state=self.state,
            previous_mascot=self.engine.previous_mascot,
        )
        self.artworkStatusLabel.setText(self.stageWidget.artwork_caption)
        self.artworkStatusLabel.setToolTip(self.stageWidget.accessibleDescription())

        self.cardFrame.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border: 1.5px solid {_rgba(pill_color, 0.45)}; border-radius: 14px; }}"
        )
        self.accentDot.setStyleSheet(f"QFrame {{ background: {m_color}; border-radius: 3px; border: none; }}")
        self.nameLabel.setText(spec["name"])
        self.nameLabel.setStyleSheet(
            f"color: {NAVY}; font-weight: 700; font-size: {max(8, int(round(9.5 * self.scale)))}pt; background: transparent; border: none;"
        )
        self.roleLabel.setText(spec["role"])
        self.roleLabel.setStyleSheet(
            f"color: {MUTED}; font-size: {max(7, int(round(7.5 * self.scale)))}pt; background: transparent; border: none;"
        )
        st_label = STATE_LABELS.get(self.state, STATE_LABELS.get(c_state, self.state))
        if self._preview_only_state:
            st_label = f"Preview only · {st_label}"
        self.statePill.setText(st_label)
        self.statePill.setStyleSheet(
            f"color: {pill_color}; background: {_rgba(pill_color, 0.12)}; border: 1px solid {_rgba(pill_color, 0.30)}; "
            f"border-radius: 8px; padding: 3px 8px; font-size: 8pt; font-weight: 600;"
        )
        self.setAccessibleName(f"SoftShell Companion — {spec['name']} ({st_label})")
        self.adjustSize()

    def _tick_motion(self) -> None:
        if not self.enabled or self.reduced_motion or not self.isVisible():
            return
        self.stageWidget.advance_phase(0.42)
        self._pulse_phase = (self._pulse_phase + 1) % 8
        c_state = canonical_state(self.state)
        m_color = MASCOT_COLORS.get(self.mascot, BRAND)
        pill_color = m_color if c_state == "idle" else STATE_ACCENTS.get(c_state, m_color)
        alpha = 0.56 if self._pulse_phase < 4 else 0.36
        self.cardFrame.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border: 1.5px solid {_rgba(pill_color, alpha)}; border-radius: 14px; }}"
        )

    def _check_idle_sleep(self) -> None:
        if not self.enabled:
            return
        tr = self.engine.check_idle_sleep(generate_speech=self.isVisible())
        if tr is not None:
            self.state = tr.state
            if self.isVisible():
                self._sync_visuals()
            self.stateChanged.emit(self.state)

    def quiet_hours_active(self) -> bool:
        if not self.respect_quiet_hours:
            return False
        try:
            from ..watch.config import load_watch_config

            wcfg = load_watch_config()
            return is_in_quiet_hours(wcfg.quiet_hours_start, wcfg.quiet_hours_end)
        except Exception:
            return False

    def set_enabled(self, enabled: bool) -> None:
        if self._shutdown and enabled:
            return
        enabled = bool(enabled)
        if self.enabled == enabled:
            return
        self.enabled = enabled
        self.engine.enabled = enabled
        if not enabled:
            self._motion_timer.stop()
            self._idle_timer.stop()
            self._bubble_timer.stop()
            self.bubbleFrame.hide()
            self.stageWidget.set_render_enabled(False)
            self.hide_companion()
            return

        self.stageWidget.set_render_enabled(True)
        self._sync_visuals()
        if self.isVisible():
            self._idle_timer.start()

    def dispatch_event(
        self,
        event: str,
        detail: Optional[str] = None,
        *,
        mascot: Optional[str] = None,
        cpu_percent: Optional[float] = None,
        force_speech: bool = False,
        preview_only: bool = False,
    ) -> Optional[CompanionTransition]:
        """Process a genuine event without rendering while disabled or hidden."""
        if not self.enabled or self._shutdown:
            return None
        visible = self.isVisible()
        tr = self.engine.dispatch_event(
            event,
            detail=detail,
            mascot=mascot,
            cpu_percent=cpu_percent,
            generate_speech=visible,
            allow_preview_state=preview_only,
        )
        if tr.ignored:
            return tr
        self.mascot = tr.mascot
        self.state = tr.state
        self._preview_only_state = bool(preview_only)
        if visible:
            self._sync_visuals()
        self.stateChanged.emit(self.state)
        if visible and tr.speech:
            urgent = (
                force_speech
                or tr.alert_state is not None
                or tr.state in ("waiting_approval", "repair_fail", "overheating", "handoff")
            )
            self.show_speech(tr.speech, force=urgent)
        return tr

    def set_mascot(self, mascot: str, announce_handoff: bool = False) -> None:
        mid = (mascot or "").lower()
        if mid not in MASCOT_SPECS:
            return
        prev = self.mascot
        if announce_handoff and prev != mid and self.enabled:
            tr = self.engine.dispatch_event(
                "mascot_switched", mascot=mid, generate_speech=self.isVisible()
            )
            self.mascot = tr.mascot
            self.state = tr.state
            if self.isVisible():
                self._sync_visuals()
                if tr.speech:
                    self.show_speech(tr.speech, force=True)
            self.stateChanged.emit(self.state)
        else:
            self.mascot = mid
            self.engine.mascot = mid
            if self.enabled and self.isVisible():
                self._sync_visuals()
        self.mascotChanged.emit(mid)

    def set_state(self, state: str, speech: Optional[str] = None, *, force_speech: bool = False) -> None:
        if not self.enabled or state not in self.STATES:
            return
        c_st = canonical_state(state)
        tr = self.engine.dispatch_event(c_st, generate_speech=False)
        if tr.ignored:
            return
        if state == "repair_fail" and tr.state in ("irritated", "overheating"):
            self.state = tr.state
        else:
            # Preserve legacy keys (eye_roll, overheat, retired) for label compatibility.
            self.state = state
        self._preview_only_state = False
        if self.isVisible():
            self._sync_visuals()
        self.stateChanged.emit(self.state)
        msg = speech if speech is not None else None
        if msg and self.isVisible():
            self.show_speech(msg, force=force_speech or c_st in ("waiting_approval", "repair_fail"))

    def set_scale(self, scale: float, *, persist: bool = False) -> None:
        self.scale = max(0.75, min(1.75, float(scale)))
        if self.enabled and self.isVisible():
            self._sync_visuals()
        if persist and self.persist_config:
            try:
                from ..config import load_config, save_config

                cfg = load_config()
                cfg.companion.scale = float(self.scale)
                save_config(cfg)
            except Exception:
                pass

    def set_always_on_top(self, enabled: bool, *, persist: bool = False) -> None:
        self.always_on_top = bool(enabled)
        self._apply_window_flags(show_after=self.isVisible())
        if persist and self.persist_config:
            try:
                from ..config import load_config, save_config

                cfg = load_config()
                cfg.companion.always_on_top = bool(self.always_on_top)
                save_config(cfg)
            except Exception:
                pass

    def set_reduced_motion(self, enabled: bool, *, persist: bool = False) -> None:
        self.reduced_motion = bool(enabled)
        if self.reduced_motion or not self.enabled or not self.isVisible():
            self._motion_timer.stop()
        elif not self._motion_timer.isActive():
            self._motion_timer.start()
        self.stageWidget.set_reduced_motion(self.reduced_motion)
        if self.enabled and self.isVisible():
            self._sync_visuals()
        if persist and self.persist_config:
            try:
                from ..config import load_config, save_config

                cfg = load_config()
                cfg.companion.reduced_motion = bool(self.reduced_motion)
                save_config(cfg)
            except Exception:
                pass

    def show_speech(self, text: str, duration_ms: int = 4500, *, force: bool = False) -> bool:
        """Display a brief non-blocking speech bubble unless suppressed by quiet hours or disabled."""
        if not text or not self.enabled or not self.isVisible():
            return False
        if not force and self.quiet_hours_active():
            return False
        self.bubbleLabel.setText(text[:240])
        self.bubbleFrame.show()
        self.adjustSize()
        self._bubble_timer.start(max(1200, int(duration_ms)))
        return True

    def dismiss_speech(self) -> None:
        self.bubbleFrame.hide()
        self.adjustSize()

    def show_companion(self) -> None:
        if not self.enabled or self._shutdown:
            return
        self._sync_visuals()
        self.show()
        if not self._idle_timer.isActive():
            self._idle_timer.start()
        self.raise_()
        if not self.reduced_motion and not self._motion_timer.isActive():
            self._motion_timer.start()
        self.visibilityChanged.emit(True)

    def hide_companion(self) -> None:
        self._motion_timer.stop()
        self._idle_timer.stop()
        self._bubble_timer.stop()
        self.bubbleFrame.hide()
        self.hide()
        self.visibilityChanged.emit(False)

    def shutdown(self) -> None:
        """Stop all timers and clear engine listeners cleanly (leak-free teardown)."""
        if self._shutdown:
            return
        self._shutdown = True
        self._motion_timer.stop()
        self._bubble_timer.stop()
        self._idle_timer.stop()
        self.engine.clear_listeners()
        self.stageWidget.set_render_enabled(False)
        self.hide()

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)

    # Mouse drag + context menu
    def mousePressEvent(self, event) -> None:
        self.engine.last_activity_at = __import__("time").monotonic()
        if canonical_state(self.state) == "sleeping":
            self.dispatch_event("wake")
        if event.button() == Qt.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._did_drag = False
            event.accept()
        elif event.button() == Qt.RightButton:
            self._open_context_menu(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.LeftButton):
            target = event.globalPosition().toPoint() - self._drag_offset
            clamped = self._clamp_to_screen(target.x(), target.y())
            self.move(clamped)
            self._did_drag = True
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        was_dragging = self._drag_offset is not None and self._did_drag
        self._drag_offset = None
        self._did_drag = False
        if was_dragging:
            self.save_position()
        super().mouseReleaseEvent(event)

    def _open_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        open_act = QAction("Open Command Center", self)
        open_act.triggered.connect(self.openCommandCenterRequested.emit)
        menu.addAction(open_act)

        crew_menu = menu.addMenu("Switch Mascot")
        for mid, spec in MASCOT_SPECS.items():
            act = QAction(f"{spec['name']} — {spec['role']}", self)
            act.setCheckable(True)
            act.setChecked(mid == self.mascot)
            act.triggered.connect(lambda _c=False, m=mid: self.set_mascot(m, announce_handoff=True))
            crew_menu.addAction(act)

        scale_menu = menu.addMenu("Scale")
        for label, val in [("75%", 0.75), ("100%", 1.0), ("125%", 1.25), ("150%", 1.5)]:
            act = QAction(label, self)
            act.setCheckable(True)
            act.setChecked(abs(self.scale - val) < 0.05)
            act.triggered.connect(lambda _c=False, s=val: self.set_scale(s, persist=True))
            scale_menu.addAction(act)

        reset_pos_act = QAction("Reset position", self)
        reset_pos_act.triggered.connect(self.reset_position)
        menu.addAction(reset_pos_act)

        top_act = QAction("Always on top", self)
        top_act.setCheckable(True)
        top_act.setChecked(self.always_on_top)
        top_act.triggered.connect(lambda chk: self.set_always_on_top(chk, persist=True))
        menu.addAction(top_act)

        rm_act = QAction("Reduced motion", self)
        rm_act.setCheckable(True)
        rm_act.setChecked(self.reduced_motion)
        rm_act.triggered.connect(lambda chk: self.set_reduced_motion(chk, persist=True))
        menu.addAction(rm_act)

        menu.addSeparator()
        hide_act = QAction("Hide companion", self)
        hide_act.triggered.connect(self.hide_companion)
        menu.addAction(hide_act)
        menu.exec(global_pos)
