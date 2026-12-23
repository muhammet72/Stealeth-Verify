"""Frozen Pydantic v2 data models and enums for the stable public contract."""

from __future__ import annotations

import unicodedata
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from stealth_verify.contracts._compat import StrEnum

_MAX_CONTEXT_TEXT_LEN = 200


def _strip_url_sensitive_parts(url: str) -> str:
    """Return URL with query string, fragment, and userinfo removed."""
    parts = urlsplit(url)
    hostname = parts.hostname
    if hostname is None:
        netloc = ""
    else:
        netloc = f"[{hostname}]" if ":" in hostname else hostname
        port = parts.port
        if port is not None:
            netloc = f"{netloc}:{port}"
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))


def _validate_domain_pattern(raw: str) -> str:
    """Normalize and validate an allowlist domain entry or wildcard pattern."""
    entry = raw.strip().lower().rstrip(".")
    if not entry:
        raise ValueError("allowed_domains entries must not be empty.")
    if "*" in entry:
        if entry in {"*", "*.*"} or not entry.startswith("*."):
            raise ValueError(
                f"Invalid wildcard domain pattern {raw!r}: "
                "only a single leading '*.' label is allowed."
            )
        suffix = entry[2:]
        if "*" in suffix:
            raise ValueError(
                f"Invalid wildcard domain pattern {raw!r}: "
                "only a single leading '*.' label is allowed."
            )
        labels = suffix.split(".")
        if len(labels) < 2 or any(not label for label in labels):
            raise ValueError(
                f"Invalid wildcard domain pattern {raw!r}: "
                "wildcard must cover at least two domain labels (e.g. '*.example.com')."
            )
    return entry


class SessionMode(StrEnum):
    """Active SeleniumBase session mode."""

    WEBDRIVER = "webdriver"
    UC = "uc"
    CDP = "cdp"
    PURE_CDP = "pure_cdp"


class Status(StrEnum):
    """Terminal status returned by a verification run."""

    NOT_DETECTED = "not_detected"
    SOLVED = "solved"
    FAILED = "failed"
    BLOCKED = "blocked"
    UNSUPPORTED = "unsupported"
    BUDGET_EXCEEDED = "budget_exceeded"


def _sanitize_element_text(text: str, max_len: int = _MAX_CONTEXT_TEXT_LEN) -> str:
    """Strip control (``Cc``) and invisible format (``Cf``) chars and truncate."""
    cleaned = "".join(ch for ch in text if unicodedata.category(ch) not in {"Cc", "Cf"})
    return cleaned[:max_len]


class ChallengeType(StrEnum):
    """Category of verification challenge detected on a page."""

    NONE = "none"
    UNKNOWN = "unknown"
    TURNSTILE = "turnstile"
    VISUAL_QA = "visual_qa"
    GRID = "grid"
    SLIDER = "slider"
    AUDIO = "audio"
    RECAPTCHA = "recaptcha"
    HCAPTCHA = "hcaptcha"
    DATADOME = "datadome"
    FRIENDLY_CAPTCHA = "friendly_captcha"
    FUNCAPTCHA = "funcaptcha"


class PageElement(BaseModel):
    """Sanitized metadata for a relevant DOM element captured in a snapshot."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    selector: str = Field(description="CSS selector targeting the element.")
    tag: str = Field(description="Lowercased HTML tag name.")
    role: str | None = Field(
        default=None, description="Element ARIA role attribute, if present."
    )
    element_id: str | None = Field(
        default=None, description="Element HTML id attribute, if present."
    )
    name: str | None = Field(
        default=None, description="Element HTML name attribute, if present."
    )
    input_type: str | None = Field(
        default=None, description="Element HTML type attribute, if present."
    )
    form_id: str | None = Field(
        default=None,
        description="Enclosing form id or name attribute, if present.",
    )
    parent_group: str | None = Field(
        default=None,
        description="Nearest ancestor element's stable CSS selector, if present.",
    )
    classes: tuple[str, ...] = Field(
        default=(), description="CSS class tokens declared on the element."
    )
    text: str = Field(
        default="",
        description="Sanitized visible element text truncated to 200 characters.",
    )
    width: int | None = Field(
        default=None,
        ge=0,
        description="Integer HTML width attribute in pixels, if present.",
    )
    height: int | None = Field(
        default=None,
        ge=0,
        description="Integer HTML height attribute in pixels, if present.",
    )
    data_index: int | None = Field(
        default=None,
        ge=0,
        description=(
            "Integer index from data-index, data-tile, or data-idx, if present."
        ),
    )

    @field_validator("text")
    @classmethod
    def _clean_text(cls, value: str) -> str:
        return _sanitize_element_text(value)


class InputField(BaseModel):
    """Metadata describing a challenge answer input element."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    field_id: str = Field(
        description="Stable identifier derived from the input selector."
    )
    selector: str = Field(description="CSS selector targeting the input element.")
    placeholder: str | None = Field(
        default=None, description="Input placeholder attribute text, if present."
    )
    aria_label: str | None = Field(
        default=None, description="Input aria-label attribute text, if present."
    )
    label_text: str | None = Field(
        default=None, description="Associated label element text, if present."
    )
    max_length: int | None = Field(
        default=None, description="HTML maxlength attribute value, if present."
    )
    pattern: str | None = Field(
        default=None, description="HTML pattern attribute regex, if present."
    )
    filled: bool = Field(
        default=False,
        description=(
            "Whether the input currently holds a non-empty value "
            "(boolean only; never exposes the raw value)."
        ),
    )


class IframeInfo(BaseModel):
    """Summary metadata for an iframe present on the page."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    selector: str = Field(description="CSS selector targeting the iframe element.")
    name: str | None = Field(
        default=None, description="Iframe name attribute, if present."
    )
    src_domain: str | None = Field(
        default=None,
        description="Host name extracted from the iframe src (never a full URL).",
    )
    title: str | None = Field(
        default=None, description="Iframe title attribute, if present."
    )
    data_attrs: tuple[str, ...] = Field(
        default=(),
        description=(
            "Sorted, deduplicated data-* attribute names present on the iframe "
            "(attribute names only; never values)."
        ),
    )


class PageSnapshot(BaseModel):
    """Single-pass sanitized snapshot of the current browser page."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    url: str = Field(
        description="Page URL with query string, fragment, and userinfo stripped."
    )
    domain: str = Field(
        description="Lowercased hostname matching the URL hostname (empty if none)."
    )
    title: str = Field(description="Document title text.")
    mode: SessionMode = Field(
        description="Active SeleniumBase session mode at capture time."
    )
    dom_summary: str = Field(
        description="Truncated, sanitized summary of the page DOM."
    )
    iframes: tuple[IframeInfo, ...] = Field(
        default=(), description="Iframes detected on the page."
    )
    inputs: tuple[InputField, ...] = Field(
        default=(), description="Relevant input fields detected on the page."
    )
    images: tuple[PageElement, ...] = Field(
        default=(), description="Candidate image elements detected on the page."
    )
    buttons: tuple[PageElement, ...] = Field(
        default=(), description="Candidate button elements detected on the page."
    )
    audios: tuple[PageElement, ...] = Field(
        default=(), description="Candidate audio elements detected on the page."
    )
    controls: tuple[PageElement, ...] = Field(
        default=(), description="Candidate interactive controls detected on the page."
    )
    captured_at: float = Field(description="Timestamp when the snapshot was captured.")

    @field_validator("url")
    @classmethod
    def _clean_url(cls, value: str) -> str:
        return _strip_url_sensitive_parts(value)

    @field_validator("domain")
    @classmethod
    def _normalize_domain(cls, value: str) -> str:
        return value.lower()

    @model_validator(mode="after")
    def _check_domain_matches_url(self) -> PageSnapshot:
        expected = (urlsplit(self.url).hostname or "").lower()
        if self.domain != expected:
            raise ValueError(
                f"PageSnapshot domain {self.domain!r} does not match "
                f"URL hostname {expected!r}."
            )
        return self


class FieldAnswer(BaseModel):
    """Validated answer for a single challenge input field."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    value: str = Field(
        repr=False, description="Final value to type into the input field."
    )
    parts: tuple[str, ...] = Field(
        default=(),
        repr=False,
        description="Component answer parts before joining.",
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Model confidence score in the range [0.0, 1.0].",
    )


class VisionRequest(BaseModel):
    """Payload sent to a VisionProvider for a single challenge crop."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    image: bytes = Field(
        repr=False, description="Raw bytes of the cropped challenge image only."
    )
    mime: str = Field(description="MIME type of the cropped challenge image.")
    context_text: tuple[str, ...] = Field(
        default=(),
        description=(
            "Short form context strings (placeholder, aria-label, label); "
            "each at most 200 characters."
        ),
    )
    expected_fields: tuple[InputField, ...] = Field(
        default=(),
        description="Input fields the Vision provider is asked to fill.",
    )
    attempt: int = Field(
        default=1,
        ge=1,
        description=(
            "1-based solve attempt number within one verify() call; "
            "providers may use it to select a fallback model."
        ),
    )

    @field_validator("context_text")
    @classmethod
    def _validate_context_text_length(cls, items: tuple[str, ...]) -> tuple[str, ...]:
        for idx, item in enumerate(items):
            if len(item) > _MAX_CONTEXT_TEXT_LEN:
                raise ValueError(
                    f"context_text[{idx}] exceeds {_MAX_CONTEXT_TEXT_LEN} characters "
                    f"(got {len(item)})."
                )
        return items


class VisionResponse(BaseModel):
    """Structured response returned by a VisionProvider."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fields: dict[str, FieldAnswer] = Field(
        description="Mapping from InputField.field_id to its FieldAnswer."
    )
    refused: bool = Field(
        default=False,
        description="True when the model refused to answer due to uncertainty.",
    )
    model: str = Field(description="Model identifier that produced this response.")


class Budget(BaseModel):
    """Execution limits enforced by the orchestrator per verify() call."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    max_attempts: int = Field(
        default=3,
        ge=1,
        description="Maximum number of solve attempts per verify() call.",
    )
    max_total_seconds: float = Field(
        default=60.0,
        gt=0.0,
        description="Maximum total elapsed time in seconds.",
    )
    max_vision_calls: int = Field(
        default=4,
        ge=0,
        description="Maximum number of external Vision API calls.",
    )


class DebugArtifact(BaseModel):
    """Optional redacted debug payload attached to VerificationResult."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    screenshot_png: bytes | None = Field(
        default=None,
        repr=False,
        description="Optional redacted PNG screenshot bytes.",
    )
    size_bytes: int = Field(ge=0, description="Size of the artifact payload in bytes.")
    redacted: bool = Field(description="Whether sensitive input values were redacted.")
    url: str | None = Field(
        default=None,
        description=(
            "Sanitized page URL with query string, fragment, and userinfo removed."
        ),
    )
    masked_regions: int = Field(
        default=0,
        ge=0,
        description="Number of input bounding-box regions masked in the screenshot.",
    )
    truncated: bool = Field(
        default=False,
        description=(
            "True when the screenshot payload was compressed or dropped "
            "to fit max_bytes."
        ),
    )

    @field_validator("url")
    @classmethod
    def _clean_url(cls, value: str | None) -> str | None:
        return None if value is None else _strip_url_sensitive_parts(value)


class VerificationResult(BaseModel):
    """Typed result returned by StealthVerifier.verify()."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: Status = Field(description="Final status of the verification attempt.")
    challenge_type: ChallengeType = Field(
        description="Type of verification challenge detected."
    )
    plugin: str | None = Field(
        description="Name of the plugin that handled the challenge, if any."
    )
    attempts: int = Field(ge=0, description="Number of solve attempts performed.")
    elapsed_time: float = Field(
        ge=0.0, description="Total elapsed duration in seconds."
    )
    vision_calls: int = Field(
        ge=0, description="Number of external Vision API calls made."
    )
    sb_version: str = Field(description="Installed SeleniumBase version string.")
    session_mode: SessionMode | None = Field(
        description="Detected SeleniumBase session mode, or None if unreadable."
    )
    error_code: str | None = Field(
        description="Stable SV_-prefixed error code on failure, if any."
    )
    error_message: str | None = Field(
        description="Human-readable error message on failure, if any."
    )
    audit_id: str = Field(
        description="Unique identifier linking this result to its audit record."
    )
    debug_artifacts: DebugArtifact | None = Field(
        default=None,
        repr=False,
        description="Optional redacted debug artifacts when enabled by policy.",
    )


class ChallengeHint(BaseModel):
    """Caller-supplied selector hints to skip heuristic challenge detection."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    image_selector: str | None = Field(
        default=None,
        description="CSS selector for the challenge image or canvas element.",
    )
    input_selectors: tuple[str, ...] = Field(
        default=(),
        description="CSS selectors for the challenge answer input elements.",
    )
    submit_selector: str | None = Field(
        default=None,
        description="CSS selector for the form submit control.",
    )
    tile_selectors: tuple[str, ...] = Field(
        default=(),
        description=(
            "Ordered CSS selectors for clickable grid challenge tiles "
            "(1-based index order)."
        ),
    )
    slider_selector: str | None = Field(
        default=None,
        description="CSS selector for the draggable slider handle element.",
    )
    track_selector: str | None = Field(
        default=None,
        description="CSS selector for the slider track or piece element, if distinct.",
    )
    audio_selector: str | None = Field(
        default=None,
        description="CSS selector for the challenge audio element.",
    )
    challenge_type: ChallengeType | None = Field(
        default=None,
        description="Optional expected challenge type hint.",
    )


class ExternalAIPolicy(BaseModel):
    """Policy controlling outbound data sharing with external AI providers."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = Field(
        default=False,
        description="Allow sending cropped challenge images to external AI.",
    )
    provider: str | None = Field(
        default=None,
        description="Authorized external AI provider name (e.g. 'gemini').",
    )
    send: Literal["crop_only"] = Field(
        default="crop_only",
        description="Scope of image data permitted to leave the host.",
    )


class DebugPolicy(BaseModel):
    """Policy controlling debug screenshot capture and redaction."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = Field(
        default=False,
        description="Enable capture of debug artifacts.",
    )
    max_bytes: int = Field(
        default=200_000,
        ge=0,
        description="Maximum size in bytes allowed for debug artifacts.",
    )
    redact: bool = Field(
        default=True,
        description="Mask sensitive input values inside debug screenshots.",
    )


class Policy(BaseModel):
    """Policy configuration for verification runs (enforced if DEFAULT_DENY=True)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    allowed_domains: tuple[str, ...] = Field(
        default=(),
        description=(
            "Authorized hostnames or single-leading-wildcard '*.domain.tld' patterns."
        ),
    )
    plugins: dict[str, bool] = Field(
        default_factory=dict,
        description="Per-plugin explicit enable/disable permission flags.",
    )
    external_ai: ExternalAIPolicy = Field(
        default_factory=ExternalAIPolicy,
        description="Policy for sending crops to external AI providers.",
    )
    debug_artifacts: DebugPolicy = Field(
        default_factory=DebugPolicy,
        description="Policy for capturing redacted debug artifacts.",
    )
    allow_mode_switch: bool = Field(
        default=False,
        description="Allow the adapter to switch session mode (e.g. UC to CDP).",
    )
    answer_format: dict[str, str] = Field(
        default_factory=dict,
        description="Per-domain format string for joining multi-part answers.",
    )

    @field_validator("allowed_domains")
    @classmethod
    def _normalize_and_validate_domains(
        cls, entries: tuple[str, ...]
    ) -> tuple[str, ...]:
        return tuple(_validate_domain_pattern(entry) for entry in entries)
