"""Headless E2E test for root-exported AsyncStealthVerifier."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fixtures.generate import PAGES_ROOT
from fixtures.server import FixtureServer

from stealth_verify import (
    AsyncStealthVerifier,
    Budget,
    ChallengeHint,
    ExternalAIPolicy,
    Policy,
    Settings,
    Status,
)
from stealth_verify.contracts import FieldAnswer, VisionRequest, VisionResponse

pytestmark = pytest.mark.e2e

_META_PATH = PAGES_ROOT / "visual_qa" / "color_plus_number" / "meta.json"
_HINT = ChallengeHint(
    image_selector="#captchaImage",
    input_selectors=("#captchaInput",),
    submit_selector="#submitBtn",
)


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


class _AsyncStubVisionProvider:
    def __init__(self, value: str, parts: tuple[str, ...]) -> None:
        self._value = value
        self._parts = parts
        self.loop_ids: list[int] = []

    async def aanalyze(self, req: VisionRequest) -> VisionResponse:
        self.loop_ids.append(id(asyncio.get_running_loop()))
        await asyncio.sleep(0)
        return VisionResponse(
            fields={
                "captchaInput": FieldAnswer(
                    value=self._value,
                    parts=self._parts,
                    confidence=0.95,
                )
            },
            refused=False,
            model="async-stub-vision",
        )


def test_async_verifier_e2e_averify_and_aclose(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    meta = json.loads(_META_PATH.read_text(encoding="utf-8"))
    field = meta["fields"]["captchaInput"]
    expected_value = str(field["value"])
    expected_parts = tuple(str(p) for p in field["parts"])
    challenge_url = f"{fixture_server.base_url}/visual_qa/color_plus_number/index.html"

    policy = Policy(
        allowed_domains=("127.0.0.1",),
        plugins={"visual_qa": True},
        external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
    )
    settings = Settings(
        budget=Budget(max_attempts=2, max_vision_calls=2, max_total_seconds=60.0),
        backoff_base_seconds=0.0,
        backoff_max_seconds=0.0,
    )

    async def _noop_async_sleep(_delay: float) -> None:
        return None

    async def _run() -> None:
        caller_loop_id = id(asyncio.get_running_loop())
        vision = _AsyncStubVisionProvider(expected_value, expected_parts)
        verifier = AsyncStealthVerifier(
            settings=settings,
            policy=policy,
            vision_provider=vision,
            audit_sinks=(),
            async_sleep=_noop_async_sleep,
        )
        try:
            with _restore_sb_config(), SB(headless=True) as sb:
                sb.open(challenge_url)
                result = await verifier.averify(sb, hint=_HINT)
                assert result.status is Status.SOLVED
                assert result.plugin == "visual_qa"
                assert result.vision_calls == 1
                assert vision.loop_ids == [caller_loop_id]
                assert sb.get_text("#result").strip() == "ok"

                # Strict policy check (DEFAULT_DENY=True) via async context manager.
                from stealth_verify.core import policy as policy_mod

                blocked_vision = _AsyncStubVisionProvider(
                    expected_value, expected_parts
                )
                with pytest.MonkeyPatch.context() as mp:
                    mp.setattr(policy_mod, "DEFAULT_DENY", True)
                    async with AsyncStealthVerifier(
                        policy=Policy(),
                        vision_provider=blocked_vision,
                        audit_sinks=(),
                        async_sleep=_noop_async_sleep,
                    ) as blocked_verifier:
                        sb.open(challenge_url)
                        blocked = await blocked_verifier.averify(sb, hint=_HINT)
                assert blocked.status is Status.BLOCKED
                assert blocked.error_code == "SV_POLICY_DOMAIN"
                assert blocked_vision.loop_ids == []
        finally:
            await verifier.aclose()

    asyncio.run(_run())
