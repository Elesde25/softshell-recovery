"""Change Your Shell — theme system using official brand tokens."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk
from ..theme import PALETTE

# Official tokens from Brand Sheet
TOKENS = {
    "brand": "#F54747",  # Crabby Coral
    "navy": "#1C344F",    # Deep Current
    "blue": "#3A90E2",    # Harbor Blue
    "mist": "#A8C2E0",    # Mist Blue
    "salt": "#FFFDED",    # Sea Salt
    "surface": "#18242F", # Ocean Floor
    "ink": "#111820",
    "success": "#83D5AD",
    "warning": "#F5C36A",
    "danger_light": "#B92332",
    "sebashian": "#DB7741",
    "crabigail": "#A56CC1",
    "shellvis": "#D9AA48",
    "clawrence": "#5D9A96",
}

THEMES = {
    "coral_deep": {"name": "Coral & Deep Current (default)", "bg": TOKENS["navy"], "fg": TOKENS["salt"], "accent": TOKENS["brand"], "surface": TOKENS["surface"]},
    "light": {"name": "Sea Salt Light", "bg": TOKENS["salt"], "fg": TOKENS["navy"], "accent": TOKENS["brand"], "surface": "#FFFFFF"},
    "high_contrast": {"name": "High Contrast", "bg": "#000000", "fg": "#FFFFFF", "accent": TOKENS["brand"], "surface": "#111111"},
    "ocean_floor": {"name": "Ocean Floor", "bg": TOKENS["surface"], "fg": TOKENS["salt"], "accent": TOKENS["blue"], "surface": TOKENS["navy"]},
}

def apply_theme(root: tk.Tk, theme_name: str = "coral_deep"):
    t = THEMES.get(theme_name, THEMES["coral_deep"])
    style = ttk.Style()
    try: style.theme_use("clam")
    except: pass
    bg, fg, accent, surface = t["bg"], t["fg"], t["accent"], t["surface"]
    root.configure(bg=bg)
    style.configure("TFrame", background=bg)
    style.configure("TLabel", background=bg, foreground=fg, font=("Lato", 10))
    style.configure("Header.TLabel", font=("Lato", 16, "bold"), foreground=fg)
    style.configure("SubHeader.TLabel", font=("Lato", 11), foreground=TOKENS["mist"] if bg==TOKENS["navy"] else fg)
    style.configure("Wordmark.TLabel", font=("Lato", 14, "bold"), foreground=accent)
    style.configure("TButton", background=accent, foreground=TOKENS["ink"], font=("Lato", 10, "bold"), padding=6)
    style.map("TButton", background=[("active", accent)])
    style.configure("Card.TFrame", background=surface, relief="raised", borderwidth=1)
    style.configure("TNotebook", background=bg)
    style.configure("TNotebook.Tab", padding=[12,6], background=surface, foreground=fg)
    return t

def wordmark_text() -> str:
    return "./softshell"
