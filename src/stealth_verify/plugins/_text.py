"""Private text sanitization helpers for plugins."""

from __future__ import annotations

import unicodedata

_MAX_CONTEXT_LEN = 200


def sanitize_context(text: str | None) -> str | None:
    """Strip Unicode Cc/Cf chars, collapse whitespace, and cap at 200 chars.

    Returns ``None`` when ``text`` is ``None`` or empty after sanitization.
    """
    if text is None:
        return None
    parts: list[str] = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat == "Cf":
            continue
        if cat == "Cc":
            if ch.isspace():
                parts.append(" ")
            continue
        parts.append(ch)
    collapsed = " ".join("".join(parts).split())
    truncated = collapsed[:_MAX_CONTEXT_LEN].rstrip()
    return truncated or None
