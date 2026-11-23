"""Reusable Qt components — cards, stats, charts, helpers."""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QLabel, QFrame, QVBoxLayout, QHBoxLayout, QProgressBar, QPushButton, QGraphicsDropShadowEffect
)
from PySide6.QtCore import Qt, QSize, QTimer, Signal
from PySide6.QtGui import QColor, QPixmap, QPainter
from .qt_theme import SUCCESS, WARNING, DANGER, MUTED, BRAND, BRAND_LOGO, NAVY, BLUE, CARD_BG, BORDER, MASCOT_COLORS


def _rgba(hex_color: str, alpha: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha:.2f})"


def add_shadow(w: QWidget, blur=18, y=2, opacity=10):
    eff = QGraphicsDropShadowEffect(w)
    eff.setBlurRadius(blur)
    eff.setOffset(0, y)
    eff.setColor(QColor(0, 0, 0, opacity))
    w.setGraphicsEffect(eff)

def icon_label(text: str, size: int = 14) -> QLabel:
    l = QLabel(text)
    l.setStyleSheet(f"font-size: {size}pt; background: transparent;")
    l.setAlignment(Qt.AlignCenter)
    return l

class Card(QFrame):
    def __init__(self, accent: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("cardAccent" if accent else "card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16,16,16,16)
        lay.setSpacing(8)
        self.content = lay
        add_shadow(self, blur=16, y=3, opacity=12)
    def layout(self):
        return self.content

class StatCard(QFrame):
    """Modern stat card with icon, value, label, progress, trend."""
    def __init__(self, icon: str, title: str, value: str, sub: str = "", pct: float | None = None, bar_name: str = "cpuBar", parent=None):
        super().__init__(parent)
        self.setObjectName("statCard")
        self.setFixedHeight(116)
        add_shadow(self, blur=12, y=2, opacity=10)
        v = QVBoxLayout(self)
        v.setContentsMargins(14,12,14,12)
        v.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(8)
        ic = QLabel(icon)
        ic.setFixedSize(32,32)
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet("background: #F1F5F9; border-radius: 8px; font-size: 13pt;")
        top.addWidget(ic)
        titleBox = QVBoxLayout()
        titleBox.setSpacing(1)
        tl = QLabel(title.upper())
        tl.setObjectName("metricLabel")
        # The sub-line is always created so it can be updated later
        # (e.g. GPU metrics refresh) without rebuilding the card.
        sv = QLabel(sub or "")
        sv.setObjectName("cardSub")
        sv.setStyleSheet(f"color: {MUTED}; font-size: 8pt;")
        sv.setWordWrap(False)
        titleBox.addWidget(tl)
        titleBox.addWidget(sv)
        self.subLbl = sv
        top.addLayout(titleBox)
        top.addStretch()
        v.addLayout(top)
        valLbl = QLabel(value)
        valLbl.setObjectName("metricValue")
        # shrink if long
        if len(value) > 18:
            valLbl.setStyleSheet(f"color: {NAVY}; font-size: 11pt; font-weight: 700;")
        v.addWidget(valLbl)
        self.valueLbl = valLbl
        if pct is not None:
            pb = QProgressBar()
            pb.setObjectName(bar_name)
            pb.setTextVisible(False)
            pb.setFixedHeight(6)
            pb.setRange(0,100)
            pb.setValue(int(max(0,min(100,pct))))
            v.addWidget(pb)
            self.bar = pb
        else:
            self.bar = None
        self._pct = pct

    def set_value(self, value: str, pct: float | None = None):
        self.valueLbl.setText(value)
        if self.bar is not None and pct is not None:
            self.bar.setValue(int(max(0,min(100,pct))))

    def set_sub(self, text: str):
        """Update the secondary line (e.g. live GPU metrics)."""
        self.subLbl.setText(text or "")

class SectionHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", action_text: str = "", parent=None):
        super().__init__(parent)
        h = QHBoxLayout(self)
        h.setContentsMargins(0,0,0,0)
        h.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("sectionTitle")
        left.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName("sectionSub")
            s.setWordWrap(True)
            left.addWidget(s)
        h.addLayout(left)
        h.addStretch()
        if action_text:
            b = QPushButton(action_text)
            b.setObjectName("secondaryBtn")
            h.addWidget(b)
            self.actionBtn = b
        else:
            self.actionBtn = None

class Badge(QLabel):
    def __init__(self, text: str, kind: str = "default", parent=None):
        super().__init__(text, parent)
        mapping = {"default":"badge","warn":"badgeWarn","ok":"badgeOk","danger":"badgeDanger","muted":"badgeMuted"}
        self.setObjectName(mapping.get(kind, "badge"))
        self.setAlignment(Qt.AlignCenter)

class ChartBar(QWidget):
    """Tiny spark/mini bar chart for resource history (no external deps)."""
    def __init__(self, values: list[float] | None = None, color: str = BLUE, parent=None):
        super().__init__(parent)
        self.values = values or [0]*12
        self.color = color
        self.setFixedHeight(28)
        self.setMinimumWidth(80)

    def set_values(self, vals: list[float]):
        self.values = vals[-20:]
        self.update()

    def paintEvent(self, event):
        from PySide6.QtGui import QPainter, QPen, QBrush
        if not self.values: return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        n = len(self.values)
        maxv = max(self.values) if max(self.values) else 1
        bar_w = max(2, (w - (n-1)*3) // n)
        for i, v in enumerate(self.values):
            x = i * (bar_w + 3)
            bh = max(2, int((v/maxv) * (h-4)))
            y = h - bh - 2
            # color alpha by recency
            alpha = 80 + int(120 * i / max(n-1,1))
            col = QColor(self.color)
            if v > 80: col = QColor(DANGER)
            elif v > 60: col = QColor(WARNING)
            col.setAlpha(alpha)
            p.setBrush(QBrush(col))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(x, y, bar_w, bh, 2, 2)
        p.end()

class EmptyState(QFrame):
    def __init__(self, icon: str, title: str, body: str, action: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        v = QVBoxLayout(self)
        v.setContentsMargins(24,24,24,24)
        v.setSpacing(8)
        v.setAlignment(Qt.AlignCenter)
        ic = QLabel(icon)
        ic.setAlignment(Qt.AlignCenter)
        ic.setStyleSheet("font-size: 26pt; background: transparent;")
        v.addWidget(ic)
        t = QLabel(title)
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet(f"font-size: 11pt; font-weight: 600; color: {NAVY}; background: transparent;")
        v.addWidget(t)
        b = QLabel(body)
        b.setAlignment(Qt.AlignCenter)
        b.setWordWrap(True)
        b.setStyleSheet(f"color: {MUTED}; font-size: 9pt; background: transparent;")
        v.addWidget(b)
        if action:
            btn = QPushButton(action)
            btn.setObjectName("secondaryBtn")
            v.addWidget(btn, alignment=Qt.AlignCenter)
            self.actionBtn = btn
        else:
            self.actionBtn = None

class MascotArtSlot(QFrame):
    """Dedicated high-DPI slot for approved illustrated Crab Crew artwork.

    - Renders crisp transparent `.png` / `.svg` / `.webp` artwork when present.
    - Never substitutes placeholder initials (`S`, `C`, `Sv`, `Cl`, `Sh`) or generic crab emoji.
    - Collapses cleanly in compact chrome (`show_empty_frame=False`) or shows an honest
      non-deceptive slot frame (`show_empty_frame=True`) until sprite files are installed.
    """
    def __init__(
        self,
        mascot: str = "sebashian",
        slot: str = "portrait",
        size: int = 48,
        state: str | None = None,
        show_empty_frame: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self._mascot = (mascot or "sebashian").lower()
        self._slot = slot
        self._size = size
        self._state = state
        self._show_empty_frame = show_empty_frame
        self._has_art = False
        self._resolved_path: str | None = None

        self.setFixedSize(size, size)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(0)
        self.imgLabel = QLabel()
        self.imgLabel.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.imgLabel)
        self.refresh_artwork()

    @property
    def has_artwork(self) -> bool:
        return self._has_art

    @property
    def resolved_path(self) -> str | None:
        return self._resolved_path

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
        pix = QPixmap(path_str)
        if not pix.isNull():
            scaled = pix.scaled(target_px, target_px, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            scaled.setDevicePixelRatio(dpr)
            return scaled
        return QPixmap()

    def refresh_artwork(self, mascot: str | None = None, state: str | None = None):
        if mascot is not None:
            self._mascot = mascot.lower()
        if state is not None:
            self._state = state

        from .artwork import resolve_mascot_asset
        asset = resolve_mascot_asset(self._mascot, slot=self._slot, state=self._state)
        color = MASCOT_COLORS.get(self._mascot, BRAND)

        if asset is not None:
            dpr = max(1.0, float(self.devicePixelRatioF() or 1.0))
            target_px = max(16, int(round((self._size - 4) * dpr)))
            scaled = self._load_pixmap(str(asset.path), target_px, dpr)
            if not scaled.isNull():
                self.imgLabel.setText("")
                self.imgLabel.setPixmap(scaled)
                self.setStyleSheet(
                    f"QFrame {{ background: {_rgba(color, 0.09)}; border: 1px solid {_rgba(color, 0.28)}; border-radius: {min(12, self._size // 4)}px; }}"
                )
                self._has_art = True
                self._resolved_path = str(asset.path)
                self.setVisible(True)
                return

        # No illustrated asset installed (or unreadable): never show fake initials or emoji
        self.imgLabel.setPixmap(QPixmap())
        self._has_art = False
        self._resolved_path = None
        if self._show_empty_frame:
            self.setStyleSheet(
                f"QFrame {{ background: #F8FAFC; border: 1px dashed {_rgba(color, 0.45)}; border-radius: 10px; }}"
            )
            self.imgLabel.setText("Sprite slot" if self._size >= 72 else "Art")
            self.imgLabel.setStyleSheet(f"color: {MUTED}; font-size: 8pt; font-weight: 600; background: transparent; border: none;")
            self.setVisible(True)
        else:
            self.imgLabel.setText("")
            self.setVisible(False)


class MascotBadge(QFrame):
    """Compact mascot badge with character accent bar, optional illustrated avatar, and display name."""
    def __init__(self, mascot: str = "sebashian", parent=None):
        super().__init__(parent)
        self.mascot = (mascot or "sebashian").lower()
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 5, 12, 5)
        h.setSpacing(8)
        self.accentBar = QFrame()
        self.accentBar.setFixedSize(4, 18)
        h.addWidget(self.accentBar)
        self.artSlot = MascotArtSlot(self.mascot, slot="avatar", size=24, show_empty_frame=False)
        h.addWidget(self.artSlot)
        self.nameLabel = QLabel("")
        h.addWidget(self.nameLabel)
        add_shadow(self, blur=10, y=2, opacity=16)
        self.set_mascot(self.mascot)

    def set_mascot(self, mascot: str):
        from .artwork import MASCOT_SPECS
        mid = (mascot or "sebashian").lower()
        self.mascot = mid
        color = MASCOT_COLORS.get(mid, BRAND)
        display_name = MASCOT_SPECS.get(mid, {}).get("name", mid.capitalize())
        self.setStyleSheet(
            f"QFrame {{ background: {color}; border-radius: 10px; }} "
            f"QLabel {{ color: white; background: transparent; font-weight: 700; }}"
        )
        self.accentBar.setStyleSheet("QFrame { background: rgba(255,255,255,0.65); border-radius: 2px; border: none; }")
        self.artSlot.refresh_artwork(mascot=mid)
        if self.artSlot.has_artwork:
            self.artSlot.setStyleSheet("QFrame { background: rgba(255,255,255,0.22); border-radius: 6px; border: none; }")
        self.nameLabel.setText(display_name)
        self.nameLabel.setStyleSheet("color: white; font-weight: 700; font-size: 8.5pt; background: transparent;")

