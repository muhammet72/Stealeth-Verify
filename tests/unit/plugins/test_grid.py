"""Unit tests for GridPlugin."""

from __future__ import annotations

import logging
from collections.abc import Sequence

import pytest
from conftest import (
    FakeBrowserAdapter,
    FakeClock,
    FakeSleep,
    FakeVisionProvider,
    make_snapshot,
)

from stealth_verify.contracts import (
    Budget,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    ExternalAIPolicy,
    FieldAnswer,
    IframeInfo,
    PageSnapshot,
    Policy,
    SolveContext,
    Status,
    VisionResponse,
)
from stealth_verify.contracts.errors import RetryableError, TerminalError
from stealth_verify.core.orchestrator import Orchestrator
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.registry import PluginRegistry
from stealth_verify.plugins.grid import GridPlugin
from stealth_verify.plugins.turnstile import TurnstilePlugin
from stealth_verify.plugins.visual_qa import VisualQAPlugin

_REQUIRED_CAPS = frozenset(
    {
        Capability.SCREENSHOT_ELEMENT,
        Capability.CLICK_PLAIN,
    }
)
_TILE_SELECTORS: tuple[str, ...] = tuple(f"#tile-{i}" for i in range(1, 10))


class _RecordingBrowserAdapter(FakeBrowserAdapter):
    """FakeBrowserAdapter recording crop() selectors and returning PNG bytes."""

    def __init__(
        self,
        *,
        crop_bytes: bytes = b"grid-crop-png",
        capabilities: frozenset[Capability] = _REQUIRED_CAPS,
        snapshots: Sequence[PageSnapshot] = (),
    ) -> None:
        super().__init__(capabilities=capabilities, snapshots=snapshots)
        self._crop_bytes = crop_bytes
        self.cropped: list[str] = []

    def crop(self, selector: str) -> bytes:
        self.cropped.append(selector)
        return self._crop_bytes


class _SpyGridPlugin(GridPlugin):
    def __init__(self) -> None:
        self.solve_calls = 0

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        self.solve_calls += 1
        super().solve(ctx, det)


def _grid_response(
    value: str,
    *,
    refused: bool = False,
    fields: dict[str, FieldAnswer] | None = None,
) -> VisionResponse:
    resolved_fields = (
        {"tiles": FieldAnswer(value=value, parts=(), confidence=0.9)}
        if fields is None
        else fields
    )
    return VisionResponse(fields=resolved_fields, refused=refused, model="gemini-test")


def _grid_hint(
    *,
    image_selector: str | None = "#grid-img",
    tile_selectors: tuple[str, ...] = _TILE_SELECTORS,
    submit_selector: str | None = "#verify-btn",
    challenge_type: ChallengeType | None = ChallengeType.GRID,
) -> ChallengeHint:
    return ChallengeHint(
        image_selector=image_selector,
        tile_selectors=tile_selectors,
        submit_selector=submit_selector,
        challenge_type=challenge_type,
    )


def _make_orchestrator(
    plugin: GridPlugin,
    policy: Policy,
    vision: FakeVisionProvider,
) -> Orchestrator:
    clock = FakeClock()
    return Orchestrator(
        registry=PluginRegistry(builtin=(plugin,)),
        policy_engine=PolicyEngine(policy),
        budget=Budget(),
        sinks=(),
        vision=vision,
        clock=clock,
        sleep=FakeSleep(clock),
    )


def test_plugin_metadata_and_priority_order() -> None:
    plugin = GridPlugin()
    assert plugin.name == "grid"
    assert plugin.challenge_type == ChallengeType.GRID
    assert plugin.priority == 40
    assert plugin.priority < VisualQAPlugin().priority < TurnstilePlugin().priority
    assert plugin.requires == _REQUIRED_CAPS
    assert plugin.sends_to_external_ai is True


def test_detect_positive_from_hint_with_type_or_selectors() -> None:
    plugin = GridPlugin()
    snap = make_snapshot()

    det_by_type = plugin.detect(snap, ChallengeHint(challenge_type=ChallengeType.GRID))
    assert det_by_type is not None
    assert det_by_type.plugin == "grid"
    assert det_by_type.challenge_type == ChallengeType.GRID
    assert det_by_type.confidence == 1.0

    hint_by_selectors = _grid_hint(challenge_type=None)
    det_by_selectors = plugin.detect(snap, hint_by_selectors)
    assert det_by_selectors is not None
    assert det_by_selectors.plugin == "grid"
    assert det_by_selectors.challenge_type == ChallengeType.GRID
    assert det_by_selectors.confidence == 1.0
    assert det_by_selectors.image_selector == "#grid-img"
    assert det_by_selectors.submit_selector == "#verify-btn"


def test_detect_negative_plain_page_and_incomplete_hint() -> None:
    plugin = GridPlugin()
    plain = make_snapshot(title="Sign in", dom_summary="<div class='css-grid'></div>")
    assert plugin.detect(plain, None) is None
    assert plugin.detect(plain, ChallengeHint(image_selector="#grid-img")) is None
    assert (
        plugin.detect(
            plain,
            ChallengeHint(tile_selectors=("#t1", "#t2")),
        )
        is None
    )


def test_detect_hint_overrides_heuristic() -> None:
    plugin = GridPlugin()
    grid_snap = make_snapshot(
        dom_summary="Select all images with traffic lights",
        iframes=(IframeInfo(selector="#hc", src_domain="newassets.hcaptcha.com"),),
    )

    assert (
        plugin.detect(grid_snap, ChallengeHint(challenge_type=ChallengeType.TURNSTILE))
        is None
    )
    assert (
        plugin.detect(grid_snap, ChallengeHint(challenge_type=ChallengeType.VISUAL_QA))
        is None
    )
    assert plugin.detect(grid_snap, ChallengeHint()) is None
    assert (
        plugin.detect(
            grid_snap,
            ChallengeHint(
                challenge_type=ChallengeType.VISUAL_QA,
                image_selector="#grid",
                tile_selectors=("#t1",),
            ),
        )
        is None
    )


def test_detect_heuristic_markers_have_lower_confidence_and_are_deterministic() -> None:
    plugin = GridPlugin()
    iframe_snap = make_snapshot(
        iframes=(
            IframeInfo(
                selector="iframe.challenge",
                src_domain="newassets.hcaptcha.com",
            ),
        )
    )
    text_snap = make_snapshot(dom_summary="Please select all squares with buses.")

    det_iframe_1 = plugin.detect(iframe_snap, None)
    det_iframe_2 = plugin.detect(iframe_snap, None)
    assert det_iframe_1 == det_iframe_2
    assert det_iframe_1 is not None
    assert det_iframe_1.confidence < 1.0
    assert det_iframe_1.iframe_selector == "iframe.challenge"

    det_text = plugin.detect(text_snap, None)
    assert det_text is not None
    assert det_text.confidence < 1.0
    assert det_text.iframe_selector is None


def test_solve_clicks_selected_tiles_in_order_then_submit_without_logging_secrets(
    caplog: pytest.LogCaptureFixture,
) -> None:
    plugin = GridPlugin()
    snap = make_snapshot(dom_summary="SENSITIVE_DOM_DATA")
    hint = _grid_hint()
    det = plugin.detect(snap, hint)
    assert det is not None

    adapter = _RecordingBrowserAdapter(crop_bytes=b"SECRET_GRID_PNG", snapshots=[snap])
    vision = FakeVisionProvider(responses=[_grid_response("2, 5, 2, 9")])
    ctx = SolveContext(
        adapter=adapter,
        snapshot=snap,
        attempt=2,
        hint=hint,
        vision=vision,
    )

    with caplog.at_level(logging.DEBUG):
        plugin.solve(ctx, det)

    assert adapter.cropped == ["#grid-img"]
    assert len(vision.requests) == 1
    req = vision.requests[0]
    assert req.image == b"SECRET_GRID_PNG"
    assert req.mime == "image/png"
    assert req.attempt == 2
    assert len(req.expected_fields) == 1
    assert req.expected_fields[0].field_id == "tiles"
    assert req.expected_fields[0].pattern is not None
    assert req.context_text
    assert all("SENSITIVE_DOM_DATA" not in item for item in req.context_text)
    assert all(len(item) <= 200 for item in req.context_text)

    assert adapter.clicked == ["#tile-2", "#tile-5", "#tile-9", "#verify-btn"]
    assert "SECRET_GRID_PNG" not in caplog.text
    assert "2, 5, 2, 9" not in caplog.text


def test_solve_without_submit_selector_clicks_tiles_only() -> None:
    plugin = GridPlugin()
    snap = make_snapshot()
    hint = _grid_hint(submit_selector=None)
    det = plugin.detect(snap, hint)
    assert det is not None

    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(responses=[_grid_response("1,4")])
    ctx = SolveContext(
        adapter=adapter, snapshot=snap, attempt=1, hint=hint, vision=vision
    )

    plugin.solve(ctx, det)

    assert adapter.clicked == ["#tile-1", "#tile-4"]


@pytest.mark.parametrize(
    ("resp",),
    [
        (_grid_response("", refused=True),),
        (_grid_response("", fields={}),),
        (_grid_response(""),),
        (_grid_response("   "),),
        (_grid_response("0"),),
        (_grid_response("10"),),
        (_grid_response("-1"),),
        (_grid_response("1,,3"),),
        (_grid_response("1,3,"),),
        (_grid_response("abc"),),
        (_grid_response("1;3"),),
        (_grid_response("١,٢"),),
    ],
)
def test_solve_refused_or_invalid_answer_raises_retryable(
    resp: VisionResponse,
) -> None:
    plugin = GridPlugin()
    snap = make_snapshot()
    hint = _grid_hint()
    det = plugin.detect(snap, hint)
    assert det is not None

    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(responses=[resp])
    ctx = SolveContext(
        adapter=adapter, snapshot=snap, attempt=1, hint=hint, vision=vision
    )

    with pytest.raises(RetryableError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_VISION_LOW_CONFIDENCE"
    assert adapter.clicked == []


def test_solve_missing_vision_raises_terminal() -> None:
    plugin = GridPlugin()
    snap = make_snapshot()
    hint = _grid_hint()
    det = plugin.detect(snap, hint)
    assert det is not None

    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    ctx = SolveContext(
        adapter=adapter, snapshot=snap, attempt=1, hint=hint, vision=None
    )

    with pytest.raises(TerminalError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_CONFIG_INVALID"
    assert adapter.cropped == []


@pytest.mark.parametrize(
    "hint",
    [
        None,
        _grid_hint(image_selector=None),
        _grid_hint(image_selector="   "),
        _grid_hint(tile_selectors=()),
        _grid_hint(tile_selectors=("#tile-1", "   ")),
    ],
)
def test_solve_missing_hint_selectors_raises_terminal(
    hint: ChallengeHint | None,
) -> None:
    plugin = GridPlugin()
    snap = make_snapshot()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.GRID,
        confidence=1.0,
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider()
    ctx = SolveContext(
        adapter=adapter, snapshot=snap, attempt=1, hint=hint, vision=vision
    )

    with pytest.raises(TerminalError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_CONFIG_INVALID"
    assert adapter.cropped == []
    assert vision.requests == []


def test_default_policy_blocks_grid_plugin_never_calls_solve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    plugin = _SpyGridPlugin()
    snap = make_snapshot(domain="example.com")
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider()
    orchestrator = _make_orchestrator(plugin, Policy(), vision)

    result = orchestrator.run(adapter, hint=_grid_hint())

    assert result.status == Status.BLOCKED
    assert result.vision_calls == 0
    assert plugin.solve_calls == 0
    assert vision.requests == []
    assert adapter.cropped == []


def test_policy_blocks_external_ai_disabled_never_calls_solve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    plugin = _SpyGridPlugin()
    snap = make_snapshot(domain="example.com")
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider()
    policy = Policy(
        allowed_domains=("example.com",),
        plugins={"grid": True},
        external_ai=ExternalAIPolicy(enabled=False),
    )
    orchestrator = _make_orchestrator(plugin, policy, vision)

    result = orchestrator.run(adapter, hint=_grid_hint())

    assert result.status == Status.BLOCKED
    assert result.error_code == "SV_POLICY_EXTERNAL_AI"
    assert result.vision_calls == 0
    assert plugin.solve_calls == 0
    assert vision.requests == []
    assert adapter.cropped == []


@pytest.mark.parametrize(
    "caps",
    [
        frozenset(),
        frozenset({Capability.SCREENSHOT_ELEMENT}),
        frozenset({Capability.CLICK_PLAIN}),
    ],
)
def test_orchestrator_reports_unsupported_when_capability_missing(
    caps: frozenset[Capability],
) -> None:
    plugin = _SpyGridPlugin()
    snap = make_snapshot(domain="example.com")
    adapter = _RecordingBrowserAdapter(capabilities=caps, snapshots=[snap])
    vision = FakeVisionProvider()
    policy = Policy(
        allowed_domains=("example.com",),
        plugins={"grid": True},
        external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
    )
    orchestrator = _make_orchestrator(plugin, policy, vision)

    result = orchestrator.run(adapter, hint=_grid_hint())

    assert result.status == Status.UNSUPPORTED
    assert result.error_code == "SV_CAP_MISSING"
    assert plugin.solve_calls == 0
    assert vision.requests == []


def test_verify_passed_and_not_passed() -> None:
    plugin = GridPlugin()
    base_det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.GRID,
        confidence=1.0,
    )

    # Passed: grid text marker disappeared on fresh snapshot.
    before_text = make_snapshot(
        url="https://example.com/challenge",
        dom_summary="Select all images with crosswalks",
    )
    after_cleared = make_snapshot(
        url="https://example.com/challenge",
        dom_summary="Verified",
    )
    adapter_cleared = _RecordingBrowserAdapter(snapshots=[after_cleared])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_cleared, snapshot=before_text, attempt=1),
            base_det,
        )
        is True
    )
    assert adapter_cleared.snapshot_calls == 1

    # Passed: URL/path advanced and no grid markers on fresh snapshot.
    before_url = make_snapshot(url="https://example.com/challenge")
    after_url = make_snapshot(url="https://example.com/done")
    adapter_url = _RecordingBrowserAdapter(snapshots=[after_url])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_url, snapshot=before_url, attempt=1),
            base_det,
        )
        is True
    )

    # Passed: tracked iframe selector disappeared even when ctx.snapshot is post-solve.
    iframe_det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.GRID,
        confidence=0.55,
        iframe_selector="#bframe",
    )
    adapter_iframe_gone = _RecordingBrowserAdapter(snapshots=[after_cleared])
    assert (
        plugin.verify(
            SolveContext(
                adapter=adapter_iframe_gone, snapshot=after_cleared, attempt=1
            ),
            iframe_det,
        )
        is True
    )

    # Not passed: grid marker still present (same URL).
    adapter_still_marker = _RecordingBrowserAdapter(snapshots=[before_text])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_still_marker, snapshot=before_text, attempt=1),
            base_det,
        )
        is False
    )

    # Not passed: grid marker still present even when URL changed.
    next_challenge = make_snapshot(
        url="https://example.com/challenge-2",
        dom_summary="Select all images with stairs",
    )
    adapter_new_marker = _RecordingBrowserAdapter(snapshots=[next_challenge])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_new_marker, snapshot=before_text, attempt=1),
            base_det,
        )
        is False
    )

    # Not passed: no error, no markers before/after, URL unchanged.
    unchanged = make_snapshot(url="https://example.com/challenge")
    adapter_unchanged = _RecordingBrowserAdapter(snapshots=[unchanged])
    assert (
        plugin.verify(
            SolveContext(adapter=adapter_unchanged, snapshot=unchanged, attempt=1),
            base_det,
        )
        is False
    )
