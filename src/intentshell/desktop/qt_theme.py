"""Qt stylesheet and brand constants — polished consumer app look."""
from __future__ import annotations

# Brand palette (same tokens as theme.py)
BRAND = "#F54747"
NAVY = "#1C344F"
BLUE = "#3A90E2"
MIST = "#A8C2E0"
SALT = "#FFFDED"
SURFACE = "#18242F"
INK = "#111820"
BG_LIGHT = "#F8F9FB"
CARD_BG = "#FFFFFF"
MUTED = "#64748B"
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

/* Sidebar */
#sidebar {{
    background: {NAVY};
    border: none;
}}
#sidebar QLabel {{
    color: rgba(255,255,255,0.9);
    background: transparent;
}}
#logoDot {{ color: {BRAND}; font-weight: 800; }}
#logoName {{ color: white; font-weight: 800; }}
#logoTagline {{ color: rgba(255,255,255,0.55); font-size: 7.5pt; }}

QPushButton#navBtn {{
    text-align: left;
    padding: 10px 16px;
    border-radius: 10px;
    border: none;
    background: transparent;
    color: rgba(255,255,255,0.75);
    font-size: 9.5pt;
    font-weight: 500;
}}
QPushButton#navBtn:hover {{
    background: rgba(255,255,255,0.08);
    color: white;
}}
QPushButton#navBtn:checked {{
    background: {BRAND};
    color: white;
    font-weight: 600;
}}
QPushButton#navBtnSmall {{
    text-align: left;
    padding: 6px 12px;
    border-radius: 8px;
    border: none;
    background: rgba(255,255,255,0.06);
    color: rgba(255,255,255,0.85);
    font-size: 8pt;
}}
QPushButton#navBtnSmall:hover {{
    background: rgba(255,255,255,0.12);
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
QFrame#heroCard QLabel {{ color: white; background: transparent; }}

/* Stat card */
QFrame#statCard {{
    background: {CARD_BG};
    border: 1px solid {BORDER};
    border-radius: 12px;
}}

/* Buttons */
QPushButton#primaryBtn {{
    background: {BRAND};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 9px 18px;
    font-weight: 600;
    font-size: 9pt;
}}
QPushButton#primaryBtn:hover {{ background: #E63E3E; }}
QPushButton#primaryBtn:pressed {{ background: #D43838; }}

QPushButton#secondaryBtn {{
    background: white;
    color: {NAVY};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 500;
}}
QPushButton#secondaryBtn:hover {{ background: #F1F5F9; border: 1px solid #CBD5E1; }}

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
QLineEdit:focus, QComboBox:focus {{ border: 1px solid {BLUE}; }}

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
    color: {NAVY};
}}
QLabel#sectionSub {{
    font-size: 9pt;
    color: {MUTED};
}}
QLabel#cardTitle {{
    font-size: 9.5pt;
    font-weight: 600;
    color: {NAVY};
}}
QLabel#cardSub {{
    font-size: 8.5pt;
    color: {MUTED};
}}
QLabel#metricValue {{
    font-size: 18pt;
    font-weight: 700;
    color: {NAVY};
}}
QLabel#metricLabel {{
    font-size: 7.5pt;
    font-weight: 600;
    letter-spacing: 0.6px;
    color: {MUTED};
}}
QLabel#badge {{
    background: #EFF6FF;
    color: {BLUE};
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 7.5pt;
    font-weight: 600;
}}
QLabel#badgeWarn {{
    background: #FEF3C7;
    color: #92400E;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 7.5pt;
    font-weight: 600;
}}
QLabel#badgeOk {{
    background: #D1FAE5;
    color: #065F46;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 7.5pt;
    font-weight: 600;
}}
QLabel#badgeDanger {{
    background: #FEE2E2;
    color: #991B1B;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 7.5pt;
    font-weight: 600;
}}
QLabel#badgeMuted {{
    background: #F1F5F9;
    color: {MUTED};
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 7.5pt;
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
