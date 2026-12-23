"""Grid image-selection challenge plugin backed by an injected VisionProvider."""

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
    VisionRequest,
)
from stealth_verify.contracts.errors import RetryableError, TerminalError
from stealth_verify.plugins._auto_select import find_grid
from stealth_verify.plugins._text import sanitize_context

_TILES_FIELD_ID = "tiles"
_TILES_PATTERN = r"^[1-9][0-9]*(,[1-9][0-9]*)*$"

_GRID_IFRAME_DOMAINS: tuple[str, ...] = (
    "hcaptcha.com",
    "recaptcha.net",
)
_GRID_IFRAME_MARKERS: tuple[str, ...] = (
    "hcaptcha",
    "recaptcha",
    "grid-captcha",
    "captcha-grid",
    "tile-grid",
)
_GRID_TEXT_MARKERS: tuple[str, ...] = (
    "select all images",
    "select all squares",
    "select all tiles",
    "click each image containing",
)

_CONFIDENCE_HINT = 1.0
_CONFIDENCE_AUTO = 0.75
_CONFIDENCE_HEURISTIC = 0.55


def _is_grid_iframe(iframe: IframeInfo) -> bool:
    """Return True when ``iframe`` matches conservative grid-challenge markers."""
    if iframe.src_domain:
        domain = iframe.src_domain.strip().lower().rstrip(".")
        if any(
            domain == host or domain.endswith(f".{host}")
            for host in _GRID_IFRAME_DOMAINS
        ):
            return True
    for raw in (iframe.selector, iframe.name, iframe.title):
        if raw is None:
            continue
        folded = raw.casefold()
        if any(marker in folded for marker in _GRID_IFRAME_MARKERS):
            return True
    return False


def _has_grid_text_marker(snap: PageSnapshot) -> bool:
    """Return True when title or DOM summary contains a grid-challenge prompt."""
    for raw in (snap.title, snap.dom_summary):
        if not raw:
            continue
        folded = raw.casefold()
        if any(marker in folded for marker in _GRID_TEXT_MARKERS):
            return True
    return False


def _has_grid_markers(snap: PageSnapshot, tracked_iframe: str | None) -> bool:
    """Return True when any grid iframe or text marker is still present."""
    if tracked_iframe is not None and any(
        iframe.selector == tracked_iframe for iframe in snap.iframes
    ):
        return True
    if any(_is_grid_iframe(iframe) for iframe in snap.iframes):
        return True
    return _has_grid_text_marker(snap)


def _parse_tile_indexes(raw: str, tile_count: int) -> tuple[int, ...]:
    """Parse and validate 1-based comma-separated tile indexes in ``1..tile_count``."""
    stripped = raw.strip()
    if not stripped:
        raise RetryableError(
            "Grid answer is empty.",
            code="SV_VISION_LOW_CONFIDENCE",
        )
    indexes: list[int] = []
    seen: set[int] = set()
    for token in stripped.split(","):
        item = token.strip()
        if not item.isascii() or not item.isdigit():
            raise RetryableError(
                "Grid answer contains a non-integer tile index.",
                code="SV_VISION_LOW_CONFIDENCE",
            )
        idx = int(item)
        if idx < 1 or idx > tile_count:
            raise RetryableError(
                "Grid answer contains an out-of-range tile index.",
                code="SV_VISION_LOW_CONFIDENCE",
            )
        if idx not in seen:
            seen.add(idx)
            indexes.append(idx)
    if not indexes:
        raise RetryableError(
            "Grid answer selected no tiles.",
            code="SV_VISION_LOW_CONFIDENCE",
        )
    return tuple(indexes)


class GridPlugin(BasePlugin):
    """Detects grid challenges and clicks Vision-selected tiles in order.

    ``priority`` is ``40`` — deliberately below ``turnstile`` (``100``) and
    ``visual_qa`` (``50``) so Turnstile and Visual Q&A win any heuristic
    collisions.

    Tile selectors are read from ``ctx.hint.tile_selectors`` because
    ``Detection`` does not carry tile metadata.
    """

    name: ClassVar[str] = "grid"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.GRID
    priority: ClassVar[int] = 40
    requires: ClassVar[frozenset[Capability]] = frozenset(
        {
            Capability.SCREENSHOT_ELEMENT,
            Capability.CLICK_PLAIN,
        }
    )
    sends_to_external_ai: ClassVar[bool] = True
    _last_solve_url: str | None = None

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        """Return a grid ``Detection`` from ``hint``, auto-select, or heuristics."""
        if hint is not None:
            if hint.challenge_type == ChallengeType.GRID:
                image_selector = hint.image_selector
                submit_selector = hint.submit_selector
                tile_selectors: tuple[str, ...] = ()
                if not image_selector or not hint.tile_selectors:
                    found = find_grid(snap)
                    if found is not None:
                        auto_tiles, auto_image, auto_submit = found
                        if not hint.tile_selectors:
                            tile_selectors = auto_tiles
                        if not image_selector:
                            image_selector = auto_image
                        if not submit_selector:
                            submit_selector = auto_submit
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.GRID,
                    confidence=_CONFIDENCE_HINT,
                    image_selector=image_selector,
                    submit_selector=submit_selector,
                    tile_selectors=tile_selectors,
                )
            if hint.challenge_type is not None:
                return None
            if hint.image_selector and hint.tile_selectors:
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.GRID,
                    confidence=_CONFIDENCE_HINT,
                    image_selector=hint.image_selector,
                    submit_selector=hint.submit_selector,
                )
            return None

        found = find_grid(snap)
        if found is not None:
            auto_tiles, auto_image, auto_submit = found
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.GRID,
                confidence=_CONFIDENCE_AUTO,
                image_selector=auto_image,
                submit_selector=auto_submit,
                tile_selectors=auto_tiles,
            )

        matched_iframe = next(
            (iframe for iframe in snap.iframes if _is_grid_iframe(iframe)),
            None,
        )
        if matched_iframe is not None:
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.GRID,
                confidence=_CONFIDENCE_HEURISTIC,
                iframe_selector=matched_iframe.selector,
            )
        if _has_grid_text_marker(snap):
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.GRID,
                confidence=_CONFIDENCE_HEURISTIC,
            )
        return None

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        """Crop the grid, ask Vision for 1-based tile indexes, and click them."""
        self._last_solve_url = None
        if ctx.vision is None:
            raise TerminalError(
                "GridPlugin requires an injected VisionProvider.",
                code="SV_CONFIG_INVALID",
            )

        hint = ctx.hint
        image_selector = (
            hint.image_selector.strip()
            if hint is not None and hint.image_selector and hint.image_selector.strip()
            else (det.image_selector.strip() if det.image_selector else "")
        )
        tile_selectors = (
            hint.tile_selectors
            if hint is not None and hint.tile_selectors
            else det.tile_selectors
        )
        submit_selector = (
            hint.submit_selector.strip()
            if hint is not None
            and hint.submit_selector
            and hint.submit_selector.strip()
            else (det.submit_selector.strip() if det.submit_selector else None)
        )
        if (
            not image_selector
            or not tile_selectors
            or any(not selector.strip() for selector in tile_selectors)
        ):
            raise TerminalError(
                "GridPlugin requires ChallengeHint.image_selector and "
                "non-empty ChallengeHint.tile_selectors.",
                code="SV_CONFIG_INVALID",
            )

        tile_count = len(tile_selectors)
        png = ctx.adapter.crop(image_selector)

        label_text = sanitize_context(
            f"Select matching tiles as 1-based comma-separated indexes "
            f"(1-{tile_count})."
        )
        context_item = sanitize_context(
            f"Grid contains {tile_count} tiles numbered 1 to {tile_count} "
            "in row-major order. Return only 1-based comma-separated indexes."
        )
        tiles_field = InputField(
            field_id=_TILES_FIELD_ID,
            selector=image_selector,
            label_text=label_text,
            pattern=_TILES_PATTERN,
        )
        req = VisionRequest(
            image=png,
            mime="image/png",
            context_text=(context_item,) if context_item is not None else (),
            expected_fields=(tiles_field,),
            attempt=ctx.attempt,
        )
        resp = ctx.vision.analyze(req)

        if resp.refused:
            raise RetryableError(
                "Vision provider refused to answer the grid challenge.",
                code="SV_VISION_LOW_CONFIDENCE",
            )

        answer = resp.fields.get(_TILES_FIELD_ID)
        if answer is None:
            raise RetryableError(
                "Vision response is missing the expected 'tiles' field.",
                code="SV_VISION_LOW_CONFIDENCE",
            )

        indexes = _parse_tile_indexes(answer.value, tile_count)
        for idx in indexes:
            ctx.adapter.click(tile_selectors[idx - 1])
        if submit_selector:
            ctx.adapter.click(submit_selector)
        self._last_solve_url = ctx.snapshot.url

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        """Return True only when grid markers/selectors vanish or the URL advances.

        Fetches a fresh snapshot via ``ctx.adapter.snapshot()``. Requires
        concrete evidence relative to ``ctx.snapshot``, ``det.iframe_selector``,
        or auto-discovered selectors; absence of error alone returns ``False``.
        """
        before_url = self._last_solve_url
        self._last_solve_url = None
        fresh = ctx.adapter.snapshot()
        if _has_grid_markers(fresh, det.iframe_selector):
            return False
        if det.tile_selectors:
            if before_url and fresh.url and fresh.url != before_url:
                return True
            if fresh.url and ctx.snapshot.url and fresh.url != ctx.snapshot.url:
                return True
            fresh_elements = (*fresh.images, *fresh.buttons, *fresh.controls)
            fresh_selectors = {el.selector for el in fresh_elements}
            if any(sel in fresh_selectors for sel in det.tile_selectors):
                return False
            if det.image_selector is not None and (
                det.image_selector in fresh_selectors
                or any(el.parent_group == det.image_selector for el in fresh_elements)
            ):
                return False
            return True
        if fresh.url and ctx.snapshot.url and fresh.url != ctx.snapshot.url:
            return True
        if _has_grid_markers(ctx.snapshot, det.iframe_selector):
            return True
        if det.iframe_selector is not None:
            return True
        return False


__all__ = ["GridPlugin"]
