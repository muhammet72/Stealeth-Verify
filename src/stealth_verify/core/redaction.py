"""Pure redaction, hashing, masking geometry, and text sanitization helpers."""

from __future__ import annotations

import hashlib
import unicodedata
from urllib.parse import urlsplit, urlunsplit

from stealth_verify.contracts.masking import MaskRegion, clamp_regions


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
