"""ShellSpeak formatter — color alignment, wrapping, monochrome fallback."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from .dictionary import TokenExplanation, explain_tokens


class VerbosityLevel(str, Enum):
    QUIET = "quiet"
    NORMAL = "normal"
    VERBOSE = "verbose"


@dataclass
class ShellSpeakConfig:
    """Configuration for ShellSpeak formatting."""
    enabled: bool = True
    color: str = "auto"  # auto | always | never
    verbosity: VerbosityLevel = VerbosityLevel.NORMAL
    show_uncertainty: bool = True
    ai_fallback: bool = True
    max_line_length: int = 120
    indent: int = 2

    def should_color(self, is_tty: bool = True) -> bool:
        if self.color == "always":
            return True
        if self.color == "never":
            return False
        return is_tty


class ShellSpeakFormatter:
    """Format ShellSpeak explanations for various output contexts."""

    def __init__(self, config: ShellSpeakConfig | None = None):
        self.config = config or ShellSpeakConfig()

    def format_inline(self, command_line: str, is_tty: bool = True) -> str:
        """Format as compact inline explanation (for terminal prompts)."""
        if not self.config.enabled:
            return ""

        explanations = explain_tokens(command_line)
        if not explanations:
            return ""

        color = self.config.should_color(is_tty)
        return self._format_explanations(explanations, color, inline=True)

    def format_block(self, command_line: str, is_tty: bool = True) -> str:
        """Format as full block explanation (for explain command, previews)."""
        if not self.config.enabled:
            return ""

        explanations = explain_tokens(command_line)
        if not explanations:
            return ""

        color = self.config.should_color(is_tty)
        return self._format_explanations(explanations, color, inline=False)

    def format_json(self, command_line: str) -> dict[str, Any]:
        """Format as JSON (for programmatic use)."""
        explanations = explain_tokens(command_line)
        return {
            "command": command_line,
            "enabled": self.config.enabled,
            "tokens": [
                {
                    "token": e.token,
                    "meaning": e.meaning,
                    "category": e.category,
                    "certainty": e.certainty,
                    "aliases": list(e.aliases),
                }
                for e in explanations
            ],
        }

    def _format_explanations(self, explanations: list[TokenExplanation],
                             color: bool, inline: bool) -> str:
        if not explanations:
            return ""

        if self.config.verbosity == VerbosityLevel.QUIET:
            return self._format_quiet(explanations, color, inline)
        elif self.config.verbosity == VerbosityLevel.VERBOSE:
            return self._format_verbose(explanations, color, inline)
        else:
            return self._format_normal(explanations, color, inline)

    def _format_normal(self, explanations: list[TokenExplanation],
                       color: bool, inline: bool) -> str:
        """Normal verbosity: token → meaning with alignment."""
        if color:
            RESET = "\033[0m"
            BOLD = "\033[1m"
            DIM = "\033[2m"
            CAT_COLORS = {
                "command": "\033[36m",    # cyan
                "subcommand": "\033[34m",  # blue
                "flag": "\033[32m",        # green
                "arg": "\033[33m",         # yellow
            }
        else:
            RESET = BOLD = DIM = ""
            CAT_COLORS = {}

        lines = []
        max_token_len = max(len(e.token) for e in explanations)

        for exp in explanations:
            cat_color = CAT_COLORS.get(exp.category, "")
            certainty_marker = ""
            if self.config.show_uncertainty and exp.certainty < 1.0:
                pct = int(exp.certainty * 100)
                certainty_marker = f" {DIM}(~{pct}% certain){RESET}"

            token_fmt = f"{BOLD}{cat_color}{exp.token}{RESET}"
            if not inline:
                # Align tokens
                padding = " " * (max_token_len - len(exp.token))
                lines.append(f"{token_fmt}{padding}  →  {exp.meaning}{certainty_marker}")
            else:
                lines.append(f"{token_fmt} → {exp.meaning}{certainty_marker}")

        return "\n".join(lines)

    def _format_quiet(self, explanations: list[TokenExplanation],
                      color: bool, inline: bool) -> str:
        """Quiet: only the command summary."""
        if not explanations:
            return ""
        cmd = next((e for e in explanations if e.category == "command"), None)
        if cmd:
            return f"{cmd.token}: {cmd.meaning}"
        return f"{explanations[0].token}: {explanations[0].meaning}"

    def _format_verbose(self, explanations: list[TokenExplanation],
                        color: bool, inline: bool) -> str:
        """Verbose: includes category, certainty, examples if available."""
        if color:
            RESET = "\033[0m"
            BOLD = "\033[1m"
            DIM = "\033[2m"
            CAT_COLORS = {
                "command": "\033[36m",
                "subcommand": "\033[34m",
                "flag": "\033[32m",
                "arg": "\033[33m",
            }
        else:
            RESET = BOLD = DIM = ""
            CAT_COLORS = {}

        lines = []
        for exp in explanations:
            cat_color = CAT_COLORS.get(exp.category, "")
            certainty_str = f"{exp.certainty:.0%}"
            certainty_marker = f" {DIM}[{exp.category}, {certainty_str} certain]{RESET}"

            token_fmt = f"{BOLD}{cat_color}{exp.token}{RESET}"
            if inline:
                lines.append(f"{token_fmt} → {exp.meaning}{certainty_marker}")
            else:
                lines.append(f"{token_fmt}  →  {exp.meaning}{certainty_marker}")

        return "\n".join(lines)

    def format_for_terminal_preview(self, command_line: str, is_tty: bool = True) -> str:
        """Format for terminal pre-execution preview (compact, colored)."""
        if not self.config.enabled:
            return ""
        explanations = explain_tokens(command_line)
        if not explanations:
            return ""
        color = self.config.should_color(is_tty)
        return self._format_explanations(explanations, color, inline=True)

    def format_for_repair_preview(self, command_line: str, is_tty: bool = True) -> str:
        """Format for repair/approval preview (full block)."""
        return self.format_block(command_line, is_tty)

    def format_for_shellwatch(self, command_line: str, is_tty: bool = True) -> str:
        """Format for ShellWatch incident display."""
        return self.format_block(command_line, is_tty)

    def format_for_rescue(self, command_line: str, is_tty: bool = True) -> str:
        """Format for Rescue plan step."""
        return self.format_block(command_line, is_tty)

    def format_for_command_center(self, command_line: str) -> dict[str, Any]:
        """Format for Command Center GUI (returns structured data)."""
        explanations = explain_tokens(command_line)
        return {
            "command": command_line,
            "tokens": [
                {
                    "text": e.token,
                    "meaning": e.meaning,
                    "category": e.category,
                    "certainty": e.certainty,
                    "color": self._category_color(e.category),
                }
                for e in explanations
            ],
        }

    def _category_color(self, category: str) -> str:
        """Return hex color for category (for GUI)."""
        return {
            "command": "#3A90E2",    # coral blue
            "subcommand": "#1C344F",  # deep blue
            "flag": "#27AE60",        # green
            "arg": "#F5A623",         # amber
        }.get(category, "#FFFFFF")


def create_formatter_from_config(cfg) -> ShellSpeakFormatter:
    """Create formatter from main Config object."""
    from .config import load_config  # type: ignore
    # We'll add shell_speak config section to main config later
    # For now, use defaults
    return ShellSpeakFormatter()