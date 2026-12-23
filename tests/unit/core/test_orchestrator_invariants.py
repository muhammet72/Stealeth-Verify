"""Tests for all 7 orchestrator invariants from src/stealth_verify/core/AGENTS.md."""

from __future__ import annotations

import pytest
from conftest import (
    FakeBrowserAdapter,
    FakeClock,
    FakeSleep,
    FakeVisionProvider,
    make_fake_plugin,
    make_snapshot,
)

from stealth_verify.contracts import (
    Budget,
    Capability,
    ChallengeType,
    ExternalAIPolicy,
    FieldAnswer,
    Policy,
    Status,
    VisionRequest,
    VisionResponse,
)
from stealth_verify.core.audit import AuditRecord, CallbackAuditSink
from stealth_verify.core.exceptions import RetryableError, TerminalError
from stealth_verify.core.orchestrator import Orchestrator
from stealth_verify.core import policy as policy_mod
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.registry import PluginRegistry
from stealth_verify.verifier import StealthVerifier


class _RaisingSink:
    def write(self, record: AuditRecord) -> None:
        raise RuntimeError("sink exploded")


def _build_orchestrator(
    plugins: tuple[object, ...],
    policy: Policy,
    *,
    budget: Budget | None = None,
    sinks: tuple[object, ...] = (),
    vision: FakeVisionProvider | None = None,
    clock: FakeClock | None = None,
    sleep: FakeSleep | None = None,
) -> Orchestrator:
    used_clock = FakeClock() if clock is None else clock
    used_sleep = FakeSleep(used_clock) if sleep is None else sleep
    return Orchestrator(
        registry=PluginRegistry(builtin=plugins),  # type: ignore[arg-type]
        policy_engine=PolicyEngine(policy),
        budget=Budget() if budget is None else budget,
        sinks=sinks,  # type: ignore[arg-type]
        vision=vision,
        clock=used_clock,
        now=lambda: 1700000000.0,
        sleep=used_sleep,
    )


def test_invariant_1_policy_denied_never_calls_solve(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    plugin = make_fake_plugin(name="p1", priority=10)
    records: list[AuditRecord] = []
    orch = _build_orchestrator(
        (plugin,),
        Policy(allowed_domains=(), plugins={"p1": True}),
        sinks=(CallbackAuditSink(records.append),),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.status == Status.BLOCKED
    assert result.error_code == "SV_POLICY_DOMAIN"
    assert plugin.solve_calls == 0
    assert plugin.verify_calls == 0
    assert len(records) == 1
    assert records[0].policy_decision == "denied"


def test_invariant_2_capability_check_runs_before_policy() -> None:
    plugin = make_fake_plugin(
        name="p1",
        priority=10,
        requires=frozenset({Capability.CAPTCHA_AUTO}),
    )
    records: list[AuditRecord] = []
    orch = _build_orchestrator(
        (plugin,),
        Policy(),  # denies domain AND plugin
        sinks=(CallbackAuditSink(records.append),),
    )
    adapter = FakeBrowserAdapter(
        capabilities=frozenset(),
        snapshots=[make_snapshot(domain="denied.example.com")],
    )

    result = orch.run(adapter)

    assert result.status == Status.UNSUPPORTED
    assert result.error_code == "SV_CAP_MISSING"
    assert result.error_message is not None
    assert Capability.CAPTCHA_AUTO.value in result.error_message
    assert plugin.solve_calls == 0
    assert len(records) == 1
    assert records[0].policy_decision == "not_evaluated"


@pytest.mark.parametrize("stage", ["snapshot", "solve", "verify"])
def test_invariant_3_budget_checked_every_step_returns_budget_exceeded(
    stage: str,
) -> None:
    clock = FakeClock()

    def _solve_effect(ctx: object, det: object) -> None:
        if stage == "verify":
            clock.advance(10.0)

    def _detect_side_effect(snap: object, hint: object) -> object:
        if stage == "solve":
            clock.advance(10.0)
        return make_fake_plugin(name="p1").detect(snap, hint)  # type: ignore[arg-type]

    if stage == "solve":
        plugin = make_fake_plugin(
            name="p1",
            detect_result=_detect_side_effect,
            solve_effects=[_solve_effect],
            verify_results=[True],
        )
    else:
        plugin = make_fake_plugin(
            name="p1",
            solve_effects=[_solve_effect],
            verify_results=[True],
        )

    records: list[AuditRecord] = []
    orch = _build_orchestrator(
        (plugin,),
        Policy(allowed_domains=("example.com",), plugins={"p1": True}),
        budget=Budget(max_attempts=3, max_total_seconds=5.0, max_vision_calls=4),
        sinks=(CallbackAuditSink(records.append),),
        clock=clock,
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])
    if stage == "snapshot":
        # Advance after BudgetTracker records _start inside run()
        calls = {"n": 0}
        base_clock = clock

        def _expiring_clock() -> float:
            calls["n"] += 1
            if calls["n"] >= 2:
                return base_clock.now + 10.0
            return base_clock.now

        orch = Orchestrator(
            registry=PluginRegistry(builtin=(plugin,)),
            policy_engine=PolicyEngine(
                Policy(allowed_domains=("example.com",), plugins={"p1": True})
            ),
            budget=Budget(max_attempts=3, max_total_seconds=5.0, max_vision_calls=4),
            sinks=(CallbackAuditSink(records.append),),
            clock=_expiring_clock,
            now=lambda: 1700000000.0,
            sleep=FakeSleep(clock),
        )

    result = orch.run(adapter)

    assert result.status == Status.BUDGET_EXCEEDED
    assert result.error_code == "SV_BUDGET_TIME"
    if stage == "snapshot":
        assert adapter.snapshot_calls == 0
        assert plugin.solve_calls == 0
    elif stage == "solve":
        assert plugin.solve_calls == 0
    else:
        assert plugin.solve_calls == 1
        assert plugin.verify_calls == 0
    assert len(records) == 1


def test_invariant_3_budget_vision_call_limit_returns_budget_exceeded() -> None:
    vision = FakeVisionProvider(
        responses=[
            VisionResponse(
                fields={"a": FieldAnswer(value="1234", confidence=0.9)},
                model="fake-model",
            ),
            VisionResponse(
                fields={"a": FieldAnswer(value="5678", confidence=0.9)},
                model="fake-model",
            ),
        ]
    )

    def _call_vision_twice(ctx: object, det: object) -> None:
        req = VisionRequest(image=b"img", mime="image/png")
        ctx.vision.analyze(req)  # type: ignore[attr-defined]
        ctx.vision.analyze(req)  # type: ignore[attr-defined]

    plugin = make_fake_plugin(
        name="vis",
        sends_to_external_ai=True,
        solve_effects=[_call_vision_twice],
    )
    records: list[AuditRecord] = []
    orch = _build_orchestrator(
        (plugin,),
        Policy(
            allowed_domains=("example.com",),
            plugins={"vis": True},
            external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
        ),
        budget=Budget(max_attempts=3, max_total_seconds=30.0, max_vision_calls=1),
        sinks=(CallbackAuditSink(records.append),),
        vision=vision,
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.status == Status.BUDGET_EXCEEDED
    assert result.error_code == "SV_BUDGET_VISION"
    assert result.vision_calls == 1
    assert len(vision.requests) == 1
    assert len(records) == 1


def test_invariant_4_only_retryable_and_failed_verify_are_retried() -> None:
    policy = Policy(allowed_domains=("example.com",), plugins={"p1": True})
    budget = Budget(max_attempts=3, max_total_seconds=60.0)
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    # TerminalError stops after 1 solve.
    term_plugin = make_fake_plugin(
        name="p1",
        solve_effects=[TerminalError("boom", code="SV_TERMINAL")],
    )
    term_result = _build_orchestrator((term_plugin,), policy, budget=budget).run(
        adapter
    )
    assert term_result.status == Status.FAILED
    assert term_result.error_code == "SV_TERMINAL"
    assert term_plugin.solve_calls == 1

    # RetryableError retries up to max_attempts.
    retry_plugin = make_fake_plugin(
        name="p1",
        solve_effects=[
            RetryableError("t1", code="SV_TIMEOUT"),
            RetryableError("t2", code="SV_TIMEOUT"),
            RetryableError("t3", code="SV_TIMEOUT"),
        ],
    )
    retry_result = _build_orchestrator((retry_plugin,), policy, budget=budget).run(
        adapter
    )
    assert retry_result.status == Status.FAILED
    assert retry_result.error_code == "SV_TIMEOUT"
    assert retry_plugin.solve_calls == 3

    # verify=False retries up to max_attempts.
    false_plugin = make_fake_plugin(
        name="p1",
        verify_results=[False, False, False],
    )
    false_result = _build_orchestrator((false_plugin,), policy, budget=budget).run(
        adapter
    )
    assert false_result.status == Status.FAILED
    assert false_result.error_code == "SV_VERIFY_FAILED"
    assert false_plugin.solve_calls == 3
    assert false_plugin.verify_calls == 3


@pytest.mark.parametrize(
    ("case", "expected_status", "expected_code"),
    [
        ("not_detected", Status.NOT_DETECTED, None),
        ("solved", Status.SOLVED, None),
        ("failed", Status.FAILED, "SV_VERIFY_FAILED"),
        ("blocked", Status.BLOCKED, "SV_POLICY_DOMAIN"),
        ("unsupported", Status.UNSUPPORTED, "SV_CAP_MISSING"),
        ("budget_exceeded", Status.BUDGET_EXCEEDED, "SV_BUDGET_TIME"),
        ("internal", Status.FAILED, "SV_INTERNAL"),
        ("raising_sink", Status.SOLVED, None),
    ],
)
def test_invariant_5_audit_record_written_in_finally_on_every_exit(
    case: str,
    expected_status: Status,
    expected_code: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = FakeClock()
    records: list[AuditRecord] = []
    policy = Policy(allowed_domains=("example.com",), plugins={"p1": True})
    caps = frozenset({Capability.CAPTCHA_AUTO})
    budget = Budget(max_attempts=2, max_total_seconds=60.0)
    sinks: list[object] = [CallbackAuditSink(records.append)]

    if case == "not_detected":
        plugin = make_fake_plugin(name="p1", detect_result=None)
    elif case == "solved":
        plugin = make_fake_plugin(name="p1", verify_results=[True])
    elif case == "failed":
        plugin = make_fake_plugin(name="p1", verify_results=[False, False])
    elif case == "blocked":
        monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
        plugin = make_fake_plugin(name="p1")
        policy = Policy()
    elif case == "unsupported":
        plugin = make_fake_plugin(name="p1", requires=caps)
        caps = frozenset()
    elif case == "budget_exceeded":

        def _expire_after_start(ctx: object, det: object) -> None:
            clock.advance(100.0)

        plugin = make_fake_plugin(name="p1", solve_effects=[_expire_after_start])
    elif case == "internal":
        plugin = make_fake_plugin(name="p1", solve_effects=[RuntimeError("unexpected")])
    else:
        plugin = make_fake_plugin(name="p1", verify_results=[True])
        sinks.insert(0, _RaisingSink())

    orch = _build_orchestrator(
        (plugin,),
        policy,
        budget=budget,
        sinks=tuple(sinks),
        clock=clock,
    )
    adapter = FakeBrowserAdapter(
        capabilities=caps,
        snapshots=[make_snapshot(domain="example.com")],
    )

    result = orch.run(adapter)

    assert result.status == expected_status
    assert result.error_code == expected_code
    assert len(records) == 1
    assert records[0].audit_id == result.audit_id
    assert records[0].status == expected_status
    assert records[0].error_code == expected_code


def test_invariant_6_verify_never_raises_except_type_error() -> None:
    plugin = make_fake_plugin(
        name="p1",
        solve_effects=[ValueError("unexpected bug")],
    )
    records: list[AuditRecord] = []
    verifier = StealthVerifier(
        policy=Policy(allowed_domains=("example.com",), plugins={"p1": True}),
        plugins=(plugin,),
        audit_sinks=(CallbackAuditSink(records.append),),
        clock=FakeClock(),
        sleep=FakeSleep(),
    )

    with pytest.raises(TypeError):
        verifier.verify("not-an-adapter")  # type: ignore[arg-type]

    result = verifier.verify(
        FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])
    )
    assert result.status == Status.FAILED
    assert result.error_code == "SV_INTERNAL"
    assert len(records) == 1


def test_invariant_7_verify_step_uses_fresh_snapshot() -> None:
    pre_solve = make_snapshot(domain="example.com", title="Before", captured_at=1.0)
    post_solve = make_snapshot(domain="example.com", title="After", captured_at=2.0)
    plugin = make_fake_plugin(
        name="p1",
        challenge_type=ChallengeType.TURNSTILE,
        verify_results=[True],
    )
    orch = _build_orchestrator(
        (plugin,),
        Policy(allowed_domains=("example.com",), plugins={"p1": True}),
    )
    adapter = FakeBrowserAdapter(snapshots=[pre_solve, post_solve])

    result = orch.run(adapter)

    assert result.status == Status.SOLVED
    assert adapter.snapshot_calls == 2
    assert plugin.solve_contexts[0].snapshot is pre_solve
    assert plugin.verify_contexts[0].snapshot is post_solve
    assert plugin.verify_contexts[0].snapshot is not plugin.solve_contexts[0].snapshot
