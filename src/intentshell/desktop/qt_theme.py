"""Qt stylesheet and brand constants — polished consumer app look."""
from __future__ import annotations

# Brand palette (same tokens as theme.py)
BRAND = "#F54747"          # decorative only — 3.57:1 on white, do NOT use as a text background
BRAND_LOGO = "#FF7A7A"     # the ./ mark on NAVY — 5.03:1; BRAND itself is 3.55:1 there
NAVY = "#1C344F"
BLUE = "#3A90E2"
MIST = "#A8C2E0"
SALT = "#FFFDED"
SURFACE = "#18242F"

# --- WCAG AA text tokens (M6.13 readability) -------------------------------
# Measured against CARD_BG #FFFFFF and BG_LIGHT #F8F9FB; all >= 4.5:1.
INK = "#172B45"            # primary text on light backgrounds — 14.31:1 on #FFFFFF
MUTED = "#475569"          # secondary text on light backgrounds — 7.58:1 on #FFFFFF
INK_SUBTLE = "#64748B"     # tertiary/disabled hint only — 4.76:1 on #FFFFFF (still AA)
SIDEBAR_TEXT = "#FFFFFF"   # sidebar primary — 12.70:1 on NAVY
SIDEBAR_TEXT_2 = "#CBD5E1" # sidebar secondary — 8.55:1 on NAVY
# Brand red is too light for 9pt white text (3.57:1). This is the nearest
# brand-consistent shade that clears AA with white text at 4.75:1.
BRAND_ON = "#D63535"
BRAND_ON_HOVER = "#C42B2B"
BRAND_ON_PRESSED = "#B01E1E"
# Badge foregrounds chosen to clear AA on their own tinted backgrounds.
BADGE_BLUE_FG = "#1D4ED8"  # 6.16:1 on #EFF6FF

BG_LIGHT = "#F8F9FB"
CARD_BG = "#FFFFFF"
BORDER = "#E2E8F0"
SUCCESS = "#10B981"
WARNING = "#F59E0B"
DANGER = "#EF4444"

MASCOT_COLORS = {
    "sebashian": "#DB7741",
    "crabigail": "#A56CC1",
    "shellvis": "#D9AA48",
    "clawrence": "#5D9A96",
    "shelly": "#E88A9A",
}

def stylesheet() -> str:
    return f"""
/* Global */
QWidget {{
    font-family: 'Inter', 'Segoe UI', 'SF Pro', sans-serif;
    font-size: 10pt;
    color: {INK};
}}
QMainWindow {{
    background: {BG_LIGHT};
}}

/* Disabled widgets must remain legible but distinguishable from active text.
   Uses INK_SUBTLE (4.76:1 on white) rather than washing the text out. */
QWidget:disabled {{
    color: {INK_SUBTLE};
}}
QPushButton:disabled {{
    color: {INK_SUBTLE};
    background: #EDF1F6;
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled {{
    color: {INK_SUBTLE};
    background: #F1F5F9;
}}

/* Sidebar */
#sidebar {{
    background: {NAVY};
    border: none;
}}
#sidebar QLabel {{
    color: {SIDEBAR_TEXT};
    background: transparent;
}}
#logoDot {{ color: {BRAND_LOGO}; font-weight: 800; }}
#logoName {{ color: {SIDEBAR_TEXT}; font-weight: 800; }}
#logoTagline {{ color: {SIDEBAR_TEXT_2}; font-size: 8pt; }}

QPushButton#navBtn {{
    text-align: left;
    padding: 10px 16px;
    border-radius: 10px;
    border: none;
    background: transparent;
    color: {SIDEBAR_TEXT_2};
    font-size: 9.5pt;
    font-weight: 500;
}}
QPushButton#navBtn:hover {{
    background: rgba(255,255,255,0.12);
    color: {SIDEBAR_TEXT};
}}
QPushButton#navBtn:checked {{
    background: {BRAND_ON};
    color: {SIDEBAR_TEXT};
    font-weight: 600;
}}
QPushButton#navBtn:focus {{
    outline: none;
    border: 1px solid {SIDEBAR_TEXT_2};
}}
QPushButton#navBtnSmall {{
    text-align: left;
    padding: 6px 12px;
    border-radius: 8px;
    border: none;
    background: rgba(255,255,255,0.06);
    color: {SIDEBAR_TEXT};
    font-size: 8pt;
}}
QPushButton#navBtnSmall:hover {{
    background: rgba(255,255,255,0.16);
}}

/* Main area */
#mainArea {{
    background: {BG_LIGHT};
    border: none;
}}
#headerBar {{
    background: {CARD_BG};
    border-bottom: 1px solid {BORDER};
}}

/* Cards */
QFrame#card {{
    background: {CARD_BG};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}
QFrame#cardAccent {{
    background: {CARD_BG};
    border: 1px solid {BORDER};
    border-left: 3px solid {BRAND};
    border-radius: 12px;
}}
QFrame#heroCard {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {NAVY}, stop:1 #243A5E);
    border-radius: 14px;
    border: none;
}}
QFrame#heroCard QLabel {{ color: {SIDEBAR_TEXT}; background: transparent; }}
/* Secondary copy on the navy hero gradient — keeps 8.5:1, not a washed-out white. */
QFrame#heroCard QLabel#cardSub {{ color: {SIDEBAR_TEXT_2}; }}
QFrame#heroCard QLabel#metricLabel {{ color: {SIDEBAR_TEXT_2}; }}

/* Stat card */
QFrame#statCard {{
    background: {CARD_BG};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}

/* Buttons */
QPushButton#primaryBtn {{
    background: {BRAND_ON};
    color: {SIDEBAR_TEXT};
    border: none;
    border-radius: 8px;
    padding: 9px 18px;
    font-weight: 600;
    font-size: 9pt;
}}
QPushButton#primaryBtn:hover {{ background: {BRAND_ON_HOVER}; }}
QPushButton#primaryBtn:pressed {{ background: {BRAND_ON_PRESSED}; }}
QPushButton#primaryBtn:disabled {{ background: #EDF1F6; color: {INK_SUBTLE}; }}

QPushButton#secondaryBtn {{
    background: {CARD_BG};
    color: {INK};
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 500;
}}
QPushButton#secondaryBtn:hover {{ background: #F1F5F9; border: 1px solid #94A3B8; }}

QPushButton#ghostBtn {{
    background: transparent;
    color: {MUTED};
    border: none;
    padding: 6px 12px;
    font-size: 8.5pt;
}}
QPushButton#ghostBtn:hover {{ color: {NAVY}; background: #F1F5F9; border-radius: 6px; }}

/* Inputs */
QLineEdit, QComboBox, QSpinBox {{
    background: white;
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 12px;
    selection-background-color: {MIST};
}}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {BLUE}; }}
QSpinBox:focus {{ border: 2px solid {BLUE}; }}
QPushButton:focus, QToolButton:focus {{ border: 2px solid {BADGE_BLUE_FG}; }}
QPushButton#primaryBtn:focus {{ border: 2px solid {SIDEBAR_TEXT}; }}
QPushButton#navBtn:focus {{ border: 2px solid {SIDEBAR_TEXT_2}; }}
QCheckBox:focus, QRadioButton:focus {{ background: #EFF6FF; }}

/* Progress */
QProgressBar {{
    border: none;
    background: #E2E8F0;
    border-radius: 4px;
    text-align: center;
    font-size: 8pt;
    color: {MUTED};
    height: 8px;
}}
QProgressBar::chunk {{
    border-radius: 4px;
    background: {BRAND};
}}
QProgressBar#cpuBar::chunk {{ background: {BLUE}; }}
QProgressBar#memBar::chunk {{ background: #8B5CF6; }}
QProgressBar#diskBar::chunk {{ background: {SUCCESS}; }}
QProgressBar#diskBarWarn::chunk {{ background: {WARNING}; }}
QProgressBar#diskBarDanger::chunk {{ background: {DANGER}; }}

/* Tab-like but for content switcher */
QLabel#sectionTitle {{
    font-size: 17pt;
    font-weight: 700;
    color: {INK};
}}
QLabel#sectionSub {{
    font-size: 9pt;
    color: {MUTED};
}}
QLabel#cardTitle {{
    font-size: 9.5pt;
    font-weight: 600;
    color: {INK};
}}
QLabel#cardSub {{
    font-size: 8.5pt;
    color: {MUTED};
}}
QLabel#metricValue {{
    font-size: 18pt;
    font-weight: 700;
    color: {INK};
}}
QLabel#metricLabel {{
    font-size: 8pt;
    font-weight: 600;
    letter-spacing: 0.6px;
    color: {MUTED};
}}
/* Small-caption token: 8pt is the floor. Anything smaller than 7.5pt is
   hard to read at 1x and is not used for body copy. */
QLabel#caption {{
    font-size: 8pt;
    color: {MUTED};
}}
QLabel#captionSubtle {{
    font-size: 8pt;
    color: {INK_SUBTLE};
}}
QLabel#badge {{
    background: #EFF6FF;
    color: {BADGE_BLUE_FG};
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 8pt;
    font-weight: 600;
}}
QLabel#badgeWarn {{
    background: #FEF3C7;
    color: #92400E;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 8pt;
    font-weight: 600;
}}
QLabel#badgeOk {{
    background: #D1FAE5;
    color: #065F46;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 8pt;
    font-weight: 600;
}}
QLabel#badgeDanger {{
    background: #FEE2E2;
    color: #991B1B;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 8pt;
    font-weight: 600;
}}
QLabel#badgeMuted {{
    background: #F1F5F9;
    color: {MUTED};
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 8pt;
    font-weight: 600;
}}

/* List items */
QFrame#listItem {{
    background: white;
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QFrame#listItem:hover {{
    border: 1px solid #CBD5E1;
    background: #F8FAFC;
}}

/* Scroll area */
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}

/* Wizard overlay */
QFrame#wizardCard {{
    background: white;
    border-radius: 16px;
    border: 1px solid {BORDER};
}}
"""
