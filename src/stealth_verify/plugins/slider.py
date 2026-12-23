"""Slider puzzle challenge plugin with lazy OpenCV gap detection."""

from __future__ import annotations

from collections.abc import Callable
from typing import ClassVar

from stealth_verify.contracts import (
    BasePlugin,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    IframeInfo,
    PageSnapshot,
    SolveContext,
)
from stealth_verify.contracts.errors import RetryableError, TerminalError
from stealth_verify.plugins._auto_select import find_slider

_CV_EXTRA_MISSING_MSG = (
    "SliderPlugin requires optional [cv] dependencies. "
    'Install with: pip install "stealth-verify[cv]"'
)

_SLIDER_IFRAME_DOMAINS: tuple[str, ...] = (
    "captcha-delivery.com",
    "geetest.com",
)
_SLIDER_IFRAME_MARKERS: tuple[str, ...] = (
    "datadome",
    "geetest",
    "slider-captcha",
    "captcha-slider",
    "puzzle-slider",
)
_SLIDER_TEXT_MARKERS: tuple[str, ...] = (
    "slide to verify",
    "drag the slider",
    "slide the puzzle",
    "drag to complete the puzzle",
)

_CONFIDENCE_HINT = 1.0
_CONFIDENCE_AUTO = 0.75
_CONFIDENCE_HEURISTIC = 0.55
_MIN_MATCH_SCORE = 0.3

OffsetCalculator = Callable[[bytes, bytes | None], int]


def _is_slider_iframe(iframe: IframeInfo) -> bool:
    """Return True when ``iframe`` matches conservative slider-challenge markers."""
    if iframe.src_domain:
        domain = iframe.src_domain.strip().lower().rstrip(".")
        if any(
            domain == host or domain.endswith(f".{host}")
            for host in _SLIDER_IFRAME_DOMAINS
        ):
            return True
    for raw in (iframe.selector, iframe.name, iframe.title):
        if raw is None:
            continue
        folded = raw.casefold()
        if any(marker in folded for marker in _SLIDER_IFRAME_MARKERS):
            return True
    return False


def _has_slider_text_marker(snap: PageSnapshot) -> bool:
    """Return True when title or DOM summary contains a slider-challenge prompt."""
    for raw in (snap.title, snap.dom_summary):
        if not raw:
            continue
        folded = raw.casefold()
        if any(marker in folded for marker in _SLIDER_TEXT_MARKERS):
            return True
    return False


def _has_slider_markers(snap: PageSnapshot, tracked_iframe: str | None) -> bool:
    """Return True when any slider iframe or text marker is still present."""
    if tracked_iframe is not None and any(
        iframe.selector == tracked_iframe for iframe in snap.iframes
    ):
        return True
    if any(_is_slider_iframe(iframe) for iframe in snap.iframes):
        return True
    return _has_slider_text_marker(snap)


def _cv_gap_offset(
    background_png: bytes,
    piece_png: bytes | None = None,
    *,
    min_score: float = _MIN_MATCH_SCORE,
) -> int:
    """Estimate horizontal slider gap offset via Canny + ``matchTemplate``.

    Imports ``cv2`` and ``numpy`` lazily inside this function so importing
    ``stealth_verify.plugins.slider`` never pulls in optional ``[cv]`` packages.
    """
    try:
        import cv2  # type: ignore[import-not-found]
        import numpy as np  # type: ignore[import-not-found]
    except ImportError as exc:
        raise TerminalError(_CV_EXTRA_MISSING_MSG, code="SV_EXTRA_MISSING") from exc

    bg_arr = np.frombuffer(background_png, dtype=np.uint8)
    bg_img = cv2.imdecode(bg_arr, cv2.IMREAD_GRAYSCALE)
    if bg_img is None or bg_img.size == 0:
        raise RetryableError(
            "Failed to decode slider background image.",
            code="SV_RETRYABLE",
        )
    bg_edges = cv2.Canny(bg_img, 100, 200)

    if piece_png is not None:
        piece_arr = np.frombuffer(piece_png, dtype=np.uint8)
        piece_img = cv2.imdecode(piece_arr, cv2.IMREAD_GRAYSCALE)
        if piece_img is None or piece_img.size == 0:
            raise RetryableError(
                "Failed to decode slider piece image.",
                code="SV_RETRYABLE",
            )
        piece_edges = cv2.Canny(piece_img, 100, 200)
        if (
            piece_edges.shape[0] > bg_edges.shape[0]
            or piece_edges.shape[1] > bg_edges.shape[1]
        ):
            raise RetryableError(
                "Slider piece image exceeds background dimensions.",
                code="SV_RETRYABLE",
            )
        result = cv2.matchTemplate(bg_edges, piece_edges, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if float(max_val) < min_score:
            raise RetryableError(
                "Slider gap match confidence is too low.",
                code="SV_RETRYABLE",
            )
        return int(max_loc[0])

    col_scores = np.sum(bg_edges, axis=0)
    if col_scores.size == 0 or float(np.max(col_scores)) <= 0.0:
        raise RetryableError(
            "Slider background image has insufficient edge signal.",
            code="SV_RETRYABLE",
        )
    return int(np.argmax(col_scores))


class SliderPlugin(BasePlugin):
    """Detects slider challenges and drags the handle by the computed gap offset.

    Runs locally with no external AI calls (``sends_to_external_ai = False``).
    Optional ``[cv]`` dependencies (``cv2``, ``numpy``) are imported only inside
    ``_cv_gap_offset()`` when no ``offset_calculator`` seam is supplied.
    """

    name: ClassVar[str] = "slider"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.SLIDER
    priority: ClassVar[int] = 45
    requires: ClassVar[frozenset[Capability]] = frozenset(
        {
            Capability.SCREENSHOT_ELEMENT,
            Capability.DRAG_OFFSET,
        }
    )
    sends_to_external_ai: ClassVar[bool] = False
    _last_solve_url: str | None = None

    def __init__(
        self,
        offset_calculator: OffsetCalculator | None = None,
    ) -> None:
        self._offset_calculator = offset_calculator

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        """Return a slider ``Detection`` from ``hint``, auto-select, or heuristics."""
        if hint is not None:
            if hint.challenge_type == ChallengeType.SLIDER:
                image_selector = hint.image_selector
                slider_selector: str | None = None
                track_selector: str | None = None
                if not image_selector or not hint.slider_selector:
                    found = find_slider(snap)
                    if found is not None:
                        auto_slider, auto_track, auto_image = found
                        if not hint.slider_selector:
                            slider_selector = auto_slider
                        if not hint.track_selector:
                            track_selector = auto_track
                        if not image_selector:
                            image_selector = auto_image
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.SLIDER,
                    confidence=_CONFIDENCE_HINT,
                    image_selector=image_selector,
                    submit_selector=hint.submit_selector,
                    slider_selector=slider_selector,
                    track_selector=track_selector,
                )
            if hint.challenge_type is not None:
                return None
            if hint.slider_selector and hint.image_selector:
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.SLIDER,
                    confidence=_CONFIDENCE_HINT,
                    image_selector=hint.image_selector,
                    submit_selector=hint.submit_selector,
                )
            return None

        found = find_slider(snap)
        if found is not None:
            auto_slider, auto_track, auto_image = found
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.SLIDER,
                confidence=_CONFIDENCE_AUTO,
                image_selector=auto_image,
                slider_selector=auto_slider,
                track_selector=auto_track,
            )

        matched_iframe = next(
            (iframe for iframe in snap.iframes if _is_slider_iframe(iframe)),
            None,
        )
        if matched_iframe is not None:
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.SLIDER,
                confidence=_CONFIDENCE_HEURISTIC,
                iframe_selector=matched_iframe.selector,
            )
        if _has_slider_text_marker(snap):
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.SLIDER,
                confidence=_CONFIDENCE_HEURISTIC,
            )
        return None

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        """Crop slider image(s), compute horizontal offset, and delegate drag."""
        self._last_solve_url = None
        hint = ctx.hint
        image_selector = (
            hint.image_selector.strip()
            if hint is not None and hint.image_selector and hint.image_selector.strip()
            else (det.image_selector.strip() if det.image_selector else "")
        )
        slider_selector = (
            hint.slider_selector.strip()
            if hint is not None
            and hint.slider_selector
            and hint.slider_selector.strip()
            else (det.slider_selector.strip() if det.slider_selector else "")
        )
        track_selector = (
            hint.track_selector.strip()
            if hint is not None and hint.track_selector and hint.track_selector.strip()
            else (det.track_selector.strip() if det.track_selector else None)
        )
        if not image_selector or not slider_selector:
            raise TerminalError(
                "SliderPlugin requires non-empty ChallengeHint.image_selector "
                "and ChallengeHint.slider_selector.",
                code="SV_CONFIG_INVALID",
            )

        bg_png = ctx.adapter.crop(image_selector)
        piece_png: bytes | None = None
        if track_selector:
            piece_png = ctx.adapter.crop(track_selector)

        if self._offset_calculator is not None:
            dx = self._offset_calculator(bg_png, piece_png)
        else:
            dx = _cv_gap_offset(bg_png, piece_png)

        ctx.adapter.drag_by_offset(slider_selector, dx, 0)
        self._last_solve_url = ctx.snapshot.url

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        """Return True only when slider markers/selectors vanish or URL advances."""
        before_url = self._last_solve_url
        self._last_solve_url = None
        fresh = ctx.adapter.snapshot()
        if _has_slider_markers(fresh, det.iframe_selector):
            return False
        if det.slider_selector is not None:
            if before_url and fresh.url and fresh.url != before_url:
                return True
            if fresh.url and ctx.snapshot.url and fresh.url != ctx.snapshot.url:
                return True
            fresh_elements = (*fresh.controls, *fresh.images, *fresh.buttons)
            fresh_selectors = {el.selector for el in fresh_elements}
            if det.slider_selector in fresh_selectors:
                return False
            if det.track_selector is not None and (
                det.track_selector in fresh_selectors
                or any(el.parent_group == det.track_selector for el in fresh_elements)
            ):
                return False
            return True
        if fresh.url and ctx.snapshot.url and fresh.url != ctx.snapshot.url:
            return True
        if _has_slider_markers(ctx.snapshot, det.iframe_selector):
            return True
        if det.iframe_selector is not None:
            return True
        return False


__all__ = ["OffsetCalculator", "SliderPlugin"]
