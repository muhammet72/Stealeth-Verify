"""Authorized verification challenge detection and solving SDK built on SeleniumBase."""

from __future__ import annotations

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
from stealth_verify.verifier import StealthVerifier

__all__ = [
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
    "DebugPolicy",
    "Detection",
    "ExternalAIPolicy",
    "FileAuditSink",
    "InputField",
    "LoggingAuditSink",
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
