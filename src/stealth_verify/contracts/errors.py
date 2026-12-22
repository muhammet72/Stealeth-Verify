"""Exception hierarchy and stable ``SV_`` error code registry.

Callers and the orchestrator must branch on ``exc.code`` (never on message
text). Every exception instance validates that its code exists in
``ERROR_CODES`` and belongs to this class or one of its bases.

Error code table:

| Code                     | Status          | Exception              |
| ------------------------ | --------------- | ---------------------- |
| SV_RETRYABLE             | FAILED          | RetryableError         |
| SV_TIMEOUT               | FAILED          | RetryableError         |
| SV_VERIFY_FAILED         | FAILED          | RetryableError         |
| SV_VISION_LOW_CONFIDENCE | FAILED          | RetryableError         |
| SV_VISION_UPSTREAM       | FAILED          | RetryableError         |
| SV_TERMINAL              | FAILED          | TerminalError          |
| SV_CONFIG_INVALID        | FAILED          | TerminalError          |
| SV_EXTRA_MISSING         | FAILED          | TerminalError          |
| SV_SESSION_BUSY          | FAILED          | TerminalError          |
| SV_VISION_REQUEST        | FAILED          | TerminalError          |
| SV_INTERNAL              | FAILED          | TerminalError          |
| SV_CAP_MISSING           | UNSUPPORTED     | CapabilityMissingError |
| SV_POLICY_DOMAIN         | BLOCKED         | PolicyViolationError   |
| SV_POLICY_PLUGIN         | BLOCKED         | PolicyViolationError   |
| SV_POLICY_EXTERNAL_AI    | BLOCKED         | PolicyViolationError   |
| SV_POLICY_MODE_SWITCH    | BLOCKED         | PolicyViolationError   |
| SV_BUDGET_TIME           | BUDGET_EXCEEDED | BudgetExceededError    |
| SV_BUDGET_VISION         | BUDGET_EXCEEDED | BudgetExceededError    |
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import ClassVar

from stealth_verify.contracts.models import Status


@dataclass(frozen=True)
class ErrorCodeInfo:
    """Metadata describing a stable ``SV_`` error code."""

    status: Status
    exception: type[StealthVerifyError]
    description: str


class StealthVerifyError(Exception):
    """Base exception for all stealth-verify errors carrying a stable code."""

    default_code: ClassVar[str] = ""

    def __init__(self, message: str = "", *, code: str | None = None) -> None:
        resolved_code = self.default_code if code is None else code
        info = ERROR_CODES.get(resolved_code)
        if info is None:
            raise ValueError(f"Unknown error code: {resolved_code!r}")
        if not isinstance(self, info.exception):
            raise ValueError(
                f"Error code {resolved_code!r} requires {info.exception.__name__} "
                f"(or a subclass), got {type(self).__name__}."
            )
        self.code: str = resolved_code
        self.message: str = message
        super().__init__(message)


class RetryableError(StealthVerifyError):
    """Transient error that the orchestrator may retry while budget remains."""

    default_code: ClassVar[str] = "SV_RETRYABLE"


class TerminalError(StealthVerifyError):
    """Non-retryable error that stops verification immediately."""

    default_code: ClassVar[str] = "SV_TERMINAL"


class CapabilityMissingError(TerminalError):
    """Raised when the adapter lacks a required plugin capability."""

    default_code: ClassVar[str] = "SV_CAP_MISSING"


class PolicyViolationError(StealthVerifyError):
    """Raised when the default-deny policy blocks an operation."""

    default_code: ClassVar[str] = "SV_POLICY_DOMAIN"


class BudgetExceededError(StealthVerifyError):
    """Raised when a time or Vision call budget limit is exceeded."""

    default_code: ClassVar[str] = "SV_BUDGET_TIME"


_ERROR_CODES: dict[str, ErrorCodeInfo] = {
    "SV_RETRYABLE": ErrorCodeInfo(
        status=Status.FAILED,
        exception=RetryableError,
        description="Generic transient failure eligible for retry.",
    ),
    "SV_TIMEOUT": ErrorCodeInfo(
        status=Status.FAILED,
        exception=RetryableError,
        description="Browser, adapter, or provider operation timed out.",
    ),
    "SV_VERIFY_FAILED": ErrorCodeInfo(
        status=Status.FAILED,
        exception=RetryableError,
        description="Post-solve verification check did not confirm clearance.",
    ),
    "SV_VISION_LOW_CONFIDENCE": ErrorCodeInfo(
        status=Status.FAILED,
        exception=RetryableError,
        description="Vision response failed confidence or field validation checks.",
    ),
    "SV_VISION_UPSTREAM": ErrorCodeInfo(
        status=Status.FAILED,
        exception=RetryableError,
        description="Transient Vision provider failure (e.g. 429, 5xx, timeout).",
    ),
    "SV_TERMINAL": ErrorCodeInfo(
        status=Status.FAILED,
        exception=TerminalError,
        description="Generic non-retryable failure.",
    ),
    "SV_CONFIG_INVALID": ErrorCodeInfo(
        status=Status.FAILED,
        exception=TerminalError,
        description="Invalid SDK or provider configuration.",
    ),
    "SV_EXTRA_MISSING": ErrorCodeInfo(
        status=Status.FAILED,
        exception=TerminalError,
        description="Required optional dependency extra is not installed.",
    ),
    "SV_SESSION_BUSY": ErrorCodeInfo(
        status=Status.FAILED,
        exception=TerminalError,
        description="Concurrent verify() call attempted on an active session.",
    ),
    "SV_VISION_REQUEST": ErrorCodeInfo(
        status=Status.FAILED,
        exception=TerminalError,
        description="Invalid Vision request, schema mismatch, or 4xx/auth error.",
    ),
    "SV_INTERNAL": ErrorCodeInfo(
        status=Status.FAILED,
        exception=TerminalError,
        description="Unexpected internal error.",
    ),
    "SV_CAP_MISSING": ErrorCodeInfo(
        status=Status.UNSUPPORTED,
        exception=CapabilityMissingError,
        description="Adapter lacks a capability required by the matched plugin.",
    ),
    "SV_POLICY_DOMAIN": ErrorCodeInfo(
        status=Status.BLOCKED,
        exception=PolicyViolationError,
        description="Page domain is not allowed by the policy allowlist.",
    ),
    "SV_POLICY_PLUGIN": ErrorCodeInfo(
        status=Status.BLOCKED,
        exception=PolicyViolationError,
        description="Matched plugin is not explicitly permitted by policy.",
    ),
    "SV_POLICY_EXTERNAL_AI": ErrorCodeInfo(
        status=Status.BLOCKED,
        exception=PolicyViolationError,
        description="External AI usage is disabled or provider is not allowed.",
    ),
    "SV_POLICY_MODE_SWITCH": ErrorCodeInfo(
        status=Status.BLOCKED,
        exception=PolicyViolationError,
        description="Session mode switch is disallowed by policy.",
    ),
    "SV_BUDGET_TIME": ErrorCodeInfo(
        status=Status.BUDGET_EXCEEDED,
        exception=BudgetExceededError,
        description="Total elapsed time exceeded the configured budget.",
    ),
    "SV_BUDGET_VISION": ErrorCodeInfo(
        status=Status.BUDGET_EXCEEDED,
        exception=BudgetExceededError,
        description="External Vision call count exceeded the configured budget.",
    ),
}

ERROR_CODES: Mapping[str, ErrorCodeInfo] = MappingProxyType(_ERROR_CODES)


def status_for(code: str) -> Status:
    """Return the terminal ``Status`` mapped to a registered ``SV_`` code."""
    info = ERROR_CODES.get(code)
    if info is None:
        raise ValueError(f"Unknown error code: {code!r}")
    return info.status


__all__ = [
    "ERROR_CODES",
    "BudgetExceededError",
    "CapabilityMissingError",
    "ErrorCodeInfo",
    "PolicyViolationError",
    "RetryableError",
    "StealthVerifyError",
    "TerminalError",
    "status_for",
]
