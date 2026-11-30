"""ShellSpeak renderer — integration layer for each surface."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Any, Optional

from .dictionary import TokenExplanation, explain_tokens
from .formatter import ShellSpeakFormatter, ShellSpeakConfig, VerbosityLevel


@dataclass
class RenderContext:
    """Context for rendering ShellSpeak output."""
    is_tty: bool = True
    is_gui: bool = False
    surface: str = "terminal"  # terminal | command_center | companion | rescue | shellwatch | cli
    mascot: Optional[str] = None
    intensity: Optional[str] = None
    color_supported: bool = True


class ShellSpeakRenderer:
    """Render ShellSpeak explanations for different surfaces."""

    def __init__(self, formatter: ShellSpeakFormatter | None = None):
        self.formatter = formatter or ShellSpeakFormatter()

    def render_terminal_preview(self, command_line: str,
                                context: Optional[RenderContext] = None) -> str:
        """Render for terminal pre-execution preview (shown before approval)."""
        ctx = context or RenderContext()
        if not self.formatter.config.enabled:
            return ""
        return self.formatter.format_for_terminal_preview(command_line, ctx.is_tty)

    def render_repair_preview(self, command_line: str,
                              context: Optional[RenderContext] = None) -> str:
        """Render for repair/approval preview."""
        ctx = context or RenderContext()
        if not self.formatter.config.enabled:
            return ""
        return self.formatter.format_for_repair_preview(command_line, ctx.is_tty)

    def render_shellwatch_incident(self, command_line: str,
                                   context: Optional[RenderContext] = None) -> str:
        """Render for ShellWatch incident."""
        ctx = context or RenderContext(surface="shellwatch")
        if not self.formatter.config.enabled:
            return ""
        return self.formatter.format_for_shellwatch(command_line, ctx.is_tty)

    def render_rescue_step(self, command_line: str,
                           context: Optional[RenderContext] = None) -> str:
        """Render for Rescue plan step."""
        ctx = context or RenderContext(surface="rescue")
        if not self.formatter.config.enabled:
            return ""
        return self.formatter.format_for_rescue(command_line, ctx.is_tty)

    def render_command_center(self, command_line: str) -> dict[str, Any]:
        """Render for Command Center GUI."""
        if not self.formatter.config.enabled:
            return {"command": command_line, "tokens": [], "enabled": False}
        return self.formatter.format_for_command_center(command_line)

    def render_companion_tooltip(self, command_line: str,
                                 context: Optional[RenderContext] = None) -> str:
        """Render for desktop companion hover tooltip (compact)."""
        ctx = context or RenderContext(surface="companion")
        if not self.formatter.config.enabled:
            return ""
        # Ultra-compact for tooltip
        explanations = explain_tokens(command_line)
        if not explanations:
            return ""
        color = self.formatter.config.should_color(ctx.is_tty and ctx.color_supported)
        return self._format_compact(explanations, color)

    def render_cli_explain(self, command_line: str, json_output: bool = False) -> str:
        """Render for `softshell explain` CLI command."""
        if not self.formatter.config.enabled:
            return "ShellSpeak is disabled."
        if json_output:
            import json
            return json.dumps(self.formatter.format_json(command_line), indent=2)
        ctx = RenderContext(surface="cli")
        return self.formatter.format_block(command_line, ctx.is_tty)

    def _format_compact(self, explanations: list[TokenExplanation], color: bool) -> str:
        """Ultra-compact format for tooltips."""
        if color:
            BOLD = "\033[1m"
            RESET = "\033[0m"
        else:
            BOLD = RESET = ""
        parts = []
        for exp in explanations:
            if exp.category == "command":
                parts.append(f"{BOLD}{exp.token}{RESET}: {exp.meaning}")
            elif exp.category in ("flag", "arg"):
                parts.append(f"{exp.token}={exp.meaning}")
        return " | ".join(parts)

    def render_with_mascot(self, command_line: str, mascot: str, intensity: str) -> str:
        """Render with mascot personality flavor (for terminal output)."""
        base = self.render_terminal_preview(command_line, RenderContext(
            mascot=mascot, intensity=intensity
        ))
        if not base:
            return ""
        # Mascot flavor is applied by personality engine, not here
        # This method exists for integration point
        return base

    def get_summary(self, command_line: str) -> str:
        """Get one-line summary for status lines."""
        from .dictionary import get_command_summary
        return get_command_summary(command_line)


# Global renderer instance (lazy init)
_renderer: Optional[ShellSpeakRenderer] = None


def get_renderer() -> ShellSpeakRenderer:
    global _renderer
    if _renderer is None:
        _renderer = ShellSpeakRenderer()
    return _renderer


def set_renderer(renderer: ShellSpeakRenderer) -> None:
    global _renderer
    _renderer = renderer


# Convenience functions for direct use
def explain_for_terminal(command_line: str) -> str:
    """Quick terminal preview."""
    return get_renderer().render_terminal_preview(command_line)


def explain_for_repair(command_line: str) -> str:
    """Quick repair preview."""
    return get_renderer().render_repair_preview(command_line)


def explain_for_shellwatch(command_line: str) -> str:
    """Quick ShellWatch incident."""
    return get_renderer().render_shellwatch_incident(command_line)


def explain_for_rescue(command_line: str) -> str:
    """Quick Rescue step."""
    return get_renderer().render_rescue_step(command_line)


def explain_for_cli(command_line: str, json_output: bool = False) -> str:
    """Quick CLI explain."""
    return get_renderer().render_cli_explain(command_line, json_output)


def explain_for_command_center(command_line: str) -> dict[str, Any]:
    """Quick Command Center data."""
    return get_renderer().render_command_center(command_line)