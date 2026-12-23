"""Unit tests for SliderPlugin."""

from __future__ import annotations

import logging
import sys
import types
from collections.abc import Sequence

import pytest
from conftest import FakeBrowserAdapter, FakeClock, FakeSleep, make_snapshot

from stealth_verify.contracts import (
    Budget,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    IframeInfo,
    PageElement,
    PageSnapshot,
    Policy,
    SolveContext,
    Status,
)
from stealth_verify.contracts.errors import RetryableError, TerminalError
from stealth_verify.core.orchestrator import Orchestrator
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.registry import PluginRegistry
from stealth_verify.plugins.slider import SliderPlugin

_REQUIRED_CAPS = frozenset(
    {
        Capability.SCREENSHOT_ELEMENT,
        Capability.DRAG_OFFSET,
    }
)
_EXACT_EXTRA_MISSING_MSG = (
    "SliderPlugin requires optional [cv] dependencies. "
    'Install with: pip install "stealth-verify[cv]"'
)


class _RecordingSliderAdapter(FakeBrowserAdapter):
    """FakeBrowserAdapter recording crop selectors and returning mapped PNG bytes."""

    def __init__(
        self,
        *,
        crops: dict[str, bytes] | None = None,
        capabilities: frozenset[Capability] = _REQUIRED_CAPS,
        snapshots: Sequence[PageSnapshot] = (),
    ) -> None:
        super().__init__(capabilities=capabilities, snapshots=snapshots)
        self._crops = {} if crops is None else dict(crops)
        self.cropped: list[str] = []

    def crop(self, selector: str) -> bytes:
        self.cropped.append(selector)
        return self._crops.get(selector, b"fake-slider-png")


class _SpySliderPlugin(SliderPlugin):
    def __init__(self, offset_calculator=None) -> None:
        super().__init__(offset_calculator=offset_calculator)
        self.solve_calls = 0

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        self.solve_calls += 1
        super().solve(ctx, det)


def _slider_hint(
    *,
    image_selector: str | None = "#slider-bg",
    slider_selector: str | None = "#slider-handle",
    track_selector: str | None = "#slider-piece",
    challenge_type: ChallengeType | None = ChallengeType.SLIDER,
) -> ChallengeHint:
    return ChallengeHint(
        image_selector=image_selector,
        slider_selector=slider_selector,
        track_selector=track_selector,
        challenge_type=challenge_type,
    )


def _make_orchestrator(plugin: SliderPlugin, policy: Policy) -> Orchestrator:
    clock = FakeClock()
    return Orchestrator(
        registry=PluginRegistry(builtin=(plugin,)),
        policy_engine=PolicyEngine(policy),
        budget=Budget(),
        sinks=(),
        vision=None,
        clock=clock,
        sleep=FakeSleep(clock),
    )


def _install_fake_cv(
    monkeypatch: pytest.MonkeyPatch,
    *,
    decode_result: object | None = None,
    match_val: float = 0.85,
    match_loc: tuple[int, int] = (142, 18),
    bg_shape: tuple[int, int] = (100, 300),
    piece_shape: tuple[int, int] = (40, 40),
) -> None:
    class _FakeArray:
        def __init__(self, shape: tuple[int, int], size: int = 1) -> None:
            self.shape = shape
            self.size = size

    call_count = 0

    def fake_imdecode(arr: object, flag: int) -> object | None:
        nonlocal call_count
        call_count += 1
        if decode_result is not None:
            return decode_result
        shape = bg_shape if call_count == 1 else piece_shape
        return _FakeArray(shape=shape, size=shape[0] * shape[1])

    fake_cv2 = types.SimpleNamespace(
        IMREAD_GRAYSCALE=0,
        TM_CCOEFF_NORMED=5,
        imdecode=fake_imdecode,
        Canny=lambda img, t1, t2: img,
        matchTemplate=lambda bg, tpl, method: object(),
        minMaxLoc=lambda res: (0.0, match_val, (0, 0), match_loc),
    )
    fake_np = types.SimpleNamespace(
        uint8="uint8",
        frombuffer=lambda data, dtype: data,
        sum=lambda img, axis=0: _FakeArray((bg_shape[1],), bg_shape[1]),
        max=lambda arr: 100.0,
        argmax=lambda arr: 96,
    )
    monkeypatch.setitem(sys.modules, "cv2", fake_cv2)
    monkeypatch.setitem(sys.modules, "numpy", fake_np)


def test_plugin_metadata() -> None:
    plugin = SliderPlugin()
    assert plugin.name == "slider"
    assert plugin.challenge_type == ChallengeType.SLIDER
    assert plugin.requires == _REQUIRED_CAPS
    assert plugin.sends_to_external_ai is False


def test_detect_positive_from_hint_and_heuristics() -> None:
    plugin = SliderPlugin()
    snap = make_snapshot()

    det_by_type = plugin.detect(
        snap, ChallengeHint(challenge_type=ChallengeType.SLIDER)
    )
    assert det_by_type is not None
    assert det_by_type.plugin == "slider"
    assert det_by_type.challenge_type == ChallengeType.SLIDER
    assert det_by_type.confidence == 1.0

    det_by_selectors = plugin.detect(snap, _slider_hint(challenge_type=None))
    assert det_by_selectors is not None
    assert det_by_selectors.confidence == 1.0
    assert det_by_selectors.image_selector == "#slider-bg"

    iframe_snap = make_snapshot(
        iframes=(
            IframeInfo(
                selector="iframe.dd",
                src_domain="geo.captcha-delivery.com",
            ),
        )
    )
    det_iframe_1 = plugin.detect(iframe_snap, None)
    det_iframe_2 = plugin.detect(iframe_snap, None)
    assert det_iframe_1 == det_iframe_2
    assert det_iframe_1 is not None
    assert det_iframe_1.confidence < 1.0
    assert det_iframe_1.iframe_selector == "iframe.dd"

    text_snap = make_snapshot(dom_summary="Please slide to verify you are here.")
    det_text = plugin.detect(text_snap, None)
    assert det_text is not None
    assert det_text.confidence < 1.0
    assert det_text.iframe_selector is None


def test_detect_negative_and_hint_overrides_heuristic() -> None:
    plugin = SliderPlugin()
    plain = make_snapshot(title="Home", dom_summary="<div class='range-slider'></div>")
    assert plugin.detect(plain, None) is None
    assert plugin.detect(plain, ChallengeHint(image_selector="#bg")) is None
    assert plugin.detect(plain, ChallengeHint(slider_selector="#handle")) is None

    slider_snap = make_snapshot(
        dom_summary="Drag the slider to complete the puzzle",
        iframes=(IframeInfo(selector="#dd", src_domain="geo.captcha-delivery.com"),),
    )
    assert (
        plugin.detect(
            slider_snap, ChallengeHint(challenge_type=ChallengeType.TURNSTILE)
        )
        is None
    )
    assert plugin.detect(slider_snap, ChallengeHint()) is None
    assert (
        plugin.detect(
            slider_snap,
            ChallengeHint(
                challenge_type=ChallengeType.GRID,
                image_selector="#bg",
                slider_selector="#handle",
            ),
        )
        is None
    )


def test_solve_through_seam_crops_and_drags_without_logging_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    seen: list[tuple[bytes, bytes | None]] = []

    def calc(bg: bytes, piece: bytes | None) -> int:
        seen.append((bg, piece))
        return 137

    plugin = SliderPlugin(offset_calculator=calc)
    snap = make_snapshot()
    hint = _slider_hint()
    det = plugin.detect(snap, hint)
    assert det is not None

    adapter = _RecordingSliderAdapter(
        crops={"#slider-bg": b"SECRET_BG", "#slider-piece": b"SECRET_PIECE"},
        snapshots=[snap],
    )
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1, hint=hint)

    with caplog.at_level(logging.DEBUG):
        plugin.solve(ctx, det)

    assert adapter.cropped == ["#slider-bg", "#slider-piece"]
    assert seen == [(b"SECRET_BG", b"SECRET_PIECE")]
    assert adapter.dragged == [("#slider-handle", 137, 0)]
    assert "SECRET_BG" not in caplog.text
    assert "SECRET_PIECE" not in caplog.text


def test_solve_through_seam_without_track_selector() -> None:
    seen: list[tuple[bytes, bytes | None]] = []
    plugin = SliderPlugin(
        offset_calculator=lambda bg, piece: seen.append((bg, piece)) or 88
    )
    snap = make_snapshot()
    hint = _slider_hint(track_selector=None)
    det = plugin.detect(snap, hint)
    assert det is not None

    adapter = _RecordingSliderAdapter(
        crops={"#slider-bg": b"BG_ONLY"},
        snapshots=[snap],
    )
    plugin.solve(
        SolveContext(adapter=adapter, snapshot=snap, attempt=1, hint=hint), det
    )

    assert adapter.cropped == ["#slider-bg"]
    assert seen == [(b"BG_ONLY", None)]
    assert adapter.dragged == [("#slider-handle", 88, 0)]


@pytest.mark.parametrize(
    "hint",
    [
        None,
        _slider_hint(image_selector=None),
        _slider_hint(image_selector="   "),
        _slider_hint(slider_selector=None),
        _slider_hint(slider_selector="   "),
    ],
)
def test_solve_missing_hint_raises_config_invalid(
    hint: ChallengeHint | None,
) -> None:
    plugin = SliderPlugin(offset_calculator=lambda bg, piece: 50)
    snap = make_snapshot()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.SLIDER,
        confidence=1.0,
    )
    adapter = _RecordingSliderAdapter(snapshots=[snap])
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1, hint=hint)

    with pytest.raises(TerminalError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_CONFIG_INVALID"
    assert adapter.cropped == []
    assert adapter.dragged == []


def test_solve_missing_cv_extra_raises_exact_sv_extra_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "cv2", None)
    plugin = SliderPlugin()
    snap = make_snapshot()
    hint = _slider_hint()
    det = plugin.detect(snap, hint)
    assert det is not None
    adapter = _RecordingSliderAdapter(snapshots=[snap])
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1, hint=hint)

    with pytest.raises(TerminalError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_EXTRA_MISSING"
    assert str(exc_info.value) == _EXACT_EXTRA_MISSING_MSG
    assert adapter.dragged == []


def test_solve_cv_matching_and_retryable_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plugin = SliderPlugin()
    snap = make_snapshot()
    hint = _slider_hint()
    det = plugin.detect(snap, hint)
    assert det is not None

    # Good match drags to matched x coordinate.
    _install_fake_cv(monkeypatch, match_val=0.92, match_loc=(142, 12))
    adapter_ok = _RecordingSliderAdapter(snapshots=[snap])
    plugin.solve(
        SolveContext(adapter=adapter_ok, snapshot=snap, attempt=1, hint=hint), det
    )
    assert adapter_ok.dragged == [("#slider-handle", 142, 0)]

    # Undecodable background image raises RetryableError.
    _install_fake_cv(monkeypatch, decode_result=None)
    monkeypatch.setattr(sys.modules["cv2"], "imdecode", lambda arr, flag: None)
    adapter_bad = _RecordingSliderAdapter(snapshots=[snap])
    with pytest.raises(RetryableError):
        plugin.solve(
            SolveContext(adapter=adapter_bad, snapshot=snap, attempt=1, hint=hint), det
        )
    assert adapter_bad.dragged == []

    # Low match confidence raises RetryableError.
    _install_fake_cv(monkeypatch, match_val=0.05, match_loc=(10, 0))
    adapter_low = _RecordingSliderAdapter(snapshots=[snap])
    with pytest.raises(RetryableError):
        plugin.solve(
            SolveContext(adapter=adapter_low, snapshot=snap, attempt=1, hint=hint), det
        )
    assert adapter_low.dragged == []


def test_verify_passed_and_not_passed() -> None:
    plugin = SliderPlugin()
    base_det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.SLIDER,
        confidence=1.0,
    )

    before_text = make_snapshot(
        url="https://example.com/challenge",
        dom_summary="Slide to verify",
    )
    after_cleared = make_snapshot(
        url="https://example.com/challenge",
        dom_summary="Verified",
    )
    adapter_cleared = _RecordingSliderAdapter(snapshots=[after_cleared])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_cleared, snapshot=before_text, attempt=1),
            base_det,
        )
        is True
    )
    assert adapter_cleared.snapshot_calls == 1

    before_url = make_snapshot(url="https://example.com/challenge")
    after_url = make_snapshot(url="https://example.com/done")
    adapter_url = _RecordingSliderAdapter(snapshots=[after_url])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_url, snapshot=before_url, attempt=1),
            base_det,
        )
        is True
    )

    iframe_det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.SLIDER,
        confidence=0.55,
        iframe_selector="#dd",
    )
    adapter_iframe_gone = _RecordingSliderAdapter(snapshots=[after_cleared])
    assert (
        plugin.verify(
            SolveContext(
                adapter=adapter_iframe_gone, snapshot=after_cleared, attempt=1
            ),
            iframe_det,
        )
        is True
    )

    # Not passed: marker still present.
    adapter_still = _RecordingSliderAdapter(snapshots=[before_text])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_still, snapshot=before_text, attempt=1),
            base_det,
        )
        is False
    )

    # Not passed: no concrete evidence.
    unchanged = make_snapshot(url="https://example.com/challenge")
    adapter_unchanged = _RecordingSliderAdapter(snapshots=[unchanged])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_unchanged, snapshot=unchanged, attempt=1),
            base_det,
        )
        is False
    )


def test_orchestrator_policy_and_capability_gating(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    plugin = _SpySliderPlugin(offset_calculator=lambda bg, piece: 100)
    before = make_snapshot(domain="example.com", dom_summary="Slide to verify")
    after = make_snapshot(domain="example.com", dom_summary="Done")

    # With DEFAULT_DENY=True, default policy denies slider without calling solve.
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    adapter_blocked = _RecordingSliderAdapter(snapshots=[before])
    res_blocked = _make_orchestrator(plugin, Policy()).run(
        adapter_blocked, hint=_slider_hint()
    )
    assert res_blocked.status == Status.BLOCKED
    assert plugin.solve_calls == 0

    # Missing DRAG_OFFSET gives UNSUPPORTED / SV_CAP_MISSING.
    allow_policy = Policy(allowed_domains=("example.com",), plugins={"slider": True})
    adapter_nocap = _RecordingSliderAdapter(
        capabilities=frozenset({Capability.SCREENSHOT_ELEMENT}),
        snapshots=[before],
    )
    res_nocap = _make_orchestrator(plugin, allow_policy).run(
        adapter_nocap, hint=_slider_hint()
    )
    assert res_nocap.status == Status.UNSUPPORTED
    assert res_nocap.error_code == "SV_CAP_MISSING"
    assert plugin.solve_calls == 0

    # Allowed domain + plugin enabled (external_ai=False) executes solve locally.
    # Orchestrator passes the post-solve snapshot to verify(), so hint-only
    # detections without iframe_selector fail closed with SV_VERIFY_FAILED
    # (same known limitation documented for GridPlugin).
    adapter_ok = _RecordingSliderAdapter(snapshots=[before, after])
    res_ok = _make_orchestrator(plugin, allow_policy).run(
        adapter_ok, hint=_slider_hint()
    )
    assert res_ok.status == Status.FAILED
    assert res_ok.error_code == "SV_VERIFY_FAILED"
    assert res_ok.vision_calls == 0
    assert plugin.solve_calls == res_ok.attempts
    assert adapter_ok.dragged[0] == ("#slider-handle", 100, 0)


def _slider_full_snapshot(
    *,
    url: str = "https://example.com/slider",
    images: tuple[PageElement, ...] = (),
    controls: tuple[PageElement, ...] = (),
    buttons: tuple[PageElement, ...] = (),
    dom_summary: str = "",
) -> PageSnapshot:
    return PageSnapshot(
        url=url,
        domain="example.com",
        title="Slider Test",
        mode=make_snapshot().mode,
        dom_summary=dom_summary,
        images=images,
        controls=controls,
        buttons=buttons,
        captured_at=0.0,
    )


def test_zero_hint_slider_detect_solve_verify_and_orchestrator() -> None:
    plugin = SliderPlugin(offset_calculator=lambda bg, piece: 123)
    handle = PageElement(
        selector="#slider-handle",
        tag="div",
        element_id="slider-handle",
        role="slider",
        classes=("slider-handle",),
        parent_group="#slider-box",
    )
    track = PageElement(
        selector="#slider-track",
        tag="div",
        element_id="slider-track",
        classes=("slider-track",),
        parent_group="#slider-box",
    )
    bg = PageElement(
        selector="#slider-bg",
        tag="img",
        element_id="slider-bg",
        classes=("slider-bg",),
        parent_group="#slider-box",
        width=300,
        height=150,
    )
    before_snap = _slider_full_snapshot(controls=(handle, track), images=(bg,))
    after_snap = _slider_full_snapshot(dom_summary="Verified")

    det = plugin.detect(before_snap, None)
    assert det is not None
    assert det.plugin == "slider"
    assert det.challenge_type == ChallengeType.SLIDER
    assert det.confidence == 0.75
    assert det.slider_selector == "#slider-handle"
    assert det.track_selector == "#slider-track"
    assert det.image_selector == "#slider-bg"

    # Typed hint without selectors also auto-fills Detection selectors.
    det_typed = plugin.detect(
        before_snap, ChallengeHint(challenge_type=ChallengeType.SLIDER)
    )
    assert det_typed is not None
    assert det_typed.confidence == 1.0
    assert det_typed.slider_selector == "#slider-handle"
    assert det_typed.track_selector == "#slider-track"
    assert det_typed.image_selector == "#slider-bg"

    # Plain range slider returns None.
    plain_range = _slider_full_snapshot(
        controls=(
            PageElement(
                selector="#volume",
                tag="input",
                element_id="volume",
                input_type="range",
            ),
        )
    )
    assert plugin.detect(plain_range, None) is None

    adapter = _RecordingSliderAdapter(
        crops={"#slider-bg": b"BG", "#slider-track": b"TRACK"},
        snapshots=[before_snap, after_snap],
    )
    res = _make_orchestrator(
        plugin,
        Policy(allowed_domains=("example.com",), plugins={"slider": True}),
    ).run(adapter, hint=None)

    assert res.status == Status.SOLVED
    assert res.plugin == "slider"
    assert adapter.cropped == ["#slider-bg", "#slider-track"]
    assert adapter.dragged == [("#slider-handle", 123, 0)]


def test_zero_hint_slider_missing_cv_extra_raises_sv_extra_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "cv2", None)
    plugin = SliderPlugin()
    handle = PageElement(
        selector="#slider-handle",
        tag="div",
        element_id="slider-handle",
        role="slider",
        classes=("slider-handle",),
        parent_group="#slider-box",
    )
    bg = PageElement(
        selector="#slider-bg",
        tag="img",
        element_id="slider-bg",
        parent_group="#slider-box",
    )
    snap = _slider_full_snapshot(controls=(handle,), images=(bg,))
    det = plugin.detect(snap, None)
    assert det is not None
    adapter = _RecordingSliderAdapter(snapshots=[snap])

    with pytest.raises(TerminalError) as exc_info:
        plugin.solve(
            SolveContext(adapter=adapter, snapshot=snap, attempt=1, hint=None), det
        )

    assert exc_info.value.code == "SV_EXTRA_MISSING"
    assert str(exc_info.value) == _EXACT_EXTRA_MISSING_MSG
    assert adapter.dragged == []


def test_zero_hint_slider_hint_precedence_and_concrete_verify() -> None:
    plugin = SliderPlugin(offset_calculator=lambda bg, piece: 77)
    handle = PageElement(
        selector="#auto-handle",
        tag="div",
        element_id="auto-handle",
        role="slider",
        parent_group="#auto-box",
    )
    track = PageElement(
        selector="#auto-track",
        tag="div",
        element_id="auto-track",
        classes=("slider-track",),
        parent_group="#auto-box",
    )
    det = Detection(
        plugin="slider",
        challenge_type=ChallengeType.SLIDER,
        confidence=0.75,
        slider_selector="#auto-handle",
        track_selector="#auto-track",
        image_selector="#auto-bg",
    )
    hint = ChallengeHint(
        slider_selector="#hint-handle",
        track_selector="#hint-piece",
        image_selector="#hint-bg",
    )
    before = _slider_full_snapshot(
        url="https://example.com/slider", controls=(handle, track)
    )
    adapter = _RecordingSliderAdapter(snapshots=[before])

    plugin.solve(
        SolveContext(adapter=adapter, snapshot=before, attempt=1, hint=hint), det
    )
    assert adapter.cropped == ["#hint-bg", "#hint-piece"]
    assert adapter.dragged == [("#hint-handle", 77, 0)]

    # Verify False when handle remains (track gone).
    only_handle = _slider_full_snapshot(
        url="https://example.com/slider", controls=(handle,)
    )
    assert (
        plugin.verify(
            SolveContext(
                adapter=_RecordingSliderAdapter(snapshots=[only_handle]),
                snapshot=only_handle,
                attempt=1,
            ),
            det,
        )
        is False
    )
    # Verify False when track remains (handle gone).
    only_track = _slider_full_snapshot(
        url="https://example.com/slider", controls=(track,)
    )
    assert (
        plugin.verify(
            SolveContext(
                adapter=_RecordingSliderAdapter(snapshots=[only_track]),
                snapshot=only_track,
                attempt=1,
            ),
            det,
        )
        is False
    )
    # Verify True when both handle and track are gone on same URL.
    cleared = _slider_full_snapshot(url="https://example.com/slider")
    assert (
        plugin.verify(
            SolveContext(
                adapter=_RecordingSliderAdapter(snapshots=[cleared]),
                snapshot=before,
                attempt=1,
            ),
            det,
        )
        is True
    )
    # Verify True when URL changes after solve() even if selectors remain.
    plugin.solve(
        SolveContext(
            adapter=_RecordingSliderAdapter(snapshots=[before]),
            snapshot=before,
            attempt=1,
        ),
        det,
    )
    moved = _slider_full_snapshot(
        url="https://example.com/done", controls=(handle, track)
    )
    assert (
        plugin.verify(
            SolveContext(
                adapter=_RecordingSliderAdapter(snapshots=[moved]),
                snapshot=moved,
                attempt=1,
            ),
            det,
        )
        is True
    )
    # Verify False when slider text marker persists even after URL change.
    next_slider = _slider_full_snapshot(
        url="https://example.com/slider-2",
        dom_summary="Slide to verify",
    )
    assert (
        plugin.verify(
            SolveContext(
                adapter=_RecordingSliderAdapter(snapshots=[next_slider]),
                snapshot=before,
                attempt=1,
            ),
            det,
        )
        is False
    )
