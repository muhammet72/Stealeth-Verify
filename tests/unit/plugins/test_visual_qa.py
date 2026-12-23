"""Unit tests for VisualQAPlugin and plugins._text."""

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
    InputField,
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
from stealth_verify.plugins._text import sanitize_context
from stealth_verify.plugins.visual_qa import VisualQAPlugin

_REQUIRED_CAPS = frozenset(
    {
        Capability.SCREENSHOT_ELEMENT,
        Capability.TYPE_HUMAN,
        Capability.CLICK_PLAIN,
    }
)


class _RecordingBrowserAdapter(FakeBrowserAdapter):
    """FakeBrowserAdapter that also records crop() selectors and returns PNG bytes."""

    def __init__(
        self,
        *,
        crop_bytes: bytes = b"cropped-challenge-png",
        capabilities: frozenset[Capability] = _REQUIRED_CAPS,
        snapshots: Sequence[PageSnapshot] = (),
    ) -> None:
        super().__init__(capabilities=capabilities, snapshots=snapshots)
        self._crop_bytes = crop_bytes
        self.cropped: list[str] = []

    def crop(self, selector: str) -> bytes:
        self.cropped.append(selector)
        return self._crop_bytes


def _make_field(
    field_id: str = "captcha_code",
    selector: str = "#captcha_code",
    *,
    placeholder: str | None = "Enter code",
    aria_label: str | None = None,
    label_text: str | None = None,
) -> InputField:
    return InputField(
        field_id=field_id,
        selector=selector,
        placeholder=placeholder,
        aria_label=aria_label,
        label_text=label_text,
    )


def _make_response(
    fields: dict[str, FieldAnswer],
    *,
    refused: bool = False,
    model: str = "gemini-test",
) -> VisionResponse:
    return VisionResponse(fields=fields, refused=refused, model=model)


def test_plugin_metadata() -> None:
    plugin = VisualQAPlugin()
    assert plugin.name == "visual_qa"
    assert plugin.challenge_type == ChallengeType.VISUAL_QA
    assert plugin.priority == 50
    assert plugin.requires == _REQUIRED_CAPS
    assert plugin.sends_to_external_ai is True


def test_sanitize_context_strips_control_format_collapses_and_caps() -> None:
    assert sanitize_context(None) is None
    assert sanitize_context("") is None
    assert sanitize_context("   \t\n\u200b\x00  ") is None

    dirty = "  Enter\u200b\x07\tcode\n\n\u202e here  "
    assert sanitize_context(dirty) == "Enter code here"

    long_text = "word " * 80
    result = sanitize_context(long_text)
    assert result is not None
    assert len(result) <= 200
    assert not result.endswith(" ")


def test_detect_hint_match_by_selector_and_hash_id() -> None:
    plugin = VisualQAPlugin()
    field_a = _make_field(field_id="code_a", selector='input[name="code_a"]')
    field_b = _make_field(field_id="code_b", selector='input[name="other"]')
    snap = make_snapshot(inputs=(field_a, field_b))
    hint = ChallengeHint(
        challenge_type=ChallengeType.VISUAL_QA,
        image_selector="#challenge-img",
        input_selectors=('input[name="code_a"]', "#code_b", "#code_b"),
        submit_selector="#submit-btn",
    )

    det = plugin.detect(snap, hint)

    assert det is not None
    assert det.plugin == "visual_qa"
    assert det.challenge_type == ChallengeType.VISUAL_QA
    assert det.confidence == 1.0
    assert det.image_selector == "#challenge-img"
    assert det.submit_selector == "#submit-btn"
    assert det.inputs == (field_a, field_b)


def test_detect_hint_no_match_returns_none() -> None:
    plugin = VisualQAPlugin()
    snap = make_snapshot(inputs=(_make_field(field_id="email", selector="#email"),))
    hint = ChallengeHint(
        image_selector="#challenge-img",
        input_selectors=("#missing-input",),
        submit_selector="#submit-btn",
    )

    assert plugin.detect(snap, hint) is None


def test_detect_hint_with_image_only_and_no_input_selectors_returns_none() -> None:
    plugin = VisualQAPlugin()
    snap = make_snapshot(inputs=(_make_field(),))
    hint = ChallengeHint(image_selector="#challenge-img")

    assert plugin.detect(snap, hint) is None


def test_detect_hint_wrong_challenge_type_returns_none() -> None:
    plugin = VisualQAPlugin()
    snap = make_snapshot(inputs=(_make_field(),))
    hint = ChallengeHint(
        challenge_type=ChallengeType.TURNSTILE,
        image_selector="#challenge-img",
        input_selectors=("#captcha_code",),
        submit_selector="#submit-btn",
    )

    assert plugin.detect(snap, hint) is None


@pytest.mark.parametrize(
    "field",
    [
        InputField(field_id="captcha_1", selector="#c1"),
        InputField(field_id="x", selector="#x", placeholder="Enter security code"),
        InputField(field_id="x", selector="#x", aria_label="Verification digits"),
        InputField(field_id="x", selector="#x", label_text="Doğrulama kodu"),
        InputField(field_id="x", selector="#x", placeholder="GÜVENLİK"),
        InputField(field_id="x", selector="#x", label_text="Güvenlik kodu"),
    ],
)
def test_detect_heuristic_turkish_and_english_keywords(field: InputField) -> None:
    plugin = VisualQAPlugin()
    snap = make_snapshot(inputs=(field,))

    det = plugin.detect(snap, None)

    assert det is not None
    assert det.plugin == "visual_qa"
    assert det.challenge_type == ChallengeType.VISUAL_QA
    assert det.confidence == 0.6
    assert det.image_selector is None
    assert det.submit_selector is None
    assert det.inputs == (field,)


def test_detect_negative_plain_email_form() -> None:
    plugin = VisualQAPlugin()
    snap = make_snapshot(
        inputs=(
            InputField(
                field_id="email",
                selector="#email",
                placeholder="you@example.com",
                label_text="Email address",
            ),
            InputField(
                field_id="password",
                selector="#password",
                placeholder="Password",
                aria_label="Account password",
            ),
        )
    )

    assert plugin.detect(snap, None) is None


def test_detect_is_deterministic() -> None:
    plugin = VisualQAPlugin()
    snap = make_snapshot(inputs=(_make_field(label_text="Doğrulama"),))

    first = plugin.detect(snap, None)
    second = plugin.detect(snap, None)

    assert first == second


def test_solve_happy_path_propagates_crop_sanitized_context_attempt_and_submits(
    caplog: pytest.LogCaptureFixture,
) -> None:
    plugin = VisualQAPlugin()
    raw_secret_url = "https://portal.example.com/secret-path"
    field_1 = _make_field(
        field_id="code_1",
        selector="#code_1",
        placeholder="  Enter\u200b first\tcode  ",
        aria_label="Enter first code",
        label_text="x" * 250,
    )
    field_2 = _make_field(
        field_id="code_2",
        selector="#code_2",
        placeholder=None,
        aria_label="\x00  Second\npart  ",
        label_text="Second part",
    )
    snap = make_snapshot(
        domain="portal.example.com",
        url=raw_secret_url,
        dom_summary="SENSITIVE_DOM_SUMMARY_TOKEN",
        inputs=(field_1, field_2),
    )
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=1.0,
        image_selector="#captcha-img",
        submit_selector="#verify-btn",
        inputs=(field_1, field_2),
    )
    adapter = _RecordingBrowserAdapter(
        crop_bytes=b"secret-crop-bytes",
        snapshots=[snap],
    )
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {
                    "code_1": FieldAnswer(
                        value="SECRET_VAL_1", parts=("AB", "12"), confidence=0.95
                    ),
                    "code_2": FieldAnswer(
                        value="SECRET_VAL_2", parts=(), confidence=0.9
                    ),
                }
            )
        ]
    )
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=2, vision=vision)

    with caplog.at_level(logging.DEBUG):
        plugin.solve(ctx, det)

    assert adapter.cropped == ["#captcha-img"]
    assert len(vision.requests) == 1
    req = vision.requests[0]
    assert req.image == b"secret-crop-bytes"
    assert req.mime == "image/png"
    assert req.attempt == 2
    assert req.expected_fields == (field_1, field_2)
    assert req.context_text == (
        "Enter first code",
        "x" * 200,
        "Second part",
    )
    for item in req.context_text:
        assert len(item) <= 200
        assert "\u200b" not in item
        assert "\x00" not in item
        assert raw_secret_url not in item
        assert "SENSITIVE_DOM_SUMMARY_TOKEN" not in item
        assert "SECRET_VAL_1" not in item
        assert "SECRET_VAL_2" not in item

    assert adapter.typed == [
        ("#code_1", "AB12"),
        ("#code_2", "SECRET_VAL_2"),
    ]
    assert adapter.clicked == ["#verify-btn"]

    log_output = caplog.text
    assert "secret-crop-bytes" not in log_output
    assert "SECRET_VAL_1" not in log_output
    assert "SECRET_VAL_2" not in log_output
    assert "AB12" not in log_output


def test_solve_reads_selectors_from_ctx_hint_when_detection_omits_them() -> None:
    plugin = VisualQAPlugin()
    field = _make_field()
    snap = make_snapshot(inputs=(field,))
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=0.6,
        inputs=(field,),
    )
    hint = ChallengeHint(image_selector="#hint-img", submit_selector="#hint-submit")
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {field.field_id: FieldAnswer(value="42", parts=(), confidence=0.9)}
            )
        ]
    )
    ctx = SolveContext(
        adapter=adapter, snapshot=snap, attempt=1, hint=hint, vision=vision
    )

    plugin.solve(ctx, det)

    assert adapter.cropped == ["#hint-img"]
    assert adapter.clicked == ["#hint-submit"]


def test_solve_without_vision_raises_sv_config_invalid() -> None:
    plugin = VisualQAPlugin()
    field = _make_field()
    snap = make_snapshot(inputs=(field,))
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=1.0,
        image_selector="#img",
        submit_selector="#submit",
        inputs=(field,),
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1, vision=None)

    with pytest.raises(TerminalError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_CONFIG_INVALID"
    assert adapter.cropped == []


@pytest.mark.parametrize(
    ("image_selector", "submit_selector", "expected_hint_name"),
    [
        (None, "#submit", "ChallengeHint.image_selector"),
        ("#img", None, "ChallengeHint.submit_selector"),
    ],
)
def test_solve_missing_selectors_raises_sv_config_invalid(
    image_selector: str | None,
    submit_selector: str | None,
    expected_hint_name: str,
) -> None:
    plugin = VisualQAPlugin()
    field = _make_field()
    snap = make_snapshot(inputs=(field,))
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=0.6,
        image_selector=image_selector,
        submit_selector=submit_selector,
        inputs=(field,),
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider()
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1, vision=vision)

    with pytest.raises(TerminalError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_CONFIG_INVALID"
    assert expected_hint_name in exc_info.value.message
    assert adapter.cropped == []
    assert vision.requests == []


def test_solve_refused_raises_sv_vision_low_confidence() -> None:
    plugin = VisualQAPlugin()
    field = _make_field()
    snap = make_snapshot(inputs=(field,))
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=1.0,
        image_selector="#img",
        submit_selector="#submit",
        inputs=(field,),
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(responses=[_make_response({}, refused=True)])
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1, vision=vision)

    with pytest.raises(RetryableError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_VISION_LOW_CONFIDENCE"
    assert adapter.typed == []
    assert adapter.clicked == []


def test_solve_missing_field_raises_sv_vision_low_confidence() -> None:
    plugin = VisualQAPlugin()
    field_a = _make_field(field_id="a", selector="#a")
    field_b = _make_field(field_id="b", selector="#b")
    snap = make_snapshot(inputs=(field_a, field_b))
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=1.0,
        image_selector="#img",
        submit_selector="#submit",
        inputs=(field_a, field_b),
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(
        responses=[
            _make_response({"a": FieldAnswer(value="1", parts=(), confidence=0.9)})
        ]
    )
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1, vision=vision)

    with pytest.raises(RetryableError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_VISION_LOW_CONFIDENCE"
    assert adapter.typed == []
    assert adapter.clicked == []


def test_solve_applies_answer_format() -> None:
    plugin = VisualQAPlugin()
    field = _make_field()
    snap = make_snapshot(inputs=(field,))
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=1.0,
        image_selector="#img",
        submit_selector="#submit",
        inputs=(field,),
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {
                    field.field_id: FieldAnswer(
                        value="1234", parts=("12", "34"), confidence=0.95
                    )
                }
            )
        ]
    )
    ctx = SolveContext(
        adapter=adapter,
        snapshot=snap,
        attempt=1,
        vision=vision,
        answer_format="{0}-{1} ({value})",
    )

    plugin.solve(ctx, det)

    assert adapter.typed == [(field.selector, "12-34 (1234)")]
    assert adapter.clicked == ["#submit"]


@pytest.mark.parametrize(
    ("parts", "value", "expected"),
    [
        (("12", "34"), "1234", "1234"),
        ((), "FALLBACK", "FALLBACK"),
    ],
)
def test_solve_applies_parts_joined_answer_format(
    parts: tuple[str, ...],
    value: str,
    expected: str,
) -> None:
    plugin = VisualQAPlugin()
    field = _make_field()
    snap = make_snapshot(inputs=(field,))
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=1.0,
        image_selector="#img",
        submit_selector="#submit",
        inputs=(field,),
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {field.field_id: FieldAnswer(value=value, parts=parts, confidence=0.95)}
            )
        ]
    )
    ctx = SolveContext(
        adapter=adapter,
        snapshot=snap,
        attempt=1,
        vision=vision,
        answer_format="{parts_joined}",
    )

    plugin.solve(ctx, det)

    assert adapter.typed == [(field.selector, expected)]
    assert adapter.clicked == ["#submit"]


@pytest.mark.parametrize("bad_format", ["{0}-{5}", "{unknown}", "{0", "{value.x}"])
def test_solve_bad_answer_format_raises_sv_config_invalid(bad_format: str) -> None:
    plugin = VisualQAPlugin()
    field = _make_field()
    snap = make_snapshot(inputs=(field,))
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=1.0,
        image_selector="#img",
        submit_selector="#submit",
        inputs=(field,),
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {
                    field.field_id: FieldAnswer(
                        value="1234", parts=("12",), confidence=0.95
                    )
                }
            )
        ]
    )
    ctx = SolveContext(
        adapter=adapter,
        snapshot=snap,
        attempt=1,
        vision=vision,
        answer_format=bad_format,
    )

    with pytest.raises(TerminalError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_CONFIG_INVALID"
    assert adapter.typed == []
    assert adapter.clicked == []


def test_verify_true_when_inputs_gone_and_false_when_present() -> None:
    plugin = VisualQAPlugin()
    field = _make_field(field_id="captcha_code", selector='input[name="code"]')
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=1.0,
        image_selector="#img",
        submit_selector="#submit",
        inputs=(field,),
    )
    cleared = make_snapshot(inputs=(InputField(field_id="home", selector="#home"),))
    same_selector = make_snapshot(
        inputs=(InputField(field_id="renamed", selector='input[name="code"]'),)
    )
    same_id = make_snapshot(
        inputs=(InputField(field_id="captcha_code", selector="#moved"),)
    )
    adapter = _RecordingBrowserAdapter(snapshots=[cleared])

    assert (
        plugin.verify(SolveContext(adapter=adapter, snapshot=cleared, attempt=1), det)
        is True
    )
    assert (
        plugin.verify(
            SolveContext(adapter=adapter, snapshot=same_selector, attempt=1), det
        )
        is False
    )
    assert (
        plugin.verify(SolveContext(adapter=adapter, snapshot=same_id, attempt=1), det)
        is False
    )

    empty_det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=0.6,
        inputs=(),
    )
    assert (
        plugin.verify(
            SolveContext(adapter=adapter, snapshot=cleared, attempt=1), empty_det
        )
        is False
    )


class _SpyVisualQAPlugin(VisualQAPlugin):
    def __init__(self) -> None:
        self.solve_calls = 0

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        self.solve_calls += 1
        super().solve(ctx, det)


def test_orchestrator_blocks_when_external_ai_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    plugin = _SpyVisualQAPlugin()
    field = _make_field()
    snap = make_snapshot(domain="example.com", inputs=(field,))
    hint = ChallengeHint(
        challenge_type=ChallengeType.VISUAL_QA,
        image_selector="#captcha-img",
        input_selectors=(field.selector,),
        submit_selector="#submit",
    )
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider()
    clock = FakeClock()
    orchestrator = Orchestrator(
        registry=PluginRegistry(builtin=(plugin,)),
        policy_engine=PolicyEngine(
            Policy(
                allowed_domains=("example.com",),
                plugins={"visual_qa": True},
                external_ai=ExternalAIPolicy(enabled=False),
            )
        ),
        budget=Budget(),
        sinks=(),
        vision=vision,
        clock=clock,
        sleep=FakeSleep(clock),
    )

    result = orchestrator.run(adapter, hint=hint)

    assert result.status == Status.BLOCKED
    assert result.error_code == "SV_POLICY_EXTERNAL_AI"
    assert result.vision_calls == 0
    assert plugin.solve_calls == 0
    assert vision.requests == []
    assert adapter.cropped == []


def test_orchestrator_counts_vision_calls_when_external_ai_enabled() -> None:
    plugin = _SpyVisualQAPlugin()
    field = _make_field()
    before_snap = make_snapshot(domain="example.com", inputs=(field,))
    after_snap = make_snapshot(
        domain="example.com",
        inputs=(InputField(field_id="done", selector="#done"),),
    )
    hint = ChallengeHint(
        challenge_type=ChallengeType.VISUAL_QA,
        image_selector="#captcha-img",
        input_selectors=(field.selector,),
        submit_selector="#submit",
    )
    adapter = _RecordingBrowserAdapter(snapshots=[before_snap, after_snap])
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {field.field_id: FieldAnswer(value="9876", parts=(), confidence=0.92)}
            )
        ]
    )
    clock = FakeClock()
    orchestrator = Orchestrator(
        registry=PluginRegistry(builtin=(plugin,)),
        policy_engine=PolicyEngine(
            Policy(
                allowed_domains=("example.com",),
                plugins={"visual_qa": True},
                external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
            )
        ),
        budget=Budget(),
        sinks=(),
        vision=vision,
        clock=clock,
        sleep=FakeSleep(clock),
    )

    result = orchestrator.run(adapter, hint=hint)

    assert result.status == Status.SOLVED
    assert result.plugin == "visual_qa"
    assert result.vision_calls == 1
    assert plugin.solve_calls == 1
    assert len(vision.requests) == 1
    assert vision.requests[0].attempt == 1
    assert adapter.cropped == ["#captcha-img"]
    assert adapter.typed == [(field.selector, "9876")]
    assert adapter.clicked == ["#submit"]


def _make_full_snapshot(
    *,
    url: str = "https://example.com/challenge",
    domain: str = "example.com",
    iframes: tuple = (),
    inputs: tuple[InputField, ...] = (),
    images: tuple = (),
    buttons: tuple = (),
    audios: tuple = (),
    controls: tuple = (),
) -> PageSnapshot:
    return PageSnapshot(
        url=url,
        domain=domain,
        title="Challenge Page",
        mode=make_snapshot().mode,
        dom_summary="",
        iframes=iframes,
        inputs=inputs,
        images=images,
        buttons=buttons,
        audios=audios,
        controls=controls,
        captured_at=0.0,
    )


def test_zero_hint_visual_qa_detect_solve_verify_and_orchestrator() -> None:
    from stealth_verify.contracts import PageElement

    plugin = VisualQAPlugin()
    img = PageElement(
        selector="#captcha-img",
        tag="img",
        element_id="captcha-img",
        width=220,
        height=70,
        form_id="captcha-form",
    )
    field = _make_field(field_id="captcha_code", selector="#captcha_code")
    ctrl = PageElement(
        selector="#captcha_code",
        tag="input",
        element_id="captcha_code",
        input_type="text",
        form_id="captcha-form",
    )
    submit = PageElement(
        selector="#verify-btn",
        tag="button",
        element_id="verify-btn",
        input_type="submit",
        text="Verify",
        form_id="captcha-form",
    )
    before_snap = _make_full_snapshot(
        images=(img,),
        inputs=(field,),
        buttons=(submit,),
        controls=(ctrl,),
    )
    after_snap = _make_full_snapshot(
        url="https://example.com/challenge",
        inputs=(InputField(field_id="home", selector="#home"),),
    )

    det = plugin.detect(before_snap, None)
    assert det is not None
    assert det.plugin == "visual_qa"
    assert det.challenge_type == ChallengeType.VISUAL_QA
    assert det.image_selector == "#captcha-img"
    assert det.submit_selector == "#verify-btn"
    assert det.inputs == (field,)

    # Explicit VISUAL_QA hint without selectors also runs auto-discovery.
    det_typed_hint = plugin.detect(
        before_snap, ChallengeHint(challenge_type=ChallengeType.VISUAL_QA)
    )
    assert det_typed_hint == det

    adapter = _RecordingBrowserAdapter(snapshots=[before_snap, after_snap])
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {field.field_id: FieldAnswer(value="ABCD", parts=(), confidence=0.95)}
            )
        ]
    )
    clock = FakeClock()
    orchestrator = Orchestrator(
        registry=PluginRegistry(builtin=(plugin,)),
        policy_engine=PolicyEngine(
            Policy(
                allowed_domains=("example.com",),
                plugins={"visual_qa": True},
                external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
            )
        ),
        budget=Budget(),
        sinks=(),
        vision=vision,
        clock=clock,
        sleep=FakeSleep(clock),
    )
    result = orchestrator.run(adapter, hint=None)

    assert result.status == Status.SOLVED
    assert result.plugin == "visual_qa"
    assert adapter.cropped == ["#captcha-img"]
    assert adapter.typed == [("#captcha_code", "ABCD")]
    assert adapter.clicked == ["#verify-btn"]


def test_zero_hint_visual_qa_hint_overrides_detection_selectors() -> None:
    plugin = VisualQAPlugin()
    field = _make_field(field_id="captcha_code", selector="#captcha_code")
    snap = _make_full_snapshot(inputs=(field,))
    det = Detection(
        plugin="visual_qa",
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=0.75,
        image_selector="#auto-img",
        submit_selector="#auto-btn",
        inputs=(field,),
    )
    hint = ChallengeHint(image_selector="#hint-img", submit_selector="#hint-btn")
    adapter = _RecordingBrowserAdapter(snapshots=[snap])
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {field.field_id: FieldAnswer(value="1234", parts=(), confidence=0.9)}
            )
        ]
    )

    plugin.solve(
        SolveContext(
            adapter=adapter, snapshot=snap, attempt=1, hint=hint, vision=vision
        ),
        det,
    )

    assert adapter.cropped == ["#hint-img"]
    assert adapter.clicked == ["#hint-btn"]


def test_zero_hint_visual_qa_verify_checks_image_input_and_url_change() -> None:
    from stealth_verify.contracts import PageElement

    plugin = VisualQAPlugin()
    img = PageElement(selector="#captcha-img", tag="img", element_id="captcha-img")
    field = _make_field(field_id="captcha_code", selector="#captcha_code")
    det = Detection(
        plugin="visual_qa",
        challenge_type=ChallengeType.VISUAL_QA,
        confidence=0.75,
        image_selector="#captcha-img",
        submit_selector="#verify-btn",
        inputs=(field,),
    )
    same_url = "https://example.com/challenge"
    adapter = _RecordingBrowserAdapter(snapshots=[_make_full_snapshot(url=same_url)])

    # Image still present even if input vanished -> False.
    assert (
        plugin.verify(
            SolveContext(
                adapter=adapter,
                snapshot=_make_full_snapshot(url=same_url, images=(img,)),
                attempt=1,
            ),
            det,
        )
        is False
    )
    # Input still present even if image vanished -> False.
    assert (
        plugin.verify(
            SolveContext(
                adapter=adapter,
                snapshot=_make_full_snapshot(url=same_url, inputs=(field,)),
                attempt=1,
            ),
            det,
        )
        is False
    )
    # Both gone on same URL -> True.
    assert (
        plugin.verify(
            SolveContext(
                adapter=adapter,
                snapshot=_make_full_snapshot(url=same_url),
                attempt=1,
            ),
            det,
        )
        is True
    )

    # URL changed after solve() -> True even if selectors remain.
    vision = FakeVisionProvider(
        responses=[
            _make_response(
                {field.field_id: FieldAnswer(value="42", parts=(), confidence=0.95)}
            )
        ]
    )
    before = _make_full_snapshot(url=same_url, images=(img,), inputs=(field,))
    moved = _make_full_snapshot(
        url="https://example.com/dashboard", images=(img,), inputs=(field,)
    )
    plugin.solve(
        SolveContext(adapter=adapter, snapshot=before, attempt=1, vision=vision),
        det,
    )
    assert (
        plugin.verify(SolveContext(adapter=adapter, snapshot=moved, attempt=1), det)
        is True
    )


def test_zero_hint_visual_qa_declines_login_turnstile_audio_and_stubs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.contracts import PageElement
    from stealth_verify.plugins import visual_qa as vqa_mod

    plugin = VisualQAPlugin()
    login_snap = _make_full_snapshot(
        images=(
            PageElement(
                selector="#logo",
                tag="img",
                element_id="logo",
                classes=("logo",),
                width=180,
                height=50,
            ),
        ),
        inputs=(
            InputField(field_id="email", selector="#email", placeholder="Email"),
            InputField(
                field_id="password", selector="#password", placeholder="Password"
            ),
        ),
        buttons=(
            PageElement(
                selector="#login-btn",
                tag="button",
                input_type="submit",
                text="Log in",
            ),
        ),
        controls=(
            PageElement(
                selector="#email", tag="input", element_id="email", input_type="email"
            ),
            PageElement(
                selector="#password",
                tag="input",
                element_id="password",
                input_type="password",
            ),
        ),
    )
    assert plugin.detect(login_snap, None) is None

    challenge_img = PageElement(
        selector="#captcha-img",
        tag="img",
        element_id="captcha-img",
        width=220,
        height=70,
        form_id="f1",
    )
    challenge_inp = _make_field(field_id="captcha_code", selector="#captcha_code")
    challenge_ctrl = PageElement(
        selector="#captcha_code",
        tag="input",
        element_id="captcha_code",
        input_type="text",
        form_id="f1",
    )
    challenge_btn = PageElement(
        selector="#verify",
        tag="button",
        input_type="submit",
        text="Verify",
        form_id="f1",
    )
    turnstile_snap = _make_full_snapshot(
        images=(challenge_img,),
        inputs=(
            challenge_inp,
            InputField(
                field_id="cf-turnstile-response", selector="#cf-turnstile-response"
            ),
        ),
        buttons=(challenge_btn,),
        controls=(challenge_ctrl,),
    )
    assert plugin.detect(turnstile_snap, None) is None

    audio_snap = _make_full_snapshot(
        images=(challenge_img,),
        audios=(
            PageElement(
                selector="#captcha-audio",
                tag="audio",
                element_id="captcha-audio",
                form_id="f1",
            ),
        ),
        inputs=(challenge_inp,),
        buttons=(challenge_btn,),
        controls=(challenge_ctrl,),
    )
    assert plugin.detect(audio_snap, None) is None

    plain_challenge = _make_full_snapshot(
        images=(challenge_img,),
        inputs=(challenge_inp,),
        buttons=(challenge_btn,),
        controls=(challenge_ctrl,),
    )
    assert plugin.detect(plain_challenge, None) is not None

    monkeypatch.setattr(vqa_mod, "has_grid_challenge", lambda _s: True)
    assert plugin.detect(plain_challenge, None) is None

    monkeypatch.setattr(vqa_mod, "has_grid_challenge", lambda _s: False)
    monkeypatch.setattr(vqa_mod, "has_slider_challenge", lambda _s: True)
    assert plugin.detect(plain_challenge, None) is None


def test_zero_hint_visual_qa_real_grid_and_slider_guards() -> None:
    from stealth_verify.contracts import PageElement

    plugin = VisualQAPlugin()

    grid_tiles = tuple(
        PageElement(
            selector=f"#tile-{i}",
            tag="img",
            element_id=f"tile-{i}",
            parent_group="#grid-box",
            form_id="grid-form",
            width=100,
            height=100,
            data_index=i - 1,
        )
        for i in range(1, 10)
    )
    grid_snap = _make_full_snapshot(
        images=(
            *grid_tiles,
            PageElement(
                selector="#captcha-img",
                tag="img",
                element_id="captcha-img",
                width=220,
                height=70,
                form_id="f1",
            ),
        ),
        inputs=(_make_field(field_id="captcha_code", selector="#captcha_code"),),
        buttons=(
            PageElement(
                selector="#verify",
                tag="button",
                input_type="submit",
                text="Verify",
                form_id="f1",
            ),
        ),
        controls=(
            PageElement(
                selector="#captcha_code",
                tag="input",
                element_id="captcha_code",
                input_type="text",
                form_id="f1",
            ),
        ),
    )
    assert plugin.detect(grid_snap, None) is None

    slider_snap = _make_full_snapshot(
        images=(
            PageElement(
                selector="#captcha-img",
                tag="img",
                element_id="captcha-img",
                width=220,
                height=70,
                form_id="f1",
            ),
            PageElement(
                selector="#slider-bg",
                tag="img",
                element_id="slider-bg",
                parent_group="#slider-box",
                width=300,
                height=150,
            ),
        ),
        inputs=(_make_field(field_id="captcha_code", selector="#captcha_code"),),
        buttons=(
            PageElement(
                selector="#verify",
                tag="button",
                input_type="submit",
                text="Verify",
                form_id="f1",
            ),
        ),
        controls=(
            PageElement(
                selector="#captcha_code",
                tag="input",
                element_id="captcha_code",
                input_type="text",
                form_id="f1",
            ),
            PageElement(
                selector="#slider-handle",
                tag="div",
                element_id="slider-handle",
                role="slider",
                classes=("slider-handle",),
                parent_group="#slider-box",
            ),
        ),
    )
    assert plugin.detect(slider_snap, None) is None
