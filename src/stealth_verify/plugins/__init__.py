"""Challenge detection and solving plugins."""

from __future__ import annotations

from stealth_verify.contracts import BasePlugin
from stealth_verify.plugins.audio import AudioPlugin
from stealth_verify.plugins.grid import GridPlugin
from stealth_verify.plugins.slider import SliderPlugin
from stealth_verify.plugins.turnstile import TurnstilePlugin
from stealth_verify.plugins.upstream_captcha import UpstreamCaptchaPlugin
from stealth_verify.plugins.visual_qa import VisualQAPlugin


def default_plugins() -> tuple[BasePlugin, ...]:
    """Return fresh instances of all built-in plugins."""
    return (
        TurnstilePlugin(),
        UpstreamCaptchaPlugin(),
        VisualQAPlugin(),
        GridPlugin(),
        SliderPlugin(),
        AudioPlugin(),
    )


__all__ = [
    "AudioPlugin",
    "GridPlugin",
    "SliderPlugin",
    "TurnstilePlugin",
    "UpstreamCaptchaPlugin",
    "VisualQAPlugin",
    "default_plugins",
]
