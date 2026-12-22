"""Lazy speech-to-text providers for optional ``[audio]`` / ``[audio-local]``.

Neither ``torch``, ``whisper``, ``faster_whisper``, nor ``speech_recognition``
is imported at module import time. Audio bytes, transcripts, and API keys are
never logged or included in ``__repr__``.
"""

from __future__ import annotations

import asyncio
import io
import threading
from collections.abc import Callable
from typing import Any

from stealth_verify.contracts.errors import (
    RetryableError,
    StealthVerifyError,
    TerminalError,
)

_AUDIO_EXTRA_MISSING_MSG = (
    "SpeechRecognitionAudioProvider requires optional [audio] dependencies. "
    'Install with: pip install "stealth-verify[audio]"'
)
_AUDIO_LOCAL_EXTRA_MISSING_MSG = (
    "LocalWhisperAudioProvider requires optional [audio-local] dependencies. "
    'Install with: pip install "stealth-verify[audio-local]"'
)

AudioBackend = Callable[[bytes, str], str]
WhisperModelFactory = Callable[[], Any]


def _import_speech_recognition() -> Any:
    try:
        import speech_recognition  # type: ignore[import-not-found]
    except ImportError as exc:
        raise TerminalError(_AUDIO_EXTRA_MISSING_MSG, code="SV_EXTRA_MISSING") from exc
    return speech_recognition


def _import_faster_whisper_model_cls() -> Any:
    try:
        from faster_whisper import WhisperModel  # type: ignore[import-not-found]
    except ImportError as exc:
        raise TerminalError(
            _AUDIO_LOCAL_EXTRA_MISSING_MSG, code="SV_EXTRA_MISSING"
        ) from exc
    return WhisperModel


def _map_stt_error(exc: Exception, *, provider_label: str) -> StealthVerifyError:
    """Map STT backend exceptions onto ``RetryableError`` / ``TerminalError``."""
    if isinstance(exc, StealthVerifyError):
        return exc
    exc_name = type(exc).__name__
    if exc_name == "UnknownValueError":
        return RetryableError(
            f"{provider_label} could not understand audio.",
            code="SV_RETRYABLE",
        )
    if exc_name == "RequestError":
        return RetryableError(
            f"{provider_label} service request failed.",
            code="SV_RETRYABLE",
        )
    if isinstance(exc, (ValueError, TypeError, KeyError, AttributeError, LookupError)):
        return TerminalError(
            f"{provider_label} configuration or backend error.",
            code="SV_CONFIG_INVALID",
        )
    return TerminalError(
        f"{provider_label} backend failed.",
        code="SV_TERMINAL",
    )


class SpeechRecognitionAudioProvider:
    """``AudioProvider`` / ``AsyncAudioProvider`` backed by ``speech_recognition``.

    Imports ``speech_recognition`` lazily inside ``transcribe()`` unless an
    offline ``backend`` callable is injected via the constructor.
    """

    def __init__(
        self,
        backend: AudioBackend | None = None,
        *,
        language: str = "en-US",
        recognize_method: str = "recognize_google",
    ) -> None:
        self._backend = backend
        self._language = language
        self._recognize_method = recognize_method

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}("
            f"language={self._language!r}, "
            f"recognize_method={self._recognize_method!r})"
        )

    def transcribe(self, audio: bytes, mime: str) -> str:
        """Transcribe audio bytes synchronously without logging bytes or text."""
        if self._backend is not None:
            if not audio:
                raise RetryableError(
                    "Audio payload is empty.",
                    code="SV_RETRYABLE",
                )
            try:
                result = self._backend(audio, mime)
            except Exception as exc:
                raise _map_stt_error(
                    exc, provider_label="SpeechRecognitionAudioProvider"
                ) from exc
            if not isinstance(result, str):
                raise TerminalError(
                    "SpeechRecognitionAudioProvider backend returned non-string text.",
                    code="SV_CONFIG_INVALID",
                )
            return result.strip()

        sr = _import_speech_recognition()
        if not audio:
            raise RetryableError(
                "Audio payload is empty.",
                code="SV_RETRYABLE",
            )
        try:
            recognizer = sr.Recognizer()
            recognize_fn = getattr(recognizer, self._recognize_method)
            with sr.AudioFile(io.BytesIO(audio)) as source:
                audio_data = recognizer.record(source)
            result = recognize_fn(audio_data, language=self._language)
        except Exception as exc:
            raise _map_stt_error(
                exc, provider_label="SpeechRecognitionAudioProvider"
            ) from exc
        if not isinstance(result, str):
            raise TerminalError(
                "SpeechRecognitionAudioProvider backend returned non-string text.",
                code="SV_CONFIG_INVALID",
            )
        return result.strip()

    async def atranscribe(self, audio: bytes, mime: str) -> str:
        """Transcribe audio bytes asynchronously via ``asyncio.to_thread``."""
        return await asyncio.to_thread(self.transcribe, audio, mime)


class LocalWhisperAudioProvider:
    """``AudioProvider`` / ``AsyncAudioProvider`` backed by ``faster_whisper``.

    Imports ``faster_whisper`` lazily inside ``transcribe()`` / ``atranscribe()``
    and caches the constructed model on this instance (never globally).
    """

    def __init__(
        self,
        model_size: str = "tiny",
        *,
        device: str = "cpu",
        compute_type: str = "int8",
        language: str | None = None,
        model_factory: WhisperModelFactory | None = None,
    ) -> None:
        self._model_size = model_size
        self._device = device
        self._compute_type = compute_type
        self._language = language
        self._model_factory = model_factory
        self._model: Any | None = None
        self._model_lock = threading.Lock()

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}("
            f"model_size={self._model_size!r}, "
            f"device={self._device!r}, "
            f"compute_type={self._compute_type!r})"
        )

    def _get_model(self) -> Any:
        if self._model is not None:
            return self._model
        with self._model_lock:
            if self._model is not None:
                return self._model
            if self._model_factory is not None:
                try:
                    self._model = self._model_factory()
                except Exception as exc:
                    raise _map_stt_error(
                        exc, provider_label="LocalWhisperAudioProvider"
                    ) from exc
                return self._model
            whisper_model_cls = _import_faster_whisper_model_cls()
            try:
                self._model = whisper_model_cls(
                    self._model_size,
                    device=self._device,
                    compute_type=self._compute_type,
                )
            except Exception as exc:
                raise _map_stt_error(
                    exc, provider_label="LocalWhisperAudioProvider"
                ) from exc
            return self._model

    def transcribe(self, audio: bytes, mime: str) -> str:
        """Transcribe audio bytes synchronously without logging bytes or text."""
        model = self._get_model()
        if not audio:
            raise RetryableError(
                "Audio payload is empty.",
                code="SV_RETRYABLE",
            )
        try:
            segments, _info = model.transcribe(
                io.BytesIO(audio),
                language=self._language,
            )
            parts: list[str] = []
            for segment in segments:
                text = getattr(segment, "text", None)
                if isinstance(text, str):
                    stripped = text.strip()
                    if stripped:
                        parts.append(stripped)
        except Exception as exc:
            raise _map_stt_error(
                exc, provider_label="LocalWhisperAudioProvider"
            ) from exc
        return " ".join(parts).strip()

    async def atranscribe(self, audio: bytes, mime: str) -> str:
        """Transcribe audio bytes asynchronously via ``asyncio.to_thread``."""
        return await asyncio.to_thread(self.transcribe, audio, mime)


__all__ = [
    "AudioBackend",
    "LocalWhisperAudioProvider",
    "SpeechRecognitionAudioProvider",
    "WhisperModelFactory",
]
