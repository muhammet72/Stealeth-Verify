"""Unit tests for Phase 3 StealthVerifier default plugin and Vision wiring."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from conftest import (
    FakeBrowserAdapter,
    FakeClock,
    FakeSleep,
    FakeVisionProvider,
    make_snapshot,
)
from pydantic import SecretStr

from stealth_verify import (
    Policy,
    Settings,
    Status,
    StealthVerifier,
)
from stealth_verify.contracts import Capability, ChallengeHint, IframeInfo
from stealth_verify.providers.gemini_vision import GeminiVisionProvider


class _FakeEntryPoint:
    def __init__(self, name: str) -> None:
        self.name = name
        self.load_calls = 0

    def load(self) -> Any:
        self.load_calls += 1
        raise AssertionError(f"Unexpected load() call for entry point {self.name!r}")


def test_default_verifier_registers_builtin_plugins_in_order() -> None:
    verifier = StealthVerifier(audit_sinks=())
    assert verifier._registry.names() == (
        "turnstile",
        "upstream_captcha",
        "visual_qa",
        "slider",
        "grid",
        "audio",
    )


def test_explicit_empty_plugins_gives_empty_registry() -> None:
    verifier = StealthVerifier(plugins=(), audit_sinks=())
    assert verifier._registry.names() == ()


def test_default_policy_blocks_turnstile_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    verifier = StealthVerifier(
        policy=Policy(),
        audit_sinks=(),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )
    snap = make_snapshot(
        domain="example.com",
        iframes=(
            IframeInfo(
                selector="iframe#cf",
                src_domain="challenges.cloudflare.com",
            ),
        ),
    )
    adapter = FakeBrowserAdapter(snapshots=[snap])

    result = verifier.verify(adapter)

    assert result.status == Status.BLOCKED
    assert result.plugin == "turnstile"
    assert result.error_code == "SV_POLICY_DOMAIN"
    assert adapter.ran == []


def test_settings_with_dummy_key_and_model_create_gemini_provider() -> None:
    settings = Settings(
        gemini_api_key=SecretStr("dummy-not-a-key"),
        vision_model_primary="test-primary-model",
    )
    verifier = StealthVerifier(settings=settings, audit_sinks=())
    assert isinstance(verifier._orchestrator._vision, GeminiVisionProvider)


def test_settings_missing_key_or_model_leaves_vision_none() -> None:
    only_key = StealthVerifier(
        settings=Settings(gemini_api_key=SecretStr("dummy-not-a-key")),
        audit_sinks=(),
    )
    only_model = StealthVerifier(
        settings=Settings(vision_model_primary="test-primary-model"),
        audit_sinks=(),
    )
    assert only_key._orchestrator._vision is None
    assert only_model._orchestrator._vision is None


def test_explicit_vision_provider_is_not_replaced() -> None:
    explicit = FakeVisionProvider()
    settings = Settings(
        gemini_api_key=SecretStr("dummy-not-a-key"),
        vision_model_primary="test-primary-model",
    )
    verifier = StealthVerifier(
        settings=settings,
        vision_provider=explicit,
        audit_sinks=(),
    )
    assert verifier._orchestrator._vision is explicit


def test_enabled_plugins_skips_duplicate_builtin_registration(
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_ep = _FakeEntryPoint("turnstile")
    with caplog.at_level(logging.WARNING, logger="stealth_verify.core.registry"):
        verifier = StealthVerifier(
            settings=Settings(enabled_plugins=("turnstile",)),
            entry_points_fn=lambda: (fake_ep,),
            audit_sinks=(),
        )

    assert verifier._registry.names() == (
        "turnstile",
        "upstream_captcha",
        "visual_qa",
        "slider",
        "grid",
        "audio",
    )
    assert fake_ep.load_calls == 0
    assert "already registered" in caplog.text


@pytest.mark.parametrize(
    ("plugin_name", "hint", "capabilities"),
    [
        (
            "grid",
            ChallengeHint(
                image_selector="#gridImage",
                tile_selectors=("#tile1", "#tile2"),
                submit_selector="#submitBtn",
            ),
            frozenset({Capability.SCREENSHOT_ELEMENT, Capability.CLICK_PLAIN}),
        ),
        (
            "slider",
            ChallengeHint(
                image_selector="#sliderBg",
                slider_selector="#sliderHandle",
            ),
            frozenset({Capability.SCREENSHOT_ELEMENT, Capability.DRAG_OFFSET}),
        ),
        (
            "audio",
            ChallengeHint(
                audio_selector="#challengeAudio",
                input_selectors=("#audioInput",),
                submit_selector="#submitBtn",
            ),
            frozenset(
                {
                    Capability.MEDIA_READ,
                    Capability.TYPE_HUMAN,
                    Capability.CLICK_PLAIN,
                }
            ),
        ),
    ],
)
def test_default_policy_blocks_new_builtin_plugins(
    plugin_name: str,
    hint: ChallengeHint,
    capabilities: frozenset[Capability],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    verifier = StealthVerifier(
        policy=Policy(),
        audit_sinks=(),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )
    snap = make_snapshot(domain="example.com")
    adapter = FakeBrowserAdapter(snapshots=[snap], capabilities=capabilities)

    result = verifier.verify(adapter, hint=hint)

    assert result.status == Status.BLOCKED
    assert result.plugin == plugin_name
    assert result.error_code == "SV_POLICY_DOMAIN"
    assert adapter.ran == []
    assert adapter.clicked == []
    assert adapter.typed == []
    assert adapter.dragged == []
    assert adapter.media_reads == []
