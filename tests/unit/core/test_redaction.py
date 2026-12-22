"""Unit tests for pure redaction, hashing, region clamping, and sanitization."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from stealth_verify.contracts import masking as contract_masking
from stealth_verify.core.redaction import (
    MaskRegion,
    clamp_regions,
    hash_answer,
    sanitize_text,
    strip_query,
)


def test_strip_query_removes_query_fragment_and_userinfo() -> None:
    raw = "https://user:secret@portal.example.com:8443/a/b?token=123#frag"
    assert strip_query(raw) == "https://portal.example.com:8443/a/b"

    assert strip_query("http://onlyuser@example.com/path?x=1") == (
        "http://example.com/path"
    )
    assert strip_query("http://[::1]:8080/test?k=v#top") == "http://[::1]:8080/test"
    assert strip_query("/relative/path?secret=1#sec") == "/relative/path"


def test_hash_answer_is_deterministic_prefixed_and_hides_input() -> None:
    secret = "Mavi99214"
    first = hash_answer(secret)
    second = hash_answer(secret)
    other = hash_answer("OtherValue")

    assert first == second
    assert first != other
    assert first.startswith("sha256:")
    assert len(first) == len("sha256:") + 64
    assert secret not in first


def test_mask_region_is_frozen_and_rejects_negative_values() -> None:
    region = MaskRegion(x=1, y=2, width=10, height=20)
    with pytest.raises(FrozenInstanceError):
        region.x = 5  # type: ignore[misc]

    with pytest.raises(ValueError, match="x"):
        MaskRegion(x=-1, y=0, width=10, height=10)
    with pytest.raises(ValueError, match="y"):
        MaskRegion(x=0, y=-1, width=10, height=10)
    with pytest.raises(ValueError, match="width"):
        MaskRegion(x=0, y=0, width=-1, height=10)
    with pytest.raises(ValueError, match="height"):
        MaskRegion(x=0, y=0, width=10, height=-1)


def test_clamp_regions_clips_and_drops_empty_or_outside() -> None:
    regions = [
        MaskRegion(x=10, y=10, width=20, height=20),  # inside
        MaskRegion(x=80, y=90, width=50, height=30),  # partially outside
        MaskRegion(x=100, y=0, width=10, height=10),  # flush outside -> empty
        MaskRegion(x=120, y=120, width=10, height=10),  # fully outside
        MaskRegion(x=5, y=5, width=0, height=10),  # zero width
        MaskRegion(x=5, y=5, width=10, height=0),  # zero height
    ]
    assert clamp_regions(regions, image_width=100, image_height=100) == (
        MaskRegion(x=10, y=10, width=20, height=20),
        MaskRegion(x=80, y=90, width=20, height=10),
    )

    with pytest.raises(ValueError, match="Image dimensions"):
        clamp_regions((), image_width=-1, image_height=10)
    with pytest.raises(ValueError, match="Image dimensions"):
        clamp_regions((), image_width=10, image_height=-1)


def test_sanitize_text_strips_control_and_invisible_chars_and_truncates() -> None:
    raw = "ab\x00cd\n\t\r\x7f\u200b\u200e\u202e\ufeffefgh"
    assert sanitize_text(raw, max_len=20) == "abcdefgh"
    assert sanitize_text(raw, max_len=4) == "abcd"
    assert sanitize_text("hello", max_len=0) == ""

    with pytest.raises(ValueError, match="max_len"):
        sanitize_text("hello", max_len=-1)


def test_masking_reexports_are_identical_contract_objects() -> None:
    assert MaskRegion is contract_masking.MaskRegion
    assert clamp_regions is contract_masking.clamp_regions
