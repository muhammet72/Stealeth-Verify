"""Unit tests for core exception hierarchy and SV_ error code table."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from types import MappingProxyType

import pytest

from stealth_verify.contracts import Status
from stealth_verify.contracts import errors as contract_errors
from stealth_verify.core import exceptions as core_exceptions
from stealth_verify.core.exceptions import (
    ERROR_CODES,
    BudgetExceededError,
    CapabilityMissingError,
    PolicyViolationError,
    RetryableError,
    StealthVerifyError,
    TerminalError,
    status_for,
)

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


def test_error_codes_are_unique_in_source_definition() -> None:
    src = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "stealth_verify"
        / "contracts"
        / "errors.py"
    )
    tree = ast.parse(src.read_text(encoding="utf-8"))
    keys: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id == "_ERROR_CODES" and isinstance(node.value, ast.Dict):
                for key in node.value.keys:
                    assert isinstance(key, ast.Constant)
                    assert isinstance(key.value, str)
                    keys.append(key.value)
    assert keys, "_ERROR_CODES dict literal not found"
    assert len(keys) == len(set(keys))


def test_error_codes_are_immutable_mapping() -> None:
    assert isinstance(ERROR_CODES, MappingProxyType)
    with pytest.raises(TypeError):
        ERROR_CODES["SV_NEW"] = ERROR_CODES["SV_INTERNAL"]  # type: ignore[index]


def test_error_codes_match_expected_set_format_and_metadata() -> None:
    assert set(ERROR_CODES) == set(_EXPECTED_CODES)
    for code, (expected_status, expected_cls) in _EXPECTED_CODES.items():
        assert _CODE_PATTERN.match(code), f"Invalid code format: {code!r}"
        info = ERROR_CODES[code]
        assert info.status is expected_status
        assert info.exception is expected_cls
        assert info.description.strip()


@pytest.mark.parametrize(
    ("cls", "expected_code", "expected_status"),
    [
        (RetryableError, "SV_RETRYABLE", Status.FAILED),
        (TerminalError, "SV_TERMINAL", Status.FAILED),
        (CapabilityMissingError, "SV_CAP_MISSING", Status.UNSUPPORTED),
        (PolicyViolationError, "SV_POLICY_DOMAIN", Status.BLOCKED),
        (BudgetExceededError, "SV_BUDGET_TIME", Status.BUDGET_EXCEEDED),
    ],
)
def test_default_code_and_status(
    cls: type[StealthVerifyError],
    expected_code: str,
    expected_status: Status,
) -> None:
    exc = cls("boom")
    assert cls.default_code == expected_code
    assert exc.code == expected_code
    assert exc.message == "boom"
    assert status_for(exc.code) is expected_status


def test_capability_missing_is_terminal_error() -> None:
    assert issubclass(CapabilityMissingError, TerminalError)
    assert isinstance(CapabilityMissingError("missing"), TerminalError)


def test_subclass_accepts_base_registered_code() -> None:
    exc = CapabilityMissingError("base code", code="SV_TERMINAL")
    assert exc.code == "SV_TERMINAL"
    assert status_for(exc.code) is Status.FAILED


def test_base_class_without_code_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Unknown error code"):
        StealthVerifyError("missing code")


@pytest.mark.parametrize(
    ("cls", "bad_code"),
    [
        (StealthVerifyError, "SV_DOES_NOT_EXIST"),
        (RetryableError, "NOT_A_CODE"),
        (PolicyViolationError, "SV_BUDGET_TIME"),
        (BudgetExceededError, "SV_POLICY_DOMAIN"),
        (RetryableError, "SV_TERMINAL"),
        (TerminalError, "SV_CAP_MISSING"),
        (StealthVerifyError, "SV_INTERNAL"),
    ],
)
def test_invalid_or_mismatched_code_raises_value_error(
    cls: type[StealthVerifyError],
    bad_code: str,
) -> None:
    with pytest.raises(ValueError):
        cls("bad", code=bad_code)


def test_status_for_covers_every_code_and_rejects_unknown() -> None:
    for code, (expected_status, _) in _EXPECTED_CODES.items():
        assert status_for(code) is expected_status
    with pytest.raises(ValueError, match="Unknown error code"):
        status_for("SV_UNKNOWN")


def test_core_exceptions_reexports_identical_contract_objects() -> None:
    assert set(core_exceptions.__all__) == set(contract_errors.__all__)
    for name in contract_errors.__all__:
        assert getattr(core_exceptions, name) is getattr(contract_errors, name)
