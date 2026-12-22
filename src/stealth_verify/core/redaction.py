"""Pure redaction, hashing, masking geometry, and text sanitization helpers."""

from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit


@dataclass(frozen=True)
class MaskRegion:
    """Axis-aligned pixel rectangle to mask in a debug screenshot (data only)."""

    x: int
    y: int
    width: int
    height: int

    def __post_init__(self) -> None:
        for name in ("x", "y", "width", "height"):
            value = getattr(self, name)
            if value < 0:
                raise ValueError(f"MaskRegion.{name} must be non-negative, got {value}")


def strip_query(url: str) -> str:
    """Return ``url`` with query string, fragment, and userinfo removed."""
    parts = urlsplit(url)
    hostname = parts.hostname
    if hostname is None:
        netloc = ""
    else:
        netloc = f"[{hostname}]" if ":" in hostname else hostname
        if parts.port is not None:
            netloc = f"{netloc}:{parts.port}"
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))


def hash_answer(value: str) -> str:
    """Return an unsalted SHA-256 digest prefixed with ``sha256:``."""
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def clamp_regions(
    regions: Iterable[MaskRegion],
    image_width: int,
    image_height: int,
) -> tuple[MaskRegion, ...]:
    """Clip ``regions`` to ``[0, image_width) x [0, image_height)`` and drop empty."""
    if image_width < 0 or image_height < 0:
        raise ValueError(
            "Image dimensions must be non-negative, "
            f"got ({image_width}, {image_height})"
        )
    clamped: list[MaskRegion] = []
    for region in regions:
        left = max(0, region.x)
        top = max(0, region.y)
        right = min(image_width, region.x + region.width)
        bottom = min(image_height, region.y + region.height)
        width = right - left
        height = bottom - top
        if width > 0 and height > 0:
            clamped.append(MaskRegion(x=left, y=top, width=width, height=height))
    return tuple(clamped)


def sanitize_text(text: str, max_len: int) -> str:
    """Strip control (``Cc``) and invisible format (``Cf``) chars and truncate."""
    if max_len < 0:
        raise ValueError(f"max_len must be non-negative, got {max_len}")
    cleaned = "".join(ch for ch in text if unicodedata.category(ch) not in {"Cc", "Cf"})
    return cleaned[:max_len]


__all__ = [
    "MaskRegion",
    "clamp_regions",
    "hash_answer",
    "sanitize_text",
    "strip_query",
]
