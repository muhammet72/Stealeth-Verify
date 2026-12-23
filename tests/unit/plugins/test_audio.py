"""Unit tests for AudioPlugin detect, solve, verify, and policy gating."""

from __future__ import annotations

import logging

import pytest
from conftest import FakeBrowserAdapter, make_snapshot

from stealth_verify import StealthVerifier
from stealth_verify.contracts import (
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    ExternalAIPolicy,
    IframeInfo,
    InputField,
    Policy,
    SolveContext,
    Status,
)
from stealth_verify.contracts.errors import RetryableError, TerminalError
from stealth_verify.plugins.audio import AudioPlugin


class _FakeAudioProvider:
    def __init__(self, result: str | BaseException) -> None:
        self._result = result
        self.calls: list[tuple[bytes, str]] = []

    def transcribe(self, audio: bytes, mime: str) -> str:
        self.calls.append((audio, mime))
        if isinstance(self._result, BaseException):
            raise self._result
        return self._result


_AUDIO_CAPS = frozenset(
    {Capability.MEDIA_READ, Capability.TYPE_HUMAN, Capability.CLICK_PLAIN}
)


def test_detect_is_hint_authoritative_and_pure() -> None:
    plugin = AudioPlugin()
    inp = InputField(field_id="audio_resp", selector="#audio-response")
    snap = make_snapshot(inputs=(inp,))

    # Explicit AUDIO hint.
    det = plugin.detect(
        snap,
        ChallengeHint(
            challenge_type=ChallengeType.AUDIO,
            audio_selector="#audio-el",
            input_selectors=("#audio-response",),
            submit_selector="#submit",
        ),
    )
    assert det is not None
    assert det.plugin == "audio"
    assert det.challenge_type is ChallengeType.AUDIO
    assert det.confidence == 1.0
    assert det.inputs == (inp,)
    assert det.submit_selector == "#submit"

    # Implicit hint with audio_selector + input_selectors.
    implicit = plugin.detect(
        snap,
        ChallengeHint(
            audio_selector="#audio-el",
            input_selectors=("#audio-response",),
        ),
    )
    assert implicit is not None
    assert implicit.challenge_type is ChallengeType.AUDIO

    # Conflicting challenge_type returns None even when audio markers exist.
    marked = make_snapshot(
        dom_summary="Enter the numbers you hear",
        iframes=(IframeInfo(selector="iframe.audio-captcha"),),
    )
    assert (
        plugin.detect(marked, ChallengeHint(challenge_type=ChallengeType.GRID)) is None
    )

    # Empty hint returns None (authoritative).
    assert plugin.detect(marked, ChallengeHint()) is None


def test_detect_heuristics_conservative() -> None:
    plugin = AudioPlugin()

    # Plain <audio> player page must not false-positive.
    benign = make_snapshot(title="Podcast", dom_summary="Listen to our latest episode")
    assert plugin.detect(benign, None) is None

    iframe_snap = make_snapshot(
        iframes=(IframeInfo(selector="iframe#rc-audiochallenge"),)
    )
    det_iframe = plugin.detect(iframe_snap, None)
    assert det_iframe is not None
    assert det_iframe.iframe_selector == "iframe#rc-audiochallenge"

    text_snap = make_snapshot(dom_summary="Please type the words you hear below")
    det_text = plugin.detect(text_snap, None)
    assert det_text is not None
    assert det_text.iframe_selector is None


def test_solve_happy_path_normalizes_and_never_logs_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    plugin = AudioPlugin()
    secret_bytes = b"SECRET_WAV_PAYLOAD"
    secret_transcript = "SECRET_DIGITS_4815"
    adapter = FakeBrowserAdapter(
        capabilities=_AUDIO_CAPS,
        media_bytes=secret_bytes,
        media_mime="audio/wav",
    )
    audio = _FakeAudioProvider(f"  {secret_transcript}\n  ")
    hint = ChallengeHint(
        audio_selector="#audio-el",
        input_selectors=("#audio-input",),
        submit_selector="#verify-btn",
        challenge_type=ChallengeType.AUDIO,
    )
    snap = make_snapshot(url="https://example.com/challenge")
    det = plugin.detect(snap, hint)
    assert det is not None
    ctx = SolveContext(
        adapter=adapter,
        snapshot=snap,
        attempt=1,
        hint=hint,
        audio=audio,
    )

    plugin.solve(ctx, det)

    assert adapter.media_reads == ["#audio-el"]
    assert audio.calls == [(secret_bytes, "audio/wav")]
    assert adapter.typed == [("#audio-input", secret_transcript)]
    assert adapter.clicked == ["#verify-btn"]

    assert secret_transcript not in caplog.text
    assert "SECRET_WAV_PAYLOAD" not in caplog.text
    assert "https://example.com/challenge" not in caplog.text


def test_solve_without_submit_and_det_inputs_fallback() -> None:
    plugin = AudioPlugin()
    inp = InputField(field_id="ans", selector="#det-input")
    snap = make_snapshot(inputs=(inp,))
    adapter = FakeBrowserAdapter(capabilities=_AUDIO_CAPS, media_bytes=b"abc")
    audio = _FakeAudioProvider("one   two\nthree")
    hint = ChallengeHint(audio_selector="#aud", challenge_type=ChallengeType.AUDIO)
    det = Detection(
        plugin="audio",
        challenge_type=ChallengeType.AUDIO,
        confidence=1.0,
        inputs=(inp,),
    )
    ctx = SolveContext(
        adapter=adapter,
        snapshot=snap,
        attempt=1,
        hint=hint,
        audio=audio,
    )

    plugin.solve(ctx, det)
    assert adapter.typed == [("#det-input", "one two three")]
    assert adapter.clicked == []


def test_solve_missing_provider_selectors_and_empty_transcript() -> None:
    plugin = AudioPlugin()
    snap = make_snapshot()
    det = Detection(
        plugin="audio",
        challenge_type=ChallengeType.AUDIO,
        confidence=1.0,
    )
    adapter = FakeBrowserAdapter(capabilities=_AUDIO_CAPS)

    # Missing AudioProvider.
    with pytest.raises(TerminalError) as no_provider:
        plugin.solve(
            SolveContext(
                adapter=adapter,
                snapshot=snap,
                attempt=1,
                hint=ChallengeHint(
                    audio_selector="#aud",
                    input_selectors=("#inp",),
                ),
                audio=None,
            ),
            det,
        )
    assert no_provider.value.code == "SV_CONFIG_INVALID"

    # Missing audio_selector.
    with pytest.raises(TerminalError) as no_audio_sel:
        plugin.solve(
            SolveContext(
                adapter=adapter,
                snapshot=snap,
                attempt=1,
                hint=ChallengeHint(audio_selector="  ", input_selectors=("#inp",)),
                audio=_FakeAudioProvider("1234"),
            ),
            det,
        )
    assert no_audio_sel.value.code == "SV_CONFIG_INVALID"

    # Missing input selector.
    with pytest.raises(TerminalError) as no_input_sel:
        plugin.solve(
            SolveContext(
                adapter=adapter,
                snapshot=snap,
                attempt=1,
                hint=ChallengeHint(audio_selector="#aud"),
                audio=_FakeAudioProvider("1234"),
            ),
            det,
        )
    assert no_input_sel.value.code == "SV_CONFIG_INVALID"

    # Empty transcript -> RetryableError, no typing or clicking.
    with pytest.raises(RetryableError) as empty_tx:
        plugin.solve(
            SolveContext(
                adapter=adapter,
                snapshot=snap,
                attempt=1,
                hint=ChallengeHint(
                    audio_selector="#aud",
                    input_selectors=("#inp",),
                    submit_selector="#sub",
                ),
                audio=_FakeAudioProvider("   \n\t "),
            ),
            det,
        )
    assert empty_tx.value.code == "SV_RETRYABLE"
    assert adapter.typed == []
    assert adapter.clicked == []


def test_verify_requires_concrete_evidence() -> None:
    plugin = AudioPlugin()
    iframe = IframeInfo(selector="iframe.audio-captcha")
    det_iframe = Detection(
        plugin="audio",
        challenge_type=ChallengeType.AUDIO,
        confidence=0.55,
        iframe_selector="iframe.audio-captcha",
    )

    # Still present -> False.
    still = FakeBrowserAdapter(snapshots=[make_snapshot(iframes=(iframe,))])
    assert (
        plugin.verify(
            SolveContext(
                adapter=still,
                snapshot=make_snapshot(iframes=(iframe,)),
                attempt=1,
            ),
            det_iframe,
        )
        is False
    )

    # Iframe vanished -> True.
    cleared = FakeBrowserAdapter(snapshots=[make_snapshot()])
    assert (
        plugin.verify(
            SolveContext(
                adapter=cleared,
                snapshot=make_snapshot(iframes=(iframe,)),
                attempt=1,
            ),
            det_iframe,
        )
        is True
    )

    # URL advanced -> True.
    det_plain = Detection(
        plugin="audio",
        challenge_type=ChallengeType.AUDIO,
        confidence=1.0,
    )
    moved = FakeBrowserAdapter(
        snapshots=[make_snapshot(url="https://example.com/done")]
    )
    assert (
        plugin.verify(
            SolveContext(
                adapter=moved,
                snapshot=make_snapshot(url="https://example.com/challenge"),
                attempt=1,
            ),
            det_plain,
        )
        is True
    )

    # No markers and no URL change -> fail closed (False).
    unchanged = FakeBrowserAdapter(
        snapshots=[make_snapshot(url="https://example.com/challenge")]
    )
    assert (
        plugin.verify(
            SolveContext(
                adapter=unchanged,
                snapshot=make_snapshot(url="https://example.com/challenge"),
                attempt=1,
            ),
            det_plain,
        )
        is False
    )


def test_orchestrator_default_deny_and_allowed_audio_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    hint = ChallengeHint(
        challenge_type=ChallengeType.AUDIO,
        audio_selector="#audio-el",
        input_selectors=("#audio-input",),
        submit_selector="#submit",
    )
    snap_before = make_snapshot(url="https://example.com/challenge")
    snap_after = make_snapshot(url="https://example.com/ok")

    # With DEFAULT_DENY=True, default Policy denies external AI / plugins.
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    default_verifier = StealthVerifier(
        plugins=[AudioPlugin()],
        audio_provider=_FakeAudioProvider("1234"),
    )
    blocked = default_verifier.verify(
        FakeBrowserAdapter(capabilities=_AUDIO_CAPS, snapshots=[snap_before]),
        hint=hint,
    )
    assert blocked.status is Status.BLOCKED

    # Missing MEDIA_READ capability -> UNSUPPORTED.
    allow_policy = Policy(
        allowed_domains=("example.com",),
        plugins={"audio": True},
        external_ai=ExternalAIPolicy(enabled=True, provider="stt"),
    )
    unsupported = StealthVerifier(
        policy=allow_policy,
        plugins=[AudioPlugin()],
        audio_provider=_FakeAudioProvider("1234"),
    ).verify(
        FakeBrowserAdapter(
            capabilities=frozenset({Capability.TYPE_HUMAN, Capability.CLICK_PLAIN}),
            snapshots=[snap_before],
        ),
        hint=hint,
    )
    assert unsupported.status is Status.UNSUPPORTED

    # Allowed policy with audio iframe disappearing -> SOLVED.
    iframe = IframeInfo(selector="iframe.audio-captcha")
    audio = _FakeAudioProvider("  5678  ")
    adapter = FakeBrowserAdapter(
        capabilities=_AUDIO_CAPS,
        snapshots=[
            make_snapshot(url="https://example.com/c", iframes=(iframe,)),
            make_snapshot(url="https://example.com/c", iframes=(iframe,)),
            snap_after,
        ],
        media_bytes=b"wav-bytes",
        media_mime="audio/wav",
    )
    solved = StealthVerifier(
        policy=allow_policy,
        plugins=[AudioPlugin()],
        audio_provider=audio,
    ).verify(adapter, hint=hint)
    assert solved.status is Status.SOLVED
    assert adapter.typed == [("#audio-input", "5678")]
    assert adapter.clicked == ["#submit"]
