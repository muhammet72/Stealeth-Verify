"""Unit tests for ``stealth_verify.contracts.errors``."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from types import MappingProxyType

import pytest

from stealth_verify.contracts.errors import (
    ERROR_CODES,
    BudgetExceededError,
    CapabilityMissingError,
    PolicyViolationError,
    RetryableError,
    StealthVerifyError,
    TerminalError,
    status_for,
)
from stealth_verify.contracts.models import Status

_CODE_PATTERN = re.compile(r"^SV_[A-Z0-9_]+$")

_EXPECTED_CODES: dict[str, tuple[Status, type[StealthVerifyError]]] = {
    "SV_RETRYABLE": (Status.FAILED, RetryableError),
    "SV_TIMEOUT": (Status.FAILED, RetryableError),
    "SV_VERIFY_FAILED": (Status.FAILED, RetryableError),
    "SV_VISION_LOW_CONFIDENCE": (Status.FAILED, RetryableError),
    "SV_VISION_UPSTREAM": (Status.FAILED, RetryableError),
    "SV_TERMINAL": (Status.FAILED, TerminalError),
    "SV_CONFIG_INVALID": (Status.FAILED, TerminalError),
    "SV_EXTRA_MISSING": (Status.FAILED, TerminalError),
    "SV_SESSION_BUSY": (Status.FAILED, TerminalError),
    "SV_VISION_REQUEST": (Status.FAILED, TerminalError),
    "SV_INTERNAL": (Status.FAILED, TerminalError),
    "SV_CAP_MISSING": (Status.UNSUPPORTED, CapabilityMissingError),
    "SV_POLICY_DOMAIN": (Status.BLOCKED, PolicyViolationError),
    "SV_POLICY_PLUGIN": (Status.BLOCKED, PolicyViolationError),
    "SV_POLICY_EXTERNAL_AI": (Status.BLOCKED, PolicyViolationError),
    "SV_POLICY_MODE_SWITCH": (Status.BLOCKED, PolicyViolationError),
    "SV_BUDGET_TIME": (Status.BUDGET_EXCEEDED, BudgetExceededError),
    "SV_BUDGET_VISION": (Status.BUDGET_EXCEEDED, BudgetExceededError),
}


def test_every_error_code_maps_to_expected_status_and_class() -> None:
    assert isinstance(ERROR_CODES, MappingProxyType)
    assert set(ERROR_CODES) == set(_EXPECTED_CODES)
    for code, (expected_status, expected_cls) in _EXPECTED_CODES.items():
        assert _CODE_PATTERN.match(code)
        info = ERROR_CODES[code]
        assert info.status is expected_status
        assert info.exception is expected_cls
        assert status_for(code) is expected_status
        exc = expected_cls("msg", code=code)
        assert exc.code == code


def test_unknown_code_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Unknown error code"):
        status_for("SV_UNKNOWN")
    with pytest.raises(ValueError, match="Unknown error code"):
        StealthVerifyError("msg", code="SV_UNKNOWN")


def test_contracts_errors_does_not_import_core() -> None:
    src = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "stealth_verify"
        / "contracts"
        / "errors.py"
    )
    tree = ast.parse(src.read_text(encoding="utf-8"), filename=str(src))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith("stealth_verify.core")
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            assert not module.startswith("stealth_verify.core")
