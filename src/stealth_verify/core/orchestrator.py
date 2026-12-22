"""Orchestrator loop enforcing policy, capabilities, budgets, retries, and audit."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, ExitStack
from datetime import datetime, timezone

from stealth_verify.contracts import (
    AudioProvider,
    BasePlugin,
    BrowserAdapter,
    Budget,
    ChallengeHint,
    ChallengeType,
    DebugArtifact,
    DebugPolicy,
    Detection,
    PageSnapshot,
    SessionMode,
    SolveContext,
    Status,
    VerificationResult,
    VisionProvider,
    VisionRequest,
    VisionResponse,
)
from stealth_verify.core.audit import (
    AuditRecord,
    AuditSink,
    PolicyDecisionLabel,
    write_all,
)
from stealth_verify.core.budget import BudgetTracker
from stealth_verify.core.exceptions import (
    ERROR_CODES,
    BudgetExceededError,
    CapabilityMissingError,
    PolicyViolationError,
    RetryableError,
    TerminalError,
    status_for,
)
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.redaction import hash_answer, strip_query
from stealth_verify.core.registry import PluginRegistry

logger = logging.getLogger(__name__)


def _default_id_factory() -> str:
    return uuid.uuid4().hex


def _format_utc_timestamp(epoch_seconds: float) -> str:
    return datetime.fromtimestamp(epoch_seconds, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%S.%fZ"
    )


def _description_for(code: str) -> str:
    info = ERROR_CODES.get(code)
    return info.description if info is not None else code


class _CountingVisionProvider:
    """Per-call proxy that enforces the Vision budget before delegating."""

    def __init__(self, inner: VisionProvider, tracker: BudgetTracker) -> None:
        self._inner = inner
        self._tracker = tracker
        self.last_model: str | None = None
        self.answer_hashes: list[str] = []

    def analyze(self, req: VisionRequest) -> VisionResponse:
        self._tracker.record_vision_call()
        response = self._inner.analyze(req)
        self.last_model = response.model
        for field_answer in response.fields.values():
            self.answer_hashes.append(hash_answer(field_answer.value))
        return response


class Orchestrator:
    """Executes the Snapshot -> Detect -> Capability -> Policy -> Solve -> Verify loop.

    All ``Exception`` subclasses are translated into a ``VerificationResult``
    and recorded in the audit log emitted from ``finally``. ``BaseException``
    subclasses such as ``KeyboardInterrupt`` and ``SystemExit`` propagate after
    the audit record has been written.
    """

    def __init__(
        self,
        registry: PluginRegistry,
        policy_engine: PolicyEngine,
        budget: Budget,
        sinks: Sequence[AuditSink],
        *,
        vision: VisionProvider | None = None,
        audio: AudioProvider | None = None,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        id_factory: Callable[[], str] = _default_id_factory,
        backoff_base: float = 0.5,
        backoff_max: float = 8.0,
    ) -> None:
        self._registry = registry
        self._policy_engine = policy_engine
        self._budget = budget
        self._sinks: tuple[AuditSink, ...] = tuple(sinks)
        self._vision = vision
        self._audio = audio
        self._clock = clock
        self._now = now
        self._sleep = sleep
        self._id_factory = id_factory
        self._backoff_base = backoff_base
        self._backoff_max = backoff_max

    def _build_context(
        self,
        adapter: BrowserAdapter,
        snapshot: PageSnapshot,
        attempt: int,
        hint: ChallengeHint | None,
        plugin: BasePlugin,
        vision_proxy: _CountingVisionProvider | None,
    ) -> SolveContext:
        use_external_ai = plugin.sends_to_external_ai
        return SolveContext(
            adapter=adapter,
            snapshot=snapshot,
            attempt=attempt,
            hint=hint,
            vision=vision_proxy if use_external_ai else None,
            audio=self._audio if use_external_ai else None,
            answer_format=self._policy_engine.answer_format_for(snapshot.domain),
            allow_mode_switch=self._policy_engine.mode_switch_decision().allowed,
        )

    def _handle_retry(
        self,
        tracker: BudgetTracker,
        attempt_number: int,
        retry_code: str,
        retry_message: str,
    ) -> tuple[Status, str, str] | None:
        if not tracker.attempts_left():
            return (Status.FAILED, retry_code, retry_message)
        delay = min(
            self._backoff_base * (2 ** (attempt_number - 1)),
            self._backoff_max,
        )
        if not tracker.fits(delay):
            return (
                Status.BUDGET_EXCEEDED,
                "SV_BUDGET_TIME",
                _description_for("SV_BUDGET_TIME"),
            )
        self._sleep(delay)
        return None

    def run(
        self,
        adapter: BrowserAdapter,
        hint: ChallengeHint | None = None,
        *,
        session_guard: Callable[[], AbstractContextManager[None]] | None = None,
        debug_capture: (
            Callable[[str | None, DebugPolicy], DebugArtifact | None] | None
        ) = None,
    ) -> VerificationResult:
        """Run verification on ``adapter`` and always emit one audit record.

        Returns a ``VerificationResult`` for every normal and error outcome.
        ``BaseException`` subclasses such as ``KeyboardInterrupt`` propagate
        after the ``finally`` block writes the audit record.
        """
        audit_id = self._id_factory()
        timestamp = _format_utc_timestamp(self._now())
        tracker = BudgetTracker(self._budget, self._clock)
        vision_proxy = (
            _CountingVisionProvider(self._vision, tracker)
            if self._vision is not None
            else None
        )

        session_mode: SessionMode | None = None
        sb_version = "unknown"
        domain = ""
        last_url: str | None = None
        plugin_name: str | None = None
        challenge_type = ChallengeType.NONE
        policy_decision: PolicyDecisionLabel = "not_evaluated"
        policy_reason: str | None = None
        status = Status.FAILED
        error_code: str | None = None
        error_message: str | None = None
        ambiguous_plugins: tuple[str, ...] = ()
        debug_artifact: DebugArtifact | None = None
        lock_acquired = False
        last_retry_code = "SV_VERIFY_FAILED"
        last_retry_message = _description_for("SV_VERIFY_FAILED")

        stack = ExitStack()
        try:
            if session_guard is not None:
                stack.enter_context(session_guard())
            lock_acquired = True
            try:
                session_mode = adapter.mode
            except Exception:
                session_mode = None
            try:
                raw_version = adapter.sb_version
                sb_version = (
                    raw_version
                    if isinstance(raw_version, str) and raw_version
                    else "unknown"
                )
            except Exception:
                sb_version = "unknown"

            while tracker.attempts_left():
                attempt_number = tracker.attempts + 1

                tracker.check_time()
                snapshot = adapter.snapshot()
                domain = snapshot.domain
                last_url = snapshot.url

                winner: BasePlugin | None = None
                winner_det: Detection | None = None
                extra_claimants: list[str] = []
                for candidate in self._registry.ordered():
                    det = candidate.detect(snapshot, hint)
                    if det is None:
                        continue
                    if winner is None:
                        winner = candidate
                        winner_det = det
                    else:
                        extra_claimants.append(candidate.name)

                if extra_claimants:
                    ambiguous_plugins = tuple(extra_claimants)

                if winner is None or winner_det is None:
                    if attempt_number == 1:
                        status = Status.NOT_DETECTED
                        challenge_type = ChallengeType.NONE
                        error_code = None
                        error_message = None
                    else:
                        status = Status.FAILED
                        error_code = "SV_VERIFY_FAILED"
                        error_message = _description_for("SV_VERIFY_FAILED")
                    break

                plugin_name = winner.name
                challenge_type = winner_det.challenge_type

                missing_caps = winner.requires - adapter.capabilities()
                if missing_caps:
                    missing_list = ", ".join(sorted(cap.value for cap in missing_caps))
                    status = Status.UNSUPPORTED
                    error_code = "SV_CAP_MISSING"
                    error_message = f"Missing required capabilities: {missing_list}"
                    break

                decision = self._policy_engine.evaluate_solve(snapshot, winner)
                policy_decision = "allowed" if decision.allowed else "denied"
                policy_reason = decision.reason
                if not decision.allowed:
                    status = Status.BLOCKED
                    error_code = decision.code
                    error_message = decision.reason
                    break

                tracker.check_time()
                tracker.record_attempt()
                solve_ctx = self._build_context(
                    adapter=adapter,
                    snapshot=snapshot,
                    attempt=attempt_number,
                    hint=hint,
                    plugin=winner,
                    vision_proxy=vision_proxy,
                )
                try:
                    winner.solve(solve_ctx, winner_det)
                except RetryableError as exc:
                    last_retry_code = exc.code
                    last_retry_message = _description_for(exc.code)
                    outcome = self._handle_retry(
                        tracker, attempt_number, last_retry_code, last_retry_message
                    )
                    if outcome is not None:
                        status, error_code, error_message = outcome
                        break
                    continue

                tracker.check_time()
                verify_snapshot = adapter.snapshot()
                domain = verify_snapshot.domain
                last_url = verify_snapshot.url
                verify_ctx = self._build_context(
                    adapter=adapter,
                    snapshot=verify_snapshot,
                    attempt=attempt_number,
                    hint=hint,
                    plugin=winner,
                    vision_proxy=vision_proxy,
                )
                try:
                    verified = winner.verify(verify_ctx, winner_det)
                except RetryableError as exc:
                    last_retry_code = exc.code
                    last_retry_message = _description_for(exc.code)
                    outcome = self._handle_retry(
                        tracker, attempt_number, last_retry_code, last_retry_message
                    )
                    if outcome is not None:
                        status, error_code, error_message = outcome
                        break
                    continue

                if verified:
                    status = Status.SOLVED
                    error_code = None
                    error_message = None
                    break

                last_retry_code = "SV_VERIFY_FAILED"
                last_retry_message = _description_for("SV_VERIFY_FAILED")
                outcome = self._handle_retry(
                    tracker, attempt_number, last_retry_code, last_retry_message
                )
                if outcome is not None:
                    status, error_code, error_message = outcome
                    break
            else:
                status = Status.FAILED
                error_code = last_retry_code
                error_message = last_retry_message
        except (
            BudgetExceededError,
            PolicyViolationError,
            CapabilityMissingError,
            TerminalError,
            RetryableError,
        ) as exc:
            status = status_for(exc.code)
            error_code = exc.code
            error_message = _description_for(exc.code)
        except Exception as exc:
            logger.error("Unexpected orchestrator error: %s", type(exc).__name__)
            status = Status.FAILED
            error_code = "SV_INTERNAL"
            error_message = f"Unexpected internal error: {type(exc).__name__}"
        finally:
            debug_policy = self._policy_engine.debug_policy
            if debug_policy.enabled and lock_acquired:
                try:
                    clean_url = strip_query(last_url) if last_url else None
                    if debug_capture is not None:
                        captured = debug_capture(clean_url, debug_policy)
                    else:
                        captured = DebugArtifact(
                            screenshot_png=None,
                            size_bytes=0,
                            redacted=debug_policy.redact,
                            url=clean_url,
                        )
                    if captured is not None:
                        if (
                            captured.screenshot_png is not None
                            and len(captured.screenshot_png) > debug_policy.max_bytes
                        ):
                            captured = captured.model_copy(
                                update={
                                    "screenshot_png": None,
                                    "size_bytes": 0,
                                    "truncated": True,
                                }
                            )
                        debug_artifact = captured
                except Exception:
                    logger.warning("Debug artifact capture failed.")
            stack.close()
            record = AuditRecord(
                timestamp=timestamp,
                audit_id=audit_id,
                domain=domain,
                plugin=plugin_name,
                policy_decision=policy_decision,
                policy_reason=policy_reason,
                status=status,
                error_code=error_code,
                attempts=tracker.attempts,
                vision_calls=tracker.vision_calls,
                model=vision_proxy.last_model if vision_proxy is not None else None,
                sb_version=sb_version,
                session_mode=session_mode,
                answer_hashes=(
                    tuple(vision_proxy.answer_hashes)
                    if vision_proxy is not None
                    else ()
                ),
                ambiguous_plugins=ambiguous_plugins,
            )
            write_all(self._sinks, record)

        return VerificationResult(
            status=status,
            challenge_type=challenge_type,
            plugin=plugin_name,
            attempts=tracker.attempts,
            elapsed_time=tracker.elapsed(),
            vision_calls=tracker.vision_calls,
            sb_version=sb_version,
            session_mode=session_mode,
            error_code=error_code,
            error_message=error_message,
            audit_id=audit_id,
            debug_artifacts=debug_artifact,
        )


__all__ = ["Orchestrator"]
