"""Tests for Python 3.10-compatible StrEnum."""

from __future__ import annotations

import json

from stealth_verify.contracts._compat import StrEnum


class _Sample(StrEnum):
    ALPHA = "alpha"
    BETA = "beta"


def test_str_enum_string_and_equality() -> None:
    member = _Sample.ALPHA
    assert str(member) == "alpha"
    assert f"{member}" == "alpha"
    assert format(member) == "alpha"
    assert format(member, ">7") == "  alpha"
    assert f"{member:>7}" == "  alpha"
    assert member == "alpha"
    assert member != "beta"
    assert json.dumps(member) == '"alpha"'
    assert json.dumps({"mode": member}) == '{"mode": "alpha"}'
