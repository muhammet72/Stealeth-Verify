"""Unit tests for Orchestrator retries, backoff, redirects, proxies, and audits."""

from __future__ import annotations

import time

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
    ChallengeType,
    DebugArtifact,
    DebugPolicy,
    Detection,
    ExternalAIPolicy,
    FieldAnswer,
    Policy,
    Status,
    VisionRequest,
    VisionResponse,
)
from stealth_verify.core.audit import AuditRecord, CallbackAuditSink
from stealth_verify.core.exceptions import (
    ERROR_CODES,
    CapabilityMissingError,
    PolicyViolationError,
    RetryableError,
    TerminalError,
)
from stealth_verify.core.orchestrator import Orchestrator
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.redaction import hash_answer
from stealth_verify.core.registry import PluginRegistry


@pytest.fixture(autouse=True)
def _forbid_real_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(seconds: float) -> None:
        raise AssertionError(f"Real time.sleep called with {seconds}")

    monkeypatch.setattr(time, "sleep", _boom)


def _make_orchestrator(
    plugins: tuple[object, ...],
    policy: Policy,
    *,
    budget: Budget | None = None,
    sinks: tuple[object, ...] = (),
    vision: FakeVisionProvider | None = None,
    clock: FakeClock | None = None,
    sleep: FakeSleep | None = None,
    backoff_base: float = 0.5,
    backoff_max: float = 8.0,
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
        backoff_base=backoff_base,
        backoff_max=backoff_max,
    )


def test_exponential_backoff_and_cap_and_attempt_numbers() -> None:
    clock = FakeClock()
    sleep = FakeSleep(clock)
    plugin = make_fake_plugin(
        name="p1",
        verify_results=[False, False, False, True],
    )
    orch = _make_orchestrator(
        (plugin,),
        Policy(allowed_domains=("example.com",), plugins={"p1": True}),
        budget=Budget(max_attempts=4, max_total_seconds=60.0),
        clock=clock,
        sleep=sleep,
        backoff_base=0.5,
        backoff_max=1.2,
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.status == Status.SOLVED
    assert result.attempts == 4
    assert sleep.delays == [0.5, 1.0, 1.2]
    assert [ctx.attempt for ctx in plugin.solve_contexts] == [1, 2, 3, 4]
    assert [ctx.attempt for ctx in plugin.verify_contexts] == [1, 2, 3, 4]
    assert result.elapsed_time == pytest.approx(2.7)


def test_backoff_that_does_not_fit_returns_budget_exceeded_without_sleep() -> None:
    clock = FakeClock()
    sleep = FakeSleep(clock)
    plugin = make_fake_plugin(name="p1", verify_results=[False, True])
    orch = _make_orchestrator(
        (plugin,),
        Policy(allowed_domains=("example.com",), plugins={"p1": True}),
        budget=Budget(max_attempts=2, max_total_seconds=0.5),
        clock=clock,
        sleep=sleep,
        backoff_base=0.5,
        backoff_max=8.0,
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.status == Status.BUDGET_EXCEEDED
    assert result.error_code == "SV_BUDGET_TIME"
    assert sleep.delays == []
    assert plugin.solve_calls == 1


def test_policy_reevaluated_after_redirect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    allowed_snap = make_snapshot(domain="allowed.example.com")
    redirected_snap = make_snapshot(domain="other.example.com")
    plugin = make_fake_plugin(name="p1", verify_results=[False, True])
    records: list[AuditRecord] = []
    orch = _make_orchestrator(
        (plugin,),
        Policy(
            allowed_domains=("allowed.example.com",),
            plugins={"p1": True},
        ),
        sinks=(CallbackAuditSink(records.append),),
    )
    adapter = FakeBrowserAdapter(
        snapshots=[allowed_snap, allowed_snap, redirected_snap]
    )

    result = orch.run(adapter)

    assert result.status == Status.BLOCKED
    assert result.error_code == "SV_POLICY_DOMAIN"
    assert plugin.solve_calls == 1
    assert len(records) == 1
    assert records[0].domain == "other.example.com"
    assert records[0].policy_decision == "denied"


def test_external_ai_plugin_blocked_when_disabled_and_non_ai_gets_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    vision = FakeVisionProvider()
    ai_plugin = make_fake_plugin(name="ai_p", sends_to_external_ai=True)
    ai_orch = _make_orchestrator(
        (ai_plugin,),
        Policy(
            allowed_domains=("example.com",),
            plugins={"ai_p": True},
            external_ai=ExternalAIPolicy(enabled=False),
        ),
        vision=vision,
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    ai_result = ai_orch.run(adapter)

    assert ai_result.status == Status.BLOCKED
    assert ai_result.error_code == "SV_POLICY_EXTERNAL_AI"
    assert ai_plugin.solve_calls == 0

    local_plugin = make_fake_plugin(
        name="local_p",
        sends_to_external_ai=False,
        verify_results=[True],
    )
    local_orch = _make_orchestrator(
        (local_plugin,),
        Policy(
            allowed_domains=("example.com",),
            plugins={"local_p": True},
            external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
        ),
        vision=vision,
    )

    local_result = local_orch.run(adapter)

    assert local_result.status == Status.SOLVED
    assert local_plugin.solve_contexts[0].vision is None
    assert local_plugin.solve_contexts[0].audio is None


def test_vision_proxy_counts_and_audits_hashes_and_model_only() -> None:
    raw_secret = "SECRET-ANSWER-42"
    vision = FakeVisionProvider(
        responses=[
            VisionResponse(
                fields={"answer": FieldAnswer(value=raw_secret, confidence=0.95)},
                model="gemini-test-model",
            )
        ]
    )

    def _solve(ctx: object, det: object) -> None:
        resp = ctx.vision.analyze(VisionRequest(image=b"png", mime="image/png"))  # type: ignore[attr-defined]
        assert resp.fields["answer"].value == raw_secret

    plugin = make_fake_plugin(
        name="vis",
        sends_to_external_ai=True,
        solve_effects=[_solve],
        verify_results=[True],
    )
    records: list[AuditRecord] = []
    orch = _make_orchestrator(
        (plugin,),
        Policy(
            allowed_domains=("example.com",),
            plugins={"vis": True},
            external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
        ),
        sinks=(CallbackAuditSink(records.append),),
        vision=vision,
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.status == Status.SOLVED
    assert result.vision_calls == 1
    assert len(records) == 1
    record = records[0]
    assert record.model == "gemini-test-model"
    assert record.answer_hashes == (hash_answer(raw_secret),)
    assert raw_secret not in record.to_json()


def test_ambiguous_plugins_recorded_in_priority_order() -> None:
    high = make_fake_plugin(name="high", priority=100, verify_results=[True])
    low = make_fake_plugin(name="low", priority=10)
    other = make_fake_plugin(name="mid", priority=50)
    records: list[AuditRecord] = []
    orch = _make_orchestrator(
        (low, high, other),
        Policy(allowed_domains=("example.com",), plugins={"high": True}),
        sinks=(CallbackAuditSink(records.append),),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.status == Status.SOLVED
    assert result.plugin == "high"
    assert records[0].ambiguous_plugins == ("mid", "low")


@pytest.mark.parametrize(
    ("exc", "expected_code"),
    [
        (RetryableError("msg", code="SV_VISION_UPSTREAM"), "SV_VISION_UPSTREAM"),
        (TerminalError("msg", code="SV_SESSION_BUSY"), "SV_SESSION_BUSY"),
        (CapabilityMissingError("msg", code="SV_CAP_MISSING"), "SV_CAP_MISSING"),
        (PolicyViolationError("msg", code="SV_POLICY_PLUGIN"), "SV_POLICY_PLUGIN"),
    ],
)
def test_error_codes_match_registry_table(
    exc: Exception,
    expected_code: str,
) -> None:
    plugin = make_fake_plugin(name="p1", solve_effects=[exc])
    orch = _make_orchestrator(
        (plugin,),
        Policy(allowed_domains=("example.com",), plugins={"p1": True}),
        budget=Budget(max_attempts=1),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.error_code == expected_code
    assert result.status == ERROR_CODES[expected_code].status


def test_adapter_mode_and_version_errors_still_return_result_and_audit() -> None:
    plugin = make_fake_plugin(name="p1", detect_result=None)
    records: list[AuditRecord] = []
    orch = _make_orchestrator(
        (plugin,),
        Policy(),
        sinks=(CallbackAuditSink(records.append),),
    )
    adapter = FakeBrowserAdapter(
        mode_error=RuntimeError("mode unreadable"),
        sb_version_error=RuntimeError("version unreadable"),
        snapshots=[make_snapshot(domain="example.com")],
    )

    result = orch.run(adapter)

    assert result.status == Status.NOT_DETECTED
    assert result.session_mode is None
    assert result.sb_version == "unknown"
    assert len(records) == 1
    assert records[0].session_mode is None
    assert records[0].sb_version == "unknown"


def test_no_detection_on_retry_returns_failed_verify_failed() -> None:
    det = Detection(
        plugin="p1",
        challenge_type=ChallengeType.TURNSTILE,
        confidence=0.9,
    )
    calls = {"n": 0}

    def _detect(snap: object, hint: object) -> Detection | None:
        calls["n"] += 1
        return det if calls["n"] == 1 else None

    plugin = make_fake_plugin(
        name="p1",
        detect_result=_detect,
        verify_results=[False, True],
    )
    orch = _make_orchestrator(
        (plugin,),
        Policy(allowed_domains=("example.com",), plugins={"p1": True}),
        budget=Budget(max_attempts=2),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.status == Status.FAILED
    assert result.error_code == "SV_VERIFY_FAILED"
    assert plugin.solve_calls == 1


def test_exception_message_does_not_leak_url_or_answer() -> None:
    secret_url = "https://secret.example.com/path?token=xyz"
    secret_answer = "TOPSECRET"
    plugin = make_fake_plugin(
        name="p1",
        solve_effects=[TerminalError(f"{secret_url} {secret_answer}")],
    )
    orch = _make_orchestrator(
        (plugin,),
        Policy(allowed_domains=("example.com",), plugins={"p1": True}),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter)

    assert result.status == Status.FAILED
    assert result.error_code == "SV_TERMINAL"
    assert result.error_message is not None
    assert secret_url not in result.error_message
    assert secret_answer not in result.error_message


def test_base_exception_propagates_and_writes_audit() -> None:
    plugin = make_fake_plugin(name="p1", solve_effects=[KeyboardInterrupt()])
    records: list[AuditRecord] = []
    orch = _make_orchestrator(
        (plugin,),
        Policy(allowed_domains=("example.com",), plugins={"p1": True}),
        sinks=(CallbackAuditSink(records.append),),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    with pytest.raises(KeyboardInterrupt):
        orch.run(adapter)

    assert len(records) == 1
    assert records[0].status == Status.FAILED


def test_debug_policy_disabled_skips_capture_and_returns_none() -> None:
    calls = 0

    def _capture(url: str | None, cfg: DebugPolicy) -> DebugArtifact | None:
        nonlocal calls
        calls += 1
        return DebugArtifact(size_bytes=0, redacted=cfg.redact, url=url)

    plugin = make_fake_plugin(name="p1", verify_results=[True])
    orch = _make_orchestrator(
        (plugin,),
        Policy(
            allowed_domains=("example.com",),
            plugins={"p1": True},
            debug_artifacts=DebugPolicy(enabled=False),
        ),
    )
    adapter = FakeBrowserAdapter(snapshots=[make_snapshot(domain="example.com")])

    result = orch.run(adapter, debug_capture=_capture)

    assert result.status is Status.SOLVED
    assert result.debug_artifacts is None
    assert calls == 0


def test_debug_policy_enabled_populates_sanitized_artifact_and_caps_size() -> None:
    captured_args: list[tuple[str | None, DebugPolicy]] = []

    def _capture(url: str | None, cfg: DebugPolicy) -> DebugArtifact | None:
        captured_args.append((url, cfg))
        return DebugArtifact(
            screenshot_png=b"x" * (cfg.max_bytes + 5),
            size_bytes=cfg.max_bytes + 5,
            redacted=cfg.redact,
            url=url,
        )

    plugin = make_fake_plugin(name="p1", verify_results=[True])
    orch = _make_orchestrator(
        (plugin,),
        Policy(
            allowed_domains=("example.com",),
            plugins={"p1": True},
            debug_artifacts=DebugPolicy(enabled=True, max_bytes=32, redact=True),
        ),
    )
    adapter = FakeBrowserAdapter(
        snapshots=[
            make_snapshot(
                domain="example.com",
                url="https://example.com/check?secret=abc#frag",
            )
        ]
    )

    result = orch.run(adapter, debug_capture=_capture)

    assert len(captured_args) == 1
    assert captured_args[0][0] == "https://example.com/check"
    assert result.debug_artifacts is not None
    assert result.debug_artifacts.url == "https://example.com/check"
    assert result.debug_artifacts.redacted is True
    assert result.debug_artifacts.screenshot_png is None
    assert result.debug_artifacts.size_bytes == 0
    assert result.debug_artifacts.truncated is True
