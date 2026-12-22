"""Challenge detection and solving plugins."""

from __future__ import annotations

from stealth_verify.contracts import BasePlugin
from stealth_verify.plugins.turnstile import TurnstilePlugin
from stealth_verify.plugins.visual_qa import VisualQAPlugin


def default_plugins() -> tuple[BasePlugin, ...]:
    """Return fresh instances of all built-in plugins."""
    return (TurnstilePlugin(), VisualQAPlugin())


__all__ = ["TurnstilePlugin", "VisualQAPlugin", "default_plugins"]
