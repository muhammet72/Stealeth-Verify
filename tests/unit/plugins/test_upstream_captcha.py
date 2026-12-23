"""Unit tests for UpstreamCaptchaPlugin."""

from __future__ import annotations

import pytest
from conftest import FakeBrowserAdapter, FakeClock, FakeSleep, make_snapshot

from stealth_verify import Policy, StealthVerifier
from stealth_verify.contracts import (
    Budget,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    IframeInfo,
    InputField,
    PageElement,
    PageSnapshot,
    SolveContext,
    Status,
)
from stealth_verify.contracts.errors import CapabilityMissingError
from stealth_verify.core.orchestrator import Orchestrator
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.registry import PluginRegistry
from stealth_verify.plugins.turnstile import SOLVE_CHAIN
from stealth_verify.plugins.upstream_captcha import UpstreamCaptchaPlugin

_FUNCAPTCHA_MSG = (
    "FunCaptcha (Arkose Labs) solving is not supported by upstream SeleniumBase."
)
_NO_CAP_MSG = "No captcha capability (captcha.auto/gui_click/gui_keyboard) available"


def _control(classes: tuple[str, ...], selector: str = "div.widget") -> PageElement:
    return PageElement(selector=selector, tag="div", classes=classes)


def _snap(
    domain: str = "example.com",
    *,
    title: str = "Test Page",
    dom_summary: str = "",
    iframes: tuple[IframeInfo, ...] = (),
    inputs: tuple[InputField, ...] = (),
    controls: tuple[PageElement, ...] = (),
) -> PageSnapshot:
    return PageSnapshot(
        url=f"https://{domain}/",
        domain=domain,
        title=title,
        mode=make_snapshot().mode,
        dom_summary=dom_summary,
        iframes=iframes,
        inputs=inputs,
        controls=controls,
        captured_at=0.0,
    )


def test_plugin_metadata() -> None:
    plugin = UpstreamCaptchaPlugin()
    assert plugin.name == "upstream_captcha"
    assert plugin.challenge_type == ChallengeType.UNKNOWN
    assert plugin.priority == 90
    assert plugin.requires == frozenset()
    assert plugin.sends_to_external_ai is False
    assert SOLVE_CHAIN == (
        Capability.CAPTCHA_AUTO,
        Capability.CAPTCHA_GUI_CLICK,
        Capability.CAPTCHA_GUI_KEYBOARD,
    )


@pytest.mark.parametrize(
    ("snap", "expected_type", "expected_conf", "expected_iframe", "expected_inputs"),
    [
        # reCAPTCHA via recaptcha.net
        (
            _snap(
                iframes=(
                    IframeInfo(selector="iframe#rc", src_domain="www.recaptcha.net"),
                ),
            ),
            ChallengeType.RECAPTCHA,
            0.95,
            "iframe#rc",
            (),
        ),
        # reCAPTCHA via google.com corroborated by title
        (
            _snap(
                iframes=(
                    IframeInfo(
                        selector="iframe#rc-google",
                        src_domain="www.google.com",
                        title="reCAPTCHA",
                    ),
                ),
            ),
            ChallengeType.RECAPTCHA,
            0.95,
            "iframe#rc-google",
            (),
        ),
        # reCAPTCHA via gstatic.com corroborated by token input
        (
            _snap(
                iframes=(
                    IframeInfo(selector="iframe#rc-gs", src_domain="www.gstatic.com"),
                ),
                inputs=(
                    InputField(
                        field_id="g-recaptcha-response",
                        selector="#g-recaptcha-response",
                    ),
                ),
            ),
            ChallengeType.RECAPTCHA,
            0.95,
            "iframe#rc-gs",
            (
                InputField(
                    field_id="g-recaptcha-response",
                    selector="#g-recaptcha-response",
                ),
            ),
        ),
        # reCAPTCHA via google.com corroborated by control class
        (
            _snap(
                iframes=(IframeInfo(selector="iframe#rc-g", src_domain="google.com"),),
                controls=(_control(("g-recaptcha",), "div.g-recaptcha"),),
            ),
            ChallengeType.RECAPTCHA,
            0.95,
            "iframe#rc-g",
            (),
        ),
        # reCAPTCHA token only
        (
            _snap(
                inputs=(
                    InputField(
                        field_id="token-0",
                        selector='textarea[name="g-recaptcha-response"]',
                    ),
                ),
            ),
            ChallengeType.RECAPTCHA,
            0.9,
            None,
            (
                InputField(
                    field_id="token-0",
                    selector='textarea[name="g-recaptcha-response"]',
                ),
            ),
        ),
        # reCAPTCHA control only
        (
            _snap(controls=(_control(("g-recaptcha",)),)),
            ChallengeType.RECAPTCHA,
            0.8,
            None,
            (),
        ),
        # hCaptcha / Incapsula
        (
            _snap(
                iframes=(
                    IframeInfo(
                        selector="iframe#hc", src_domain="newassets.hcaptcha.com"
                    ),
                ),
            ),
            ChallengeType.HCAPTCHA,
            0.95,
            "iframe#hc",
            (),
        ),
        (
            _snap(
                iframes=(
                    IframeInfo(
                        selector="iframe#incapsula",
                        src_domain=None,
                        data_attrs=("data-hcaptcha-widget-id",),
                    ),
                ),
                inputs=(
                    InputField(
                        field_id="h-captcha-response",
                        selector="#h-captcha-response",
                    ),
                ),
            ),
            ChallengeType.HCAPTCHA,
            0.9,
            "iframe#incapsula",
            (
                InputField(
                    field_id="h-captcha-response",
                    selector="#h-captcha-response",
                ),
            ),
        ),
        (
            _snap(controls=(_control(("h-captcha",)),)),
            ChallengeType.HCAPTCHA,
            0.8,
            None,
            (),
        ),
        # DataDome
        (
            _snap(
                iframes=(
                    IframeInfo(
                        selector="iframe#dd", src_domain="geo.captcha-delivery.com"
                    ),
                ),
            ),
            ChallengeType.DATADOME,
            0.95,
            "iframe#dd",
            (),
        ),
        # Friendly Captcha (.com and .eu)
        (
            _snap(
                iframes=(
                    IframeInfo(
                        selector="iframe#frc-com",
                        src_domain="api.friendlycaptcha.com",
                    ),
                ),
            ),
            ChallengeType.FRIENDLY_CAPTCHA,
            0.95,
            "iframe#frc-com",
            (),
        ),
        (
            _snap(
                iframes=(
                    IframeInfo(
                        selector="iframe#frc-eu",
                        src_domain="eu-api.friendlycaptcha.eu",
                    ),
                ),
            ),
            ChallengeType.FRIENDLY_CAPTCHA,
            0.95,
            "iframe#frc-eu",
            (),
        ),
        (
            _snap(
                iframes=(
                    IframeInfo(
                        selector="iframe#frc-data",
                        src_domain=None,
                        data_attrs=("data--frc-frame-id",),
                    ),
                ),
                inputs=(
                    InputField(
                        field_id="frc-captcha-solution",
                        selector="#frc-captcha-solution",
                    ),
                ),
            ),
            ChallengeType.FRIENDLY_CAPTCHA,
            0.9,
            "iframe#frc-data",
            (
                InputField(
                    field_id="frc-captcha-solution",
                    selector="#frc-captcha-solution",
                ),
            ),
        ),
        (
            _snap(controls=(_control(("frc-captcha",)),)),
            ChallengeType.FRIENDLY_CAPTCHA,
            0.8,
            None,
            (),
        ),
        # FunCaptcha (arkoselabs.com, funcaptcha.com, fc-token, FunCaptcha-Token)
        (
            _snap(
                iframes=(
                    IframeInfo(selector="iframe#fc", src_domain="cdn.arkoselabs.com"),
                ),
            ),
            ChallengeType.FUNCAPTCHA,
            0.95,
            "iframe#fc",
            (),
        ),
        (
            _snap(
                iframes=(
                    IframeInfo(
                        selector="iframe#fc2", src_domain="client-api.funcaptcha.com"
                    ),
                ),
            ),
            ChallengeType.FUNCAPTCHA,
            0.95,
            "iframe#fc2",
            (),
        ),
        (
            _snap(
                inputs=(InputField(field_id="fc-token", selector="#fc-token"),),
            ),
            ChallengeType.FUNCAPTCHA,
            0.9,
            None,
            (InputField(field_id="fc-token", selector="#fc-token"),),
        ),
        (
            _snap(
                inputs=(
                    InputField(
                        field_id="response",
                        selector='input[name="FunCaptcha-Token"]',
                    ),
                ),
            ),
            ChallengeType.FUNCAPTCHA,
            0.9,
            None,
            (
                InputField(
                    field_id="response",
                    selector='input[name="FunCaptcha-Token"]',
                ),
            ),
        ),
        (
            _snap(controls=(_control(("FunCaptcha",)),)),
            ChallengeType.FUNCAPTCHA,
            0.8,
            None,
            (),
        ),
    ],
)
def test_detect_positive_per_provider(
    snap: PageSnapshot,
    expected_type: ChallengeType,
    expected_conf: float,
    expected_iframe: str | None,
    expected_inputs: tuple[InputField, ...],
) -> None:
    plugin = UpstreamCaptchaPlugin()
    det = plugin.detect(snap, None)

    assert det is not None
    assert det.plugin == "upstream_captcha"
    assert det.challenge_type == expected_type
    assert det.confidence == expected_conf
    assert det.iframe_selector == expected_iframe
    assert det.inputs == expected_inputs


@pytest.mark.parametrize(
    "snap",
    [
        # Bare google.com iframe without corroboration
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe#yt",
                    src_domain="www.google.com",
                    title="Embedded Video",
                ),
            ),
        ),
        # Bare gstatic.com iframe with dom_summary mention only
        _snap(
            dom_summary="Read more about recaptcha privacy",
            iframes=(
                IframeInfo(selector="iframe#static", src_domain="www.gstatic.com"),
            ),
        ),
        # Supporting data_attrs and dom_summary alone must not trigger detection
        _snap(
            dom_summary="hcaptcha recaptcha datadome friendlycaptcha funcaptcha",
            iframes=(
                IframeInfo(
                    selector="iframe#incapsula-only",
                    src_domain=None,
                    data_attrs=("data-hcaptcha-widget-id",),
                ),
            ),
        ),
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe#frc-only",
                    src_domain=None,
                    data_attrs=("data--frc-frame-id",),
                ),
            ),
        ),
        # Lookalike domains
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe#evil1", src_domain="recaptcha.net.evil.test"
                ),
            ),
        ),
        _snap(
            iframes=(
                IframeInfo(
                    selector="iframe#evil2", src_domain="evilcaptcha-delivery.com"
                ),
            ),
        ),
        _snap(
            iframes=(
                IframeInfo(selector="iframe#evil3", src_domain="evilarkoselabs.com"),
            ),
        ),
    ],
)
def test_detect_negative_uncorroborated_and_lookalikes(snap: PageSnapshot) -> None:
    plugin = UpstreamCaptchaPlugin()
    assert plugin.detect(snap, None) is None


def test_funcaptcha_wins_over_other_provider_markers() -> None:
    plugin = UpstreamCaptchaPlugin()
    snap = _snap(
        iframes=(
            IframeInfo(selector="iframe#hc", src_domain="hcaptcha.com"),
            IframeInfo(selector="iframe#rc", src_domain="www.recaptcha.net"),
        ),
        inputs=(
            InputField(
                field_id="fc",
                selector='input[name="FunCaptcha-Token"]',
            ),
        ),
    )
    det = plugin.detect(snap, None)
    assert det is not None
    assert det.challenge_type == ChallengeType.FUNCAPTCHA
    assert det.confidence == 0.9


@pytest.mark.parametrize(
    "challenge_type",
    [
        ChallengeType.RECAPTCHA,
        ChallengeType.HCAPTCHA,
        ChallengeType.DATADOME,
        ChallengeType.FRIENDLY_CAPTCHA,
        ChallengeType.FUNCAPTCHA,
    ],
)
def test_detect_hint_routes_supported_types(challenge_type: ChallengeType) -> None:
    plugin = UpstreamCaptchaPlugin()
    det = plugin.detect(
        _snap(title="Plain"),
        ChallengeHint(challenge_type=challenge_type),
    )
    assert det is not None
    assert det.plugin == "upstream_captcha"
    assert det.challenge_type == challenge_type
    assert det.confidence == 1.0


@pytest.mark.parametrize(
    "challenge_type",
    [
        ChallengeType.TURNSTILE,
        ChallengeType.VISUAL_QA,
        ChallengeType.GRID,
        ChallengeType.SLIDER,
        ChallengeType.AUDIO,
        ChallengeType.NONE,
        ChallengeType.UNKNOWN,
    ],
)
def test_detect_hint_rejects_other_types(challenge_type: ChallengeType) -> None:
    plugin = UpstreamCaptchaPlugin()
    snap = _snap(iframes=(IframeInfo(selector="iframe#hc", src_domain="hcaptcha.com"),))
    assert plugin.detect(snap, ChallengeHint(challenge_type=challenge_type)) is None


def test_detect_untyped_hint_falls_through_to_heuristics() -> None:
    plugin = UpstreamCaptchaPlugin()
    snap = _snap(iframes=(IframeInfo(selector="iframe#hc", src_domain="hcaptcha.com"),))
    det = plugin.detect(snap, ChallengeHint(image_selector="#ignored"))
    assert det is not None
    assert det.challenge_type == ChallengeType.HCAPTCHA
    assert det.confidence == 0.95


@pytest.mark.parametrize(
    "challenge_type",
    [
        ChallengeType.RECAPTCHA,
        ChallengeType.HCAPTCHA,
        ChallengeType.DATADOME,
        ChallengeType.FRIENDLY_CAPTCHA,
    ],
)
@pytest.mark.parametrize(
    ("caps", "expected"),
    [
        (
            frozenset(
                {
                    Capability.CAPTCHA_AUTO,
                    Capability.CAPTCHA_GUI_CLICK,
                    Capability.CAPTCHA_GUI_KEYBOARD,
                }
            ),
            Capability.CAPTCHA_AUTO,
        ),
        (
            frozenset({Capability.CAPTCHA_GUI_CLICK, Capability.CAPTCHA_GUI_KEYBOARD}),
            Capability.CAPTCHA_GUI_CLICK,
        ),
        (
            frozenset({Capability.CAPTCHA_GUI_KEYBOARD, Capability.DOM_READ}),
            Capability.CAPTCHA_GUI_KEYBOARD,
        ),
    ],
)
def test_solve_delegates_in_solve_chain_order_once(
    challenge_type: ChallengeType,
    caps: frozenset[Capability],
    expected: Capability,
) -> None:
    plugin = UpstreamCaptchaPlugin()
    snap = _snap()
    adapter = FakeBrowserAdapter(capabilities=caps, snapshots=[snap])
    det = Detection(
        plugin=plugin.name,
        challenge_type=challenge_type,
        confidence=0.95,
    )
    plugin.solve(SolveContext(adapter=adapter, snapshot=snap, attempt=1), det)
    assert adapter.ran == [expected]


@pytest.mark.parametrize(
    "caps",
    [frozenset(), frozenset({Capability.DOM_READ, Capability.CLICK_PLAIN})],
)
def test_solve_raises_sv_cap_missing_when_no_captcha_cap(
    caps: frozenset[Capability],
) -> None:
    plugin = UpstreamCaptchaPlugin()
    snap = _snap()
    adapter = FakeBrowserAdapter(capabilities=caps, snapshots=[snap])
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.RECAPTCHA,
        confidence=0.95,
    )
    with pytest.raises(CapabilityMissingError) as exc_info:
        plugin.solve(SolveContext(adapter=adapter, snapshot=snap, attempt=1), det)

    assert exc_info.value.code == "SV_CAP_MISSING"
    assert exc_info.value.message == _NO_CAP_MSG
    assert adapter.ran == []


def test_funcaptcha_solve_raises_before_touching_adapter() -> None:
    plugin = UpstreamCaptchaPlugin()
    snap = _snap(
        iframes=(IframeInfo(selector="iframe#fc", src_domain="arkoselabs.com"),)
    )
    adapter = FakeBrowserAdapter(
        capabilities=frozenset(SOLVE_CHAIN),
        snapshots=[snap],
    )
    det = plugin.detect(snap, None)
    assert det is not None
    assert det.challenge_type == ChallengeType.FUNCAPTCHA

    with pytest.raises(CapabilityMissingError) as exc_info:
        plugin.solve(SolveContext(adapter=adapter, snapshot=snap, attempt=1), det)

    assert exc_info.value.code == "SV_CAP_MISSING"
    assert exc_info.value.message == _FUNCAPTCHA_MSG
    assert adapter.ran == []


def test_funcaptcha_end_to_end_orchestrator_and_verifier_return_unsupported() -> None:
    snap = _snap(
        domain="example.com",
        iframes=(
            IframeInfo(selector="iframe#fc", src_domain="client-api.funcaptcha.com"),
        ),
    )

    # Orchestrator
    orch_adapter = FakeBrowserAdapter(
        capabilities=frozenset(SOLVE_CHAIN),
        snapshots=[snap],
    )
    clock = FakeClock()
    orchestrator = Orchestrator(
        registry=PluginRegistry(builtin=(UpstreamCaptchaPlugin(),)),
        policy_engine=PolicyEngine(Policy()),
        budget=Budget(),
        sinks=(),
        clock=clock,
        sleep=FakeSleep(clock),
    )
    orch_result = orchestrator.run(orch_adapter)
    assert orch_result.status == Status.UNSUPPORTED
    assert orch_result.error_code == "SV_CAP_MISSING"
    assert orch_result.plugin == "upstream_captcha"
    assert orch_result.challenge_type == ChallengeType.FUNCAPTCHA
    assert orch_adapter.ran == []

    # StealthVerifier
    verifier_adapter = FakeBrowserAdapter(
        capabilities=frozenset(SOLVE_CHAIN),
        snapshots=[snap],
    )
    verifier = StealthVerifier(
        audit_sinks=(),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )
    ver_result = verifier.verify(verifier_adapter)
    assert ver_result.status == Status.UNSUPPORTED
    assert ver_result.error_code == "SV_CAP_MISSING"
    assert ver_result.plugin == "upstream_captcha"
    assert ver_result.challenge_type == ChallengeType.FUNCAPTCHA
    assert verifier_adapter.ran == []


def test_verify_token_filled_returns_true() -> None:
    plugin = UpstreamCaptchaPlugin()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.HCAPTCHA,
        confidence=0.95,
        iframe_selector="iframe#hc",
        inputs=(InputField(field_id="h-captcha-response", selector="#hc-tok"),),
    )
    snap = _snap(
        iframes=(IframeInfo(selector="iframe#hc", src_domain="hcaptcha.com"),),
        inputs=(
            InputField(field_id="h-captcha-response", selector="#hc-tok", filled=True),
        ),
    )
    ctx = SolveContext(
        adapter=FakeBrowserAdapter(snapshots=[snap]), snapshot=snap, attempt=1
    )
    assert plugin.verify(ctx, det) is True


def test_verify_iframe_removed_returns_true() -> None:
    plugin = UpstreamCaptchaPlugin()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.DATADOME,
        confidence=0.95,
        iframe_selector="iframe#dd",
    )
    snap = _snap(title="Welcome")
    ctx = SolveContext(
        adapter=FakeBrowserAdapter(snapshots=[snap]), snapshot=snap, attempt=1
    )
    assert plugin.verify(ctx, det) is True


@pytest.mark.parametrize(
    "persisting_snap",
    [
        # Provider iframe still present
        _snap(
            iframes=(
                IframeInfo(selector="iframe#rc2", src_domain="www.recaptcha.net"),
            ),
        ),
        # Unfilled provider token field still present
        _snap(
            inputs=(
                InputField(
                    field_id="g-recaptcha-response",
                    selector="#rc-tok",
                    filled=False,
                ),
            ),
        ),
        # Tracked iframe_selector still present even with unrelated domain
        _snap(
            iframes=(IframeInfo(selector="iframe#rc", src_domain="about.blank"),),
        ),
        # Tracked input selector still present
        _snap(
            inputs=(InputField(field_id="renamed", selector="#rc-tok", filled=False),),
        ),
    ],
)
def test_verify_returns_false_while_markers_or_tracked_selectors_persist(
    persisting_snap: PageSnapshot,
) -> None:
    plugin = UpstreamCaptchaPlugin()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.RECAPTCHA,
        confidence=0.95,
        iframe_selector="iframe#rc",
        inputs=(
            InputField(
                field_id="g-recaptcha-response", selector="#rc-tok", filled=False
            ),
        ),
    )
    ctx = SolveContext(
        adapter=FakeBrowserAdapter(snapshots=[persisting_snap]),
        snapshot=persisting_snap,
        attempt=1,
    )
    assert plugin.verify(ctx, det) is False


def test_verify_funcaptcha_always_false() -> None:
    plugin = UpstreamCaptchaPlugin()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.FUNCAPTCHA,
        confidence=0.95,
        iframe_selector="iframe#fc",
    )
    cleared = _snap(
        inputs=(InputField(field_id="fc-token", selector="#fc-token", filled=True),)
    )
    ctx = SolveContext(
        adapter=FakeBrowserAdapter(snapshots=[cleared]), snapshot=cleared, attempt=1
    )
    assert plugin.verify(ctx, det) is False
