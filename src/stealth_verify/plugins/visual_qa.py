"""Visual Q&A challenge plugin backed by an injected VisionProvider."""

from __future__ import annotations

from typing import ClassVar

from stealth_verify.contracts import (
    BasePlugin,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    InputField,
    PageSnapshot,
    SolveContext,
    VisionRequest,
)
from stealth_verify.contracts.errors import RetryableError, TerminalError
from stealth_verify.plugins._auto_select import (
    find_answer_inputs,
    find_audio,
    find_challenge_image,
    find_submit_button,
    has_grid_challenge,
    has_provider_widget,
    has_slider_challenge,
)
from stealth_verify.plugins._text import sanitize_context

_HEURISTIC_KEYWORDS: tuple[str, ...] = (
    "captcha",
    "security",
    "verification",
    "doğrulama",
    "güvenlik",
)

_CONFIDENCE_HINT = 1.0
_CONFIDENCE_AUTO = 0.75
_CONFIDENCE_HEURISTIC = 0.6


def _match_hinted_inputs(
    inputs: tuple[InputField, ...], selectors: tuple[str, ...]
) -> tuple[InputField, ...]:
    """Return inputs matching ``selectors`` by CSS selector or ``#field_id``."""
    matched: list[InputField] = []
    seen: set[tuple[str, str]] = set()
    for sel in selectors:
        for field in inputs:
            key = (field.field_id, field.selector)
            if key in seen:
                continue
            if field.selector == sel or f"#{field.field_id}" == sel:
                seen.add(key)
                matched.append(field)
    return tuple(matched)


def _matches_heuristic(field: InputField) -> bool:
    """Return True when any visible input metadata contains a challenge keyword."""
    for value in (
        field.field_id,
        field.placeholder,
        field.aria_label,
        field.label_text,
    ):
        if value is None:
            continue
        folded = value.casefold().replace("i\u0307", "i")
        if any(keyword in folded for keyword in _HEURISTIC_KEYWORDS):
            return True
    return False


def _collect_context(inputs: tuple[InputField, ...]) -> tuple[str, ...]:
    """Collect de-duplicated, ordered, sanitized form labels from ``inputs`` only."""
    items: list[str] = []
    seen: set[str] = set()
    for field in inputs:
        for raw in (field.placeholder, field.aria_label, field.label_text):
            cleaned = sanitize_context(raw)
            if cleaned is not None and cleaned not in seen:
                seen.add(cleaned)
                items.append(cleaned)
    return tuple(items)


def _format_answer(
    answer_format: str | None, parts: tuple[str, ...], value: str
) -> str:
    """Format a field answer using ``answer_format`` or join ``parts``."""
    parts_joined = "".join(parts) if parts else value
    if answer_format:
        try:
            return answer_format.format(*parts, value=value, parts_joined=parts_joined)
        except (AttributeError, IndexError, KeyError, ValueError):
            raise TerminalError(
                "Invalid answer_format for VisualQAPlugin.",
                code="SV_CONFIG_INVALID",
            ) from None
    return parts_joined


class VisualQAPlugin(BasePlugin):
    """Detects visual Q&A challenges and solves them via an injected VisionProvider.

    ``PageSnapshot`` carries no ``img``, ``canvas``, or ``button`` metadata, so
    hint-less heuristic detection can match only answer inputs and cannot pair an
    image or submit selector automatically. Callers must supply
    ``ChallengeHint.image_selector`` and ``ChallengeHint.submit_selector`` for
    solving (see the open user question in ``.agents/memory/ledger.md``).
    """

    name: ClassVar[str] = "visual_qa"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.VISUAL_QA
    priority: ClassVar[int] = 50
    requires: ClassVar[frozenset[Capability]] = frozenset(
        {
            Capability.SCREENSHOT_ELEMENT,
            Capability.TYPE_HUMAN,
            Capability.CLICK_PLAIN,
        }
    )
    sends_to_external_ai: ClassVar[bool] = True
    _last_solve_url: str | None = None

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        """Return a Visual Q&A ``Detection`` via hint, auto-select, or heuristics."""
        if hint is not None:
            if hint.challenge_type not in (None, ChallengeType.VISUAL_QA):
                return None
            if hint.image_selector or hint.input_selectors:
                matched = _match_hinted_inputs(snap.inputs, hint.input_selectors)
                if not matched:
                    return None
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.VISUAL_QA,
                    confidence=_CONFIDENCE_HINT,
                    image_selector=hint.image_selector,
                    submit_selector=hint.submit_selector,
                    inputs=matched,
                )

        if (
            has_provider_widget(snap)
            or find_audio(snap) is not None
            or has_grid_challenge(snap)
            or has_slider_challenge(snap)
        ):
            return None

        image = find_challenge_image(snap)
        if image is not None:
            auto_inputs = find_answer_inputs(snap, anchor=image)
            if auto_inputs:
                submit = find_submit_button(snap, anchor=image, inputs=auto_inputs)
                if submit is not None:
                    return Detection(
                        plugin=self.name,
                        challenge_type=ChallengeType.VISUAL_QA,
                        confidence=_CONFIDENCE_AUTO,
                        image_selector=image.selector,
                        submit_selector=submit.selector,
                        inputs=auto_inputs,
                    )

        if not snap.images and not snap.buttons:
            matched = tuple(field for field in snap.inputs if _matches_heuristic(field))
            if matched:
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.VISUAL_QA,
                    confidence=_CONFIDENCE_HEURISTIC,
                    image_selector=None,
                    submit_selector=None,
                    inputs=matched,
                )
        return None

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        """Crop the challenge element, query VisionProvider, type, and submit."""
        self._last_solve_url = None
        if ctx.vision is None:
            raise TerminalError(
                "VisualQAPlugin requires an injected VisionProvider.",
                code="SV_CONFIG_INVALID",
            )

        image_selector = (
            ctx.hint.image_selector
            if ctx.hint is not None and ctx.hint.image_selector
            else det.image_selector
        )
        if not image_selector:
            raise TerminalError(
                "Missing ChallengeHint.image_selector for VisualQAPlugin.",
                code="SV_CONFIG_INVALID",
            )

        submit_selector = (
            ctx.hint.submit_selector
            if ctx.hint is not None and ctx.hint.submit_selector
            else det.submit_selector
        )
        if not submit_selector:
            raise TerminalError(
                "Missing ChallengeHint.submit_selector for VisualQAPlugin.",
                code="SV_CONFIG_INVALID",
            )

        image = ctx.adapter.crop(image_selector)
        req = VisionRequest(
            image=image,
            mime="image/png",
            context_text=_collect_context(det.inputs),
            expected_fields=det.inputs,
            attempt=ctx.attempt,
        )
        resp = ctx.vision.analyze(req)

        if resp.refused:
            raise RetryableError(
                "Vision provider refused to answer the challenge.",
                code="SV_VISION_LOW_CONFIDENCE",
            )

        missing = [
            field.field_id for field in det.inputs if field.field_id not in resp.fields
        ]
        if missing:
            raise RetryableError(
                "Vision response is missing expected challenge field(s).",
                code="SV_VISION_LOW_CONFIDENCE",
            )

        formatted = [
            (
                field.selector,
                _format_answer(
                    ctx.answer_format,
                    resp.fields[field.field_id].parts,
                    resp.fields[field.field_id].value,
                ),
            )
            for field in det.inputs
        ]

        for selector, answer in formatted:
            ctx.adapter.type_text(selector, answer)
        ctx.adapter.click(submit_selector)
        self._last_solve_url = ctx.snapshot.url

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        """Return True only on concrete clearance in ``ctx.snapshot``."""
        before_url = self._last_solve_url
        self._last_solve_url = None
        if ctx.hint is not None:
            if not det.inputs:
                return False
            tracked_selectors = {field.selector for field in det.inputs}
            tracked_ids = {field.field_id for field in det.inputs}
            return not any(
                field.selector in tracked_selectors or field.field_id in tracked_ids
                for field in ctx.snapshot.inputs
            )

        if not det.inputs and not det.image_selector:
            return False
        if before_url and ctx.snapshot.url and ctx.snapshot.url != before_url:
            return True
        image_present = det.image_selector is not None and any(
            img.selector == det.image_selector for img in ctx.snapshot.images
        )
        tracked_selectors = {field.selector for field in det.inputs}
        tracked_ids = {field.field_id for field in det.inputs}
        inputs_present = bool(det.inputs) and any(
            field.selector in tracked_selectors or field.field_id in tracked_ids
            for field in ctx.snapshot.inputs
        )
        return not image_present and not inputs_present


__all__ = ["VisualQAPlugin"]
