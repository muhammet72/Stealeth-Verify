"""Headless E2E tests for SliderPlugin using local synthetic fixtures only."""

from __future__ import annotations

import json
import sys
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
from stealth_verify.contracts import SolveContext
from stealth_verify.plugins.slider import SliderPlugin

pytestmark = pytest.mark.e2e

_META_PATH = PAGES_ROOT / "slider" / "challenge" / "meta.json"
_HINT = ChallengeHint(
    image_selector="#sliderBg",
    track_selector="#sliderPiece",
    slider_selector="#sliderHandle",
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


def test_slider_e2e_flows(
    fixture_server: FixtureServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from seleniumbase import SB

    # Prove SliderPlugin E2E works via offset_calculator seam with [cv] absent.
    monkeypatch.setitem(sys.modules, "cv2", None)
    monkeypatch.setitem(sys.modules, "numpy", None)

    meta = json.loads(_META_PATH.read_text(encoding="utf-8"))
    gap_x = int(meta["fields"]["offset"]["gap_x"])
    challenge_url = f"{fixture_server.base_url}/slider/challenge/index.html"
    no_challenge_url = f"{fixture_server.base_url}/slider/no_challenge/index.html"

    captured_crops: list[tuple[int, int | None]] = []

    def _deterministic_offset(bg_png: bytes, piece_png: bytes | None) -> int:
        captured_crops.append((len(bg_png), len(piece_png) if piece_png else None))
        return gap_x

    plugin = SliderPlugin(offset_calculator=_deterministic_offset)

    with _restore_sb_config(), SB(headless=True) as sb:
        adapter = SeleniumBaseAdapter(sb)
        assert adapter.mode is SessionMode.WEBDRIVER
        assert {Capability.SCREENSHOT_ELEMENT, Capability.DRAG_OFFSET}.issubset(
            adapter.capabilities()
        )

        # (a) Positive drag_by_offset flow -> done.html (#result == "ok"), verify True.
        sb.open(challenge_url)
        pre_snap = adapter.snapshot()
        det = plugin.detect(pre_snap, _HINT)
        assert det is not None
        ctx = SolveContext(
            adapter=adapter,
            snapshot=pre_snap,
            attempt=1,
            hint=_HINT,
        )
        plugin.solve(ctx, det)
        assert len(captured_crops) == 1
        assert captured_crops[0][0] > 0
        assert captured_crops[0][1] is not None and captured_crops[0][1] > 0
        assert sb.get_text("#result").strip() == "ok"
        assert plugin.verify(ctx, det) is True

        # (b) No-challenge page without hint -> NOT_DETECTED.
        sb.open(no_challenge_url)
        nc_result = StealthVerifier(
            policy=Policy(allowed_domains=("127.0.0.1",)),
            audit_sinks=(),
        ).verify(sb)
        assert nc_result.status is Status.NOT_DETECTED

        # (c) Default Policy() with DEFAULT_DENY=True blocks slider plugin.
        from stealth_verify.core import policy as policy_mod

        sb.open(challenge_url)
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(policy_mod, "DEFAULT_DENY", True)
            blocked = StealthVerifier(
                policy=Policy(),
                audit_sinks=(),
            ).verify(sb, hint=_HINT)
        assert blocked.status is Status.BLOCKED
        assert blocked.plugin == "slider"
        assert blocked.error_code == "SV_POLICY_DOMAIN"


def test_slider_zero_hint_e2e(
    fixture_server: FixtureServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from seleniumbase import SB

    monkeypatch.setitem(sys.modules, "cv2", None)
    monkeypatch.setitem(sys.modules, "numpy", None)

    meta = json.loads(_META_PATH.read_text(encoding="utf-8"))
    gap_x = int(meta["fields"]["offset"]["gap_x"])
    challenge_url = f"{fixture_server.base_url}/slider/challenge/index.html"

    captured_crops: list[tuple[int, int | None]] = []

    def _deterministic_offset(bg_png: bytes, piece_png: bytes | None) -> int:
        captured_crops.append((len(bg_png), len(piece_png) if piece_png else None))
        return gap_x

    verifier = StealthVerifier(
        policy=Policy(allowed_domains=("127.0.0.1",)),
        plugins=(SliderPlugin(offset_calculator=_deterministic_offset),),
        audit_sinks=(),
    )

    with _restore_sb_config(), SB(headless=True) as sb:
        sb.open(challenge_url)
        result = verifier.verify(sb)
        assert result.status is Status.SOLVED
        assert result.plugin == "slider"
        assert len(captured_crops) == 1
        assert captured_crops[0][0] > 0
        assert captured_crops[0][1] is not None and captured_crops[0][1] > 0
        assert sb.get_text("#result").strip() == "ok"
