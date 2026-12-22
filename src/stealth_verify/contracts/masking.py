"""Pure masking rectangle data type and clipping helper (stdlib only)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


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


__all__ = [
    "MaskRegion",
    "clamp_regions",
]
