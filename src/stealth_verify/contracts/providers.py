"""Protocols for external Vision and Audio providers."""

from __future__ import annotations

from typing import Protocol

from stealth_verify.contracts.models import VisionRequest, VisionResponse

__all__ = [
    "AsyncAudioProvider",
    "AsyncVisionProvider",
    "AudioProvider",
    "VisionProvider",
]


class VisionProvider(Protocol):
    """Protocol for providers that analyze cropped challenge images."""

    def analyze(self, req: VisionRequest) -> VisionResponse:
        """Analyze a cropped challenge image and return structured field answers."""
        ...


class AsyncVisionProvider(Protocol):
    """Async protocol for providers that analyze cropped challenge images."""

    async def aanalyze(self, req: VisionRequest) -> VisionResponse:
        """Analyze a cropped challenge image asynchronously and return answers."""
        ...


class AudioProvider(Protocol):
    """Minimal protocol for speech-to-text providers."""

    def transcribe(self, audio: bytes, mime: str) -> str:
        """Transcribe audio bytes of the given MIME type into text."""
        ...


class AsyncAudioProvider(Protocol):
    """Async protocol for speech-to-text providers."""

    async def atranscribe(self, audio: bytes, mime: str) -> str:
        """Transcribe audio bytes of the given MIME type into text asynchronously."""
        ...
