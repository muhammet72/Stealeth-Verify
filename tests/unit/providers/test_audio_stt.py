"""Unit tests for lazy audio STT providers (offline, no network)."""

from __future__ import annotations

import asyncio
import logging
import sys
import types
from typing import Any

import pytest

from stealth_verify.contracts import AsyncAudioProvider, AudioProvider
from stealth_verify.contracts.errors import RetryableError, TerminalError
from stealth_verify.providers.audio_stt import (
    LocalWhisperAudioProvider,
    SpeechRecognitionAudioProvider,
)

_EXPECTED_AUDIO_MISSING_MSG = (
    "SpeechRecognitionAudioProvider requires optional [audio] dependencies. "
    'Install with: pip install "stealth-verify[audio]"'
)
_EXPECTED_LOCAL_MISSING_MSG = (
    "LocalWhisperAudioProvider requires optional [audio-local] dependencies. "
    'Install with: pip install "stealth-verify[audio-local]"'
)


class UnknownValueError(Exception):
    """Fake speech_recognition.UnknownValueError."""


class RequestError(Exception):
    """Fake speech_recognition.RequestError."""


class _FakeSegment:
    def __init__(self, text: str) -> None:
        self.text = text


def test_providers_satisfy_sync_and_async_protocols() -> None:
    sr_provider = SpeechRecognitionAudioProvider()
    whisper_provider = LocalWhisperAudioProvider()

    sync_sr: AudioProvider = sr_provider
    async_sr: AsyncAudioProvider = sr_provider
    sync_wh: AudioProvider = whisper_provider
    async_wh: AsyncAudioProvider = whisper_provider

    assert sync_sr is sr_provider
    assert async_sr is sr_provider
    assert sync_wh is whisper_provider
    assert async_wh is whisper_provider


def test_speech_recognition_missing_extra_raises_exact_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "speech_recognition", None)
    provider = SpeechRecognitionAudioProvider()

    with pytest.raises(TerminalError) as exc_info:
        provider.transcribe(b"RIFFfake", "audio/wav")
    assert exc_info.value.code == "SV_EXTRA_MISSING"
    assert str(exc_info.value) == _EXPECTED_AUDIO_MISSING_MSG

    with pytest.raises(TerminalError) as async_exc:
        asyncio.run(provider.atranscribe(b"RIFFfake", "audio/wav"))
    assert async_exc.value.code == "SV_EXTRA_MISSING"
    assert str(async_exc.value) == _EXPECTED_AUDIO_MISSING_MSG


def test_local_whisper_missing_extra_raises_exact_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    provider = LocalWhisperAudioProvider()

    with pytest.raises(TerminalError) as exc_info:
        provider.transcribe(b"RIFFfake", "audio/wav")
    assert exc_info.value.code == "SV_EXTRA_MISSING"
    assert str(exc_info.value) == _EXPECTED_LOCAL_MISSING_MSG

    with pytest.raises(TerminalError) as async_exc:
        asyncio.run(provider.atranscribe(b"RIFFfake", "audio/wav"))
    assert async_exc.value.code == "SV_EXTRA_MISSING"
    assert str(async_exc.value) == _EXPECTED_LOCAL_MISSING_MSG


def test_speech_recognition_injected_backend_and_async(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    seen: list[tuple[bytes, str]] = []
    secret_bytes = b"SECRET_AUDIO_BYTES_SR"
    secret_text = "SECRET_TRANSCRIPT_7391"

    def fake_backend(audio: bytes, mime: str) -> str:
        seen.append((audio, mime))
        return f"  {secret_text} \n "

    provider = SpeechRecognitionAudioProvider(backend=fake_backend)
    assert provider.transcribe(secret_bytes, "audio/wav") == secret_text
    assert asyncio.run(provider.atranscribe(secret_bytes, "audio/mpeg")) == secret_text
    assert seen == [(secret_bytes, "audio/wav"), (secret_bytes, "audio/mpeg")]

    assert "SECRET_AUDIO_BYTES_SR" not in caplog.text
    assert secret_text not in caplog.text
    assert secret_text not in repr(provider)


def test_speech_recognition_lazy_module_path_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorded: dict[str, Any] = {}

    class _FakeAudioFile:
        def __init__(self, fileobj: Any) -> None:
            recorded["audio"] = fileobj.read()

        def __enter__(self) -> _FakeAudioFile:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    class _FakeRecognizer:
        def record(self, source: _FakeAudioFile) -> str:
            return "recorded-audio"

        def recognize_google(self, audio_data: str, *, language: str) -> str:
            recorded["data"] = audio_data
            recorded["language"] = language
            return "  four two  "

    fake_sr = types.ModuleType("speech_recognition")
    fake_sr.Recognizer = _FakeRecognizer  # type: ignore[attr-defined]
    fake_sr.AudioFile = _FakeAudioFile  # type: ignore[attr-defined]
    fake_sr.UnknownValueError = UnknownValueError  # type: ignore[attr-defined]
    fake_sr.RequestError = RequestError  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "speech_recognition", fake_sr)

    provider = SpeechRecognitionAudioProvider(language="en-GB")
    assert provider.transcribe(b"wav-data", "audio/wav") == "four two"
    assert recorded == {
        "audio": b"wav-data",
        "data": "recorded-audio",
        "language": "en-GB",
    }


def test_local_whisper_caches_model_per_instance_and_joins_segments(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    created = 0
    secret_bytes = b"SECRET_AUDIO_BYTES_WH"
    secret_text = "alpha bravo"

    class _FakeModel:
        def transcribe(
            self, fileobj: Any, *, language: str | None = None
        ) -> tuple[list[_FakeSegment], object]:
            assert fileobj.read() == secret_bytes
            return (
                [_FakeSegment(" alpha "), _FakeSegment(""), _FakeSegment("bravo")],
                object(),
            )

    def factory() -> _FakeModel:
        nonlocal created
        created += 1
        return _FakeModel()

    provider_a = LocalWhisperAudioProvider(model_factory=factory)
    provider_b = LocalWhisperAudioProvider(model_factory=factory)

    assert provider_a.transcribe(secret_bytes, "audio/wav") == secret_text
    assert asyncio.run(provider_a.atranscribe(secret_bytes, "audio/wav")) == secret_text
    assert created == 1

    # Separate instance creates and caches its own model (no global state).
    assert provider_b.transcribe(secret_bytes, "audio/wav") == secret_text
    assert created == 2

    assert "SECRET_AUDIO_BYTES_WH" not in caplog.text
    assert secret_text not in caplog.text
    assert "alpha" not in repr(provider_a)


def test_local_whisper_lazy_module_path_offline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    init_args: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    class _FakeWhisperModel:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            init_args.append((args, kwargs))

        def transcribe(
            self, fileobj: Any, *, language: str | None = None
        ) -> tuple[list[_FakeSegment], object]:
            assert fileobj.read() == b"ogg-bytes"
            return ([_FakeSegment("nine"), _FakeSegment("one")], object())

    fake_fw = types.ModuleType("faster_whisper")
    fake_fw.WhisperModel = _FakeWhisperModel  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", fake_fw)

    provider = LocalWhisperAudioProvider(
        model_size="base",
        device="cpu",
        compute_type="int8",
        language="en",
    )
    assert provider.transcribe(b"ogg-bytes", "audio/ogg") == "nine one"
    assert init_args == [(("base",), {"device": "cpu", "compute_type": "int8"})]


@pytest.mark.parametrize(
    ("exc", "expected_cls", "expected_code"),
    [
        (UnknownValueError("unintelligible"), RetryableError, "SV_RETRYABLE"),
        (RequestError("upstream down"), RetryableError, "SV_RETRYABLE"),
        (ValueError("bad config"), TerminalError, "SV_CONFIG_INVALID"),
        (TypeError("bad arg"), TerminalError, "SV_CONFIG_INVALID"),
        (RuntimeError("backend crash"), TerminalError, "SV_TERMINAL"),
        (
            RetryableError("custom retry", code="SV_TIMEOUT"),
            RetryableError,
            "SV_TIMEOUT",
        ),
    ],
)
def test_stt_error_mapping(
    exc: Exception,
    expected_cls: type[Exception],
    expected_code: str,
) -> None:
    def failing_backend(audio: bytes, mime: str) -> str:
        raise exc

    sr_provider = SpeechRecognitionAudioProvider(backend=failing_backend)
    with pytest.raises(expected_cls) as sr_exc:
        sr_provider.transcribe(b"audio", "audio/wav")
    assert sr_exc.value.code == expected_code  # type: ignore[attr-defined]

    class _FailingModel:
        def transcribe(self, fileobj: Any, *, language: str | None = None) -> Any:
            raise exc

    wh_provider = LocalWhisperAudioProvider(model_factory=_FailingModel)
    with pytest.raises(expected_cls) as wh_exc:
        wh_provider.transcribe(b"audio", "audio/wav")
    assert wh_exc.value.code == expected_code  # type: ignore[attr-defined]


def test_empty_audio_and_non_string_backend_return() -> None:
    sr_empty = SpeechRecognitionAudioProvider(backend=lambda b, m: "ok")
    with pytest.raises(RetryableError) as exc_info:
        sr_empty.transcribe(b"", "audio/wav")
    assert exc_info.value.code == "SV_RETRYABLE"

    sr_bad = SpeechRecognitionAudioProvider(backend=lambda b, m: 123)  # type: ignore[arg-type, return-value]
    with pytest.raises(TerminalError) as bad_exc:
        sr_bad.transcribe(b"audio", "audio/wav")
    assert bad_exc.value.code == "SV_CONFIG_INVALID"

    wh_empty = LocalWhisperAudioProvider(model_factory=lambda: object())
    with pytest.raises(RetryableError) as wh_exc:
        wh_empty.transcribe(b"", "audio/wav")
    assert wh_exc.value.code == "SV_RETRYABLE"
