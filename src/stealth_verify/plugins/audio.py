"""Audio verification challenge plugin backed by an injected AudioProvider."""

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
from stealth_verify.contracts.errors import RetryableError, TerminalError
from stealth_verify.plugins._auto_select import (
    find_audio,
    find_submit_button,
    has_provider_widget,
)

_AUDIO_IFRAME_MARKERS: tuple[str, ...] = (
    "audio-captcha",
    "captcha-audio",
    "rc-audiochallenge",
)
_AUDIO_TEXT_MARKERS: tuple[str, ...] = (
    "enter the numbers you hear",
    "type the words you hear",
    "audio challenge",
    "play the audio",
)

_CONFIDENCE_HINT = 1.0
_CONFIDENCE_AUTO = 0.75
_CONFIDENCE_HEURISTIC = 0.55


def _is_audio_iframe(iframe: IframeInfo) -> bool:
    """Return True when ``iframe`` matches conservative audio-challenge markers."""
    for raw in (iframe.selector, iframe.name, iframe.title):
        if raw is None:
            continue
        folded = raw.casefold()
        if any(marker in folded for marker in _AUDIO_IFRAME_MARKERS):
            return True
    return False


def _has_audio_text_marker(snap: PageSnapshot) -> bool:
    """Return True when title or DOM summary contains an audio-challenge prompt."""
    for raw in (snap.title, snap.dom_summary):
        if not raw:
            continue
        folded = raw.casefold()
        if any(marker in folded for marker in _AUDIO_TEXT_MARKERS):
            return True
    return False


def _has_audio_markers(snap: PageSnapshot, tracked_iframe: str | None) -> bool:
    """Return True when any audio iframe or text marker is still present."""
    if tracked_iframe is not None and any(
        iframe.selector == tracked_iframe for iframe in snap.iframes
    ):
        return True
    if any(_is_audio_iframe(iframe) for iframe in snap.iframes):
        return True
    return _has_audio_text_marker(snap)


def _match_inputs(
    snap: PageSnapshot, selectors: tuple[str, ...]
) -> tuple[InputField, ...]:
    """Match hint input selectors to ``snap.inputs`` metadata in hint order."""
    if not selectors:
        return ()
    by_selector = {field.selector: field for field in snap.inputs}
    matched: list[InputField] = []
    for selector in selectors:
        field = by_selector.get(selector)
        if field is not None:
            matched.append(field)
    return tuple(matched)


class AudioPlugin(BasePlugin):
    """Detects audio challenges, reads same-origin media, transcribes, and submits.

    Policy-gated with ``sends_to_external_ai = True`` so outbound audio leaves
    only when policy explicitly authorizes external AI. Never logs audio bytes
    or transcripts, and never performs its own retry loop.
    """

    name: ClassVar[str] = "audio"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.AUDIO
    priority: ClassVar[int] = 35
    requires: ClassVar[frozenset[Capability]] = frozenset(
        {
            Capability.MEDIA_READ,
            Capability.TYPE_HUMAN,
            Capability.CLICK_PLAIN,
        }
    )
    sends_to_external_ai: ClassVar[bool] = True
    _last_solve_url: str | None = None

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        """Return an audio ``Detection`` from ``hint``, auto-select, or heuristics."""
        if hint is not None:
            if hint.challenge_type == ChallengeType.AUDIO:
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.AUDIO,
                    confidence=_CONFIDENCE_HINT,
                    inputs=_match_inputs(snap, hint.input_selectors),
                    submit_selector=hint.submit_selector,
                )
            if hint.challenge_type is not None:
                return None
            if hint.audio_selector and hint.input_selectors:
                return Detection(
                    plugin=self.name,
                    challenge_type=ChallengeType.AUDIO,
                    confidence=_CONFIDENCE_HINT,
                    inputs=_match_inputs(snap, hint.input_selectors),
                    submit_selector=hint.submit_selector,
                )
            return None

        if has_provider_widget(snap):
            return None

        found = find_audio(snap)
        if found is not None:
            audio_el, audio_inputs = found
            submit = find_submit_button(snap, anchor=audio_el, inputs=audio_inputs)
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.AUDIO,
                confidence=_CONFIDENCE_AUTO,
                audio_selector=audio_el.selector,
                inputs=audio_inputs,
                submit_selector=submit.selector if submit is not None else None,
            )

        if snap.audios:
            return None

        matched_iframe = next(
            (iframe for iframe in snap.iframes if _is_audio_iframe(iframe)),
            None,
        )
        if matched_iframe is not None:
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.AUDIO,
                confidence=_CONFIDENCE_HEURISTIC,
                iframe_selector=matched_iframe.selector,
            )
        if _has_audio_text_marker(snap):
            return Detection(
                plugin=self.name,
                challenge_type=ChallengeType.AUDIO,
                confidence=_CONFIDENCE_HEURISTIC,
            )
        return None

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        """Read same-origin audio, transcribe it, type the answer, and submit."""
        self._last_solve_url = None
        if ctx.audio is None:
            raise TerminalError(
                "AudioPlugin requires an injected AudioProvider.",
                code="SV_CONFIG_INVALID",
            )

        hint = ctx.hint
        audio_selector = ""
        if hint is not None and hint.audio_selector is not None:
            audio_selector = hint.audio_selector.strip()
        if not audio_selector and det.audio_selector is not None:
            audio_selector = det.audio_selector.strip()
        if not audio_selector:
            raise TerminalError(
                "AudioPlugin requires a non-empty ChallengeHint.audio_selector.",
                code="SV_CONFIG_INVALID",
            )

        input_selector = ""
        if hint is not None and hint.input_selectors:
            for candidate in hint.input_selectors:
                if candidate and candidate.strip():
                    input_selector = candidate.strip()
                    break
        if not input_selector and det.inputs:
            candidate = det.inputs[0].selector
            if candidate and candidate.strip():
                input_selector = candidate.strip()
        if not input_selector:
            raise TerminalError(
                "AudioPlugin requires a non-empty input selector.",
                code="SV_CONFIG_INVALID",
            )

        data, mime = ctx.adapter.read_media(audio_selector)
        raw_text = ctx.audio.transcribe(data, mime)
        normalized = " ".join(raw_text.split()) if isinstance(raw_text, str) else ""
        if not normalized:
            raise RetryableError(
                "Audio transcript was empty.",
                code="SV_RETRYABLE",
            )

        ctx.adapter.type_text(input_selector, normalized)
        submit_selector = (
            hint.submit_selector if hint is not None and hint.submit_selector else None
        ) or det.submit_selector
        if submit_selector and submit_selector.strip():
            ctx.adapter.click(submit_selector.strip())
        self._last_solve_url = ctx.snapshot.url

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        """Return True only when audio markers/selectors vanish or the URL advances."""
        before_url = self._last_solve_url
        self._last_solve_url = None
        fresh = ctx.adapter.snapshot()
        if det.audio_selector is not None:
            if before_url and fresh.url and fresh.url != before_url:
                return True
            if any(el.selector == det.audio_selector for el in fresh.audios):
                return False
            if det.inputs:
                tracked_selectors = {field.selector for field in det.inputs}
                tracked_ids = {field.field_id for field in det.inputs}
                if any(
                    field.selector in tracked_selectors or field.field_id in tracked_ids
                    for field in fresh.inputs
                ):
                    return False
            if _has_audio_markers(fresh, det.iframe_selector):
                return False
            return True
        if _has_audio_markers(fresh, det.iframe_selector):
            return False
        if fresh.url and ctx.snapshot.url and fresh.url != ctx.snapshot.url:
            return True
        if _has_audio_markers(ctx.snapshot, det.iframe_selector):
            return True
        if det.iframe_selector is not None:
            return True
        return False


__all__ = ["AudioPlugin"]
