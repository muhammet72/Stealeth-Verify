"""Time-limited workarounds for confirmed upstream SeleniumBase bugs.

Convention — every entry in ``ACTIVE_PATCHES`` MUST carry:

1. An upstream issue or PR URL starting with
   ``https://github.com/seleniumbase/SeleniumBase/``.
2. An ``applies_to`` version range (comma-separated ``>=``, ``>``, ``<``,
   ``<=``, ``==`` comparisons over dotted integers, e.g. ``">=4.60,<4.62"``).
3. A matching expiry test function named ``test_expiry_<name>`` in
   ``tests/compatibility/test_patch_expiry.py`` that turns red once upstream
   fixes the underlying bug.

This module is the **only** place in the repository permitted to branch on
``seleniumbase.__version__`` or touch private SeleniumBase attributes (names
starting with ``_``).
"""

from __future__ import annotations

import logging
import operator
import re
from collections.abc import Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)

UPSTREAM_URL_PREFIX = "https://github.com/seleniumbase/SeleniumBase/"

_OPS: dict[str, Callable[[tuple[int, ...], tuple[int, ...]], bool]] = {
    ">=": operator.ge,
    "<=": operator.le,
    "==": operator.eq,
    ">": operator.gt,
    "<": operator.lt,
}

_VERSION_RE = re.compile(r"^\d+(?:\.\d+)*$")
_CLAUSE_RE = re.compile(r"^(>=|<=|==|>|<)\s*(\d+(?:\.\d+)*)$")


@dataclass(frozen=True)
class Patch:
    """One version-bounded upstream SeleniumBase patch."""

    name: str
    applies_to: str
    upstream_url: str
    apply: Callable[[], None]


def _parse_version(version: str) -> tuple[int, ...]:
    cleaned = version.strip()
    if not _VERSION_RE.match(cleaned):
        raise ValueError(f"Invalid dotted integer version: {version!r}")
    return tuple(int(part) for part in cleaned.split("."))


def _parse_spec(spec: str) -> list[tuple[str, tuple[int, ...]]]:
    cleaned = spec.strip()
    if not cleaned:
        raise ValueError("Version range spec must not be empty.")
    clauses: list[tuple[str, tuple[int, ...]]] = []
    for raw_clause in cleaned.split(","):
        clause = raw_clause.strip()
        match = _CLAUSE_RE.match(clause)
        if match is None:
            raise ValueError(f"Invalid version range clause: {raw_clause!r}")
        op_symbol, ver_str = match.groups()
        clauses.append((op_symbol, _parse_version(ver_str)))
    return clauses


def _normalize_pair(
    left: tuple[int, ...], right: tuple[int, ...]
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    width = max(len(left), len(right))
    return (
        left + (0,) * (width - len(left)),
        right + (0,) * (width - len(right)),
    )


def version_in_range(version: str, spec: str) -> bool:
    """Return True if ``version`` satisfies every clause in ``spec``.

    Supports comma-separated ``>=``, ``>``, ``<``, ``<=``, and ``==`` clauses
    on dotted integers (stdlib only). Shorter versions are zero-padded on the
    right so ``"4.60"`` compares equal to ``"4.60.0"``.
    """
    parsed_version = _parse_version(version)
    clauses = _parse_spec(spec)
    for op_symbol, target in clauses:
        left, right = _normalize_pair(parsed_version, target)
        if not _OPS[op_symbol](left, right):
            return False
    return True


ACTIVE_PATCHES: tuple[Patch, ...] = ()


def apply_patches(sb_version: str) -> tuple[str, ...]:
    """Apply every patch in ``ACTIVE_PATCHES`` matching ``sb_version``.

    No-op when ``ACTIVE_PATCHES`` is empty or no patch matches. Returns the
    names of applied patches in order.
    """
    if not ACTIVE_PATCHES:
        return ()
    applied: list[str] = []
    for patch in ACTIVE_PATCHES:
        if version_in_range(sb_version, patch.applies_to):
            patch.apply()
            applied.append(patch.name)
            logger.info(
                "Applied SeleniumBase patch %r for version %s",
                patch.name,
                sb_version,
            )
    return tuple(applied)


__all__ = [
    "ACTIVE_PATCHES",
    "UPSTREAM_URL_PREFIX",
    "Patch",
    "apply_patches",
    "version_in_range",
]
