"""SeleniumBase browser adapter."""

from stealth_verify.adapters.seleniumbase.adapter import (
    DEFAULT_DOM_MAX_LEN,
    SeleniumBaseAdapter,
    mask_image_regions,
)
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
    "DEFAULT_DOM_MAX_LEN",
    "EXPECTED_TABLE",
    "STRATEGY_TABLE",
    "ResolvedStrategy",
    "SeleniumBaseAdapter",
    "StrategyRow",
    "mask_image_regions",
    "probe",
    "require",
    "static_report",
]
