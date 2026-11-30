"""ShellSpeak — Inline plain-English command token explanations.

Deterministic dictionary for known flags/commands; optional AI fallback
for unknown tokens with uncertainty labels. Integrates across terminal,
Command Center, Rescue, ShellWatch, and desktop companion.
"""
from __future__ import annotations

from .dictionary import SHELLSPEAK_DICT, explain_tokens, format_explanation
from .formatter import ShellSpeakFormatter, ShellSpeakConfig, VerbosityLevel
from .renderer import (ShellSpeakRenderer, explain_for_terminal, explain_for_repair,
                        explain_for_shellwatch, explain_for_rescue, explain_for_cli,
                        explain_for_command_center)

__all__ = [
    "SHELLSPEAK_DICT",
    "explain_tokens",
    "format_explanation",
    "ShellSpeakFormatter",
    "ShellSpeakConfig",
    "VerbosityLevel",
    "ShellSpeakRenderer",
    "explain_for_terminal",
    "explain_for_repair",
    "explain_for_shellwatch",
    "explain_for_rescue",
    "explain_for_cli",
    "explain_for_command_center",
]