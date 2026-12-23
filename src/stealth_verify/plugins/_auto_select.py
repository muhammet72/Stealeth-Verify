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


def has_grid_challenge(snap: PageSnapshot) -> bool:
    """Placeholder for Phase 3 grid auto-detection."""
    return False


def has_slider_challenge(snap: PageSnapshot) -> bool:
    """Placeholder for Phase 3 slider auto-detection."""
    return False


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
    "IMAGE_SCORE_THRESHOLD",
    "INPUT_SCORE_THRESHOLD",
    "SUBMIT_SCORE_THRESHOLD",
    "find_answer_inputs",
    "find_audio",
    "find_challenge_image",
    "find_submit_button",
    "has_grid_challenge",
    "has_provider_widget",
    "has_slider_challenge",
    "is_dangerous",
    "is_provider_token",
]
