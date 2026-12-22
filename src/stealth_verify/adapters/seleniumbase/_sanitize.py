"""Stdlib-only text, URL, and HTML sanitization helpers for the adapter layer.

This module intentionally duplicates ``sanitize_text`` from
``stealth_verify.core.redaction`` because ``.importlinter`` forbids
``stealth_verify.adapters`` from importing ``stealth_verify.core``.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urlsplit

from stealth_verify.contracts import IframeInfo, InputField

_SKIP_TEXT_TAGS: frozenset[str] = frozenset({"script", "style", "noscript", "template"})
_ATTR_MAX_LEN = 200


def sanitize_text(text: str, max_len: int) -> str:
    """Strip control (``Cc``) and invisible format (``Cf``) chars and truncate."""
    if max_len < 0:
        raise ValueError(f"max_len must be non-negative, got {max_len}")
    cleaned = "".join(ch for ch in text if unicodedata.category(ch) not in {"Cc", "Cf"})
    return cleaned[:max_len]


def hostname_of(url: str) -> str:
    """Return the lowercased hostname of ``url``, or ``""`` if absent/invalid."""
    try:
        hostname = urlsplit(url).hostname
    except ValueError:
        return ""
    return hostname.lower() if hostname else ""


def _clean_optional_attr(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = sanitize_text(value, _ATTR_MAX_LEN).strip()
    return cleaned or None


def _escape_css_attr(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _parse_max_length(raw: str | None) -> int | None:
    if raw is None:
        return None
    stripped = raw.strip()
    if not stripped:
        return None
    try:
        value = int(stripped)
    except ValueError:
        return None
    return value if value >= 0 else None


@dataclass(frozen=True)
class ParsedPage:
    """Sanitized summary, iframe metadata, and input metadata from raw HTML."""

    dom_summary: str
    iframes: tuple[IframeInfo, ...]
    inputs: tuple[InputField, ...]


class _SnapshotHTMLParser(HTMLParser):
    """Collect visible text, ``<input>``, ``<label for>``, and ``<iframe>`` metadata.

    Never stores HTML ``value`` attributes.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._text_parts: list[str] = []
        self._raw_inputs: list[dict[str, str | None]] = []
        self._iframes: list[IframeInfo] = []
        self._labels: dict[str, list[str]] = {}
        self._active_label_for: str | None = None
        self._active_label_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        if lower_tag in _SKIP_TEXT_TAGS:
            self._skip_depth += 1
            return

        attr_map: dict[str, str | None] = {}
        for key, val in attrs:
            lower_key = key.lower()
            # Never store input values or other sensitive value attributes.
            if lower_key == "value":
                continue
            attr_map[lower_key] = val

        if lower_tag == "label":
            target_id = _clean_optional_attr(attr_map.get("for"))
            if target_id is not None:
                self._active_label_for = target_id
                self._active_label_parts = []
            return

        if lower_tag == "input":
            self._record_input(attr_map)
            return

        if lower_tag == "iframe":
            self._record_iframe(attr_map)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        if lower_tag in _SKIP_TEXT_TAGS:
            return
        self.handle_starttag(tag, attrs)
        if lower_tag == "label":
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        lower_tag = tag.lower()
        if lower_tag in _SKIP_TEXT_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if lower_tag == "label" and self._active_label_for is not None:
            joined = " ".join(self._active_label_parts).strip()
            if joined:
                self._labels.setdefault(self._active_label_for, []).append(joined)
            self._active_label_for = None
            self._active_label_parts = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        stripped = data.strip()
        if not stripped:
            return
        self._text_parts.append(stripped)
        if self._active_label_for is not None:
            self._active_label_parts.append(stripped)

    def _record_input(self, attr_map: dict[str, str | None]) -> None:
        self._raw_inputs.append(
            {
                "id": _clean_optional_attr(attr_map.get("id")),
                "name": _clean_optional_attr(attr_map.get("name")),
                "placeholder": _clean_optional_attr(attr_map.get("placeholder")),
                "aria_label": _clean_optional_attr(attr_map.get("aria-label")),
                "maxlength": attr_map.get("maxlength"),
                "pattern": _clean_optional_attr(attr_map.get("pattern")),
            }
        )

    def _record_iframe(self, attr_map: dict[str, str | None]) -> None:
        idx = len(self._iframes) + 1
        elem_id = _clean_optional_attr(attr_map.get("id"))
        name = _clean_optional_attr(attr_map.get("name"))
        title = _clean_optional_attr(attr_map.get("title"))
        raw_src = attr_map.get("src")
        src_domain = (hostname_of(raw_src) or None) if raw_src else None
        if elem_id is not None:
            selector = f'iframe[id="{_escape_css_attr(elem_id)}"]'
        elif name is not None:
            selector = f'iframe[name="{_escape_css_attr(name)}"]'
        else:
            selector = f"iframe:nth-of-type({idx})"
        self._iframes.append(
            IframeInfo(
                selector=selector,
                name=name,
                src_domain=src_domain,
                title=title,
            )
        )

    def build(self, dom_max_len: int) -> ParsedPage:
        raw_summary = " ".join(self._text_parts)
        dom_summary = sanitize_text(raw_summary, dom_max_len)

        inputs: list[InputField] = []
        for idx, item in enumerate(self._raw_inputs, start=1):
            elem_id = item["id"]
            name = item["name"]
            field_id = elem_id or name or f"input-{idx}"
            if elem_id is not None:
                selector = f"#{elem_id}"
            elif name is not None:
                selector = f'input[name="{_escape_css_attr(name)}"]'
            else:
                selector = f"input:nth-of-type({idx})"

            label_text: str | None = None
            if elem_id is not None and elem_id in self._labels:
                label_text = _clean_optional_attr(" ".join(self._labels[elem_id]))

            inputs.append(
                InputField(
                    field_id=field_id,
                    selector=selector,
                    placeholder=item["placeholder"],
                    aria_label=item["aria_label"],
                    label_text=label_text,
                    max_length=_parse_max_length(item["maxlength"]),
                    pattern=item["pattern"],
                )
            )

        return ParsedPage(
            dom_summary=dom_summary,
            iframes=tuple(self._iframes),
            inputs=tuple(inputs),
        )


def parse_html_snapshot(html: str, *, dom_max_len: int) -> ParsedPage:
    """Parse raw HTML into sanitized summary text, iframes, and input metadata."""
    parser = _SnapshotHTMLParser()
    parser.feed(html)
    parser.close()
    return parser.build(dom_max_len)


__all__ = [
    "ParsedPage",
    "hostname_of",
    "parse_html_snapshot",
    "sanitize_text",
]
