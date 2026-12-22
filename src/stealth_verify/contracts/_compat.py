"""Python 3.10 compatibility helpers for stealth-verify contracts."""

from __future__ import annotations

from enum import Enum


class StrEnum(str, Enum):
    """String enum compatible with Python 3.10+ (replaces enum.StrEnum)."""

    def __str__(self) -> str:
        return str(self.value)

    def __format__(self, format_spec: str) -> str:
        return format(str(self.value), format_spec)
