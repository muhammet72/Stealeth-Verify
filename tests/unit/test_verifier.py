"""Tests for the immutable StealthVerifier public API and top-level exports."""

from __future__ import annotations

import pytest
from conftest import (
    FakeBrowserAdapter,
    FakeClock,
    FakeSleep,
    make_fake_plugin,
    make_snapshot,
)

import stealth_verify
from stealth_verify import (
    AuditRecord,
    CallbackAuditSink,
    ChallengeHint,
    ChallengeType,
    Policy,
    SessionMode,
    Status,
    StealthVerifier,
)

from .adapters.conftest import fake_sb

EXPECTED_EXPORTS = (
    "StealthVerifier",
    "Settings",
    "Policy",
    "ExternalAIPolicy",
    "DebugPolicy",
    "ChallengeHint",
    "VerificationResult",
    "Status",
    "ChallengeType",
    "SessionMode",
    "Budget",
    "Capability",
    "BrowserAdapter",
    "VisionProvider",
    "AudioProvider",
    "BasePlugin",
    "Detection",
    "SolveContext",
    "PageSnapshot",
    "InputField",
    "StealthVerifyError",
    "RetryableError",
    "TerminalError",
    "CapabilityMissingError",
    "PolicyViolationError",
    "BudgetExceededError",
    "AuditRecord",
    "FileAuditSink",
    "LoggingAuditSink",
    "CallbackAuditSink",
)


def test_public_exports_are_importable_from_root() -> None:
    assert set(stealth_verify.__all__) == set(EXPECTED_EXPORTS)
    for name in EXPECTED_EXPORTS:
        assert hasattr(stealth_verify, name), f"Missing export: {name}"


def test_invalid_adapter_and_hint_raise_type_error_without_audit() -> None:
    records: list[AuditRecord] = []
    verifier = StealthVerifier(audit_sinks=(CallbackAuditSink(records.append),))

    with pytest.raises(TypeError):
        verifier.verify(None)  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        verifier.verify(object())  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        verifier.verify(42)  # type: ignore[arg-type]

    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])
    with pytest.raises(TypeError):
        verifier.verify(adapter, hint="bad-hint")  # type: ignore[arg-type]

    assert records == []


def test_verifier_is_immutable() -> None:
    verifier = StealthVerifier()
    with pytest.raises(AttributeError):
        verifier._policy = Policy()  # type: ignore[misc]
    with pytest.raises(AttributeError):
        verifier.extra_attr = 123  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        del verifier._policy  # type: ignore[misc]


def test_default_policy_is_deny_all() -> None:
    plugin = make_fake_plugin(name="permissive", verify_results=[True])
    records: list[AuditRecord] = []
    verifier = StealthVerifier(
        plugins=(plugin,),
        audit_sinks=(CallbackAuditSink(records.append),),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = verifier.verify(adapter)

    assert result.status == Status.BLOCKED
    assert result.error_code == "SV_POLICY_DOMAIN"
    assert plugin.solve_calls == 0
    assert len(records) == 1


def test_two_verifiers_have_independent_registries_and_policies() -> None:
    p1 = make_fake_plugin(name="p1", verify_results=[True])
    p2 = make_fake_plugin(name="p2", verify_results=[True])
    v1 = StealthVerifier(
        policy=Policy(allowed_domains=("a.example.com",), plugins={"p1": True}),
        plugins=(p1,),
        audit_sinks=(),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )
    v2 = StealthVerifier(
        policy=Policy(allowed_domains=("b.example.com",), plugins={"p2": True}),
        plugins=(p2,),
        audit_sinks=(),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )

    r1 = v1.verify(FakeBrowserAdapter(snapshots=[make_snapshot("a.example.com")]))
    r2 = v2.verify(FakeBrowserAdapter(snapshots=[make_snapshot("a.example.com")]))

    assert r1.status == Status.SOLVED
    assert r1.plugin == "p1"
    assert r2.status == Status.BLOCKED
    assert r2.plugin == "p2"


def test_end_to_end_solved_returns_matching_audit_id() -> None:
    plugin = make_fake_plugin(
        name="turnstile_fake",
        challenge_type=ChallengeType.TURNSTILE,
        verify_results=[True],
    )
    records: list[AuditRecord] = []
    verifier = StealthVerifier(
        policy=Policy(
            allowed_domains=("example.com",),
            plugins={"turnstile_fake": True},
        ),
        plugins=(plugin,),
        audit_sinks=(CallbackAuditSink(records.append),),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])
    hint = ChallengeHint(challenge_type=ChallengeType.TURNSTILE)

    result = verifier.verify(adapter, hint=hint)

    assert result.status == Status.SOLVED
    assert result.plugin == "turnstile_fake"
    assert result.attempts == 1
    assert result.vision_calls == 0
    assert result.error_code is None
    assert len(records) == 1
    assert records[0].audit_id == result.audit_id
    assert records[0].status == Status.SOLVED
    assert records[0].domain == "example.com"
    assert records[0].timestamp.endswith("Z")


def test_verify_wraps_raw_seleniumbase_session_and_respects_default_policy() -> None:
    raw_sb = fake_sb(
        "sb_basecase",
        uc=True,
        methods={
            "get_current_url": lambda: "https://portal.example.test/check?secret=1",
            "get_title": lambda: "Check",
            "get_page_source": lambda: "<html><body>plain</body></html>",
        },
    )
    records: list[AuditRecord] = []
    verifier = StealthVerifier(
        audit_sinks=(CallbackAuditSink(records.append),),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )

    # No plugin matches -> NOT_DETECTED with expected session_mode.
    not_detected = verifier.verify(raw_sb)
    assert not_detected.status == Status.NOT_DETECTED
    assert not_detected.session_mode is SessionMode.UC
    assert not_detected.error_code is None
    assert len(records) == 1
    assert records[0].session_mode is SessionMode.UC
    assert records[0].domain == "portal.example.test"

    # Matching plugin under default-deny policy -> BLOCKED.
    plugin = make_fake_plugin(name="p", verify_results=[True])
    deny_verifier = StealthVerifier(
        plugins=(plugin,),
        audit_sinks=(),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )
    blocked = deny_verifier.verify(raw_sb)
    assert blocked.status == Status.BLOCKED
    assert blocked.error_code == "SV_POLICY_DOMAIN"
    assert blocked.session_mode is SessionMode.UC
    assert plugin.solve_calls == 0

    # Bad hint on raw session still raises TypeError without emitting audit.
    empty_audit: list[AuditRecord] = []
    hint_verifier = StealthVerifier(
        audit_sinks=(CallbackAuditSink(empty_audit.append),)
    )
    with pytest.raises(TypeError):
        hint_verifier.verify(raw_sb, hint="bad-hint")  # type: ignore[arg-type]
    assert empty_audit == []
