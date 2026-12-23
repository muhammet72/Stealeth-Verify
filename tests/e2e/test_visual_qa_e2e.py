"""Headless E2E tests for VisualQAPlugin using local synthetic fixtures only."""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any

import pytest
from fixtures.generate import PAGES_ROOT
from fixtures.server import FixtureServer
from PIL import Image
from pydantic import SecretStr

from stealth_verify import (
    Budget,
    Capability,
    ChallengeHint,
    ExternalAIPolicy,
    Policy,
    SessionMode,
    Settings,
    Status,
    StealthVerifier,
)
from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.contracts import FieldAnswer, VisionRequest, VisionResponse
from stealth_verify.providers.gemini_vision import GeminiVisionProvider

pytestmark = pytest.mark.e2e

_META_PATH = PAGES_ROOT / "visual_qa" / "color_plus_number" / "meta.json"
_HINT = ChallengeHint(
    image_selector="#captchaImage",
    input_selectors=("#captchaInput",),
    submit_selector="#submitBtn",
)


def _noop_sleep(_delay: float) -> None:
    return None


def _load_meta_field() -> tuple[str, tuple[str, ...]]:
    meta = json.loads(_META_PATH.read_text(encoding="utf-8"))
    field = meta["fields"]["captchaInput"]
    return str(field["value"]), tuple(str(part) for part in field["parts"])


@contextmanager
def _restore_sb_config() -> Iterator[None]:
    from seleniumbase import config as sb_config

    saved = dict(sb_config.__dict__)
    try:
        yield
    finally:
        for key in list(sb_config.__dict__):
            if key not in saved:
                delattr(sb_config, key)
        for key, value in saved.items():
            if sb_config.__dict__.get(key) is not value:
                setattr(sb_config, key, value)


def _enabled_policy() -> Policy:
    return Policy(
        allowed_domains=("127.0.0.1",),
        plugins={"visual_qa": True},
        external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
    )


class _StubVisionProvider:
    def __init__(self, value: str, parts: tuple[str, ...]) -> None:
        self._value = value
        self._parts = parts
        self.calls = 0

    def analyze(self, req: VisionRequest) -> VisionResponse:
        self.calls += 1
        return VisionResponse(
            fields={
                "captchaInput": FieldAnswer(
                    value=self._value,
                    parts=self._parts,
                    confidence=0.95,
                )
            },
            refused=False,
            model="stub-vision",
        )


def _make_capturing_client_factory(
    raw_text: str,
    captured_parts: list[bytes],
) -> Any:
    class _FakeModels:
        def generate_content(
            self,
            *,
            model: str,
            contents: Any,
            config: Any,
        ) -> SimpleNamespace:
            part = contents[0]
            inline_data = getattr(part, "inline_data", None)
            data = getattr(inline_data, "data", None)
            assert isinstance(data, bytes)
            captured_parts.append(data)
            return SimpleNamespace(text=raw_text)

    class _FakeClient:
        models = _FakeModels()

    def _factory(api_key: str) -> _FakeClient:
        return _FakeClient()

    return _factory


def test_visual_qa_e2e_flows(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    expected_value, expected_parts = _load_meta_field()
    challenge_url = f"{fixture_server.base_url}/visual_qa/color_plus_number/index.html"
    fail_url = f"{challenge_url}?fail=1"
    no_challenge_url = f"{fixture_server.base_url}/visual_qa/no_challenge/index.html"
    required_caps = {
        Capability.SCREENSHOT_ELEMENT,
        Capability.TYPE_HUMAN,
        Capability.CLICK_PLAIN,
    }

    with _restore_sb_config(), SB(headless=True) as sb:
        adapter = SeleniumBaseAdapter(sb)
        assert adapter.mode is SessionMode.WEBDRIVER
        assert required_caps.issubset(adapter.capabilities())

        # (a) Stub VisionProvider -> SOLVED, vision_calls == 1.
        sb.open(challenge_url)
        stub = _StubVisionProvider(expected_value, expected_parts)
        stub_settings = Settings(
            budget=Budget(max_attempts=2, max_vision_calls=2, max_total_seconds=60.0),
            backoff_base_seconds=0.0,
            backoff_max_seconds=0.0,
        )
        verifier_a = StealthVerifier(
            settings=stub_settings,
            policy=_enabled_policy(),
            vision_provider=stub,
            sleep=_noop_sleep,
        )
        result_a = verifier_a.verify(sb, hint=_HINT)
        assert result_a.status is Status.SOLVED
        assert result_a.plugin == "visual_qa"
        assert result_a.vision_calls == 1
        assert stub.calls == 1
        assert sb.get_text("#result").strip() == "ok"

        # (b) Real GeminiVisionProvider + fake client_factory -> SOLVED,
        # and outbound payload image is the Pillow-downscaled browser crop.
        sb.open(challenge_url)
        raw_crop = adapter.crop("#captchaImage")
        with Image.open(io.BytesIO(raw_crop)) as crop_img:
            crop_longest = max(crop_img.size)
        downscale_edge = 200
        assert crop_longest > downscale_edge

        captured_parts: list[bytes] = []
        raw_json = json.dumps(
            {
                "fields": {
                    "captchaInput": {
                        "value": expected_value,
                        "parts": list(expected_parts),
                        "confidence": 0.94,
                    }
                },
                "refused": False,
            }
        )
        provider = GeminiVisionProvider(
            api_key=SecretStr("dummy-e2e-key"),
            primary_model="fake-gemini-model",
            max_image_edge=downscale_edge,
            client_factory=_make_capturing_client_factory(raw_json, captured_parts),
        )
        verifier_b = StealthVerifier(
            settings=stub_settings,
            policy=_enabled_policy(),
            vision_provider=provider,
            sleep=_noop_sleep,
        )
        result_b = verifier_b.verify(sb, hint=_HINT)
        assert result_b.status is Status.SOLVED
        assert result_b.plugin == "visual_qa"
        assert result_b.vision_calls == 1
        assert len(captured_parts) == 1
        with Image.open(io.BytesIO(captured_parts[0])) as sent_img:
            assert sent_img.format == "PNG"
            assert max(sent_img.size) == downscale_edge
        assert sb.get_text("#result").strip() == "ok"

        # (c) ?fail=1 -> FAILED, attempts == max_attempts, vision_calls == attempts.
        sb.open(fail_url)
        fail_stub = _StubVisionProvider(expected_value, expected_parts)
        fail_settings = Settings(
            budget=Budget(max_attempts=2, max_vision_calls=4, max_total_seconds=60.0),
            backoff_base_seconds=0.0,
            backoff_max_seconds=0.0,
        )
        verifier_c = StealthVerifier(
            settings=fail_settings,
            policy=_enabled_policy(),
            vision_provider=fail_stub,
            sleep=_noop_sleep,
        )
        result_c = verifier_c.verify(sb, hint=_HINT)
        assert result_c.status is Status.FAILED
        assert result_c.attempts == 2
        assert result_c.vision_calls == result_c.attempts
        assert fail_stub.calls == result_c.attempts

        # (d) no_challenge without hint -> NOT_DETECTED, zero vision calls.
        sb.open(no_challenge_url)
        nc_stub = _StubVisionProvider(expected_value, expected_parts)
        verifier_d = StealthVerifier(
            settings=stub_settings,
            policy=_enabled_policy(),
            vision_provider=nc_stub,
            sleep=_noop_sleep,
        )
        result_d = verifier_d.verify(sb)
        assert result_d.status is Status.NOT_DETECTED
        assert result_d.vision_calls == 0
        assert nc_stub.calls == 0

        # (e) Default Policy() with DEFAULT_DENY=True -> BLOCKED, zero vision calls.
        from stealth_verify.core import policy as policy_mod

        sb.open(challenge_url)
        blocked_stub = _StubVisionProvider(expected_value, expected_parts)
        verifier_e = StealthVerifier(
            settings=stub_settings,
            policy=Policy(),
            vision_provider=blocked_stub,
            sleep=_noop_sleep,
        )
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(policy_mod, "DEFAULT_DENY", True)
            result_e = verifier_e.verify(sb, hint=_HINT)
        assert result_e.status is Status.BLOCKED
        assert result_e.error_code == "SV_POLICY_DOMAIN"
        assert result_e.vision_calls == 0
        assert blocked_stub.calls == 0


def test_visual_qa_zero_hint_e2e(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    expected_value, expected_parts = _load_meta_field()
    challenge_url = f"{fixture_server.base_url}/visual_qa/color_plus_number/index.html"
    stub = _StubVisionProvider(expected_value, expected_parts)
    settings = Settings(
        budget=Budget(max_attempts=2, max_vision_calls=2, max_total_seconds=60.0),
        backoff_base_seconds=0.0,
        backoff_max_seconds=0.0,
    )
    verifier = StealthVerifier(
        settings=settings,
        policy=_enabled_policy(),
        vision_provider=stub,
        sleep=_noop_sleep,
        audit_sinks=(),
    )

    with _restore_sb_config(), SB(headless=True) as sb:
        sb.open(challenge_url)
        result = verifier.verify(sb)
        assert result.status is Status.SOLVED
        assert result.plugin == "visual_qa"
        assert result.vision_calls == 1
        assert stub.calls == 1
        assert sb.get_text("#result").strip() == "ok"
