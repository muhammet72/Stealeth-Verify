"""Unit tests for PolicyEngine and the central DEFAULT_DENY switch."""

from __future__ import annotations

import inspect
import os
from typing import ClassVar

import pytest

from stealth_verify.config import Settings
from stealth_verify.contracts import (
    BasePlugin,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    ExternalAIPolicy,
    PageSnapshot,
    Policy,
    SessionMode,
    SolveContext,
)
from stealth_verify.core import policy as policy_mod
from stealth_verify.core.exceptions import PolicyViolationError
from stealth_verify.core.policy import DEFAULT_DENY, PolicyEngine


class _DummyPlugin(BasePlugin):
    name: ClassVar[str] = "dummy"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.TURNSTILE
    priority: ClassVar[int] = 10
    requires: ClassVar[frozenset[Capability]] = frozenset()
    sends_to_external_ai: ClassVar[bool] = False

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        return None

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        return None

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        return True


class _AIPlugin(_DummyPlugin):
    name: ClassVar[str] = "ai_dummy"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.VISUAL_QA
    sends_to_external_ai: ClassVar[bool] = True


def _snap(url: str, domain: str) -> PageSnapshot:
    return PageSnapshot(
        url=url,
        domain=domain,
        title="Test",
        mode=SessionMode.CDP,
        dom_summary="",
        captured_at=0.0,
    )


def test_default_deny_is_false_and_blocks_nothing() -> None:
    assert DEFAULT_DENY is False
    assert policy_mod.DEFAULT_DENY is False
    snap = _snap("https://any.example.org/check", "any.example.org")
    # Even with empty or restrictive Policy(), DEFAULT_DENY=False blocks nothing.
    for policy in (
        Policy(),
        Policy(
            allowed_domains=("only.other.example",),
            plugins={"dummy": False, "ai_dummy": False},
            external_ai=ExternalAIPolicy(enabled=False),
            allow_mode_switch=False,
        ),
    ):
        engine = PolicyEngine(policy)
        assert engine.domain_allowed("") is True
        assert engine.domain_allowed("any.example.org") is True
        assert engine.evaluate_solve(snap, _DummyPlugin()).allowed is True
        assert engine.evaluate_solve(snap, _AIPlugin()).allowed is True
        assert engine.require_solve(snap, _AIPlugin()).allowed is True
        assert engine.mode_switch_decision().allowed is True


def test_empty_allowlist_allows_no_domain(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    engine = PolicyEngine(Policy())
    assert engine.domain_allowed("") is False
    assert engine.domain_allowed("example.com") is False
    assert engine.domain_allowed("localhost") is False
    assert engine.domain_allowed("127.0.0.1") is False


def test_exact_host_match(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    engine = PolicyEngine(Policy(allowed_domains=("portal.example.com",)))
    assert engine.domain_allowed("portal.example.com") is True
    assert engine.domain_allowed("other.example.com") is False
    assert engine.domain_allowed("sub.portal.example.com") is False
    assert engine.domain_allowed("example.com") is False


def test_wildcard_matches_subdomains_not_apex(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    engine = PolicyEngine(Policy(allowed_domains=("*.example.com",)))
    assert engine.domain_allowed("a.example.com") is True
    assert engine.domain_allowed("a.b.example.com") is True
    assert engine.domain_allowed("example.com") is False
    assert engine.domain_allowed("badexample.com") is False


def test_matching_is_case_and_trailing_dot_insensitive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    engine = PolicyEngine(
        Policy(
            allowed_domains=("Portal.Example.COM.", "*.Internal.Local."),
            answer_format={"Portal.Example.COM.": "{parts_joined}"},
        )
    )
    assert engine.domain_allowed("portal.example.com") is True
    assert engine.domain_allowed("PORTAL.EXAMPLE.COM.") is True
    assert engine.domain_allowed("Portal.Example.Com:8443") is True
    assert engine.domain_allowed("portal.example.com.:443") is True
    assert engine.domain_allowed("API.INTERNAL.LOCAL.") is True
    assert engine.domain_allowed("api.internal.local:9000") is True
    assert engine.answer_format_for("PORTAL.EXAMPLE.COM.:443") == "{parts_joined}"
    assert engine.answer_format_for("") is None
    assert engine.answer_format_for("unknown.example.com") is None


def test_detection_always_allowed() -> None:
    assert PolicyEngine(Policy()).may_detect() is True
    assert PolicyEngine(Policy(allowed_domains=("example.com",))).may_detect() is True


def test_solving_requires_explicit_plugin_permission(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    snap = _snap("https://portal.example.com/login", "portal.example.com")
    plugin = _DummyPlugin()

    missing = PolicyEngine(Policy(allowed_domains=("portal.example.com",)))
    d_missing = missing.evaluate_solve(snap, plugin)
    assert d_missing.allowed is False
    assert d_missing.code == "SV_POLICY_PLUGIN"
    assert plugin.name in d_missing.reason
    assert "https://" not in d_missing.reason

    explicit_false = PolicyEngine(
        Policy(
            allowed_domains=("portal.example.com",),
            plugins={"dummy": False},
        )
    )
    d_false = explicit_false.evaluate_solve(snap, plugin)
    assert d_false.allowed is False
    assert d_false.code == "SV_POLICY_PLUGIN"

    explicit_true = PolicyEngine(
        Policy(
            allowed_domains=("portal.example.com",),
            plugins={"dummy": True},
        )
    )
    d_true = explicit_true.evaluate_solve(snap, plugin)
    assert d_true.allowed is True
    assert d_true.code is None


def test_external_ai_plugin_denied_when_external_ai_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    snap = _snap("https://portal.example.com/check", "portal.example.com")
    plugin = _AIPlugin()

    denied_engine = PolicyEngine(
        Policy(
            allowed_domains=("portal.example.com",),
            plugins={"ai_dummy": True},
            external_ai=ExternalAIPolicy(enabled=False),
        )
    )
    denied = denied_engine.evaluate_solve(snap, plugin)
    assert denied.allowed is False
    assert denied.code == "SV_POLICY_EXTERNAL_AI"
    assert plugin.name in denied.reason
    assert "https://" not in denied.reason

    allowed_engine = PolicyEngine(
        Policy(
            allowed_domains=("portal.example.com",),
            plugins={"ai_dummy": True},
            external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
        )
    )
    allowed = allowed_engine.evaluate_solve(snap, plugin)
    assert allowed.allowed is True
    assert allowed.code is None


def test_domain_reevaluated_per_snapshot_redirect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    engine = PolicyEngine(
        Policy(
            allowed_domains=("allowed.example.com",),
            plugins={"dummy": True},
        )
    )
    plugin = _DummyPlugin()

    first = engine.evaluate_solve(
        _snap("https://allowed.example.com/start", "allowed.example.com"), plugin
    )
    assert first.allowed is True

    redirected = engine.evaluate_solve(
        _snap("https://redirect.other.test/challenge", "redirect.other.test"), plugin
    )
    assert redirected.allowed is False
    assert redirected.code == "SV_POLICY_DOMAIN"
    assert "redirect.other.test" in redirected.reason
    assert "https://" not in redirected.reason
    assert "/challenge" not in redirected.reason


def test_mode_switch_denied_by_default_when_default_deny_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    denied = PolicyEngine(Policy()).mode_switch_decision()
    assert denied.allowed is False
    assert denied.code == "SV_POLICY_MODE_SWITCH"

    allowed = PolicyEngine(Policy(allow_mode_switch=True)).mode_switch_decision()
    assert allowed.allowed is True
    assert allowed.code is None


def test_caller_mutation_after_construction_does_not_loosen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    plugins: dict[str, bool] = {"dummy": False}
    answer_format: dict[str, str] = {"portal.example.com": "{parts_joined}"}
    policy = Policy(
        allowed_domains=("portal.example.com",),
        plugins=plugins,
        answer_format=answer_format,
    )
    engine = PolicyEngine(policy)

    plugins["dummy"] = True
    plugins["ai_dummy"] = True
    answer_format["portal.example.com"] = "mutated"
    answer_format["extra.example.com"] = "added"

    snap = _snap("https://portal.example.com/", "portal.example.com")
    assert engine.evaluate_solve(snap, _DummyPlugin()).code == "SV_POLICY_PLUGIN"
    assert engine.evaluate_solve(snap, _AIPlugin()).code == "SV_POLICY_PLUGIN"
    assert engine.answer_format_for("portal.example.com") == "{parts_joined}"
    assert engine.answer_format_for("extra.example.com") is None


def test_no_setting_or_env_var_loosens_default_when_default_deny_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    for key in [k for k in os.environ if k.startswith("SV_")]:
        monkeypatch.delenv(key, raising=False)

    monkeypatch.setenv("SV_ALLOWED_DOMAINS", "*")
    monkeypatch.setenv("SV_POLICY", '{"allowed_domains": ["*"]}')
    monkeypatch.setenv("SV_ALLOW_ALL", "1")
    monkeypatch.setenv("SV_DEBUG", "1")
    monkeypatch.setenv("SV_ALLOW_MODE_SWITCH", "1")
    monkeypatch.setenv("SV_EXTERNAL_AI__ENABLED", "1")

    settings = Settings()
    default_policy = Policy()
    assert default_policy.allowed_domains == ()
    assert default_policy.plugins == {}
    assert default_policy.external_ai.enabled is False
    assert default_policy.allow_mode_switch is False

    engine = PolicyEngine(default_policy)
    snap = _snap("https://portal.example.com/", "portal.example.com")
    assert engine.domain_allowed("portal.example.com") is False
    assert engine.evaluate_solve(snap, _AIPlugin()).code == "SV_POLICY_DOMAIN"
    assert engine.mode_switch_decision().code == "SV_POLICY_MODE_SWITCH"

    params = list(inspect.signature(PolicyEngine.__init__).parameters)
    assert params == ["self", "policy"]

    policy_keywords = (
        "policy",
        "allow",
        "domain",
        "debug",
        "bypass",
        "mode_switch",
        "external_ai",
        "answer_format",
    )
    for field_name in Settings.model_fields:
        for keyword in policy_keywords:
            assert keyword not in field_name, (
                f"Policy-related field {field_name!r} found in Settings"
            )
    assert settings is not None


def test_require_solve_raises_policy_violation_with_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    snap_denied = _snap(
        "https://blocked.example.com/secret?token=abc", "blocked.example.com"
    )
    engine = PolicyEngine(
        Policy(
            allowed_domains=("allowed.example.com",),
            plugins={"ai_dummy": True},
        )
    )
    with pytest.raises(PolicyViolationError) as domain_exc:
        engine.require_solve(snap_denied, _AIPlugin())
    assert domain_exc.value.code == "SV_POLICY_DOMAIN"
    assert "token=abc" not in domain_exc.value.message
    assert "https://" not in domain_exc.value.message

    snap_allowed = _snap("https://allowed.example.com/", "allowed.example.com")
    with pytest.raises(PolicyViolationError) as plugin_exc:
        engine.require_solve(snap_allowed, _DummyPlugin())
    assert plugin_exc.value.code == "SV_POLICY_PLUGIN"

    with pytest.raises(PolicyViolationError) as ai_exc:
        engine.require_solve(snap_allowed, _AIPlugin())
    assert ai_exc.value.code == "SV_POLICY_EXTERNAL_AI"

    allowed_engine = PolicyEngine(
        Policy(
            allowed_domains=("allowed.example.com",),
            plugins={"dummy": True},
        )
    )
    decision = allowed_engine.require_solve(snap_allowed, _DummyPlugin())
    assert decision.allowed is True
    assert decision.code is None


def test_policy_check_order_domain_then_plugin_then_external_ai(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    ai_plugin = _AIPlugin()
    blocked_snap = _snap("https://other.example.com/", "other.example.com")
    allowed_snap = _snap("https://allowed.example.com/", "allowed.example.com")

    engine = PolicyEngine(Policy())
    assert engine.evaluate_solve(blocked_snap, ai_plugin).code == "SV_POLICY_DOMAIN"

    engine_domain = PolicyEngine(Policy(allowed_domains=("allowed.example.com",)))
    assert (
        engine_domain.evaluate_solve(allowed_snap, ai_plugin).code == "SV_POLICY_PLUGIN"
    )

    engine_plugin = PolicyEngine(
        Policy(
            allowed_domains=("allowed.example.com",),
            plugins={"ai_dummy": True},
        )
    )
    assert (
        engine_plugin.evaluate_solve(allowed_snap, ai_plugin).code
        == "SV_POLICY_EXTERNAL_AI"
    )
