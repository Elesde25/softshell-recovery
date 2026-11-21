"""Git contextual corrections."""
from __future__ import annotations

from ..parser import LineEditor
from ..risk import Risk
from .base import AnalysisContext, Correction, Rule, register


@register
class GitUpstream(Rule):
    id = "git-upstream"
    category = "git"
    modes = ("pre", "post")

    def find(self, ac):
        seg = ac.parsed.first
        if seg is None or seg.command != "git":
            return None
        args = seg.arg_values
        if not args:
            return None
        sub = args[0]
        if sub not in ("push", "pull"):
            return None
        # only bare `git push` / `git pull` (no remote/branch given)
        if len(args) > 1:
            return None
        info = ac.ctx.git_info()
        if not info["is_repo"] or info["upstream"]:
            return None
        branch = info["branch"]
        if not branch:
            return None
        remote = "origin" if "origin" in info["remotes"] else (
            info["remotes"][0] if info["remotes"] else None)
        if not remote:
            return None
        editor = LineEditor(ac.parsed)
        if sub == "push":
            editor.insert_after(seg.args[0], f" -u {remote} {branch}")
            expl = (f"Branch '{branch}' has no upstream; "
                    f"pushing sets it to {remote}/{branch}.")
        else:
            editor.insert_after(seg.args[0], f" {remote} {branch}")
            expl = (f"Branch '{branch}' has no upstream; "
                    f"pulling from {remote}/{branch}.")
        return Correction(
            corrected=editor.build(),
            explanation=expl,
            confidence=0.85, risk=Risk.MEDIUM,
            category=self.category, rule_id=self.id)
