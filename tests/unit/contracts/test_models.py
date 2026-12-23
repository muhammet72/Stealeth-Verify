"""Tests for contracts Pydantic models, constraints, and policy validation."""

from __future__ import annotations

import inspect
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

import stealth_verify.contracts as contracts
from stealth_verify.contracts import (
    Budget,
    ChallengeHint,
    ChallengeType,
    DebugArtifact,
    DebugPolicy,
    Detection,
    ExternalAIPolicy,
    FieldAnswer,
    IframeInfo,
    InputField,
    PageElement,
    PageSnapshot,
    Policy,
    SessionMode,
    Status,
    VerificationResult,
    VisionRequest,
    VisionResponse,
)


def _all_contract_models() -> list[type[BaseModel]]:
    models: list[type[BaseModel]] = []
    for name in contracts.__all__:
        obj = getattr(contracts, name)
        if inspect.isclass(obj) and issubclass(obj, BaseModel) and obj is not BaseModel:
            models.append(obj)
    return sorted(models, key=lambda cls: cls.__name__)


def _sample_instances() -> list[BaseModel]:
    field = InputField(field_id="captcha_input", selector="#captcha")
    iframe = IframeInfo(
        selector="iframe.cf", name="cf", src_domain="challenges.example.com", title="t"
    )
    elem = PageElement(selector="#btn", tag="button", text="Verify")
    snap = PageSnapshot(
        url="https://example.com/login",
        domain="example.com",
        title="Login",
        mode=SessionMode.CDP,
        dom_summary="<form/>",
        iframes=(iframe,),
        inputs=(field,),
        buttons=(elem,),
        captured_at=1.0,
    )
    answer = FieldAnswer(value="Mavi99214", parts=("Mavi", "99214"), confidence=0.9)
    artifact = DebugArtifact(screenshot_png=b"png", size_bytes=3, redacted=True)
    return [
        field,
        iframe,
        elem,
        snap,
        answer,
        VisionRequest(
            image=b"img",
            mime="image/png",
            context_text=("Enter code",),
            expected_fields=(field,),
        ),
        VisionResponse(fields={"captcha_input": answer}, refused=False, model="m"),
        Budget(),
        artifact,
        VerificationResult(
            status=Status.SOLVED,
            challenge_type=ChallengeType.VISUAL_QA,
            plugin="visual_qa",
            attempts=1,
            elapsed_time=0.5,
            vision_calls=1,
            sb_version="4.60.4",
            session_mode=SessionMode.CDP,
            error_code=None,
            error_message=None,
            audit_id="audit-1",
            debug_artifacts=artifact,
        ),
        ChallengeHint(
            image_selector="#img",
            input_selectors=("#captcha",),
            submit_selector="#submit",
            challenge_type=ChallengeType.VISUAL_QA,
        ),
        ExternalAIPolicy(),
        DebugPolicy(),
        Policy(),
        Detection(
            plugin="visual_qa",
            challenge_type=ChallengeType.VISUAL_QA,
            confidence=0.8,
            image_selector="#img",
            iframe_selector=None,
            inputs=(field,),
            submit_selector="#submit",
        ),
    ]


def test_all_expected_models_are_exported_and_frozen() -> None:
    expected = {
        "Budget",
        "ChallengeHint",
        "DebugArtifact",
        "DebugPolicy",
        "Detection",
        "ExternalAIPolicy",
        "FieldAnswer",
        "IframeInfo",
        "InputField",
        "PageElement",
        "PageSnapshot",
        "Policy",
        "VerificationResult",
        "VisionRequest",
        "VisionResponse",
    }
    found = {cls.__name__ for cls in _all_contract_models()}
    assert found == expected

    samples = _sample_instances()
    assert {type(item).__name__ for item in samples} == expected
    for item in samples:
        first_field = next(iter(type(item).model_fields))
        with pytest.raises((ValidationError, TypeError)):
            setattr(item, first_field, None)


def test_every_model_field_has_non_empty_description() -> None:
    models = _all_contract_models()
    assert models
    missing: list[str] = []
    for model_cls in models:
        for field_name, field_info in model_cls.model_fields.items():
            desc = field_info.description
            if not isinstance(desc, str) or not desc.strip():
                missing.append(f"{model_cls.__name__}.{field_name}")
    assert not missing, f"Fields missing non-empty description: {missing}"


def test_extra_fields_forbidden() -> None:
    with pytest.raises(ValidationError):
        Budget(unknown_option=1)  # type: ignore[call-arg]


@pytest.mark.parametrize("bad_confidence", [-0.01, 1.01, -10.0, 2.0])
def test_confidence_bounds(bad_confidence: float) -> None:
    with pytest.raises(ValidationError):
        FieldAnswer(value="abc", confidence=bad_confidence)
    with pytest.raises(ValidationError):
        Detection(
            plugin="p",
            challenge_type=ChallengeType.TURNSTILE,
            confidence=bad_confidence,
        )


def test_vision_request_context_text_length() -> None:
    ok = VisionRequest(image=b"x", mime="image/png", context_text=("a" * 200,))
    assert len(ok.context_text[0]) == 200

    with pytest.raises(ValidationError):
        VisionRequest(image=b"x", mime="image/png", context_text=("a" * 201,))


def test_vision_request_attempt_default_bounds_and_round_trip() -> None:
    default_req = VisionRequest(image=b"x", mime="image/png")
    assert default_req.attempt == 1

    with pytest.raises(ValidationError):
        VisionRequest(image=b"x", mime="image/png", attempt=0)

    req = VisionRequest(image=b"x", mime="image/png", attempt=2)
    restored = VisionRequest.model_validate_json(req.model_dump_json())
    assert restored.attempt == 2
    assert restored == req


def test_budget_defaults_and_bounds() -> None:
    default = Budget()
    assert default.max_attempts == 3
    assert default.max_total_seconds == 60.0
    assert default.max_vision_calls == 4

    ok = Budget(max_attempts=1, max_total_seconds=0.1, max_vision_calls=0)
    assert ok.max_vision_calls == 0

    for kwargs in (
        {"max_attempts": 0},
        {"max_total_seconds": 0.0},
        {"max_total_seconds": -1.0},
        {"max_vision_calls": -1},
    ):
        with pytest.raises(ValidationError):
            Budget(**kwargs)


def test_page_snapshot_strips_url_and_normalizes_domain() -> None:
    snap = PageSnapshot(
        url="https://user:secret@Example.COM:8443/login?token=abc#frag",
        domain="EXAMPLE.COM",
        title="Login",
        mode=SessionMode.UC,
        dom_summary="",
        captured_at=10.0,
    )
    assert snap.url == "https://example.com:8443/login"
    assert snap.domain == "example.com"


def test_page_snapshot_ipv6_and_hostless_urls() -> None:
    ipv6 = PageSnapshot(
        url="http://user:pw@[::1]:8080/test?x=1#y",
        domain="::1",
        title="Local",
        mode=SessionMode.WEBDRIVER,
        dom_summary="",
        captured_at=1.0,
    )
    assert ipv6.url == "http://[::1]:8080/test"
    assert ipv6.domain == "::1"

    blank = PageSnapshot(
        url="about:blank?foo=bar#baz",
        domain="",
        title="",
        mode=SessionMode.PURE_CDP,
        dom_summary="",
        captured_at=1.0,
    )
    assert blank.url == "about:blank"
    assert blank.domain == ""


@pytest.mark.parametrize(
    ("url", "domain"),
    [
        ("https://example.com/login", "evil.example"),
        ("https://sub.example.com/login", "example.com"),
        ("about:blank", "example.com"),
        ("file:///tmp/page.html", "localhost"),
    ],
)
def test_page_snapshot_rejects_domain_mismatch(url: str, domain: str) -> None:
    with pytest.raises(ValidationError):
        PageSnapshot(
            url=url,
            domain=domain,
            title="Test",
            mode=SessionMode.CDP,
            dom_summary="",
            captured_at=1.0,
        )


def test_repr_hides_sensitive_values_and_bytes() -> None:
    answer = FieldAnswer(
        value="SECRET_ANSWER_123",
        parts=("SECRET_PART_A", "99214"),
        confidence=0.95,
    )
    assert "SECRET_ANSWER_123" not in repr(answer)
    assert "SECRET_PART_A" not in repr(answer)

    req = VisionRequest(image=b"UNIQUE_PNG_SECRET_BYTES", mime="image/png")
    assert "UNIQUE_PNG_SECRET_BYTES" not in repr(req)

    artifact = DebugArtifact(
        screenshot_png=b"DEBUG_PNG_SECRET_BYTES", size_bytes=22, redacted=True
    )
    assert "DEBUG_PNG_SECRET_BYTES" not in repr(artifact)

    result = VerificationResult(
        status=Status.SOLVED,
        challenge_type=ChallengeType.TURNSTILE,
        plugin="turnstile",
        attempts=1,
        elapsed_time=1.0,
        vision_calls=0,
        sb_version="4.60.4",
        session_mode=None,
        error_code=None,
        error_message=None,
        audit_id="a1",
        debug_artifacts=artifact,
    )
    assert result.session_mode is None
    assert "DEBUG_PNG_SECRET_BYTES" not in repr(result)
    assert "debug_artifacts" not in repr(result)


def test_policy_defaults() -> None:
    policy = Policy()
    assert policy.allowed_domains == ()
    assert policy.plugins == {}
    assert policy.external_ai.enabled is False
    assert policy.external_ai.provider is None
    assert policy.external_ai.send == "crop_only"
    assert policy.debug_artifacts.enabled is False
    assert policy.debug_artifacts.max_bytes == 200_000
    assert policy.debug_artifacts.redact is True
    assert policy.allow_mode_switch is False
    assert policy.answer_format == {}


def test_policy_normalizes_valid_domains() -> None:
    policy = Policy(
        allowed_domains=[
            "  Portal.Example.COM. ",
            "*.Internal-System.Local.",
            "a.b.example.org",
        ]
    )
    assert policy.allowed_domains == (
        "portal.example.com",
        "*.internal-system.local",
        "a.b.example.org",
    )


@pytest.mark.parametrize(
    "pattern",
    [
        "",
        "   ",
        ".",
        "*",
        "*.*",
        "*.*.example.com",
        "*.com",
        "*.",
        "*.example.",
        "sub.*.example.com",
        "*example.com",
        "example.*",
        "*..com",
        "*.a..b",
    ],
)
def test_policy_rejects_allow_all_and_invalid_wildcards(pattern: str) -> None:
    with pytest.raises(ValidationError):
        Policy(allowed_domains=(pattern,))


def test_policy_external_ai_rejects_non_crop_only() -> None:
    bad: Any = "full_page"
    with pytest.raises(ValidationError):
        ExternalAIPolicy(enabled=True, provider="gemini", send=bad)


def test_input_field_filled_default_and_frozen() -> None:
    default_field = InputField(field_id="token", selector="#token")
    assert default_field.filled is False

    filled_field = InputField(field_id="token", selector="#token", filled=True)
    assert filled_field.filled is True
    with pytest.raises(ValidationError):
        filled_field.filled = False  # type: ignore[misc]


def test_debug_artifact_sanitizes_url_and_defaults() -> None:
    artifact = DebugArtifact(
        screenshot_png=b"secret-png-bytes",
        size_bytes=16,
        redacted=True,
        url="https://user:pw@Portal.Example.COM:8443/check?token=abc#frag",
    )
    assert artifact.url == "https://portal.example.com:8443/check"
    assert artifact.masked_regions == 0
    assert artifact.truncated is False
    assert "secret-png-bytes" not in repr(artifact)

    minimal = DebugArtifact(size_bytes=0, redacted=True)
    assert minimal.url is None
    assert minimal.screenshot_png is None


def test_challenge_type_grid_and_hint_tile_selectors() -> None:
    assert ChallengeType.GRID == "grid"
    assert ChallengeType.GRID.value == "grid"

    default_hint = ChallengeHint()
    assert default_hint.tile_selectors == ()

    hint = ChallengeHint(
        image_selector="#grid",
        tile_selectors=("#t1", "#t2", "#t3"),
        submit_selector="#submit",
        challenge_type=ChallengeType.GRID,
    )
    assert hint.tile_selectors == ("#t1", "#t2", "#t3")
    with pytest.raises(ValidationError):
        hint.tile_selectors = ()  # type: ignore[misc]

    schema_props = set(ChallengeHint.model_json_schema()["properties"])
    assert {
        "challenge_type",
        "image_selector",
        "input_selectors",
        "submit_selector",
        "tile_selectors",
    }.issubset(schema_props)


def test_challenge_type_slider_and_hint_slider_selectors() -> None:
    assert ChallengeType.SLIDER == "slider"
    assert ChallengeType.SLIDER.value == "slider"

    default_hint = ChallengeHint()
    assert default_hint.slider_selector is None
    assert default_hint.track_selector is None

    hint = ChallengeHint(
        image_selector="#bg",
        slider_selector="#handle",
        track_selector="#piece",
        challenge_type=ChallengeType.SLIDER,
    )
    assert hint.slider_selector == "#handle"
    assert hint.track_selector == "#piece"
    with pytest.raises(ValidationError):
        hint.slider_selector = None  # type: ignore[misc]

    schema_props = set(ChallengeHint.model_json_schema()["properties"])
    assert {
        "slider_selector",
        "track_selector",
    }.issubset(schema_props)


def test_challenge_type_audio_and_hint_audio_selector() -> None:
    assert ChallengeType.AUDIO == "audio"
    assert ChallengeType.AUDIO.value == "audio"

    default_hint = ChallengeHint()
    assert default_hint.audio_selector is None

    hint = ChallengeHint(
        audio_selector="#audio-el",
        input_selectors=("#audio-input",),
        submit_selector="#submit",
        challenge_type=ChallengeType.AUDIO,
    )
    assert hint.audio_selector == "#audio-el"
    with pytest.raises(ValidationError):
        hint.audio_selector = None  # type: ignore[misc]

    schema_props = set(ChallengeHint.model_json_schema()["properties"])
    assert "audio_selector" in schema_props


def test_page_element_frozen_extra_forbid_text_truncation_and_bounds() -> None:
    raw = "A\x00\u200b" + ("x" * 250)
    elem = PageElement(
        selector="#tile1",
        tag="img",
        role="img",
        element_id="tile1",
        classes=("tile", "active"),
        text=raw,
        width=100,
        height=80,
        data_index=0,
    )
    assert len(elem.text) == 200
    assert "\x00" not in elem.text
    assert "\u200b" not in elem.text
    assert elem.text.startswith("Ax")

    with pytest.raises(ValidationError):
        elem.tag = "div"  # type: ignore[misc]

    with pytest.raises(ValidationError):
        PageElement(selector="#x", tag="div", extra_attr="nope")  # type: ignore[call-arg]

    for kwargs in ({"width": -1}, {"height": -1}, {"data_index": -1}):
        with pytest.raises(ValidationError):
            PageElement(selector="#x", tag="img", **kwargs)


def test_faz1_defaults_backward_compat_and_challenge_types() -> None:
    snap = PageSnapshot(
        url="https://example.com/",
        domain="example.com",
        title="T",
        mode=SessionMode.CDP,
        dom_summary="",
        captured_at=0.0,
    )
    assert snap.images == ()
    assert snap.buttons == ()
    assert snap.audios == ()
    assert snap.controls == ()

    iframe = IframeInfo(selector="iframe:nth-of-type(1)")
    assert iframe.data_attrs == ()

    det = Detection(
        plugin="p",
        challenge_type=ChallengeType.TURNSTILE,
        confidence=0.9,
    )
    assert det.tile_selectors == ()
    assert det.slider_selector is None
    assert det.track_selector is None
    assert det.audio_selector is None

    members = [m.value for m in ChallengeType]
    assert members[-6:] == [
        "audio",
        "recaptcha",
        "hcaptcha",
        "datadome",
        "friendly_captcha",
        "funcaptcha",
    ]
