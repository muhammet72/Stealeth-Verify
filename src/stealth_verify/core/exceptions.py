"""Re-export of the exception hierarchy and stable ``SV_`` error code registry.

The canonical definitions live in ``stealth_verify.contracts.errors`` so that
adapters, providers, and plugins can raise ``SV_`` errors without importing
``stealth_verify.core``.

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

from stealth_verify.contracts.errors import (
    ERROR_CODES,
    BudgetExceededError,
    CapabilityMissingError,
    ErrorCodeInfo,
    PolicyViolationError,
    RetryableError,
    StealthVerifyError,
    TerminalError,
    status_for,
)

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
