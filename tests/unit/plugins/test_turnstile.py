"""Unit tests for TurnstilePlugin."""

from __future__ import annotations

import pytest
from conftest import FakeBrowserAdapter, FakeClock, FakeSleep, make_snapshot

from stealth_verify.contracts import (
    Budget,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    IframeInfo,
    InputField,
    PageSnapshot,
    Policy,
    SolveContext,
    Status,
)
from stealth_verify.contracts.errors import CapabilityMissingError
from stealth_verify.core.orchestrator import Orchestrator
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.registry import PluginRegistry
from stealth_verify.plugins.turnstile import SOLVE_CHAIN, TurnstilePlugin


def _make_turnstile_iframe(
    src_domain: str | None = "challenges.cloudflare.com",
    selector: str = 'iframe[id="cf-widget"]',
) -> IframeInfo:
    return IframeInfo(selector=selector, src_domain=src_domain)


def _make_token_input(
    field_id: str = "cf-turnstile-response",
    selector: str = 'input[name="cf-turnstile-response"]',
) -> InputField:
    return InputField(field_id=field_id, selector=selector)


def test_plugin_metadata() -> None:
    plugin = TurnstilePlugin()
    assert plugin.name == "turnstile"
    assert plugin.challenge_type == ChallengeType.TURNSTILE
    assert plugin.priority == 100
    assert plugin.requires == frozenset()
    assert plugin.sends_to_external_ai is False
    assert SOLVE_CHAIN == (
        Capability.CAPTCHA_AUTO,
        Capability.CAPTCHA_GUI_CLICK,
        Capability.CAPTCHA_GUI_KEYBOARD,
    )


@pytest.mark.parametrize(
    "iframe_domain",
    [
        "challenges.cloudflare.com",
        "widget.challenges.cloudflare.com",
        "CHALLENGES.CLOUDFLARE.COM.",
    ],
)
def test_detect_positive_iframe_domain_and_subdomain(iframe_domain: str) -> None:
    plugin = TurnstilePlugin()
    iframe = _make_turnstile_iframe(src_domain=iframe_domain)
    snap = make_snapshot(iframes=(iframe,))

    det = plugin.detect(snap, None)

    assert det is not None
    assert det.plugin == "turnstile"
    assert det.challenge_type == ChallengeType.TURNSTILE
    assert det.confidence == 0.95
    assert det.iframe_selector == iframe.selector
    assert det.inputs == ()


def test_detect_positive_token_input_by_field_id_and_selector() -> None:
    plugin = TurnstilePlugin()
    token_by_id = _make_token_input(
        field_id="cf-turnstile-response-0",
        selector="#token-field",
    )
    det_id = plugin.detect(make_snapshot(inputs=(token_by_id,)), None)
    assert det_id is not None
    assert det_id.confidence == 0.9
    assert det_id.iframe_selector is None
    assert det_id.inputs == (token_by_id,)

    token_by_selector = _make_token_input(
        field_id="response-token",
        selector='input[name="cf-turnstile-response"]',
    )
    det_sel = plugin.detect(make_snapshot(inputs=(token_by_selector,)), None)
    assert det_sel is not None
    assert det_sel.confidence == 0.9
    assert det_sel.inputs == (token_by_selector,)


def test_detect_iframe_and_token_input_returns_highest_confidence() -> None:
    plugin = TurnstilePlugin()
    iframe = _make_turnstile_iframe()
    token = _make_token_input()
    snap = make_snapshot(iframes=(iframe,), inputs=(token,), title="Just a moment...")

    det = plugin.detect(snap, None)

    assert det is not None
    assert det.confidence == 0.95
    assert det.iframe_selector == iframe.selector
    assert det.inputs == (token,)


@pytest.mark.parametrize(
    "title",
    [
        "Just a moment...",
        "JUST A MOMENT...",
        "  Just a moment...  ",
        "Attention Required! | Cloudflare",
    ],
)
def test_detect_positive_interstitial_title_alone(title: str) -> None:
    plugin = TurnstilePlugin()
    det = plugin.detect(make_snapshot(title=title), None)

    assert det is not None
    assert det.challenge_type == ChallengeType.TURNSTILE
    assert det.confidence == 0.6
    assert det.iframe_selector is None
    assert det.inputs == ()


@pytest.mark.parametrize(
    "snap",
    [
        make_snapshot(
            iframes=(
                _make_turnstile_iframe(
                    src_domain="challenges.cloudflare.com.evil.test"
                ),
            )
        ),
        make_snapshot(
            iframes=(
                _make_turnstile_iframe(src_domain="evilchallenges.cloudflare.com"),
            )
        ),
        make_snapshot(iframes=(_make_turnstile_iframe(src_domain=None),)),
        make_snapshot(
            title="Welcome Home",
            iframes=(_make_turnstile_iframe(src_domain="cdn.example.com"),),
            inputs=(InputField(field_id="username", selector="#username"),),
        ),
    ],
)
def test_detect_negative_lookalike_and_unrelated(snap: PageSnapshot) -> None:
    plugin = TurnstilePlugin()
    assert plugin.detect(snap, None) is None


def test_detect_hint_precedence() -> None:
    plugin = TurnstilePlugin()
    plain_snap = make_snapshot(title="Normal Page")
    turnstile_snap = make_snapshot(
        title="Just a moment...",
        iframes=(_make_turnstile_iframe(),),
        inputs=(_make_token_input(),),
    )

    forced = plugin.detect(
        plain_snap, ChallengeHint(challenge_type=ChallengeType.TURNSTILE)
    )
    assert forced is not None
    assert forced.plugin == "turnstile"
    assert forced.challenge_type == ChallengeType.TURNSTILE
    assert forced.confidence == 1.0

    suppressed = plugin.detect(
        turnstile_snap, ChallengeHint(challenge_type=ChallengeType.VISUAL_QA)
    )
    assert suppressed is None

    untyped_hint = plugin.detect(
        turnstile_snap, ChallengeHint(image_selector="#captcha-img")
    )
    assert untyped_hint is not None
    assert untyped_hint.confidence == 0.95


def test_detect_is_deterministic() -> None:
    plugin = TurnstilePlugin()
    snap = make_snapshot(
        title="Just a moment...",
        iframes=(_make_turnstile_iframe("sub.challenges.cloudflare.com"),),
        inputs=(_make_token_input(),),
    )
    first = plugin.detect(snap, None)
    second = plugin.detect(snap, None)
    assert first == second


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
            frozenset(
                {
                    Capability.CAPTCHA_GUI_CLICK,
                    Capability.CAPTCHA_GUI_KEYBOARD,
                }
            ),
            Capability.CAPTCHA_GUI_CLICK,
        ),
        (
            frozenset({Capability.CAPTCHA_GUI_KEYBOARD, Capability.DOM_READ}),
            Capability.CAPTCHA_GUI_KEYBOARD,
        ),
    ],
)
def test_solve_selects_first_available_capability_once(
    caps: frozenset[Capability], expected: Capability
) -> None:
    plugin = TurnstilePlugin()
    snap = make_snapshot(iframes=(_make_turnstile_iframe(),))
    adapter = FakeBrowserAdapter(capabilities=caps, snapshots=[snap])
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.TURNSTILE,
        confidence=0.95,
    )
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1)

    plugin.solve(ctx, det)

    assert adapter.ran == [expected]


@pytest.mark.parametrize(
    "caps",
    [
        frozenset(),
        frozenset({Capability.DOM_READ, Capability.CLICK_PLAIN}),
    ],
)
def test_solve_raises_sv_cap_missing_when_no_captcha_capability(
    caps: frozenset[Capability],
) -> None:
    plugin = TurnstilePlugin()
    snap = make_snapshot(iframes=(_make_turnstile_iframe(),))
    adapter = FakeBrowserAdapter(capabilities=caps, snapshots=[snap])
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.TURNSTILE,
        confidence=0.95,
    )
    ctx = SolveContext(adapter=adapter, snapshot=snap, attempt=1)

    with pytest.raises(CapabilityMissingError) as exc_info:
        plugin.solve(ctx, det)

    assert exc_info.value.code == "SV_CAP_MISSING"
    assert adapter.ran == []


def test_verify_true_only_when_cleared() -> None:
    plugin = TurnstilePlugin()
    iframe = _make_turnstile_iframe()
    token = _make_token_input()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.TURNSTILE,
        confidence=0.95,
        iframe_selector=iframe.selector,
        inputs=(token,),
    )
    cleared_snap = make_snapshot(
        title="Dashboard",
        inputs=(InputField(field_id="search", selector="#search"),),
    )
    adapter = FakeBrowserAdapter(snapshots=[cleared_snap])
    ctx = SolveContext(adapter=adapter, snapshot=cleared_snap, attempt=1)

    assert plugin.verify(ctx, det) is True


@pytest.mark.parametrize(
    "persisting_snap",
    [
        make_snapshot(
            title="Dashboard",
            iframes=(_make_turnstile_iframe(),),
        ),
        make_snapshot(
            title="Dashboard",
            inputs=(_make_token_input(),),
        ),
        make_snapshot(title="Just a moment..."),
        make_snapshot(
            title="Dashboard",
            iframes=(
                IframeInfo(selector='iframe[id="cf-widget"]', src_domain="about.blank"),
            ),
        ),
        make_snapshot(
            title="Dashboard",
            inputs=(
                InputField(
                    field_id="renamed",
                    selector='input[name="cf-turnstile-response"]',
                ),
            ),
        ),
    ],
)
def test_verify_false_when_markers_or_tracked_selectors_persist(
    persisting_snap: PageSnapshot,
) -> None:
    plugin = TurnstilePlugin()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.TURNSTILE,
        confidence=0.95,
        iframe_selector='iframe[id="cf-widget"]',
        inputs=(_make_token_input(),),
    )
    adapter = FakeBrowserAdapter(snapshots=[persisting_snap])
    ctx = SolveContext(adapter=adapter, snapshot=persisting_snap, attempt=1)

    assert plugin.verify(ctx, det) is False


def test_verify_ignores_hint_and_checks_heuristics() -> None:
    plugin = TurnstilePlugin()
    hint = ChallengeHint(challenge_type=ChallengeType.TURNSTILE)
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.TURNSTILE,
        confidence=1.0,
    )
    still_challenged = make_snapshot(
        title="Just a moment...",
        iframes=(_make_turnstile_iframe(),),
    )
    adapter = FakeBrowserAdapter(snapshots=[still_challenged])
    ctx = SolveContext(adapter=adapter, snapshot=still_challenged, attempt=1, hint=hint)

    assert plugin.verify(ctx, det) is False


class _SpyTurnstilePlugin(TurnstilePlugin):
    def __init__(self) -> None:
        self.solve_calls = 0

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        self.solve_calls += 1
        super().solve(ctx, det)


def test_default_policy_blocks_turnstile_plugin_without_solving(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    plugin = _SpyTurnstilePlugin()
    snap = make_snapshot(
        domain="example.com",
        title="Just a moment...",
        iframes=(_make_turnstile_iframe(),),
    )
    adapter = FakeBrowserAdapter(
        capabilities=frozenset({Capability.CAPTCHA_AUTO}),
        snapshots=[snap],
    )
    clock = FakeClock()
    orchestrator = Orchestrator(
        registry=PluginRegistry(builtin=(plugin,)),
        policy_engine=PolicyEngine(Policy()),
        budget=Budget(),
        sinks=(),
        clock=clock,
        sleep=FakeSleep(clock),
    )

    result = orchestrator.run(adapter)

    assert result.status == Status.BLOCKED
    assert result.error_code == "SV_POLICY_DOMAIN"
    assert result.plugin == "turnstile"
    assert plugin.solve_calls == 0
    assert adapter.ran == []


def test_allowed_domain_without_plugin_flag_blocks_turnstile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    plugin = _SpyTurnstilePlugin()
    snap = make_snapshot(
        domain="example.com",
        iframes=(_make_turnstile_iframe(),),
    )
    adapter = FakeBrowserAdapter(
        capabilities=frozenset({Capability.CAPTCHA_AUTO}),
        snapshots=[snap],
    )
    clock = FakeClock()
    orchestrator = Orchestrator(
        registry=PluginRegistry(builtin=(plugin,)),
        policy_engine=PolicyEngine(Policy(allowed_domains=("example.com",))),
        budget=Budget(),
        sinks=(),
        clock=clock,
        sleep=FakeSleep(clock),
    )

    result = orchestrator.run(adapter)

    assert result.status == Status.BLOCKED
    assert result.error_code == "SV_POLICY_PLUGIN"
    assert plugin.solve_calls == 0
    assert adapter.ran == []


def test_verify_true_when_embedded_token_input_filled() -> None:
    plugin = TurnstilePlugin()
    token_input = InputField(
        field_id="cf-turnstile-response",
        selector="#cf-turnstile-response",
        filled=True,
    )
    snap = make_snapshot(
        title="Portal Check",
        iframes=(_make_turnstile_iframe(),),
        inputs=(token_input,),
    )
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.TURNSTILE,
        confidence=0.95,
        iframe_selector='iframe[id="cf-widget"]',
        inputs=(
            InputField(
                field_id="cf-turnstile-response",
                selector="#cf-turnstile-response",
                filled=False,
            ),
        ),
    )
    ctx = SolveContext(
        adapter=FakeBrowserAdapter(snapshots=[snap]), snapshot=snap, attempt=1
    )

    assert plugin.verify(ctx, det) is True


def test_verify_false_when_embedded_token_unfilled_or_interstitial_title() -> None:
    plugin = TurnstilePlugin()
    det = Detection(
        plugin=plugin.name,
        challenge_type=ChallengeType.TURNSTILE,
        confidence=0.95,
        iframe_selector='iframe[id="cf-widget"]',
        inputs=(_make_token_input(),),
    )

    unfilled_snap = make_snapshot(
        title="Portal Check",
        iframes=(_make_turnstile_iframe(),),
        inputs=(
            InputField(
                field_id="cf-turnstile-response",
                selector="#cf-turnstile-response",
                filled=False,
            ),
        ),
    )
    assert (
        plugin.verify(
            SolveContext(
                adapter=FakeBrowserAdapter(snapshots=[unfilled_snap]),
                snapshot=unfilled_snap,
                attempt=1,
            ),
            det,
        )
        is False
    )

    interstitial_snap = make_snapshot(
        title="Just a moment...",
        iframes=(_make_turnstile_iframe(),),
        inputs=(
            InputField(
                field_id="cf-turnstile-response",
                selector="#cf-turnstile-response",
                filled=True,
            ),
        ),
    )
    assert (
        plugin.verify(
            SolveContext(
                adapter=FakeBrowserAdapter(snapshots=[interstitial_snap]),
                snapshot=interstitial_snap,
                attempt=1,
            ),
            det,
        )
        is False
    )
