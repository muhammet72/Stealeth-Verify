"""Headless E2E tests for GridPlugin using local synthetic fixtures only."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fixtures.generate import PAGES_ROOT
from fixtures.server import FixtureServer

from stealth_verify import (
    Capability,
    ChallengeHint,
    Policy,
    SessionMode,
    Status,
    StealthVerifier,
)
from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.contracts import (
    FieldAnswer,
    SolveContext,
    VisionRequest,
    VisionResponse,
)
from stealth_verify.plugins.grid import GridPlugin

pytestmark = pytest.mark.e2e

_META_PATH = PAGES_ROOT / "grid" / "challenge" / "meta.json"
_HINT = ChallengeHint(
    image_selector="#gridImage",
    tile_selectors=("#tile1", "#tile2", "#tile3", "#tile4"),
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


class _FakeGridVision:
    def __init__(self, tiles: str) -> None:
        self._tiles = tiles
        self.calls = 0

    def analyze(self, req: VisionRequest) -> VisionResponse:
        self.calls += 1
        return VisionResponse(
            fields={
                "tiles": FieldAnswer(
                    value=self._tiles,
                    parts=tuple(self._tiles.split(",")),
                    confidence=0.96,
                )
            },
            refused=False,
            model="stub-grid-vision",
        )


def test_grid_e2e_flows(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    meta = json.loads(_META_PATH.read_text(encoding="utf-8"))
    expected_tiles = str(meta["fields"]["tiles"]["value"])
    challenge_url = f"{fixture_server.base_url}/grid/challenge/index.html"
    no_challenge_url = f"{fixture_server.base_url}/grid/no_challenge/index.html"
    plugin = GridPlugin()

    with _restore_sb_config(), SB(headless=True) as sb:
        adapter = SeleniumBaseAdapter(sb)
        assert adapter.mode is SessionMode.WEBDRIVER
        assert {Capability.SCREENSHOT_ELEMENT, Capability.CLICK_PLAIN}.issubset(
            adapter.capabilities()
        )

        # (a) Positive flow: fake VisionProvider returns known tiles, real clicks submit
        # and navigate to done.html; verify() passes against pre-solve snapshot.
        sb.open(challenge_url)
        pre_snap = adapter.snapshot()
        det = plugin.detect(pre_snap, _HINT)
        assert det is not None
        vision = _FakeGridVision(expected_tiles)
        ctx = SolveContext(
            adapter=adapter,
            snapshot=pre_snap,
            attempt=1,
            hint=_HINT,
            vision=vision,
        )
        plugin.solve(ctx, det)
        assert vision.calls == 1
        assert sb.get_text("#result").strip() == "ok"
        assert plugin.verify(ctx, det) is True

        # (b) Wrong answer refreshes challenge page with error; verify() returns False.
        sb.open(challenge_url)
        wrong_snap = adapter.snapshot()
        wrong_det = plugin.detect(wrong_snap, _HINT)
        assert wrong_det is not None
        wrong_vision = _FakeGridVision("2,3")
        wrong_ctx = SolveContext(
            adapter=adapter,
            snapshot=wrong_snap,
            attempt=1,
            hint=_HINT,
            vision=wrong_vision,
        )
        plugin.solve(wrong_ctx, wrong_det)
        assert "Incorrect selection" in sb.get_text("#error")
        assert plugin.verify(wrong_ctx, wrong_det) is False

        # (c) No-challenge page without hint -> NOT_DETECTED, zero vision calls.
        sb.open(no_challenge_url)
        nc_vision = _FakeGridVision(expected_tiles)
        nc_result = StealthVerifier(
            policy=Policy(allowed_domains=("127.0.0.1",)),
            vision_provider=nc_vision,
            audit_sinks=(),
        ).verify(sb)
        assert nc_result.status is Status.NOT_DETECTED
        assert nc_vision.calls == 0

        # (d) Default Policy() with DEFAULT_DENY=True blocks grid plugin.
        from stealth_verify.core import policy as policy_mod

        sb.open(challenge_url)
        blocked_vision = _FakeGridVision(expected_tiles)
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(policy_mod, "DEFAULT_DENY", True)
            blocked = StealthVerifier(
                policy=Policy(),
                vision_provider=blocked_vision,
                audit_sinks=(),
            ).verify(sb, hint=_HINT)
        assert blocked.status is Status.BLOCKED
        assert blocked.plugin == "grid"
        assert blocked.error_code == "SV_POLICY_DOMAIN"
        assert blocked_vision.calls == 0


def test_grid_zero_hint_e2e(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    meta = json.loads(_META_PATH.read_text(encoding="utf-8"))
    expected_tiles = str(meta["fields"]["tiles"]["value"])
    challenge_url = f"{fixture_server.base_url}/grid/challenge/index.html"
    vision = _FakeGridVision(expected_tiles)
    verifier = StealthVerifier(
        policy=Policy(allowed_domains=("127.0.0.1",)),
        vision_provider=vision,
        audit_sinks=(),
    )

    with _restore_sb_config(), SB(headless=True) as sb:
        sb.open(challenge_url)
        result = verifier.verify(sb)
        assert result.status is Status.SOLVED
        assert result.plugin == "grid"
        assert vision.calls == 1
        assert sb.get_text("#result").strip() == "ok"
