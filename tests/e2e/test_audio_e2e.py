"""Headless E2E tests for AudioPlugin using local synthetic fixtures only."""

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
    ChallengeType,
    Policy,
    SessionMode,
    Status,
    StealthVerifier,
)
from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.contracts import SolveContext
from stealth_verify.plugins.audio import AudioPlugin

pytestmark = pytest.mark.e2e

_CASE_DIR = PAGES_ROOT / "audio" / "challenge"
_META_PATH = _CASE_DIR / "meta.json"
_WAV_PATH = _CASE_DIR / "challenge.wav"
# Set challenge_type explicitly so VisualQAPlugin (priority 50) does not
# claim input_selectors on pages with a visible #audioInput before AudioPlugin.
_HINT = ChallengeHint(
    challenge_type=ChallengeType.AUDIO,
    audio_selector="#challengeAudio",
    input_selectors=("#audioInput",),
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


class _FakeAudioProvider:
    def __init__(self, answer: str) -> None:
        self._answer = answer
        self.received: list[tuple[bytes, str]] = []

    def transcribe(self, audio: bytes, mime: str) -> str:
        self.received.append((audio, mime))
        return self._answer


def test_audio_e2e_flows(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    meta = json.loads(_META_PATH.read_text(encoding="utf-8"))
    expected_answer = str(meta["fields"]["audioInput"]["value"])
    expected_wav = _WAV_PATH.read_bytes()
    challenge_url = f"{fixture_server.base_url}/audio/challenge/index.html"
    no_challenge_url = f"{fixture_server.base_url}/audio/no_challenge/index.html"
    plugin = AudioPlugin()

    with _restore_sb_config(), SB(headless=True) as sb:
        adapter = SeleniumBaseAdapter(sb)
        assert adapter.mode is SessionMode.WEBDRIVER
        assert {
            Capability.MEDIA_READ,
            Capability.TYPE_HUMAN,
            Capability.CLICK_PLAIN,
        }.issubset(adapter.capabilities())

        # (a) Positive flow: real <audio> read_media, fake STT, real type + submit.
        sb.open(challenge_url)
        pre_snap = adapter.snapshot()
        det = plugin.detect(pre_snap, _HINT)
        assert det is not None
        audio_provider = _FakeAudioProvider(expected_answer)
        ctx = SolveContext(
            adapter=adapter,
            snapshot=pre_snap,
            attempt=1,
            hint=_HINT,
            audio=audio_provider,
        )
        plugin.solve(ctx, det)
        assert len(audio_provider.received) == 1
        got_bytes, got_mime = audio_provider.received[0]
        assert got_bytes == expected_wav
        assert got_mime == "audio/wav"
        assert sb.get_text("#result").strip() == "ok"
        assert plugin.verify(ctx, det) is True

        # (b) No-challenge page without hint -> NOT_DETECTED, zero audio calls.
        sb.open(no_challenge_url)
        nc_provider = _FakeAudioProvider(expected_answer)
        nc_result = StealthVerifier(
            policy=Policy(allowed_domains=("127.0.0.1",)),
            audio_provider=nc_provider,
            audit_sinks=(),
        ).verify(sb)
        assert nc_result.status is Status.NOT_DETECTED
        assert nc_provider.received == []

        # (c) Default Policy() with DEFAULT_DENY=True blocks audio plugin.
        from stealth_verify.core import policy as policy_mod

        sb.open(challenge_url)
        blocked_provider = _FakeAudioProvider(expected_answer)
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(policy_mod, "DEFAULT_DENY", True)
            blocked = StealthVerifier(
                policy=Policy(),
                audio_provider=blocked_provider,
                audit_sinks=(),
            ).verify(sb, hint=_HINT)
        assert blocked.status is Status.BLOCKED
        assert blocked.plugin == "audio"
        assert blocked.error_code == "SV_POLICY_DOMAIN"
        assert blocked_provider.received == []


def test_audio_zero_hint_e2e(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    meta = json.loads(_META_PATH.read_text(encoding="utf-8"))
    expected_answer = str(meta["fields"]["audioInput"]["value"])
    expected_wav = _WAV_PATH.read_bytes()
    challenge_url = f"{fixture_server.base_url}/audio/challenge/index.html"
    audio_provider = _FakeAudioProvider(expected_answer)
    verifier = StealthVerifier(
        policy=Policy(allowed_domains=("127.0.0.1",)),
        audio_provider=audio_provider,
        audit_sinks=(),
    )

    with _restore_sb_config(), SB(headless=True) as sb:
        sb.open(challenge_url)
        result = verifier.verify(sb)
        assert result.status is Status.SOLVED
        assert result.plugin == "audio"
        assert len(audio_provider.received) == 1
        got_bytes, got_mime = audio_provider.received[0]
        assert got_bytes == expected_wav
        assert got_mime == "audio/wav"
        assert sb.get_text("#result").strip() == "ok"
