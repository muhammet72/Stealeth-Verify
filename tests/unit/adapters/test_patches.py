"""Unit tests for ``stealth_verify.adapters.seleniumbase.patches``."""

from __future__ import annotations

import pytest

from stealth_verify.adapters.seleniumbase import patches


@pytest.mark.parametrize(
    ("version", "spec", "expected"),
    [
        ("4.60.4", ">=4.60,<4.62", True),
        ("4.60.0", ">=4.60,<4.62", True),
        ("4.60", ">=4.60.0,<4.62", True),
        ("4.62.0", ">=4.60,<4.62", False),
        ("4.59.9", ">=4.60,<4.62", False),
        ("4.60.4", ">4.60.4", False),
        ("4.60.5", ">4.60.4", True),
        ("4.60.4", "<=4.60.4", True),
        ("4.60.5", "<=4.60.4", False),
        ("4.60.4", "==4.60.4", True),
        ("4.60", "==4.60.0", True),
        ("4.60.4", "==4.60.5", False),
        ("4.60.4", ">= 4.60 , <= 4.60.4", True),
    ],
)
def test_version_in_range(version: str, spec: str, expected: bool) -> None:
    assert patches.version_in_range(version, spec) is expected


@pytest.mark.parametrize(
    ("version", "spec"),
    [
        ("", ">=4.60"),
        ("4.60.dev0", ">=4.60"),
        ("4.60.4", ""),
        ("4.60.4", "   "),
        ("4.60.4", "~=4.60"),
        ("4.60.4", "!=4.60"),
        ("4.60.4", ">=4.60, bad"),
    ],
)
def test_version_in_range_rejects_invalid_inputs(version: str, spec: str) -> None:
    with pytest.raises(ValueError):
        patches.version_in_range(version, spec)


def test_active_patches_empty_and_apply_is_noop() -> None:
    assert patches.ACTIVE_PATCHES == ()
    assert patches.apply_patches("4.60.4") == ()


def test_apply_patches_runs_only_matching_entries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    p1 = patches.Patch(
        name="match_one",
        applies_to=">=4.60,<4.61",
        upstream_url=f"{patches.UPSTREAM_URL_PREFIX}issues/1",
        apply=lambda: calls.append("match_one"),
    )
    p2 = patches.Patch(
        name="skip_one",
        applies_to=">=4.62,<4.63",
        upstream_url=f"{patches.UPSTREAM_URL_PREFIX}issues/2",
        apply=lambda: calls.append("skip_one"),
    )
    monkeypatch.setattr(patches, "ACTIVE_PATCHES", (p1, p2))

    applied = patches.apply_patches("4.60.4")
    assert applied == ("match_one",)
    assert calls == ["match_one"]
