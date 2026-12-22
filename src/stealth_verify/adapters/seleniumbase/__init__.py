"""SeleniumBase browser adapter."""

from stealth_verify.adapters.seleniumbase.capabilities import (
    CALL_ADAPTERS,
    EXPECTED_TABLE,
    STRATEGY_TABLE,
    ResolvedStrategy,
    StrategyRow,
    probe,
    require,
    static_report,
)

__all__ = [
    "CALL_ADAPTERS",
    "EXPECTED_TABLE",
    "STRATEGY_TABLE",
    "ResolvedStrategy",
    "StrategyRow",
    "probe",
    "require",
    "static_report",
]
