"""The Crab Shack — beautiful integrated onboarding experience with 5 mascots + 5 intensities + consent."""

from __future__ import annotations
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QWidget, QProgressBar, QStackedWidget, QButtonGroup, QScrollArea, QCheckBox
)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont
from .qt_theme import BRAND, BRAND_LOGO, BRAND_ON, NAVY, BLUE, MIST, SALT, MUTED, CARD_BG, BORDER, MASCOT_COLORS, SUCCESS
from .qt_components import MascotArtSlot

MASCOTS = {
    "sebashian": {"name":"Sebashian","role":"The Burned-Out Sysadmin","desc":"Red crab, black hoodie, coffee mug, exhausted. Secretly cares.","q":"Great. Another human. Let's get this over with so I can go home.","color": MASCOT_COLORS["sebashian"]},
    "crabigail": {"name":"Crabigail","role":"The Perfectionist","desc":"Purple, cat-eye glasses, immaculate, devastatingly polite.","q":"Oh, darling. We have standards. Let's begin.","color": MASCOT_COLORS["crabigail"]},
    "shellvis": {"name":"Shellvis","role":"The Rockstar","desc":"Pompadour, sunglasses, extravagant — your build is his stage.","q":"Thank you, thank you very much — the show begins!","color": MASCOT_COLORS["shellvis"]},
    "clawrence": {"name":"Clawrence","role":"The Unix Veteran","desc":"Gray mustache, cardigan, 40 years computing. Seen it all.","q":"Forty years and here we are again. Let's proceed.","color": MASCOT_COLORS["clawrence"]},
    "shelly": {"name":"Shelly","role":"Chief Encouragement Officer","desc":"Warm coral-pink, cardigan, gentle smile — patient, cheerful, nurturing. Perfect for beginners & Shell School.","q":"Hi friend! I'm Shelly — we'll figure this out together, one step at a time!","color": MASCOT_COLORS["shelly"]},
}
INTENSITIES = [
    ("sweet_supportive","Sweet & Supportive","Genuinely encouraging — patient, cheerful, nurturing"),
    ("professional","Professional","Clean, respectful, no sarcasm"),
    ("crabby","Crabby","Dry remarks, our default — competence with a side-eye"),
    ("extra_salty","Extra Salty","Frequent sarcasm — the crabs are feeling spicy"),
    ("unhinged_crustacean","Unhinged Crustacean","Maximum crustacean — unfiltered, theatrical"),
]
LEVELS = [
    ("beginner","Beginner","Maximum guidance, ShellSpeak always on"),
    ("experienced","Experienced","Balanced — concise, on demand"),
    ("expert","Expert","Terse, fastest path"),
]

# Sample dialogue previews per intensity (representative)
INTENSITY_SAMPLES = {
    "sweet_supportive": "That didn't work — and that's okay! Let's try a clearer step together. You've got this.",
    "professional": "Command did not succeed. Let's diagnose and retry with the next safe step.",
    "crabby": "Another typo. We're noticing a pattern. Corrected — you're welcome.",
    "extra_salty": "Fantastic. Another process squatting on our port. Should I evict it or frame the eviction notice?",
    "unhinged_crustacean": "Release the Kraken. I'm done. Your dependencies have formed a union and they're striking.",
}

PROFANITY_SAMPLE = "For Neptune's sake — what in the seven seas is this? (Profanity OFF mutes stronger language; intensity controls sarcasm separately)"

def _brand_dot_slash() -> QLabel:
    w = QWidget()
    w.setStyleSheet("background: transparent;")
    h = QHBoxLayout(w); h.setContentsMargins(0,0,0,0); h.setSpacing(0)
    dot = QLabel("./"); dot.setStyleSheet(f"color: {BRAND_LOGO}; font-size: 11pt; font-weight: 800; background: transparent;")
    name = QLabel("softshell"); name.setStyleSheet("color: white; font-size: 11pt; font-weight: 800; background: transparent;")
    h.addWidget(dot); h.addWidget(name); h.addStretch()
    return w

class ChoiceCard(QFrame):
    clicked = Signal(str)
    def __init__(self, key: str, title: str, desc: str, icon: str = "", color: str = NAVY, mascot_id: str | None = None, parent=None):
        super().__init__(parent)
        self.key = key
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("choiceCard")
        self._selected = False
        self._color = color
        v = QVBoxLayout(self); v.setContentsMargins(12,10,12,10); v.setSpacing(4)
        top = QHBoxLayout(); top.setSpacing(8)
        if mascot_id:
            accent = QFrame(); accent.setFixedSize(4, 48)
            accent.setStyleSheet(f"QFrame {{ background: {color}; border-radius: 2px; border: none; }}")
            top.addWidget(accent)
            self.artSlot = MascotArtSlot(mascot_id, slot="portrait", size=52, show_empty_frame=False)
            top.addWidget(self.artSlot)
        elif icon:
            ic = QLabel(icon); ic.setFixedSize(28,28); ic.setAlignment(Qt.AlignCenter)
            ic.setStyleSheet(f"background: {color}; color: white; border-radius: 6px; font-size: 11pt;")
            top.addWidget(ic)
        tl = QLabel(title); tl.setStyleSheet(f"font-weight: 600; color: {NAVY}; font-size: 9pt;")
        top.addWidget(tl); top.addStretch()
        self.check = QLabel(""); self.check.setFixedSize(18,18); self.check.setAlignment(Qt.AlignCenter)
        self.check.setStyleSheet("background: transparent; color: transparent; border: 1.5px solid #CBD5E1; border-radius: 9px; font-size: 8pt;")
        top.addWidget(self.check)
        v.addLayout(top)
        if desc:
            d = QLabel(desc); d.setWordWrap(True); d.setStyleSheet(f"color: {MUTED}; font-size: 8pt;")
            v.addWidget(d)
        self.titleLbl = tl
        self.update_style(False)

    def update_style(self, sel: bool):
        if sel:
            self.setStyleSheet(f"QFrame#choiceCard {{ background: #FFF7F7; border: 1.5px solid {BRAND}; border-radius: 10px; }}")
            self.check.setStyleSheet(f"background: {BRAND_ON}; color: white; border: 1.5px solid {BRAND_ON}; border-radius: 9px; font-size: 9pt;")
            self.check.setText("✓")
        else:
            self.setStyleSheet("QFrame#choiceCard { background: white; border: 1.5px solid #E2E8F0; border-radius: 10px; } QFrame#choiceCard:hover { border: 1.5px solid #CBD5E1; }")
            self.check.setStyleSheet("background: transparent; color: transparent; border: 1.5px solid #CBD5E1; border-radius: 9px;")
            self.check.setText("")

    def set_selected(self, sel: bool):
        self._selected = sel
        self.update_style(sel)

    def mousePressEvent(self, e):
        self.clicked.emit(self.key)
        super().mousePressEvent(e)

class CrabShackDialog(QDialog):
    """Full 8-step onboarding with progress, brand visuals, skippable, integrated. 5 mascots, 5 intensities, consent."""
    completed = Signal()
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("The Crab Shack — Welcome to SoftShell")
        self.setModal(True)
        self.resize(760, 560)
        self.setStyleSheet(f"QDialog {{ background: #F1F5F9; }}")
        self.idx = 0
        self.mascot = "sebashian"
        self.level = "experienced"
        self.intensity = "crabby"
        self.profanity = False
        self.enable_watch = False
        self.enable_ai = False
        self.enable_companion = False
        try:
            from ..config import load_config
            _cfg = load_config()
            self.mascot = _cfg.personality.mascot
            self.level = getattr(_cfg, "experience", "experienced")
            self.intensity = _cfg.personality.intensity
            self.profanity = bool(_cfg.personality.profanity)
            self.enable_ai = bool(_cfg.ai.enabled)
            self.enable_companion = bool(_cfg.companion.enabled)
        except Exception:
            pass

        root = QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(0)

        # top brand bar
        bar = QFrame(); bar.setFixedHeight(48); bar.setStyleSheet(f"QFrame {{ background: {NAVY}; }}")
        hb = QHBoxLayout(bar); hb.setContentsMargins(16,0,16,0)
        hb.addWidget(_brand_dot_slash())
        title = QLabel("THE CRAB SHACK  ·  Onboarding"); title.setStyleSheet("color: rgba(255,255,255,0.9); font-size: 8pt; letter-spacing: 0.8px; font-weight: 600;")
        hb.addWidget(title); hb.addStretch()
        skip = QPushButton("Skip → Command Center"); skip.setObjectName("ghostBtn")
        skip.setStyleSheet("QPushButton { color: rgba(255,255,255,0.85); background: rgba(255,255,255,0.10); border-radius: 8px; padding: 6px 12px; } QPushButton:hover { background: rgba(255,255,255,0.16); }")
        skip.clicked.connect(self._finish)
        hb.addWidget(skip)
        root.addWidget(bar)

        # progress
        progWrap = QFrame(); progWrap.setStyleSheet("QFrame { background: white; border-bottom: 1px solid #E2E8F0; }")
        progWrap.setFixedHeight(42)
        pv = QVBoxLayout(progWrap); pv.setContentsMargins(16,6,16,6); pv.setSpacing(4)
        self.progress = QProgressBar(); self.progress.setRange(0,8); self.progress.setValue(1)
        self.progress.setTextVisible(False); self.progress.setFixedHeight(6)
        self.progress.setStyleSheet(f"QProgressBar {{ border: none; background: #E2E8F0; border-radius: 3px; }} QProgressBar::chunk {{ background: {BRAND}; border-radius: 3px; }}")
        pv.addWidget(self.progress)
        self.stepLbl = QLabel("Step 1 of 8 — Welcome"); self.stepLbl.setStyleSheet(f"color: {MUTED}; font-size: 8pt; font-weight: 600; letter-spacing: 0.5px;")
        pv.addWidget(self.stepLbl)
        root.addWidget(progWrap)

        # stacked content
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        # build 8 pages
        self._build_pages()

        # footer
        foot = QFrame(); foot.setStyleSheet("QFrame { background: white; border-top: 1px solid #E2E8F0; }")
        foot.setFixedHeight(56)
        fh = QHBoxLayout(foot); fh.setContentsMargins(16,0,16,0)
        self.backBtn = QPushButton("Back"); self.backBtn.setObjectName("secondaryBtn")
        self.backBtn.clicked.connect(self._back)
        fh.addWidget(self.backBtn)
        fh.addStretch()
        self.dots = QLabel("● ○ ○ ○ ○ ○ ○ ○"); self.dots.setStyleSheet(f"color: {MUTED}; letter-spacing: 2px; font-size: 8pt;")
        fh.addWidget(self.dots)
        fh.addStretch()
        self.nextBtn = QPushButton("Continue →"); self.nextBtn.setObjectName("primaryBtn")
        self.nextBtn.clicked.connect(self._next)
        fh.addWidget(self.nextBtn)
        root.addWidget(foot)

        self._refresh()

    def _build_pages(self):
        # Page 0 — Welcome with onboarding copy + approved Crab Crew lineup
        p0 = QFrame(); p0.setStyleSheet("QFrame { background: #F8FAFC; }")
        v0 = QVBoxLayout(p0); v0.setContentsMargins(24,18,24,18); v0.setSpacing(10)
        hero = QFrame(); hero.setObjectName("heroCard"); hero.setMinimumHeight(148)
        hero.setStyleSheet("QFrame#heroCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1C344F, stop:1 #243A5E); border-radius: 14px; border: none; }")
        hv = QVBoxLayout(hero); hv.setContentsMargins(20,14,20,14); hv.setSpacing(6)
        htitle = QLabel("Hard commands. Soft landing."); htitle.setStyleSheet("color: white; font-size: 16pt; font-weight: 800; background: transparent;")
        hv.addWidget(htitle)
        hsub = QLabel("Shell shock making you crabby? We fix that. Welcome to The Crab Shack — SoftShell's official onboarding."); hsub.setWordWrap(True); hsub.setStyleSheet("color: rgba(255,255,255,0.88); font-size: 9pt; background: transparent;")
        hv.addWidget(hsub)
        season = QLabel("Whether your treatment improves or deteriorates from here is entirely up to you. Season to taste."); season.setWordWrap(True); season.setStyleSheet("color: #F5C36A; font-size: 8pt; font-style: italic; background: transparent; font-weight: 600;")
        hv.addWidget(season)
        v0.addWidget(hero)
        # Approved Crab Crew lineup preview bar
        crewBar = QFrame(); crewBar.setObjectName("crewBar")
        crewBar.setStyleSheet(f"QFrame#crewBar {{ background: white; border: 1px solid {BORDER}; border-radius: 12px; }}")
        cbh = QHBoxLayout(crewBar); cbh.setContentsMargins(14, 10, 14, 10); cbh.setSpacing(12)
        for _mid, _minfo in MASCOTS.items():
            cell = QWidget(); cell.setStyleSheet("background: transparent;")
            cv = QVBoxLayout(cell); cv.setContentsMargins(0, 0, 0, 0); cv.setSpacing(3)
            mslot = MascotArtSlot(_mid, slot="portrait", size=64, show_empty_frame=False)
            cv.addWidget(mslot, alignment=Qt.AlignCenter)
            mlbl = QLabel(_minfo["name"]); mlbl.setAlignment(Qt.AlignCenter)
            mlbl.setStyleSheet(f"color: {NAVY}; font-size: 8pt; font-weight: 700; background: transparent; border: none;")
            cv.addWidget(mlbl)
            cbh.addWidget(cell, 1)
        v0.addWidget(crewBar)
        intro = QLabel("This takes ~60 seconds. Everything is skippable, nothing privileged runs without consent. Your terminal, your rules. Competence is mandatory — sarcasm is configurable.")
        intro.setWordWrap(True); intro.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;")
        v0.addWidget(intro)
        principle = QLabel("<b style='color:#1C344F;'>Our promise:</b> You can change how you're treated anytime — via Command Center or <code>softshell personality</code> — without affecting technical capabilities. The crabs never compromise correctness to be funny.")
        principle.setWordWrap(True); principle.setStyleSheet(f"color: {MUTED}; font-size: 8pt; background: white; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px;")
        v0.addWidget(principle)
        v0.addStretch()
        self.stack.addWidget(p0)

        # Page 1 — Mascot (5)
        p1 = self._choice_page("Choose your emotional support crustacean", "You can change anytime via Change Your Shell. All five support every intensity.", "mascot")
        self.stack.addWidget(p1)

        # Page 2 — Experience level
        p2 = self._choice_page("How should SoftShell talk to you?", "Controls verbosity, not capability. Shelly + Beginner is perfect for Shell School.", "level")
        self.stack.addWidget(p2)

        # Page 3 — Intensity + profanity (combined, 5 intensities)
        p3 = self._build_intensity_page()
        self.stack.addWidget(p3)

        # Page 4 — ShellWatch
        p4 = QFrame(); p4.setStyleSheet("QFrame { background: #F8FAFC; }")
        v4 = QVBoxLayout(p4); v4.setContentsMargins(24,18,24,18); v4.setSpacing(10)
        v4.addWidget(self._header("Enable ShellWatch?", "Proactive monitoring even when terminal is closed. Opt-in only."))
        v4.addWidget(self._toggle_card("ShellWatch monitoring", "Detects failures, diagnoses, and asks before repairing.", "enable_watch"))
        v4.addWidget(self._info_box("No privileged monitoring without consent. You approve every repair.", "ok"))
        v4.addStretch()
        self.stack.addWidget(p4)

        # Page 5 — AI
        p5 = QFrame(); p5.setStyleSheet("QFrame { background: #F8FAFC; }")
        v5 = QVBoxLayout(p5); v5.setContentsMargins(24,18,24,18); v5.setSpacing(10)
        v5.addWidget(self._header("Enable AI assistance?", "SoftShell is useful without AI — this just makes it smarter."))
        v5.addWidget(self._toggle_card("AI provider", "Auto-detect Ollama / LM Studio / Lemonade. Credentials stored securely.", "enable_ai"))
        v5.addWidget(self._info_box("No data leaves your machine unless you configure a provider. Offline fallback always works.", "muted"))
        v5.addStretch()
        self.stack.addWidget(p5)

        # Page 6 — Companion
        p6 = QFrame(); p6.setStyleSheet("QFrame { background: #F8FAFC; }")
        v6 = QVBoxLayout(p6); v6.setContentsMargins(24,18,24,18); v6.setSpacing(10)
        v6.addWidget(self._header("Desktop companion?", "A small crab on your desktop — draggable, hideable, quiet hours aware."))
        v6.addWidget(self._toggle_card("Desktop companion", "Shows status, celebrates wins, sulks when ignored. Disabled by default.", "enable_companion"))
        compPrev = QFrame(); compPrev.setObjectName("compPrev")
        compPrev.setStyleSheet(f"QFrame#compPrev {{ background: white; border: 1px solid {BORDER}; border-radius: 12px; }}")
        cph = QHBoxLayout(compPrev); cph.setContentsMargins(14, 12, 14, 12); cph.setSpacing(14)
        self.companionArtSlot = MascotArtSlot(self.mascot, slot="full", size=92, show_empty_frame=False)
        cph.addWidget(self.companionArtSlot)
        self.companionPrevLbl = QLabel("")
        self.companionPrevLbl.setWordWrap(True)
        self.companionPrevLbl.setStyleSheet(f"color: {NAVY}; font-size: 8.5pt; background: transparent; border: none;")
        cph.addWidget(self.companionPrevLbl, 1)
        v6.addWidget(compPrev)
        v6.addStretch()
        self.stack.addWidget(p6)

        # Page 7 — All set
        p7 = QFrame(); p7.setStyleSheet("QFrame { background: #F8FAFC; }")
        v7 = QVBoxLayout(p7); v7.setContentsMargins(24,18,24,18); v7.setSpacing(12)
        doneHero = QFrame(); doneHero.setObjectName("heroCard"); doneHero.setMinimumHeight(112)
        doneHero.setStyleSheet("QFrame#heroCard { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1C344F, stop:1 #243A5E); border-radius: 14px; border: none; }")
        dh = QHBoxLayout(doneHero); dh.setContentsMargins(20,14,20,14); dh.setSpacing(16)
        self.readyArtSlot = MascotArtSlot(self.mascot, slot="card", size=80, show_empty_frame=False)
        dh.addWidget(self.readyArtSlot)
        dhtxt = QVBoxLayout(); dhtxt.setSpacing(4)
        rl1 = QLabel("You're ready.  ./softshell awaits.")
        rl1.setStyleSheet("color: white; font-size: 13pt; font-weight: 700; background: transparent; border: none;")
        rl2 = QLabel("Five crabs, now on payroll. Try:  softshell status  ·  softshell rescue scan .  ·  softshell watch status")
        rl2.setWordWrap(True)
        rl2.setStyleSheet("color: rgba(255,255,255,0.85); font-size: 8.5pt; background: transparent; border: none;")
        dhtxt.addWidget(rl1); dhtxt.addWidget(rl2)
        dh.addLayout(dhtxt, 1)
        v7.addWidget(doneHero)
        # Summary of choices
        self.summaryLbl = QLabel(""); self.summaryLbl.setWordWrap(True); self.summaryLbl.setStyleSheet(f"color: {NAVY}; font-size: 9pt; background: white; border: 1px solid {BORDER}; border-radius: 8px; padding: 10px;")
        v7.addWidget(self.summaryLbl)
        audioBox = QFrame(); audioBox.setObjectName("audioBox")
        audioBox.setStyleSheet(f"QFrame#audioBox {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; }} QLabel {{ border: none; background: transparent; }}")
        av = QHBoxLayout(audioBox); av.setContentsMargins(12,10,12,10)
        av.addWidget(QLabel("♪"))
        al = QLabel("Audio concept: “You've got crabs!” — original SoftShell sound, not the copyrighted AOL recording. Configurable volume, quiet hours, accessibility alternatives.")
        al.setWordWrap(True); al.setStyleSheet(f"color: {MUTED}; font-size: 8pt;"); av.addWidget(al,1)
        v7.addWidget(audioBox)
        v7.addStretch()
        self.stack.addWidget(p7)

    def _build_intensity_page(self):
        p = QFrame(); p.setStyleSheet("QFrame { background: #F8FAFC; }")
        v = QVBoxLayout(p); v.setContentsMargins(24,14,24,14); v.setSpacing(8)
        v.addWidget(self._header("Pick your crab's attitude", "Competence is mandatory. Sarcasm is configurable. Profanity is separately opt-in."))
        grid = QWidget(); gl = QVBoxLayout(grid); gl.setContentsMargins(0,0,0,0); gl.setSpacing(6)
        self.choice_groups = getattr(self, "choice_groups", {})
        cards = []
        for key, name, desc in INTENSITIES:
            c = ChoiceCard(key, name, desc, icon="◐", color=BRAND)
            c.clicked.connect(lambda k, g="intensity": self._pick(g,k)); cards.append(c); gl.addWidget(c)
        self.choice_groups["intensity"] = cards
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(grid)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        v.addWidget(scroll,1)
        # Preview box for intensity
        self.intensityPreview = QLabel(""); self.intensityPreview.setWordWrap(True)
        self.intensityPreview.setStyleSheet(f"color: {NAVY}; font-style: italic; font-size: 8.5pt; background: white; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px;")
        self.intensityPreview.setText(f"Preview (Crabby default): “{INTENSITY_SAMPLES['crabby']}”")
        v.addWidget(self.intensityPreview)
        # Profanity toggle
        profRow = QFrame(); profRow.setStyleSheet(f"QFrame {{ background: white; border: 1px solid {BORDER}; border-radius: 8px; }}")
        ph = QHBoxLayout(profRow); ph.setContentsMargins(10,8,10,8); ph.setSpacing(8)
        pt = QLabel("<b style='color:#1C344F;'>Allow stronger language?</b> <span style='color:#475569; font-size:8pt;'>Off by default. Independent of sarcasm level.</span>")
        pt.setWordWrap(True); ph.addWidget(pt,1)
        self.profanityBtn = QPushButton("Off"); self.profanityBtn.setCheckable(True); self.profanityBtn.setFixedSize(64,28)
        self.profanityBtn.setStyleSheet("QPushButton { background: #E2E8F0; color: #475569; border-radius: 14px; font-weight: 600; } QPushButton:checked { background: #D63535; color: white; }")
        def toggleProf():
            checked = self.profanityBtn.isChecked()
            self.profanityBtn.setText("On" if checked else "Off")
            self.profanity = checked
            self._update_intensity_preview()
        self.profanityBtn.toggled.connect(toggleProf)
        ph.addWidget(self.profanityBtn)
        v.addWidget(profRow)
        # Guardrail note
        guard = QLabel("Humor never targets protected characteristics, genuine hardship, disabilities, or vulnerabilities — it targets technical mistakes and situations. Serious incidents prioritize clear assistance over comedy. Family-friendly preset: Shelly + Sweet & Supportive + profanity off.")
        guard.setWordWrap(True); guard.setStyleSheet(f"color: {MUTED}; font-size: 8pt; background: #FFFBEB; border: 1px solid #FDE68A; border-radius: 6px; padding: 6px;")
        v.addWidget(guard)
        # Family-friendly shortcut
        famBtn = QPushButton("Use family-friendly preset (Shelly + Sweet && Supportive, no profanity)"); famBtn.setObjectName("secondaryBtn")
        def applyFamily():
            self.mascot = "shelly"
            self.intensity = "sweet_supportive"
            self.profanity = False
            self.profanityBtn.setChecked(False)
            self._refresh()
            self._update_intensity_preview()
        famBtn.clicked.connect(applyFamily)
        v.addWidget(famBtn)
        # Change anytime note
        changeNote = QLabel("You can change treatment anytime without affecting technical capabilities: Command Center → Crab Crew or <code>softshell personality set sweet_supportive</code> / <code>softshell mascot set shelly</code>")
        changeNote.setWordWrap(True); changeNote.setStyleSheet(f"color: {MUTED}; font-size: 8pt;")
        v.addWidget(changeNote)
        return p

    def _update_intensity_preview(self):
        sample = INTENSITY_SAMPLES.get(self.intensity, INTENSITY_SAMPLES["crabby"])
        profNote = " + stronger language allowed" if self.profanity else " (profanity off)"
        try:
            # Try engine live preview if available
            from ..config import Config
            cfg = Config()
            cfg.personality.mascot = self.mascot
            cfg.personality.intensity = self.intensity
            cfg.personality.profanity = self.profanity
            from ..personality.engine import PersonalityEngine
            import tempfile, os
            # Don't pollute real state — use temp XDG
            old_xdg = os.environ.get("XDG_DATA_HOME")
            # Just try direct quip without state file side effect via seed
            eng = PersonalityEngine(cfg, seed=1, persist=False)
            q = eng.quip("typo") or eng.quip("general") or sample
            sample = q
        except Exception:
            pass
        self.intensityPreview.setText(f"Preview — {self.mascot} · {self.intensity}{profNote}: “{sample}”")
        if self.mascot == "shelly" and self.intensity == "sweet_supportive":
            self.intensityPreview.setStyleSheet(f"color: {NAVY}; font-style: italic; font-size: 8.5pt; background: #FFF7ED; border: 1px solid #FDBA74; border-radius: 8px; padding: 8px;")
        else:
            self.intensityPreview.setStyleSheet(f"color: {NAVY}; font-style: italic; font-size: 8.5pt; background: white; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px;")

    def _header(self, title, sub):
        w = QWidget()
        v = QVBoxLayout(w); v.setContentsMargins(0,0,0,0); v.setSpacing(3)
        t = QLabel(title); t.setStyleSheet(f"font-size: 13pt; font-weight: 700; color: {NAVY};"); v.addWidget(t)
        s = QLabel(sub); s.setWordWrap(True); s.setStyleSheet(f"color: {MUTED}; font-size: 8.5pt;"); v.addWidget(s)
        return w

    def _info_box(self, text, kind="ok"):
        f = QFrame(); bg = "#ECFDF5" if kind=="ok" else "#F8FAFC" if kind=="muted" else "#FEF3C7"
        f.setStyleSheet(f"QFrame {{ background: {bg}; border-radius: 8px; border: 1px solid {BORDER}; }}")
        h = QHBoxLayout(f); h.setContentsMargins(10,8,10,8)
        h.addWidget(QLabel("✓" if kind=="ok" else "ℹ"))
        l = QLabel(text); l.setWordWrap(True); l.setStyleSheet(f"color: {MUTED}; font-size: 8pt;"); h.addWidget(l,1)
        return f

    def _toggle_card(self, title, desc, attr):
        f = QFrame(); f.setObjectName("toggleCard")
        f.setStyleSheet("QFrame#toggleCard { background: white; border: 1px solid #E2E8F0; border-radius: 10px; } QLabel { border: none; background: transparent; }")
        h = QHBoxLayout(f); h.setContentsMargins(12,10,12,10)
        v = QVBoxLayout(); v.setSpacing(2)
        tl = QLabel(title); tl.setStyleSheet(f"font-weight: 600; color: {NAVY}; font-size: 9pt;")
        dl = QLabel(desc); dl.setWordWrap(True); dl.setStyleSheet(f"color: {MUTED}; font-size: 8pt;")
        v.addWidget(tl); v.addWidget(dl)
        h.addLayout(v,1)
        btn = QPushButton("Off")
        btn.setCheckable(True)
        btn.setFixedSize(64,28)
        btn.setStyleSheet("QPushButton { background: #E2E8F0; color: #475569; border-radius: 14px; font-weight: 600; } QPushButton:checked { background: #047857; color: white; }")
        def toggle():
            checked = btn.isChecked()
            btn.setText("On" if checked else "Off")
            setattr(self, attr, checked)
        btn.toggled.connect(toggle)
        btn.setChecked(getattr(self, attr))
        toggle()
        h.addWidget(btn)
        return f

    def _choice_page(self, title, sub, group):
        p = QFrame(); p.setStyleSheet("QFrame { background: #F8FAFC; }")
        v = QVBoxLayout(p); v.setContentsMargins(24,14,24,14); v.setSpacing(8)
        v.addWidget(self._header(title, sub))
        grid = QWidget(); gl = QVBoxLayout(grid); gl.setContentsMargins(0,0,0,0); gl.setSpacing(6)
        self.choice_groups = getattr(self, "choice_groups", {})
        cards = []
        if group == "mascot":
            for mid, info in MASCOTS.items():
                c = ChoiceCard(mid, f"{info['name']} — {info['role']}", info["desc"], color=info["color"], mascot_id=mid)
                c.clicked.connect(lambda k, g=group: self._pick(g,k))
                cards.append(c); gl.addWidget(c)
        elif group == "level":
            for key, name, desc in LEVELS:
                c = ChoiceCard(key, name, desc, icon="◎", color=NAVY)
                c.clicked.connect(lambda k, g=group: self._pick(g,k)); cards.append(c); gl.addWidget(c)
        elif group == "intensity":
            for key, name, desc in INTENSITIES:
                c = ChoiceCard(key, name, desc, icon="◐", color=BRAND)
                c.clicked.connect(lambda k, g=group: self._pick(g,k)); cards.append(c); gl.addWidget(c)
        self.choice_groups[group] = cards
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(grid)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        v.addWidget(scroll,1)
        quote = QLabel(""); quote.setWordWrap(True); quote.setStyleSheet(f"color: {MUTED}; font-style: italic; font-size: 8.5pt; background: white; border: 1px solid {BORDER}; border-radius: 8px; padding: 8px;")
        quote.hide()
        # store per-group quote label
        if not hasattr(self, "_quotes"): self._quotes = {}
        self._quotes[group] = quote
        v.addWidget(quote)
        return p

    def _pick(self, group, key):
        if group=="mascot": self.mascot = key
        elif group=="level": self.level = key
        elif group=="intensity": self.intensity = key
        cards = self.choice_groups.get(group, [])
        for c in cards:
            c.set_selected(c.key == key)
        if group=="mascot":
            q = self._quotes.get(group)
            if q:
                q.setText(f"“{MASCOTS[key]['q']}” — {MASCOTS[key]['name']}")
                q.show()
        if group in ("intensity", "mascot"):
            self._refresh()

    def _refresh(self):
        self.stack.setCurrentIndex(self.idx)
        self.progress.setValue(self.idx+1)
        steps = ["Welcome","Mascot","Experience","Intensity","ShellWatch","AI","Companion","Ready"]
        self.stepLbl.setText(f"Step {self.idx+1} of 8 — {steps[self.idx]}")
        self.backBtn.setEnabled(self.idx>0)
        self.nextBtn.setText("Open Command Center →" if self.idx==7 else "Continue →")
        dots = " ".join("●" if i==self.idx else "○" for i in range(8))
        self.dots.setText(dots)
        for group, attr in [("mascot","mascot"),("level","level"),("intensity","intensity")]:
            val = getattr(self, attr)
            for c in self.choice_groups.get(group, []):
                c.set_selected(c.key == val)
        # update mascot quote visibility
        q = getattr(self, "_quotes", {}).get("mascot")
        if q and self.mascot in MASCOTS:
            q.setText(f"“{MASCOTS[self.mascot]['q']}” — {MASCOTS[self.mascot]['name']}")
            q.show()
        self._update_intensity_preview()
        # profanity sync
        if hasattr(self, "profanityBtn"):
            self.profanityBtn.setChecked(self.profanity)
        # sync companion & ready mascot previews
        mname = MASCOTS.get(self.mascot, {}).get("name", self.mascot)
        mrole = MASCOTS.get(self.mascot, {}).get("role", "")
        if hasattr(self, "companionArtSlot"):
            self.companionArtSlot.refresh_artwork(mascot=self.mascot)
        if hasattr(self, "companionPrevLbl"):
            self.companionPrevLbl.setText(
                f"<b>{mname}</b> ({mrole}) will perch quietly in your chosen screen corner when enabled — "
                f"draggable, resizable, quiet-hours & reduced-motion aware."
            )
        if hasattr(self, "readyArtSlot"):
            self.readyArtSlot.refresh_artwork(mascot=self.mascot)
        # summary
        if hasattr(self, "summaryLbl"):
            self.summaryLbl.setText(f"Your choices: <b>{mname}</b> · <b>{self.intensity}</b> · profanity {'on' if self.profanity else 'off'} · {self.level}. Change anytime in Command Center → Crab Crew or via <code>softshell mascot/personality</code>.")

    def _next(self):
        if self.idx < 7:
            self.idx+=1
            self._refresh()
        else:
            self._finish()

    def _back(self):
        if self.idx>0:
            self.idx-=1
            self._refresh()

    def _finish(self):
        try:
            from ..config import load_config, save_config, MASCOTS as MASCOT_IDS, INTENSITIES as INT_IDS
            cfg = load_config()
            if self.mascot in MASCOT_IDS: cfg.personality.mascot = self.mascot
            if hasattr(cfg, "experience"): cfg.experience = self.level
            else: setattr(cfg, "experience", self.level)
            if self.intensity in INT_IDS: cfg.personality.intensity = self.intensity
            cfg.personality.profanity = bool(self.profanity)
            # Persist additional onboarding preferences (all verified to persist)
            cfg.ai.enabled = bool(self.enable_ai)
            cfg.companion.enabled = bool(self.enable_companion)
            if hasattr(cfg, "first_run_done"): cfg.first_run_done = True
            save_config(cfg)
            if self.enable_watch:
                from pathlib import Path as P
                import os
                base = os.environ.get("XDG_CONFIG_HOME") or str(P.home()/".config")
                p = P(base)/"intentshell"/"watch.toml"
                p.parent.mkdir(parents=True, exist_ok=True)
                existing = p.read_text() if p.exists() else ""
                if "enabled" not in existing:
                    p.write_text(existing + "\n[watch]\nenabled = true\n")
                else:
                    p.write_text(existing.replace("enabled = false","enabled = true"))
        except Exception as e:
            print(f"[CrabShack] persist failed: {e}")
        self.accept()
        self.completed.emit()
