"""Tests verifying built-in plugin entry points are declared and loadable."""

from __future__ import annotations

import importlib.metadata

from stealth_verify.contracts import BasePlugin
from stealth_verify.plugins.audio import AudioPlugin
from stealth_verify.plugins.grid import GridPlugin
from stealth_verify.plugins.slider import SliderPlugin
from stealth_verify.plugins.turnstile import TurnstilePlugin
from stealth_verify.plugins.upstream_captcha import UpstreamCaptchaPlugin
from stealth_verify.plugins.visual_qa import VisualQAPlugin

EXPECTED_ENTRY_POINTS: dict[str, tuple[str, type[BasePlugin]]] = {
    "turnstile": ("stealth_verify.plugins.turnstile:TurnstilePlugin", TurnstilePlugin),
    "upstream_captcha": (
        "stealth_verify.plugins.upstream_captcha:UpstreamCaptchaPlugin",
        UpstreamCaptchaPlugin,
    ),
    "visual_qa": ("stealth_verify.plugins.visual_qa:VisualQAPlugin", VisualQAPlugin),
    "grid": ("stealth_verify.plugins.grid:GridPlugin", GridPlugin),
    "slider": ("stealth_verify.plugins.slider:SliderPlugin", SliderPlugin),
    "audio": ("stealth_verify.plugins.audio:AudioPlugin", AudioPlugin),
}


def test_builtin_plugin_entry_points_resolve_to_base_plugin_subclasses() -> None:
    eps = {
        ep.name: ep
        for ep in importlib.metadata.entry_points(group="stealth_verify.plugins")
    }
    for name, (expected_value, expected_cls) in EXPECTED_ENTRY_POINTS.items():
        assert name in eps, f"Missing entry point {name!r} in stealth_verify.plugins"
        ep = eps[name]
        assert ep.value == expected_value
        loaded = ep.load()
        assert isinstance(loaded, type)
        assert issubclass(loaded, BasePlugin)
        assert loaded is expected_cls
