"""Upstream CAPTCHA widget plugin delegating solving to SeleniumBase capabilities.

Heuristic marker references (read-only citations, no upstream code copied):
- ``.reference/seleniumbase/seleniumbase/core/sb_cdp.py``
  - L2514-L2522 / L2643-L2690 (Incapsula / hCaptcha)
  - L2523-L2532 / L2613-L2641 (DataDome)
  - L2534-L2538 / L2692-L2738 (Friendly Captcha)
  - L2540-L2563 / L2565-L2611 (reCAPTCHA)
  - L2742-L2774 (``solve_captcha`` -> ``__click_captcha``)
- ``.reference/seleniumbase/seleniumbase/core/browser_launcher.py``
  - L1370-L1405, L1674, and L1915-L1934 (reCAPTCHA UC GUI paths)
- Upstream SeleniumBase ``v4.60.4`` contains no ``funcaptcha`` or ``arkose``
  handling anywhere under ``seleniumbase/``. FunCaptcha is therefore detected
  for classification and rejected with ``SV_CAP_MISSING`` before touching the
  adapter.

Only markers visible on the sanitized ``PageSnapshot`` are inspected here.
``data_attrs`` and ``dom_summary`` are treated as supporting signals only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from stealth_verify.contracts import (
    BasePlugin,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    IframeInfo,
    InputField,
    PageSnapshot,
    SolveContext,
)
from stealth_verify.contracts.errors import CapabilityMissingError
from stealth_verify.plugins.turnstile import SOLVE_CHAIN

_FUNCAPTCHA_UNSUPPORTED_MSG = (
    "FunCaptcha (Arkose Labs) solving is not supported by upstream SeleniumBase."
)
_NO_CAPTCHA_CAP_MSG = (
    "No captcha capability (captcha.auto/gui_click/gui_keyboard) available"
)

_CONFIDENCE_HINT = 1.0
_CONFIDENCE_IFRAME = 0.95
_CONFIDENCE_TOKEN_INPUT = 0.9
_CONFIDENCE_CONTROL = 0.8


@dataclass(frozen=True)
class _ProviderSpec:
    """Pure-data marker specification for an upstream CAPTCHA provider."""

    challenge_type: ChallengeType
    iframe_hosts: tuple[str, ...]
    corroborated_hosts: tuple[str, ...] = ()
    iframe_title_markers: tuple[str, ...] = ()
    iframe_data_attr_markers: tuple[str, ...] = ()
    token_markers: tuple[str, ...] = ()
    control_classes: tuple[str, ...] = ()
    dom_markers: tuple[str, ...] = ()


# Order defines tie-breaking. FunCaptcha is listed first and checked ahead of
# all other providers so it wins whenever any of its markers are present.
_PROVIDERS: tuple[_ProviderSpec, ...] = (
    _ProviderSpec(
        challenge_type=ChallengeType.FUNCAPTCHA,
        iframe_hosts=("arkoselabs.com", "funcaptcha.com"),
        token_markers=("fc-token", "funcaptcha-token"),
        control_classes=("funcaptcha",),
        dom_markers=("funcaptcha", "arkoselabs"),
    ),
    _ProviderSpec(
        challenge_type=ChallengeType.RECAPTCHA,
        iframe_hosts=("recaptcha.net",),
        corroborated_hosts=("google.com", "gstatic.com"),
        iframe_title_markers=("recaptcha",),
        iframe_data_attr_markers=("data-recaptcha-",),
        token_markers=("g-recaptcha-response",),
        control_classes=("g-recaptcha",),
        dom_markers=("recaptcha",),
    ),
    _ProviderSpec(
        challenge_type=ChallengeType.HCAPTCHA,
        iframe_hosts=("hcaptcha.com",),
        iframe_data_attr_markers=("data-hcaptcha-widget-id",),
        token_markers=("h-captcha-response",),
        control_classes=("h-captcha",),
        dom_markers=("hcaptcha",),
    ),
    _ProviderSpec(
        challenge_type=ChallengeType.DATADOME,
        iframe_hosts=("captcha-delivery.com",),
        dom_markers=("datadome",),
    ),
    _ProviderSpec(
        challenge_type=ChallengeType.FRIENDLY_CAPTCHA,
        iframe_hosts=("friendlycaptcha.com", "friendlycaptcha.eu"),
        iframe_data_attr_markers=("data--frc-frame-id",),
        token_markers=("frc-captcha-solution",),
        control_classes=("frc-captcha",),
        dom_markers=("friendlycaptcha", "frc-captcha"),
    ),
)

_PROVIDERS_BY_TYPE: dict[ChallengeType, _ProviderSpec] = {
    spec.challenge_type: spec for spec in _PROVIDERS
}
_SUPPORTED_TYPES: frozenset[ChallengeType] = frozenset(_PROVIDERS_BY_TYPE)


def _host_matches(src_domain: str | None, host: str) -> bool:
    """Return True when ``src_domain`` equals ``host`` or is a subdomain of it."""
    if not src_domain:
        return False
    domain = src_domain.strip().lower().rstrip(".")
    return domain == host or domain.endswith(f".{host}")


def _matches_token(field: InputField, spec: _ProviderSpec) -> bool:
    """Return True when an input field matches a provider token marker."""
    if not spec.token_markers:
        return False
    field_id = field.field_id.lower()
    selector = field.selector.lower()
    return any(
        marker in field_id or marker in selector for marker in spec.token_markers
    )


def _matches_control(snap: PageSnapshot, spec: _ProviderSpec) -> bool:
    """Return True when any control element declares a provider widget class."""
    if not spec.control_classes:
        return False
    return any(
        cls.lower() in spec.control_classes
        for ctrl in snap.controls
        for cls in ctrl.classes
    )


def _iframe_title_matches(iframe: IframeInfo, spec: _ProviderSpec) -> bool:
    """Return True when ``iframe.title`` contains a provider title marker."""
    if not iframe.title or not spec.iframe_title_markers:
        return False
    title = iframe.title.casefold()
    return any(marker in title for marker in spec.iframe_title_markers)


def _supporting_iframe_selector(snap: PageSnapshot, spec: _ProviderSpec) -> str | None:
    """Return the first iframe selector carrying a supporting ``data-*`` attr."""
    if not spec.iframe_data_attr_markers:
        return None
    for iframe in snap.iframes:
        if any(
            attr.lower().startswith(marker)
            for attr in iframe.data_attrs
            for marker in spec.iframe_data_attr_markers
        ):
            return iframe.selector
    return None


def _match_iframe(
    snap: PageSnapshot,
    spec: _ProviderSpec,
    *,
    has_token: bool,
    has_control: bool,
) -> IframeInfo | None:
    """Return the first iframe matching direct or corroborated provider hosts."""
    for iframe in snap.iframes:
        if any(_host_matches(iframe.src_domain, host) for host in spec.iframe_hosts):
            return iframe
        if any(
            _host_matches(iframe.src_domain, host) for host in spec.corroborated_hosts
        ) and (_iframe_title_matches(iframe, spec) or has_token or has_control):
            return iframe
    return None


def _detect_provider(
    plugin_name: str,
    snap: PageSnapshot,
    spec: _ProviderSpec,
) -> Detection | None:
    """Run iframe/token/control heuristics for a single provider spec."""
    matched_inputs = tuple(
        field for field in snap.inputs if _matches_token(field, spec)
    )
    has_control = _matches_control(snap, spec)
    matched_iframe = _match_iframe(
        snap,
        spec,
        has_token=bool(matched_inputs),
        has_control=has_control,
    )

    if matched_iframe is not None:
        return Detection(
            plugin=plugin_name,
            challenge_type=spec.challenge_type,
            confidence=_CONFIDENCE_IFRAME,
            iframe_selector=matched_iframe.selector,
            inputs=matched_inputs,
        )

    if matched_inputs:
        return Detection(
            plugin=plugin_name,
            challenge_type=spec.challenge_type,
            confidence=_CONFIDENCE_TOKEN_INPUT,
            iframe_selector=_supporting_iframe_selector(snap, spec),
            inputs=matched_inputs,
        )

    if has_control:
        return Detection(
            plugin=plugin_name,
            challenge_type=spec.challenge_type,
            confidence=_CONFIDENCE_CONTROL,
            iframe_selector=_supporting_iframe_selector(snap, spec),
            inputs=matched_inputs,
        )

    return None


class UpstreamCaptchaPlugin(BasePlugin):
    """Detects upstream CAPTCHA widgets and delegates solving via ``SOLVE_CHAIN``.

    Supports reCAPTCHA, hCaptcha/Incapsula, DataDome, and Friendly Captcha.
    FunCaptcha (Arkose Labs) is detected for classification and rejected inside
    :meth:`solve` with ``CapabilityMissingError(SV_CAP_MISSING)`` because
    upstream SeleniumBase provides no solver for it.
    """

    name: ClassVar[str] = "upstream_captcha"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.UNKNOWN
    priority: ClassVar[int] = 90
    requires: ClassVar[frozenset[Capability]] = frozenset()
    sends_to_external_ai: ClassVar[bool] = False

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        """Return a provider ``Detection`` from ``hint`` or snapshot heuristics."""
        if hint is not None and hint.challenge_type is not None:
            if hint.challenge_type in _SUPPORTED_TYPES:
                return Detection(
                    plugin=self.name,
                    challenge_type=hint.challenge_type,
                    confidence=_CONFIDENCE_HINT,
                )
            return None

        funcaptcha_spec = _PROVIDERS_BY_TYPE[ChallengeType.FUNCAPTCHA]
        funcaptcha_det = _detect_provider(self.name, snap, funcaptcha_spec)
        if funcaptcha_det is not None:
            return funcaptcha_det

        best: Detection | None = None
        for spec in _PROVIDERS:
            if spec.challenge_type == ChallengeType.FUNCAPTCHA:
                continue
            det = _detect_provider(self.name, snap, spec)
            if det is not None and (best is None or det.confidence > best.confidence):
                best = det
        return best

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        """Run the first supported ``SOLVE_CHAIN`` capability; reject FunCaptcha."""
        if det.challenge_type == ChallengeType.FUNCAPTCHA:
            raise CapabilityMissingError(
                _FUNCAPTCHA_UNSUPPORTED_MSG,
                code="SV_CAP_MISSING",
            )
        caps = ctx.adapter.capabilities()
        for cap in SOLVE_CHAIN:
            if cap in caps:
                ctx.adapter.run(cap)
                return
        raise CapabilityMissingError(
            _NO_CAPTCHA_CAP_MSG,
            code="SV_CAP_MISSING",
        )

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        """Return True when the token field is filled or provider markers vanish."""
        if det.challenge_type == ChallengeType.FUNCAPTCHA:
            return False
        spec = _PROVIDERS_BY_TYPE.get(det.challenge_type)
        if spec is None:
            return False
        snap = ctx.snapshot
        if any(_matches_token(field, spec) and field.filled for field in snap.inputs):
            return True
        has_token = any(_matches_token(field, spec) for field in snap.inputs)
        has_control = _matches_control(snap, spec)
        if (
            _match_iframe(snap, spec, has_token=has_token, has_control=has_control)
            is not None
        ):
            return False
        if has_token:
            return False
        if det.iframe_selector is not None and any(
            iframe.selector == det.iframe_selector for iframe in snap.iframes
        ):
            return False
        if det.inputs:
            tracked_selectors = {field.selector for field in det.inputs}
            if any(field.selector in tracked_selectors for field in snap.inputs):
                return False
        return True


__all__ = ["UpstreamCaptchaPlugin"]
