"""Windows-style commands entered on Linux."""
from __future__ import annotations

from ..parser import LineEditor
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register

_WINDOWS_COMMANDS = {
    "dir": "ls",
    "del": "rm",
    "erase": "rm",
    "copy": "cp",
    "move": "mv",
    "ren": "mv",
    "cls": "clear",
    "type": "cat",
    "ipconfig": "ip addr",
    "findstr": "grep",
    "xcopy": "cp -r",
    "attrib": "chmod",
    "tasklist": "ps aux",
    "taskkill": "pkill",
    "ping": None,  # exists on Linux too
    "notepad": None,
    "calc": None,
}


@register
class WindowsCommands(Rule):
    id = "windows-commands"
    category = "compat"
    modes = ("pre",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        tok = seg.command_token
        if tok is None:
            return None
        name = tok.value
        replacement = _WINDOWS_COMMANDS.get(name)
        if not replacement:
            return None
        if ac.ctx.command_exists(name):
            return None  # exists on this system; not a Windows-ism
        # the replacement's first word should exist
        first = replacement.split()[0]
        if not ac.ctx.command_exists(first):
            return None
        editor = LineEditor(ac.parsed)
        editor.replace(tok, replacement)
        return Correction(
            corrected=editor.build(),
            explanation=f"'{name}' is a Windows command; the Linux equivalent is '{replacement}'.",
            confidence=0.85, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)
