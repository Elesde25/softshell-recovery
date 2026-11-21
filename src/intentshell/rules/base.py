"""Rule base classes and registry.

A rule inspects a parsed command + local context and either returns a
:class:`Correction` or None.  Rules are ordered by priority in the
registry; the analyzer collects all candidates and picks the best by
(confidence, registry order).
"""
from __future__ import annotations

from dataclasses import dataclass

from ..context import Context
from ..parser import ParsedCommand
from ..risk import Risk

__all__ = ["Correction", "AnalysisContext", "Rule", "register", "RULES",
           "iter_rules"]


@dataclass
class Correction:
    corrected: str
    explanation: str
    confidence: float
    risk: Risk
    category: str
    rule_id: str


@dataclass
class AnalysisContext:
    parsed: ParsedCommand
    ctx: Context
    mode: str = "pre"          # pre | post
    rc: int | None = None      # exit code (post mode)
    shell: str = "bash"


class Rule:
    id: str = "base"
    category: str = "path"
    modes: tuple = ("pre",)

    def find(self, ac: AnalysisContext) -> Correction | None:
        raise NotImplementedError


RULES: list[Rule] = []


def register(cls):
    """Decorator — instantiate and register the rule."""
    try:
        inst = cls()
    except Exception:
        inst = cls
    RULES.append(inst)
    return cls


def iter_rules(mode: str) -> list[Rule]:
    out = []
    for r in RULES:
        # r may be an instance or a class (if instantiation failed)
        modes = getattr(r, "modes", ())
        if mode in modes:
            out.append(r)
    return out
