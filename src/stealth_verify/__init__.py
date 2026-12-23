"""Authorized verification challenge detection and solving SDK built on SeleniumBase."""

from __future__ import annotations

from typing import TYPE_CHECKING

from stealth_verify.config import Settings
from stealth_verify.contracts import (
    AudioProvider,
    BasePlugin,
    BrowserAdapter,
    Budget,
    Capability,
    ChallengeHint,
    ChallengeType,
    DebugPolicy,
    Detection,
    ExternalAIPolicy,
    InputField,
    PageElement,
    PageSnapshot,
    Policy,
    SessionMode,
    SolveContext,
    Status,
    VerificationResult,
    VisionProvider,
)
from stealth_verify.core.audit import (
    AuditRecord,
    CallbackAuditSink,
    FileAuditSink,
    LoggingAuditSink,
)
from stealth_verify.core.exceptions import (
    BudgetExceededError,
    CapabilityMissingError,
    PolicyViolationError,
    RetryableError,
    StealthVerifyError,
    TerminalError,
)
from stealth_verify.core.policy import DEFAULT_DENY
from stealth_verify.verifier import StealthVerifier

if TYPE_CHECKING:
    from stealth_verify.async_verifier import AsyncStealthVerifier


def __getattr__(name: str) -> object:
    if name == "AsyncStealthVerifier":
        from stealth_verify.async_verifier import AsyncStealthVerifier

        return AsyncStealthVerifier
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AsyncStealthVerifier",
    "AudioProvider",
    "AuditRecord",
    "BasePlugin",
    "BrowserAdapter",
    "Budget",
    "BudgetExceededError",
    "CallbackAuditSink",
    "Capability",
    "CapabilityMissingError",
    "ChallengeHint",
    "ChallengeType",
    "DEFAULT_DENY",
    "DebugPolicy",
    "Detection",
    "ExternalAIPolicy",
    "FileAuditSink",
    "InputField",
    "LoggingAuditSink",
    "PageElement",
    "PageSnapshot",
    "Policy",
    "PolicyViolationError",
    "RetryableError",
    "SessionMode",
    "Settings",
    "SolveContext",
    "Status",
    "StealthVerifier",
    "StealthVerifyError",
    "TerminalError",
    "VerificationResult",
    "VisionProvider",
]
