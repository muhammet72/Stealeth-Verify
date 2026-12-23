"""Pure, deterministic auto-selector helpers for challenge plugins.

Imports only stdlib and ``stealth_verify.contracts``.
"""

from __future__ import annotations

import re

from stealth_verify.contracts import IframeInfo, InputField, PageElement, PageSnapshot

IMAGE_SCORE_THRESHOLD = 3.0
INPUT_SCORE_THRESHOLD = 2.0
SUBMIT_SCORE_THRESHOLD = 2.0
AUDIO_SCORE_THRESHOLD = 3.0
GRID_SCORE_THRESHOLD = 2.0
SLIDER_SCORE_THRESHOLD = 3.0
GRID_VALID_SIZES: frozenset[int] = frozenset({4, 6, 9, 12, 16})

_CAMEL_BOUNDARY_RE = re.compile(r"([a-z0-9])([A-Z])")

_DANGEROUS_WORDS: tuple[str, ...] = (
    "logout",
    "log-out",
    "signout",
    "delete",
    "remove",
    "cancel",
    "close",
    "dismiss",
    "logo",
)
_DANGEROUS_RE = re.compile(
    r"(?<![a-z0-9])(?:"
    + "|".join(re.escape(w) for w in _DANGEROUS_WORDS)
    + r")(?![a-z0-9])"
)

_PROVIDER_TOKEN_MARKERS: tuple[str, ...] = (
    "cf-turnstile-response",
    "g-recaptcha-response",
    "h-captcha-response",
    "frc-captcha-solution",
    "fc-token",
    "funcaptcha-token",
)

_PROVIDER_IFRAME_HOSTS: tuple[str, ...] = (
    "challenges.cloudflare.com",
    "recaptcha.net",
    "hcaptcha.com",
    "captcha-delivery.com",
    "arkoselabs.com",
    "funcaptcha.com",
    "friendlycaptcha.com",
)

_PROVIDER_IFRAME_MARKERS: tuple[str, ...] = (
    "recaptcha",
    "hcaptcha",
    "turnstile",
    "datadome",
    "funcaptcha",
    "arkoselabs",
    "friendlycaptcha",
    "frc-captcha",
)

_PROVIDER_IFRAME_DATA_PREFIXES: tuple[str, ...] = (
    "data-hcaptcha-",
    "data-turnstile-",
    "data-recaptcha-",
    "data-frc-",
)

_PROVIDER_WIDGET_CLASSES: frozenset[str] = frozenset(
    {
        "g-recaptcha",
        "h-captcha",
        "frc-captcha",
        "cf-turnstile",
        "funcaptcha",
    }
)

_TEXT_INPUT_TYPES: frozenset[str] = frozenset({"text", "number", "tel"})

_IMAGE_KEYWORDS: tuple[str, ...] = (
    "captcha",
    "challenge",
    "security",
    "verify",
    "verification",
    "code",
    "dogrulama",
    "guvenlik",
    "kaptcha",
    "securimage",
)

_STRONG_INPUT_KEYWORDS: tuple[str, ...] = (
    "captcha",
    "security",
    "verification",
    "verify",
    "challenge",
    "dogrulama",
    "guvenlik",
    "answer",
    "solution",
    "hear",
)

_SOFT_INPUT_KEYWORDS: tuple[str, ...] = (
    "code",
    "kod",
    "digits",
    "numbers",
    "words",
    "letters",
    "what you see",
    "what you hear",
)

_NEGATIVE_INPUT_WORDS: tuple[str, ...] = (
    "email",
    "username",
    "user",
    "login",
    "password",
    "passwd",
    "phone",
    "search",
    "query",
    "address",
    "comment",
    "message",
)
_NEGATIVE_INPUT_RE = re.compile(
    r"(?<![a-z0-9])(?:"
    + "|".join(re.escape(w) for w in _NEGATIVE_INPUT_WORDS)
    + r")(?![a-z0-9])"
)

_SUBMIT_POSITIVE_WORDS: tuple[str, ...] = (
    "verify",
    "submit",
    "check",
    "continue",
    "confirm",
    "validate",
    "send",
    "ok",
    "done",
    "next",
    "dogrula",
    "gonder",
    "onayla",
    "kontrol",
    "devam",
)
_SUBMIT_POSITIVE_RE = re.compile(
    r"(?<![a-z0-9])(?:"
    + "|".join(re.escape(w) for w in _SUBMIT_POSITIVE_WORDS)
    + r")(?![a-z0-9])"
)

_SUBMIT_NEGATIVE_WORDS: tuple[str, ...] = (
    "refresh",
    "reload",
    "play",
    "pause",
    "listen",
    "download",
    "help",
    "info",
    "reset",
    "clear",
    "back",
    "login",
    "log in",
    "sign in",
    "signin",
    "signup",
    "sign up",
    "register",
)
_SUBMIT_NEGATIVE_RE = re.compile(
    r"(?<![a-z0-9])(?:"
    + "|".join(re.escape(w) for w in _SUBMIT_NEGATIVE_WORDS)
    + r")(?![a-z0-9])"
)

_AUDIO_KEYWORDS: tuple[str, ...] = (
    "captcha",
    "challenge",
    "verify",
    "verification",
    "security",
    "dogrulama",
    "guvenlik",
)

_AUDIO_PAGE_MARKERS: tuple[str, ...] = (
    "enter the numbers you hear",
    "type the words you hear",
    "audio challenge",
    "play the audio",
    "what you hear",
)

_GRID_GROUP_KEYWORDS: tuple[str, ...] = (
    "grid",
    "tile",
    "tiles",
    "captcha",
    "challenge",
    "puzzle",
    "matrix",
    "square",
    "squares",
    "verify",
    "security",
    "dogrulama",
    "guvenlik",
)

_GRID_TILE_KEYWORDS: tuple[str, ...] = (
    "tile",
    "grid",
    "cell",
    "square",
    "captcha",
    "challenge",
    "puzzle",
    "piece",
    "select",
)

_GRID_PAGE_MARKERS: tuple[str, ...] = (
    "select all images",
    "select all squares",
    "select all tiles",
    "click each image containing",
)

_NAV_GROUP_WORDS: tuple[str, ...] = (
    "nav",
    "navbar",
    "menu",
    "menubar",
    "header",
    "footer",
    "breadcrumb",
    "pagination",
    "sidebar",
    "toolbar",
)
_NAV_GROUP_RE = re.compile(
    r"(?<![a-z0-9])(?:"
    + "|".join(re.escape(w) for w in _NAV_GROUP_WORDS)
    + r")(?![a-z0-9])"
)

_NON_TILE_INPUT_TYPES: frozenset[str] = frozenset(
    {
        "text",
        "password",
        "email",
        "hidden",
        "number",
        "tel",
        "search",
        "url",
        "submit",
        "reset",
    }
)

_SLIDER_TOKEN_RE = re.compile(r"(?<![a-z0-9])(?:slider|handle|knob|thumb)(?![a-z0-9])")
_SLIDER_HANDLE_RE = re.compile(r"(?<![a-z0-9])(?:handle|knob|thumb)(?![a-z0-9])")
_SLIDER_TRACK_RE = re.compile(r"(?<![a-z0-9])(?:track|piece)(?![a-z0-9])")
_SLIDER_PIECE_RE = re.compile(r"(?<![a-z0-9])piece(?![a-z0-9])")

_SLIDER_IMAGE_KEYWORDS: tuple[str, ...] = (
    "slider",
    "puzzle",
    "captcha",
    "challenge",
    "background",
    "bg",
    "gap",
    "verify",
    "security",
)


def _fold(raw: str) -> str:
    """Fold case, normalize Turkish dotted I, and ASCII-fold common letters."""
    return (
        _CAMEL_BOUNDARY_RE.sub(r"\1 \2", raw)
        .casefold()
        .replace("i\u0307", "i")
        .replace("ğ", "g")
        .replace("ö", "o")
        .replace("ü", "u")
        .replace("ş", "s")
        .replace("ç", "c")
        .replace("ı", "i")
    )


def _element_texts(
    el: PageElement | InputField, aria: str | None = None
) -> tuple[str, ...]:
    """Extract searchable attribute/text strings from an element or input field."""
    parts: list[str] = []
    if isinstance(el, InputField):
        for val in (
            el.field_id,
            el.selector,
            el.placeholder,
            el.aria_label,
            el.label_text,
        ):
            if val:
                parts.append(val)
    else:
        for val in (el.element_id, el.name, *el.classes, el.text, el.role, el.selector):
            if val:
                parts.append(val)
    if aria:
        parts.append(aria)
    return tuple(parts)


def is_dangerous(el: PageElement | InputField, *, aria: str | None = None) -> bool:
    """Return True when ``el`` matches a dangerous action or logo word."""
    for raw in _element_texts(el, aria=aria):
        if _DANGEROUS_RE.search(_fold(raw)):
            return True
    return False


def is_provider_token(field: InputField) -> bool:
    """Return True when ``field`` is a known captcha-provider response token field."""
    folded_id = field.field_id.casefold()
    folded_sel = field.selector.casefold()
    return any(
        marker in folded_id or marker in folded_sel
        for marker in _PROVIDER_TOKEN_MARKERS
    )


def _is_provider_iframe(iframe: IframeInfo) -> bool:
    if iframe.src_domain:
        host = iframe.src_domain.strip().lower().rstrip(".")
        if any(
            host == pattern or host.endswith(f".{pattern}")
            for pattern in _PROVIDER_IFRAME_HOSTS
        ):
            return True
    for raw in (iframe.name, iframe.title, iframe.selector):
        if not raw:
            continue
        folded = raw.casefold()
        if any(marker in folded for marker in _PROVIDER_IFRAME_MARKERS):
            return True
    for attr in iframe.data_attrs:
        folded = attr.casefold()
        if folded == "data-sitekey" or folded.startswith(
            _PROVIDER_IFRAME_DATA_PREFIXES
        ):
            return True
    return False


def has_provider_widget(snap: PageSnapshot) -> bool:
    """Return True when ``snap`` contains a third-party captcha provider widget."""
    if any(_is_provider_iframe(iframe) for iframe in snap.iframes):
        return True
    if any(is_provider_token(field) for field in snap.inputs):
        return True
    for ctrl in snap.controls:
        if _PROVIDER_WIDGET_CLASSES.intersection(ctrl.classes):
            return True
    return False


def _largest_image(images: list[PageElement]) -> PageElement:
    """Return the image with largest ``width * height`` (first in DOM on ties)."""
    return max(images, key=lambda img: (img.width or 0) * (img.height or 0))


def _is_grid_tile_candidate(el: PageElement) -> bool:
    """Return True when ``el`` can represent a clickable grid tile."""
    if is_dangerous(el):
        return False
    if el.tag in {"textarea", "select"}:
        return False
    if el.tag == "input" and el.input_type in _NON_TILE_INPUT_TYPES:
        return False
    if el.input_type in {"submit", "reset"}:
        return False
    if _PROVIDER_WIDGET_CLASSES.intersection(el.classes):
        return False
    return True


def _score_grid_group(
    group_key: str,
    tiles: list[PageElement],
    *,
    has_page_marker: bool,
) -> float:
    """Score a valid-size sibling group as a grid challenge."""
    score = 0.0
    folded_group = _fold(group_key)
    if _NAV_GROUP_RE.search(folded_group):
        score -= 4.0

    all_images = all(el.tag in {"img", "canvas", "svg"} for el in tiles)
    if all_images:
        score += 2.0
        sized = [el for el in tiles if el.width is not None and el.height is not None]
        if sized and all(
            (el.width or 0) < 32 and (el.height or 0) < 32 for el in sized
        ):
            score -= 2.0

    if all(el.data_index is not None for el in tiles):
        score += 3.0
    elif any(el.data_index is not None for el in tiles):
        score += 1.0

    if _has_keyword((group_key,), _GRID_GROUP_KEYWORDS):
        score += 2.0

    tile_kw_count = sum(
        1 for el in tiles if _has_keyword(_element_texts(el), _GRID_TILE_KEYWORDS)
    )
    if tile_kw_count * 2 >= len(tiles):
        score += 2.0

    if has_page_marker:
        score += 1.5

    return score


def find_grid(
    snap: PageSnapshot,
) -> tuple[tuple[str, ...], str, str | None] | None:
    """Return ``(tile_selectors, image_or_container_selector, submit_selector)``."""
    groups: dict[str, list[tuple[int, PageElement]]] = {}
    seen_selectors: set[str] = set()
    dom_idx = 0
    for el in (*snap.images, *snap.buttons, *snap.controls):
        if el.selector in seen_selectors:
            continue
        seen_selectors.add(el.selector)
        idx = dom_idx
        dom_idx += 1
        if el.parent_group is None or not _is_grid_tile_candidate(el):
            continue
        groups.setdefault(el.parent_group, []).append((idx, el))

    if not groups:
        return None

    has_page_marker = any(
        any(marker in raw.casefold() for marker in _GRID_PAGE_MARKERS)
        for raw in (snap.title, snap.dom_summary)
        if raw
    )

    best: tuple[float, int, int, str, list[PageElement]] | None = None
    for group_key, items in groups.items():
        candidates = items
        if len(candidates) not in GRID_VALID_SIZES:
            img_only = [
                pair for pair in items if pair[1].tag in {"img", "canvas", "svg"}
            ]
            if len(img_only) in GRID_VALID_SIZES:
                candidates = img_only
            else:
                continue

        tiles = [el for _idx, el in candidates]
        score = _score_grid_group(
            group_key,
            tiles,
            has_page_marker=has_page_marker,
        )
        if score < GRID_SCORE_THRESHOLD:
            continue

        first_dom_idx = candidates[0][0]
        rank = (score, len(tiles), -first_dom_idx)
        if best is None or rank > (best[0], best[1], best[2]):
            best = (score, len(tiles), -first_dom_idx, group_key, tiles)

    if best is None:
        return None

    group_key = best[3]
    tiles = best[4]
    if all(el.data_index is not None for el in tiles):
        ordered = sorted(
            tiles,
            key=lambda el: el.data_index if el.data_index is not None else 0,
        )
    else:
        ordered = tiles

    tile_selectors = tuple(el.selector for el in ordered)
    tile_set = set(tile_selectors)
    group_form_id = next((el.form_id for el in ordered if el.form_id is not None), None)
    external_images = [
        img
        for img in snap.images
        if not is_dangerous(img)
        and img.selector not in tile_set
        and (
            img.parent_group == group_key
            or (group_form_id is not None and img.form_id == group_form_id)
        )
    ]
    if external_images:
        image_selector = _largest_image(external_images).selector
    else:
        tile_images = [el for el in ordered if el.tag in {"img", "canvas", "svg"}]
        sized_tile_images = [
            el for el in tile_images if el.width is not None and el.height is not None
        ]
        if (
            sized_tile_images
            and len({(el.width, el.height) for el in sized_tile_images}) > 1
        ):
            image_selector = _largest_image(sized_tile_images).selector
        else:
            image_selector = group_key

    submit_el = find_submit_button(snap, anchor=ordered[0])
    submit_selector = submit_el.selector if submit_el is not None else None
    return (tile_selectors, image_selector, submit_selector)


def find_slider(
    snap: PageSnapshot,
) -> tuple[str, str | None, str | None] | None:
    """Return ``(slider_selector, track_selector, image_selector)`` or ``None``."""
    best: tuple[float, int, PageElement] | None = None
    for idx, ctrl in enumerate(snap.controls):
        if is_dangerous(ctrl):
            continue
        if _PROVIDER_WIDGET_CLASSES.intersection(ctrl.classes):
            continue
        if ctrl.tag in {"textarea", "select"}:
            continue
        if ctrl.tag == "input" and ctrl.input_type not in {None, "range", "button"}:
            continue

        folded_texts = tuple(_fold(t) for t in _element_texts(ctrl))
        score = 0.0
        if ctrl.role == "slider":
            score += 3.0
        if ctrl.tag not in {"input", "select", "textarea"}:
            score += 1.5
        if ctrl.input_type == "range":
            score += 1.5

        has_handle = any(_SLIDER_HANDLE_RE.search(t) for t in folded_texts)
        has_slider = any(_SLIDER_TOKEN_RE.search(t) for t in folded_texts)
        has_track_only = (
            any(_SLIDER_TRACK_RE.search(t) for t in folded_texts) and not has_handle
        )
        if has_handle:
            score += 2.5
        elif has_slider:
            score += 2.0
        if has_track_only:
            score -= 1.5

        if score < SLIDER_SCORE_THRESHOLD:
            continue
        if best is None or score > best[0]:
            best = (score, idx, ctrl)

    if best is None:
        return None

    slider_el = best[2]

    track_selector: str | None = None
    track_best: tuple[int, int, str] | None = None
    seen_track: set[str] = {slider_el.selector}
    for idx, el in enumerate((*snap.controls, *snap.images, *snap.buttons)):
        if el.selector in seen_track or is_dangerous(el):
            continue
        seen_track.add(el.selector)
        folded_texts = tuple(_fold(t) for t in _element_texts(el))
        if not any(_SLIDER_TRACK_RE.search(t) for t in folded_texts):
            continue
        priority = 0
        if _is_colocated(slider_el, el):
            priority += 2
        if any(_SLIDER_PIECE_RE.search(t) for t in folded_texts):
            priority += 1
        if track_best is None or priority > track_best[0]:
            track_best = (priority, idx, el.selector)

    if track_best is not None:
        track_selector = track_best[2]
    elif slider_el.parent_group is not None and _SLIDER_TRACK_RE.search(
        _fold(slider_el.parent_group)
    ):
        track_selector = slider_el.parent_group

    image_selector: str | None = None
    image_candidates = [img for img in snap.images if not is_dangerous(img)]
    non_track_images = [
        img for img in image_candidates if img.selector != track_selector
    ]
    pool = non_track_images if non_track_images else image_candidates
    img_best: tuple[float, int, int, str] | None = None
    for idx, img in enumerate(pool):
        img_score = 0.0
        if _is_colocated(slider_el, img):
            img_score += 2.0
        if _has_keyword(_element_texts(img), _SLIDER_IMAGE_KEYWORDS):
            img_score += 2.0
        if img_score <= 0.0:
            continue
        area = (img.width or 0) * (img.height or 0)
        rank = (img_score, area, -idx)
        if img_best is None or rank > (img_best[0], img_best[1], img_best[2]):
            img_best = (img_score, area, -idx, img.selector)
    if img_best is not None:
        image_selector = img_best[3]

    return (slider_el.selector, track_selector, image_selector)


def has_grid_challenge(snap: PageSnapshot) -> bool:
    """Return True when ``snap`` appears to contain a grid challenge."""
    return find_grid(snap) is not None


def has_slider_challenge(snap: PageSnapshot) -> bool:
    """Return True when ``snap`` appears to contain a slider challenge."""
    return find_slider(snap) is not None


def _control_for_input(
    field: InputField, controls: tuple[PageElement, ...]
) -> PageElement | None:
    """Match an ``InputField`` to its ``PageElement`` in ``snap.controls``."""
    for ctrl in controls:
        if ctrl.selector == field.selector:
            return ctrl
    for ctrl in controls:
        if (
            ctrl.tag in {"input", "textarea"}
            and ctrl.element_id is not None
            and ctrl.element_id == field.field_id
        ):
            return ctrl
    for ctrl in controls:
        if (
            ctrl.tag in {"input", "textarea"}
            and ctrl.element_id is None
            and ctrl.name is not None
            and ctrl.name == field.field_id
        ):
            return ctrl
    return None


def _is_colocated(a: PageElement, b: PageElement) -> bool:
    if a.form_id is not None and a.form_id == b.form_id:
        return True
    if a.parent_group is not None and a.parent_group == b.parent_group:
        return True
    return False


def _has_keyword(texts: tuple[str, ...], keywords: tuple[str, ...]) -> bool:
    return any(keyword in _fold(raw) for raw in texts for keyword in keywords)


def _is_eligible_input(field: InputField, ctrl: PageElement | None) -> bool:
    if is_provider_token(field) or is_dangerous(field):
        return False
    if ctrl is not None:
        if is_dangerous(ctrl):
            return False
        if ctrl.tag != "input":
            return False
        if ctrl.input_type is not None and ctrl.input_type not in _TEXT_INPUT_TYPES:
            return False
    return True


def _score_input(
    field: InputField,
    ctrl: PageElement | None,
    anchor: PageElement | None,
) -> float:
    texts = _element_texts(field)
    score = 0.0
    has_strong = _has_keyword(texts, _STRONG_INPUT_KEYWORDS)
    has_soft = _has_keyword(texts, _SOFT_INPUT_KEYWORDS)
    if has_strong:
        score += 3.0
    if has_soft:
        score += 1.5
    if anchor is not None and ctrl is not None:
        same_form = anchor.form_id is not None and anchor.form_id == ctrl.form_id
        same_parent = (
            anchor.parent_group is not None and anchor.parent_group == ctrl.parent_group
        )
        if same_form:
            score += 2.0
        elif same_parent:
            score += 2.0
        if same_form and same_parent:
            score += 0.5
    if field.max_length is not None and 1 <= field.max_length <= 12:
        score += 0.5
    if field.pattern:
        score += 0.5
    if (
        not has_strong
        and not has_soft
        and any(_NEGATIVE_INPUT_RE.search(_fold(t)) for t in texts)
    ):
        score -= 2.5
    return score


def find_challenge_image(snap: PageSnapshot) -> PageElement | None:
    """Return the highest-scoring challenge image above threshold, or ``None``."""
    eligible_inputs: list[tuple[InputField, PageElement | None, bool]] = []
    for field in snap.inputs:
        ctrl = _control_for_input(field, snap.controls)
        if not _is_eligible_input(field, ctrl):
            continue
        texts = _element_texts(field)
        has_kw = _has_keyword(texts, _STRONG_INPUT_KEYWORDS) or _has_keyword(
            texts, _SOFT_INPUT_KEYWORDS
        )
        eligible_inputs.append((field, ctrl, has_kw))

    best: tuple[float, int, PageElement] | None = None
    for idx, img in enumerate(snap.images):
        if is_dangerous(img):
            continue
        score = 0.0
        if _has_keyword(_element_texts(img), _IMAGE_KEYWORDS):
            score += 4.0
        if img.tag == "canvas":
            score += 2.0
        if img.width is not None and img.height is not None:
            if (
                80 <= img.width <= 600
                and 25 <= img.height <= 250
                and img.width >= img.height
            ):
                score += 1.0
        if (img.width is not None and img.width < 40) or (
            img.height is not None and img.height < 20
        ):
            score -= 3.0
        if (img.width is not None and img.width > 800) or (
            img.height is not None and img.height > 400
        ):
            score -= 2.0

        colocated_kw = False
        colocated_plain = False
        for _field, ctrl, has_kw in eligible_inputs:
            if ctrl is not None and _is_colocated(img, ctrl):
                if has_kw:
                    colocated_kw = True
                else:
                    colocated_plain = True
        if colocated_kw:
            score += 2.5
        elif colocated_plain:
            score += 0.5

        if score < IMAGE_SCORE_THRESHOLD:
            continue
        if best is None or score > best[0]:
            best = (score, idx, img)

    return best[2] if best is not None else None


def find_answer_inputs(
    snap: PageSnapshot,
    *,
    anchor: PageElement | None = None,
) -> tuple[InputField, ...]:
    """Return text-like answer inputs scoring at or above ``INPUT_SCORE_THRESHOLD``."""
    scored: list[tuple[float, int, bool, InputField]] = []
    for idx, field in enumerate(snap.inputs):
        ctrl = _control_for_input(field, snap.controls)
        if not _is_eligible_input(field, ctrl):
            continue
        score = _score_input(field, ctrl, anchor)
        if score < INPUT_SCORE_THRESHOLD:
            continue
        colocated = (
            anchor is not None and ctrl is not None and _is_colocated(anchor, ctrl)
        )
        scored.append((score, idx, colocated, field))

    if not scored:
        return ()

    colocated_items = [item for item in scored if item[2]]
    if colocated_items:
        colocated_items.sort(key=lambda item: item[1])
        return tuple(item[3] for item in colocated_items)

    scored.sort(key=lambda item: (-item[0], item[1]))
    return tuple(item[3] for item in scored)


def find_submit_button(
    snap: PageSnapshot,
    *,
    anchor: PageElement | None = None,
    inputs: tuple[InputField, ...] = (),
) -> PageElement | None:
    """Return the highest-scoring safe submit button above threshold, or ``None``."""
    input_controls: list[PageElement] = []
    for field in inputs:
        ctrl = _control_for_input(field, snap.controls)
        if ctrl is not None:
            input_controls.append(ctrl)
    anchors = [el for el in (anchor, *input_controls) if el is not None]

    best: tuple[float, int, PageElement] | None = None
    for idx, btn in enumerate(snap.buttons):
        if is_dangerous(btn) or btn.input_type == "reset":
            continue
        score = 0.0
        if btn.input_type == "submit":
            score += 2.0
        elif btn.tag == "button" and btn.input_type is None:
            score += 1.0

        texts = _element_texts(btn)
        has_positive = any(_SUBMIT_POSITIVE_RE.search(_fold(t)) for t in texts)
        has_negative = any(_SUBMIT_NEGATIVE_RE.search(_fold(t)) for t in texts)
        if has_positive:
            score += 2.5
        if has_negative and not has_positive:
            score -= 3.0

        if anchors:
            if any(a.form_id is not None and a.form_id == btn.form_id for a in anchors):
                score += 1.5
            elif any(
                a.parent_group is not None and a.parent_group == btn.parent_group
                for a in anchors
            ):
                score += 1.0

        if score < SUBMIT_SCORE_THRESHOLD:
            continue
        if best is None or score > best[0]:
            best = (score, idx, btn)

    return best[2] if best is not None else None


def find_audio(
    snap: PageSnapshot,
) -> tuple[PageElement, tuple[InputField, ...]] | None:
    """Return ``(audio_element, answer_inputs)`` above threshold, or ``None``."""
    if not snap.audios:
        return None

    has_page_marker = any(
        any(marker in raw.casefold() for marker in _AUDIO_PAGE_MARKERS)
        for raw in (snap.title, snap.dom_summary)
        if raw
    )

    best: tuple[float, int, PageElement, tuple[InputField, ...]] | None = None
    for idx, audio_el in enumerate(snap.audios):
        if is_dangerous(audio_el):
            continue
        inputs = find_answer_inputs(snap, anchor=audio_el)
        if not inputs:
            continue

        score = 2.0
        if _has_keyword(_element_texts(audio_el), _AUDIO_KEYWORDS):
            score += 2.0
        if has_page_marker:
            score += 1.5

        for field in inputs:
            ctrl = _control_for_input(field, snap.controls)
            if ctrl is not None and _is_colocated(audio_el, ctrl):
                score += 2.0
                break

        if score < AUDIO_SCORE_THRESHOLD:
            continue
        if best is None or score > best[0]:
            best = (score, idx, audio_el, inputs)

    if best is None:
        return None
    return (best[2], best[3])


__all__ = [
    "AUDIO_SCORE_THRESHOLD",
    "GRID_SCORE_THRESHOLD",
    "GRID_VALID_SIZES",
    "IMAGE_SCORE_THRESHOLD",
    "INPUT_SCORE_THRESHOLD",
    "SLIDER_SCORE_THRESHOLD",
    "SUBMIT_SCORE_THRESHOLD",
    "find_answer_inputs",
    "find_audio",
    "find_challenge_image",
    "find_grid",
    "find_slider",
    "find_submit_button",
    "has_grid_challenge",
    "has_provider_widget",
    "has_slider_challenge",
    "is_dangerous",
    "is_provider_token",
]
