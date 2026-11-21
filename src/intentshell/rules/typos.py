"""Typo corrections for commands and git subcommands."""
from __future__ import annotations

import difflib

from ..parser import LineEditor
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register

_GIT_SUBCOMMANDS = frozenset("""
add am apply archive bisect blame branch checkout cherry-pick clean clone
commit config count-objects describe diff difftool fetch format-patch gc
grep help init log ls-files ls-remote merge mv notes pull push range-diff
rebase reflog remote rename reset restore revert rm show stash status
submodule switch tag worktree
""".split())


@register
class CommandTypo(Rule):
    id = "command-typo"
    category = "typo"
    modes = ("pre",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None:
            return None
        tok = seg.command_token
        if tok is None:
            return None
        name = tok.value
        if not name or "/" in name or name.startswith("-") or "=" in name:
            return None
        if ac.ctx.command_exists(name):
            return None
        # A file in cwd with this name is handled by missing-dot-slash.
        if ac.ctx.is_file(name):
            return None
        suggestion = ac.ctx.close_command(name)
        if not suggestion:
            return None
        ratio = difflib.SequenceMatcher(None, name, suggestion).ratio()
        confidence = max(0.7, min(0.97, ratio))
        editor = LineEditor(ac.parsed)
        editor.replace(tok, suggestion)
        return Correction(
            corrected=editor.build(),
            explanation=f"Command '{name}' not found; did you mean '{suggestion}'?",
            confidence=confidence, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)


@register
class GitSubcommandTypo(Rule):
    id = "git-subcommand-typo"
    category = "git"
    modes = ("pre",)

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None or seg.command != "git":
            return None
        args = seg.args
        if not args:
            return None
        tok = args[0]
        sub = tok.value
        if sub.startswith("-") or sub in _GIT_SUBCOMMANDS:
            return None
        close = difflib.get_close_matches(sub, _GIT_SUBCOMMANDS, n=1, cutoff=0.7)
        if not close:
            return None
        editor = LineEditor(ac.parsed)
        editor.replace(tok, close[0])
        return Correction(
            corrected=editor.build(),
            explanation=f"Unknown git subcommand '{sub}'; did you mean '{close[0]}'?",
            confidence=0.9, risk=Risk.SAFE,
            category=self.category, rule_id=self.id)
