"""Protocols for external Vision and Audio providers."""

from __future__ import annotations

from typing import Protocol

from stealth_verify.contracts.models import VisionRequest, VisionResponse

__all__ = ["AudioProvider", "VisionProvider"]


class VisionProvider(Protocol):
    """Protocol for providers that analyze cropped challenge images."""

    def analyze(self, req: VisionRequest) -> VisionResponse:
        """Analyze a cropped challenge image and return structured field answers."""
        ...


class AudioProvider(Protocol):
    """Minimal protocol for speech-to-text providers (plugin deferred to Phase 5)."""

    def transcribe(self, audio: bytes, mime: str) -> str:
        """Transcribe audio bytes of the given MIME type into text."""
        ...
