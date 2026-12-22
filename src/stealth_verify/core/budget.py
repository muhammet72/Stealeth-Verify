"""Per-call budget tracking for attempts, elapsed time, and Vision calls."""

from __future__ import annotations

from collections.abc import Callable

from stealth_verify.contracts import Budget
from stealth_verify.core.exceptions import BudgetExceededError


class BudgetTracker:
    """Tracks execution limits for a single ``verify()`` call.

    This object is strictly per-call and must never be shared across concurrent
    or sequential ``verify()`` invocations. Time is read exclusively from the
    injected ``clock`` callable; this module never calls ``time.sleep``.
    """

    def __init__(self, budget: Budget, clock: Callable[[], float]) -> None:
        self._budget = budget
        self._clock = clock
        self._start = clock()
        self._attempts = 0
        self._vision_calls = 0

    @property
    def attempts(self) -> int:
        """Number of solve attempts recorded so far."""
        return self._attempts

    @property
    def vision_calls(self) -> int:
        """Number of Vision calls permitted and recorded so far."""
        return self._vision_calls

    def elapsed(self) -> float:
        """Return elapsed seconds since tracker construction (never negative)."""
        return max(0.0, self._clock() - self._start)

    def remaining_seconds(self) -> float:
        """Return remaining time budget in seconds (never negative)."""
        return max(0.0, self._budget.max_total_seconds - self.elapsed())

    def record_attempt(self) -> None:
        """Increment the recorded attempt count by one."""
        self._attempts += 1

    def attempts_left(self) -> bool:
        """Return True when fewer than ``max_attempts`` have been recorded."""
        return self._attempts < self._budget.max_attempts

    def check_time(self) -> None:
        """Raise ``BudgetExceededError(SV_BUDGET_TIME)`` when time is exhausted."""
        if self.elapsed() >= self._budget.max_total_seconds:
            raise BudgetExceededError(
                "Total time budget exceeded.", code="SV_BUDGET_TIME"
            )

    def record_vision_call(self) -> None:
        """Check and reserve one Vision call before issuing it.

        Raises ``BudgetExceededError(SV_BUDGET_VISION)`` without incrementing
        the counter when the call would exceed ``max_vision_calls``.
        """
        if self._vision_calls >= self._budget.max_vision_calls:
            raise BudgetExceededError(
                "Vision call budget exceeded.", code="SV_BUDGET_VISION"
            )
        self._vision_calls += 1

    def fits(self, delay: float) -> bool:
        """Return True if a backoff ``delay`` leaves strictly positive time."""
        return delay >= 0.0 and delay < self.remaining_seconds()


__all__ = ["BudgetTracker"]
