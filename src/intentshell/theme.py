"""SoftShell brand palette — single source of truth for UI.

Official recommended main palette (2026-11-20):
  Primary coral #F54747, Main deep blue #1C344F, Accent blue #3A90E2,
  Light blue #A8C2E0, Light neutral #FFFDED
Alternative themes allowed; this is the default unless superseded.
"""
PALETTE = {
    "primary_coral": "#F54747",
    "deep_blue": "#1C344F",
    "accent_blue": "#3A90E2",
    "light_blue": "#A8C2E0",
    "light_neutral": "#FFFDED",
}
# CSS variables for web/desktop
CSS_VARIABLES = "\n".join(f"--softshell-{k.replace('_','-')}: {v};" for k, v in PALETTE.items())
# CLI ANSI mapping (approx)
ANSI = {
    "primary_coral": "\x1b[38;2;245;71;71m",
    "deep_blue": "\x1b[38;2;28;52;79m",
    "accent_blue": "\x1b[38;2;58;144;226m",
}
RESET = "\x1b[0m"
def brand_dot_slash(text: str = "./softshell") -> str:
    """Render ./softshell with dot+slash in accent color for terminals."""
    if text.startswith("./"):
        return f"{ANSI['primary_coral']}./{RESET}{ANSI['deep_blue']}{text[2:]}{RESET}"
    return text
