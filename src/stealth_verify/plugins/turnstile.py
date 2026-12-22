"""Turnstile challenge plugin delegating solving to SeleniumBase capabilities.

Heuristic marker reference (read-only citation, no upstream code copied):
- ``.reference/seleniumbase/seleniumbase/core/sb_cdp.py`` L2496-L2512
  (``_on_a_cf_turnstile_page``)
- ``.reference/seleniumbase/seleniumbase/core/browser_launcher.py`` L1353-L1367
  (``_on_a_cf_turnstile_page``)

Only markers visible on the sanitized ``PageSnapshot`` are checked here
(iframe ``src_domain``, input ``field_id``/``selector``, and document title).
"""

from __future__ import annotations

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

SOLVE_CHAIN: tuple[Capability, ...] = (
    Capability.CAPTCHA_AUTO,
    Capability.CAPTCHA_GUI_CLICK,
    Capability.CAPTCHA_GUI_KEYBOARD,
)

_TOKEN_MARKER = "cf-turnstile-response"
_IFRAME_DOMAIN = "challenges.cloudflare.com"
_INTERSTITIAL_TITLES: frozenset[str] = frozenset(
    {
        "just a moment...",
        "attention required! | cloudflare",
    }
)

_CONFIDENCE_HINT = 1.0
_CONFIDENCE_IFRAME = 0.95
_CONFIDENCE_TOKEN_INPUT = 0.9
_CONFIDENCE_TITLE = 0.6


def _is_turnstile_iframe(iframe: IframeInfo) -> bool:
    """Return True when ``iframe.src_domain`` matches the Turnstile host."""
    if not iframe.src_domain:
        return False
    domain = iframe.src_domain.strip().lower().rstrip(".")
    return domain == _IFRAME_DOMAIN or domain.endswith(f".{_IFRAME_DOMAIN}")


def _is_token_input(field: InputField) -> bool:
    """Return True when an input field references the Turnstile token marker."""
    return (
        _TOKEN_MARKER in field.field_id.lower()
        or _TOKEN_MARKER in field.selector.lower()
    )


def _is_interstitial_title(title: str) -> bool:
    """Return True when ``title`` matches a known interstitial page title."""
    return title.strip().casefold() in _INTERSTITIAL_TITLES


class TurnstilePlugin(BasePlugin):
    """Detects Turnstile challenges and delegates solving via adapter capabilities.

    ``requires`` is intentionally empty so sessions supporting either CDP
    (``captcha.auto``) or UC (``captcha.gui_click`` / ``captcha.gui_keyboard``)
    qualify for capability gating inside :meth:`solve`.
    """

    name: ClassVar[str] = "turnstile"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.TURNSTILE
    priority: ClassVar[int] = 100
    requires: ClassVar[frozenset[Capability]] = frozenset()
    sends_to_external_ai: ClassVar[bool] = False

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        """Return a Turnstile ``Detection`` from ``hint`` or snapshot heuristics."""
        if hint is not None and hint.challenge_type is not None:
            if hint.challenge_type == ChallengeType.TURNSTILE:
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.TURNSTILE,
                    confidence=_CONFIDENCE_HINT,
                )
            return None

        matched_iframe = next(
            (iframe for iframe in snap.iframes if _is_turnstile_iframe(iframe)),
            None,
        )
        matched_inputs = tuple(field for field in snap.inputs if _is_token_input(field))

        if matched_iframe is not None:
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.TURNSTILE,
                confidence=_CONFIDENCE_IFRAME,
                iframe_selector=matched_iframe.selector,
                inputs=matched_inputs,
            )

        if matched_inputs:
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.TURNSTILE,
                confidence=_CONFIDENCE_TOKEN_INPUT,
                inputs=matched_inputs,
            )

        if _is_interstitial_title(snap.title):
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.TURNSTILE,
                confidence=_CONFIDENCE_TITLE,
            )

        return None

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        """Run the first supported captcha capability in ``SOLVE_CHAIN`` once."""
        caps = ctx.adapter.capabilities()
        for cap in SOLVE_CHAIN:
            if cap in caps:
                ctx.adapter.run(cap)
                return
        raise CapabilityMissingError(
            "No captcha capability (captcha.auto/gui_click/gui_keyboard) available",
            code="SV_CAP_MISSING",
        )

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        """Return True when the token input is filled or Turnstile markers vanish."""
        snap = ctx.snapshot
        if _is_interstitial_title(snap.title):
            return False
        if any(_is_token_input(field) and field.filled for field in snap.inputs):
            return True
        if any(_is_turnstile_iframe(iframe) for iframe in snap.iframes):
            return False
        if any(_is_token_input(field) for field in snap.inputs):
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


__all__ = ["SOLVE_CHAIN", "TurnstilePlugin"]
