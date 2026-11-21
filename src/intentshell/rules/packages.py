"""Package manager syntax corrections."""
from __future__ import annotations

from ..parser import LineEditor
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register

# Foreign package managers -> apt equivalents (on Debian/Ubuntu).
_FOREIGN_PM = {
    "yum": ("sudo apt install", "install"),
    "dnf": ("sudo apt install", "install"),
    "pacman": ("sudo apt install", "install"),
    "brew": ("sudo apt install", "install"),
    "apk": ("sudo apt install", "install"),
}


@register
class AptUninstall(Rule):
    id = "apt-uninstall"
    category = "package"
    modes = ("pre",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None or seg.command not in ("apt", "apt-get"):
            return None
        args = seg.args
        if not args:
            return None
        tok = args[0]
        if tok.value != "uninstall":
            return None
        editor = LineEditor(ac.parsed)
        editor.replace(tok, "remove")
        return Correction(
            corrected=editor.build(),
            explanation="'apt uninstall' is not a command; use 'apt remove'.",
            confidence=0.95, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class ForeignPackageManager(Rule):
    id = "foreign-package-manager"
    category = "package"
    modes = ("pre",)

    def find(self, ac):
        if ac.ctx.package_manager() != "apt":
            return None
        seg = ac.parsed.first
        if seg is None:
            return None
        cmd = seg.command
        if cmd not in _FOREIGN_PM:
            return None
        if ac.ctx.command_exists(cmd):
            return None  # actually installed; leave it alone
        replacement, sub = _FOREIGN_PM[cmd]
        editor = LineEditor(ac.parsed)
        editor.replace(seg.command_token, replacement)
        return Correction(
            corrected=editor.build(),
            explanation=(f"'{cmd}' is not available on this system; "
                         f"the equivalent is '{replacement}'."),
            confidence=0.8, risk=Risk.MEDIUM,
            category=self.category, rule_id=self.id)
