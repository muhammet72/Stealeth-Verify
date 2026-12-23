"""Stable public contracts: models, enums, and protocols."""

from __future__ import annotations

from stealth_verify.contracts._compat import StrEnum
from stealth_verify.contracts.adapter import BrowserAdapter, Capability, SessionMode
from stealth_verify.contracts.models import (
    Budget,
    ChallengeHint,
    ChallengeType,
    DebugArtifact,
    DebugPolicy,
    ExternalAIPolicy,
    FieldAnswer,
    IframeInfo,
    InputField,
    PageElement,
    PageSnapshot,
    Policy,
    Status,
    VerificationResult,
    VisionRequest,
    VisionResponse,
)
from stealth_verify.contracts.plugin import BasePlugin, Detection, SolveContext
from stealth_verify.contracts.providers import (
    AsyncAudioProvider,
    AsyncVisionProvider,
    AudioProvider,
    VisionProvider,
)

__all__ = [
    "AsyncAudioProvider",
    "AsyncVisionProvider",
    "AudioProvider",
    "BasePlugin",
    "BrowserAdapter",
    "Budget",
    "Capability",
    "ChallengeHint",
    "ChallengeType",
    "DebugArtifact",
    "DebugPolicy",
    "Detection",
    "ExternalAIPolicy",
    "FieldAnswer",
    "IframeInfo",
    "InputField",
    "PageElement",
    "PageSnapshot",
    "Policy",
    "SessionMode",
    "SolveContext",
    "Status",
    "StrEnum",
    "VerificationResult",
    "VisionProvider",
    "VisionRequest",
    "VisionResponse",
]
