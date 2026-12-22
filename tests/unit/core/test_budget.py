"""Unit tests for BudgetTracker using an injected FakeClock."""

from __future__ import annotations

import pytest

from stealth_verify.contracts import Budget
from stealth_verify.core.budget import BudgetTracker
from stealth_verify.core.exceptions import BudgetExceededError


class FakeClock:
    """Deterministic manual clock for budget tests."""

    def __init__(self, start: float = 100.0) -> None:
        self._now = start

    def __call__(self) -> float:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += seconds


def test_check_time_raises_when_elapsed_reaches_or_exceeds_limit() -> None:
    clock = FakeClock(start=50.0)
    tracker = BudgetTracker(Budget(max_total_seconds=10.0), clock)

    tracker.check_time()
    clock.advance(9.9)
    tracker.check_time()

    clock.advance(0.1)
    assert tracker.elapsed() == pytest.approx(10.0)
    with pytest.raises(BudgetExceededError) as exact_exc:
        tracker.check_time()
    assert exact_exc.value.code == "SV_BUDGET_TIME"

    clock.advance(5.0)
    with pytest.raises(BudgetExceededError) as over_exc:
        tracker.check_time()
    assert over_exc.value.code == "SV_BUDGET_TIME"


def test_vision_limit_raises_before_over_limit_call() -> None:
    clock = FakeClock()
    tracker = BudgetTracker(Budget(max_vision_calls=2), clock)

    tracker.record_vision_call()
    assert tracker.vision_calls == 1
    tracker.record_vision_call()
    assert tracker.vision_calls == 2

    with pytest.raises(BudgetExceededError) as exc:
        tracker.record_vision_call()
    assert exc.value.code == "SV_BUDGET_VISION"
    assert tracker.vision_calls == 2


def test_zero_vision_calls_rejects_any_call() -> None:
    clock = FakeClock()
    tracker = BudgetTracker(Budget(max_vision_calls=0), clock)

    with pytest.raises(BudgetExceededError) as exc:
        tracker.record_vision_call()
    assert exc.value.code == "SV_BUDGET_VISION"
    assert tracker.vision_calls == 0


def test_attempt_counting_and_attempts_left() -> None:
    clock = FakeClock()
    tracker = BudgetTracker(Budget(max_attempts=2), clock)

    assert tracker.attempts == 0
    assert tracker.attempts_left() is True

    tracker.record_attempt()
    assert tracker.attempts == 1
    assert tracker.attempts_left() is True

    tracker.record_attempt()
    assert tracker.attempts == 2
    assert tracker.attempts_left() is False


def test_fits_checks_backoff_delay_against_remaining_time() -> None:
    clock = FakeClock(start=0.0)
    tracker = BudgetTracker(Budget(max_total_seconds=10.0), clock)

    clock.advance(4.0)
    assert tracker.remaining_seconds() == pytest.approx(6.0)
    assert tracker.fits(0.0) is True
    assert tracker.fits(5.9) is True
    assert tracker.fits(6.0) is False
    assert tracker.fits(7.0) is False
    assert tracker.fits(-0.5) is False

    clock.advance(6.0)
    assert tracker.fits(0.0) is False


def test_remaining_seconds_and_elapsed_never_negative() -> None:
    clock = FakeClock(start=20.0)
    tracker = BudgetTracker(Budget(max_total_seconds=5.0), clock)

    clock.advance(12.0)
    assert tracker.remaining_seconds() == 0.0
    assert tracker.elapsed() == pytest.approx(12.0)

    clock_backward = FakeClock(start=20.0)
    tracker_backward = BudgetTracker(Budget(max_total_seconds=5.0), clock_backward)
    clock_backward.advance(-3.0)
    assert tracker_backward.elapsed() == 0.0
    assert tracker_backward.remaining_seconds() == 5.0
