"""Tests for BrowserAdapter, Provider protocols, Capability, and BasePlugin."""

from __future__ import annotations

import inspect
from dataclasses import FrozenInstanceError

import pytest

from stealth_verify.contracts import (
    AsyncAudioProvider,
    AsyncVisionProvider,
    AudioProvider,
    BasePlugin,
    BrowserAdapter,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    PageSnapshot,
    SessionMode,
    SolveContext,
    VisionProvider,
    VisionRequest,
    VisionResponse,
)


class _FakeAdapter:
    @property
    def mode(self) -> SessionMode:
        return SessionMode.CDP

    @property
    def sb_version(self) -> str:
        return "4.60.4"

    def capabilities(self) -> frozenset[Capability]:
        return frozenset({Capability.DOM_READ})

    def snapshot(self) -> PageSnapshot:
        return PageSnapshot(
            url="https://example.com/",
            domain="example.com",
            title="Example",
            mode=SessionMode.CDP,
            dom_summary="",
            captured_at=0.0,
        )

    def crop(self, selector: str) -> bytes:
        return b""

    def type_text(self, selector: str, text: str) -> None:
        return None

    def click(self, selector: str) -> None:
        return None

    def drag_by_offset(self, selector: str, dx: int, dy: int = 0) -> None:
        return None

    def read_media(self, selector: str) -> tuple[bytes, str]:
        return (b"", "audio/wav")

    def run(self, cap: Capability) -> None:
        return None


def test_browser_adapter_runtime_checkable() -> None:
    adapter = _FakeAdapter()
    assert isinstance(adapter, BrowserAdapter)
    assert not isinstance(None, BrowserAdapter)
    assert not isinstance(object(), BrowserAdapter)


def test_capability_contains_exact_ten_values() -> None:
    assert {cap.value for cap in Capability} == {
        "captcha.auto",
        "captcha.gui_click",
        "captcha.gui_keyboard",
        "type.human",
        "click.physical",
        "click.plain",
        "screenshot.element",
        "dom.read",
        "drag.offset",
        "media.read",
    }
    assert "mode.cdp" not in {cap.value for cap in Capability}
    assert "drag.center" not in {cap.value for cap in Capability}


def test_base_plugin_is_abstract() -> None:
    class _Incomplete(BasePlugin):
        name = "incomplete"
        challenge_type = ChallengeType.UNKNOWN
        priority = 10
        requires = frozenset()

    with pytest.raises(TypeError):
        _Incomplete()  # type: ignore[abstract]

    class _Complete(BasePlugin):
        name = "complete"
        challenge_type = ChallengeType.TURNSTILE
        priority = 10
        requires = frozenset({Capability.CAPTCHA_AUTO})

        def detect(
            self, snap: PageSnapshot, hint: ChallengeHint | None
        ) -> Detection | None:
            return None

        def solve(self, ctx: SolveContext, det: Detection) -> None:
            return None

        def verify(self, ctx: SolveContext, det: Detection) -> bool:
            return True

    plugin = _Complete()
    assert plugin.sends_to_external_ai is False


def test_solve_context_is_frozen_dataclass() -> None:
    adapter = _FakeAdapter()
    snap = adapter.snapshot()
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1)
    assert ctx.attempt == 1
    assert ctx.allow_mode_switch is False
    with pytest.raises(FrozenInstanceError):
        ctx.attempt = 2  # type: ignore[misc]


def test_sync_and_async_provider_protocols_accept_structural_fakes() -> None:
    class _SyncVision:
        def analyze(self, req: VisionRequest) -> VisionResponse:
            return VisionResponse(fields={}, refused=False, model="fake")

    class _AsyncVision:
        async def aanalyze(self, req: VisionRequest) -> VisionResponse:
            return VisionResponse(fields={}, refused=False, model="fake")

    class _SyncAudio:
        def transcribe(self, audio: bytes, mime: str) -> str:
            return "ok"

    class _AsyncAudio:
        async def atranscribe(self, audio: bytes, mime: str) -> str:
            return "ok"

    sync_vision: VisionProvider = _SyncVision()
    async_vision: AsyncVisionProvider = _AsyncVision()
    sync_audio: AudioProvider = _SyncAudio()
    async_audio: AsyncAudioProvider = _AsyncAudio()

    assert not inspect.iscoroutinefunction(sync_vision.analyze)
    assert inspect.iscoroutinefunction(async_vision.aanalyze)
    assert not inspect.iscoroutinefunction(sync_audio.transcribe)
    assert inspect.iscoroutinefunction(async_audio.atranscribe)

    for proto in (
        VisionProvider,
        AudioProvider,
        AsyncVisionProvider,
        AsyncAudioProvider,
    ):
        assert not getattr(proto, "_is_runtime_protocol", False)

    assert not inspect.iscoroutinefunction(VisionProvider.analyze)
    assert inspect.iscoroutinefunction(AsyncVisionProvider.aanalyze)
    assert not inspect.iscoroutinefunction(AudioProvider.transcribe)
    assert inspect.iscoroutinefunction(AsyncAudioProvider.atranscribe)
