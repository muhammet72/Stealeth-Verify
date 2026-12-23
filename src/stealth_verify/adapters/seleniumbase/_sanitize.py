"""Stdlib-only text, URL, and HTML sanitization helpers for the adapter layer.

This module intentionally duplicates ``sanitize_text`` from
``stealth_verify.core.redaction`` because ``.importlinter`` forbids
``stealth_verify.adapters`` from importing ``stealth_verify.core``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urlsplit

from stealth_verify.contracts import IframeInfo, InputField, PageElement

_SKIP_TEXT_TAGS: frozenset[str] = frozenset({"script", "style", "noscript", "template"})
_VOID_ELEMENTS: frozenset[str] = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
_IGNORED_ATTRS: frozenset[str] = frozenset({"value", "src", "href", "srcset", "poster"})
_NO_ELEMENT_TEXT_TAGS: frozenset[str] = frozenset({"textarea", "select", "audio"})
_BUTTON_INPUT_TYPES: frozenset[str] = frozenset({"submit", "button", "image"})
_CAPTCHA_CONTROL_CLASSES: frozenset[str] = frozenset(
    {"g-recaptcha", "h-captcha", "frc-captcha"}
)
_PLAIN_CSS_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
_ATTR_MAX_LEN = 200
_MAX_ELEMENTS_PER_CATEGORY = 64
_MAX_IFRAME_DATA_ATTRS = 16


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


def _build_id_selector(elem_id: str) -> str:
    if _PLAIN_CSS_IDENT_RE.match(elem_id):
        return f"#{elem_id}"
    return f'[id="{_escape_css_attr(elem_id)}"]'


def _build_element_selector(
    tag: str,
    elem_id: str | None,
    data_testid: str | None,
    name: str | None,
    nth_of_type: int,
) -> tuple[str, str | None]:
    """Return ``(selector, stable_selector_or_none)`` following priority order."""
    if elem_id is not None:
        sel = _build_id_selector(elem_id)
        return sel, sel
    if data_testid is not None:
        sel = f'[data-testid="{_escape_css_attr(data_testid)}"]'
        return sel, sel
    if name is not None:
        sel = f'{tag}[name="{_escape_css_attr(name)}"]'
        return sel, sel
    return f"{tag}:nth-of-type({nth_of_type})", None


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


def _parse_data_index(attr_map: dict[str, str | None]) -> int | None:
    for key in ("data-index", "data-tile", "data-idx"):
        parsed = _parse_max_length(attr_map.get(key))
        if parsed is not None:
            return parsed
    return None


@dataclass
class _ElementDraft:
    selector: str
    tag: str
    role: str | None
    element_id: str | None
    name: str | None
    input_type: str | None
    form_id: str | None
    parent_group: str | None
    classes: tuple[str, ...]
    width: int | None
    height: int | None
    data_index: int | None
    text_parts: list[str] = field(default_factory=list)

    def freeze(self) -> PageElement:
        return PageElement(
            selector=self.selector,
            tag=self.tag,
            role=self.role,
            element_id=self.element_id,
            name=self.name,
            input_type=self.input_type,
            form_id=self.form_id,
            parent_group=self.parent_group,
            classes=self.classes,
            text=sanitize_text(" ".join(self.text_parts), _ATTR_MAX_LEN),
            width=self.width,
            height=self.height,
            data_index=self.data_index,
        )


@dataclass
class _StackFrame:
    tag: str
    stable_selector: str | None = None
    form_id: str | None = None
    draft: _ElementDraft | None = None
    collect_text: bool = False
    audio_recorded: bool = False
    child_tag_counts: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class ParsedPage:
    """Sanitized summary, iframe metadata, input metadata, and elements from HTML."""

    dom_summary: str
    iframes: tuple[IframeInfo, ...]
    inputs: tuple[InputField, ...]
    images: tuple[PageElement, ...] = ()
    buttons: tuple[PageElement, ...] = ()
    audios: tuple[PageElement, ...] = ()
    controls: tuple[PageElement, ...] = ()


class _SnapshotHTMLParser(HTMLParser):
    """Single-pass HTML parser collecting sanitized snapshot metadata.

    Never stores HTML ``value``, ``src``, ``href``, ``srcset``, ``poster``, or
    raw ``data-*`` attribute values (other than ``data-testid`` for selector
    construction and integer ``data-index``/``data-tile``/``data-idx``).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._textarea_depth = 0
        self._stack: list[_StackFrame] = [_StackFrame(tag="__root__")]
        self._text_parts: list[str] = []
        self._raw_inputs: list[dict[str, str | int | None]] = []
        self._input_count = 0
        self._textarea_count = 0
        self._iframes: list[IframeInfo] = []
        self._images: list[_ElementDraft] = []
        self._buttons: list[_ElementDraft] = []
        self._audios: list[_ElementDraft] = []
        self._controls: list[_ElementDraft] = []
        self._labels: dict[str, list[str]] = {}
        self._active_label_for: str | None = None
        self._active_label_parts: list[str] = []

    def _nearest_parent_group(self) -> str | None:
        for frame in reversed(self._stack):
            if frame.stable_selector is not None:
                return frame.stable_selector
        return None

    def _enclosing_form_id(self) -> str | None:
        for frame in reversed(self._stack):
            if frame.form_id is not None:
                return frame.form_id
        return None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        if lower_tag in _SKIP_TEXT_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        parent = self._stack[-1]
        nth_of_type = parent.child_tag_counts.get(lower_tag, 0) + 1
        parent.child_tag_counts[lower_tag] = nth_of_type

        attr_map: dict[str, str | None] = {}
        iframe_src_domain: str | None = None
        for key, val in attrs:
            lower_key = key.lower()
            if lower_key == "src" and lower_tag == "iframe" and val:
                iframe_src_domain = hostname_of(val) or None
                continue
            if lower_key in _IGNORED_ATTRS:
                continue
            attr_map[lower_key] = val

        elem_id = _clean_optional_attr(attr_map.get("id"))
        data_testid = _clean_optional_attr(attr_map.get("data-testid"))
        name = _clean_optional_attr(attr_map.get("name"))
        raw_role = _clean_optional_attr(attr_map.get("role"))
        role = raw_role.lower() if raw_role is not None else None
        raw_type = _clean_optional_attr(attr_map.get("type"))
        input_type = raw_type.lower() if raw_type is not None else None
        raw_class = _clean_optional_attr(attr_map.get("class"))
        classes = tuple(raw_class.split()) if raw_class else ()
        class_set = frozenset(classes)

        selector, stable_selector = _build_element_selector(
            lower_tag, elem_id, data_testid, name, nth_of_type
        )
        parent_group = self._nearest_parent_group()
        form_id = self._enclosing_form_id()

        if lower_tag == "label":
            target_id = _clean_optional_attr(attr_map.get("for"))
            if target_id is not None:
                self._active_label_for = target_id
                self._active_label_parts = []
        elif lower_tag == "input":
            self._record_input(attr_map, tag="input")
        elif lower_tag == "textarea":
            self._record_input(attr_map, tag="textarea", nth_of_type=nth_of_type)
        elif lower_tag == "iframe":
            self._record_iframe(attr_map, src_domain=iframe_src_domain)

        is_image = lower_tag in {"img", "canvas"} or (
            lower_tag == "svg" and role == "img"
        )
        is_button = (
            lower_tag == "button"
            or (lower_tag == "input" and input_type in _BUTTON_INPUT_TYPES)
            or role == "button"
        )
        is_audio = lower_tag == "audio"
        is_audio_source = (
            lower_tag == "source"
            and parent.tag == "audio"
            and not parent.audio_recorded
        )
        is_control = (
            lower_tag in {"input", "select", "textarea"}
            or role == "slider"
            or "draggable" in attr_map
            or "aria-valuenow" in attr_map
            or "data-sitekey" in attr_map
            or bool(_CAPTCHA_CONTROL_CLASSES & class_set)
        )

        draft: _ElementDraft | None = None
        if is_image or is_button or is_audio or is_control:
            draft = _ElementDraft(
                selector=selector,
                tag=lower_tag,
                role=role,
                element_id=elem_id,
                name=name,
                input_type=input_type,
                form_id=form_id,
                parent_group=parent_group,
                classes=classes,
                width=_parse_max_length(attr_map.get("width")),
                height=_parse_max_length(attr_map.get("height")),
                data_index=_parse_data_index(attr_map),
            )
            if is_image and len(self._images) < _MAX_ELEMENTS_PER_CATEGORY:
                self._images.append(draft)
            if is_button and len(self._buttons) < _MAX_ELEMENTS_PER_CATEGORY:
                self._buttons.append(draft)
            if is_audio and len(self._audios) < _MAX_ELEMENTS_PER_CATEGORY:
                self._audios.append(draft)
            if is_control and len(self._controls) < _MAX_ELEMENTS_PER_CATEGORY:
                self._controls.append(draft)
        elif is_audio_source and len(self._audios) < _MAX_ELEMENTS_PER_CATEGORY:
            parent_draft = parent.draft
            if parent_draft is not None:
                self._audios.append(parent_draft)
                parent.audio_recorded = True

        if lower_tag not in _VOID_ELEMENTS:
            frame_form_id = (elem_id or name) if lower_tag == "form" else None
            self._stack.append(
                _StackFrame(
                    tag=lower_tag,
                    stable_selector=stable_selector,
                    form_id=frame_form_id,
                    draft=draft,
                    collect_text=(
                        draft is not None and lower_tag not in _NO_ELEMENT_TEXT_TAGS
                    ),
                    audio_recorded=is_audio,
                )
            )
            if lower_tag == "textarea":
                self._textarea_depth += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        if lower_tag in _SKIP_TEXT_TAGS:
            return
        self.handle_starttag(tag, attrs)
        if lower_tag not in _VOID_ELEMENTS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        lower_tag = tag.lower()
        if lower_tag in _SKIP_TEXT_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0 or lower_tag in _VOID_ELEMENTS:
            return

        match_idx: int | None = None
        for idx in range(len(self._stack) - 1, 0, -1):
            if self._stack[idx].tag == lower_tag:
                match_idx = idx
                break
        if match_idx is None:
            return

        while len(self._stack) > match_idx:
            frame = self._stack.pop()
            if frame.tag == "textarea" and self._textarea_depth > 0:
                self._textarea_depth -= 1
            if frame.tag == "label" and self._active_label_for is not None:
                joined = " ".join(self._active_label_parts).strip()
                if joined:
                    self._labels.setdefault(self._active_label_for, []).append(joined)
                self._active_label_for = None
                self._active_label_parts = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0 or self._textarea_depth > 0:
            return
        stripped = data.strip()
        if not stripped:
            return
        self._text_parts.append(stripped)
        if self._active_label_for is not None:
            self._active_label_parts.append(stripped)
        for frame in self._stack:
            if frame.collect_text and frame.draft is not None:
                frame.draft.text_parts.append(stripped)

    def _record_input(
        self,
        attr_map: dict[str, str | None],
        *,
        tag: str,
        nth_of_type: int | None = None,
    ) -> None:
        if tag == "textarea":
            self._textarea_count += 1
            seq = self._textarea_count
        else:
            self._input_count += 1
            seq = self._input_count
        self._raw_inputs.append(
            {
                "tag": tag,
                "seq": seq,
                "nth": nth_of_type if nth_of_type is not None else seq,
                "id": _clean_optional_attr(attr_map.get("id")),
                "name": _clean_optional_attr(attr_map.get("name")),
                "placeholder": _clean_optional_attr(attr_map.get("placeholder")),
                "aria_label": _clean_optional_attr(attr_map.get("aria-label")),
                "maxlength": attr_map.get("maxlength"),
                "pattern": _clean_optional_attr(attr_map.get("pattern")),
            }
        )

    def _record_iframe(
        self,
        attr_map: dict[str, str | None],
        *,
        src_domain: str | None,
    ) -> None:
        idx = len(self._iframes) + 1
        elem_id = _clean_optional_attr(attr_map.get("id"))
        name = _clean_optional_attr(attr_map.get("name"))
        title = _clean_optional_attr(attr_map.get("title"))
        data_attrs = tuple(
            sorted({key for key in attr_map if key.startswith("data-")})
        )[:_MAX_IFRAME_DATA_ATTRS]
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
                data_attrs=data_attrs,
            )
        )

    def build(self, dom_max_len: int) -> ParsedPage:
        raw_summary = " ".join(self._text_parts)
        dom_summary = sanitize_text(raw_summary, dom_max_len)

        inputs: list[InputField] = []
        for item in self._raw_inputs:
            tag = str(item["tag"])
            seq = int(item["seq"]) if item["seq"] is not None else 1
            nth = int(item["nth"]) if item["nth"] is not None else seq
            elem_id = item["id"] if isinstance(item["id"], str) else None
            name = item["name"] if isinstance(item["name"], str) else None
            placeholder = (
                item["placeholder"] if isinstance(item["placeholder"], str) else None
            )
            aria_label = (
                item["aria_label"] if isinstance(item["aria_label"], str) else None
            )
            maxlength = (
                item["maxlength"] if isinstance(item["maxlength"], str) else None
            )
            pattern = item["pattern"] if isinstance(item["pattern"], str) else None

            field_id = elem_id or name or f"{tag}-{seq}"
            if elem_id is not None:
                selector = (
                    _build_id_selector(elem_id) if tag == "textarea" else f"#{elem_id}"
                )
            elif name is not None:
                selector = f'{tag}[name="{_escape_css_attr(name)}"]'
            else:
                selector = f"{tag}:nth-of-type({nth})"

            label_text: str | None = None
            if elem_id is not None and elem_id in self._labels:
                label_text = _clean_optional_attr(" ".join(self._labels[elem_id]))

            inputs.append(
                InputField(
                    field_id=field_id,
                    selector=selector,
                    placeholder=placeholder,
                    aria_label=aria_label,
                    label_text=label_text,
                    max_length=_parse_max_length(maxlength),
                    pattern=pattern,
                )
            )

        return ParsedPage(
            dom_summary=dom_summary,
            iframes=tuple(self._iframes),
            inputs=tuple(inputs),
            images=tuple(draft.freeze() for draft in self._images),
            buttons=tuple(draft.freeze() for draft in self._buttons),
            audios=tuple(draft.freeze() for draft in self._audios),
            controls=tuple(draft.freeze() for draft in self._controls),
        )


def parse_html_snapshot(html: str, *, dom_max_len: int) -> ParsedPage:
    """Parse raw HTML into sanitized summary text, iframes, inputs, and elements."""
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
