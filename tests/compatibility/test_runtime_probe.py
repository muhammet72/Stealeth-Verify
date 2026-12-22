"""Runtime compatibility checks comparing live ``probe()`` to ``static_report()``."""

from __future__ import annotations

import inspect

import pytest
from fixtures.server import FixtureServer

from stealth_verify.adapters.seleniumbase.capabilities import (
    STRATEGY_TABLE,
    StrategyRow,
    probe,
    static_report,
)
from stealth_verify.adapters.seleniumbase.session import (
    SessionKind,
    read_mode,
    recognize,
)
from stealth_verify.contracts import Capability, SessionMode

pytestmark = pytest.mark.compat

_COMMON_REQUIRED = frozenset(
    {
        Capability.DOM_READ,
        Capability.TYPE_HUMAN,
        Capability.CLICK_PLAIN,
        Capability.SCREENSHOT_ELEMENT,
    }
)


def _present_keys() -> set[tuple[str, str]]:
    report = static_report()
    entries = [*report["methods"], *report["dom_read_candidates"]]
    return {(e["owner"], e["candidate"]) for e in entries if e["present"]}


def _effective_path(row: StrategyRow, mode: SessionMode) -> tuple[str, ...]:
    if (
        mode is SessionMode.PURE_CDP
        and row.reach == "via_sb_cdp_namespace"
        and len(row.path) > 1
        and row.path[0] == "cdp"
    ):
        return row.path[1:]
    return row.path


def _matches_target(target: object, row: StrategyRow, mode: SessionMode) -> bool:
    current: object | None = target
    for attr in _effective_path(row, mode):
        if current is None or not hasattr(current, attr):
            return False
        current = getattr(current, attr, None)
    if current is None or not callable(current):
        return False
    try:
        sig = inspect.signature(current)
    except (TypeError, ValueError):
        return False
    if not row.expected_params:
        return True
    kinds = {param.kind for param in sig.parameters.values()}
    if (
        inspect.Parameter.VAR_POSITIONAL in kinds
        and inspect.Parameter.VAR_KEYWORD in kinds
    ):
        return True
    return set(row.expected_params).issubset(sig.parameters.keys())


def _assert_live_probe(
    target: object,
    expected_kind: SessionKind,
    expected_mode: SessionMode,
    present_keys: set[tuple[str, str]],
) -> None:
    kind = recognize(target)
    assert kind is expected_kind
    mode = read_mode(target, kind)
    assert mode is expected_mode

    resolved = probe(target, mode)
    assert _COMMON_REQUIRED.issubset(resolved.keys()), (
        f"Missing required capabilities for {expected_mode}: "
        f"{_COMMON_REQUIRED - set(resolved.keys())}"
    )
    if mode in {SessionMode.CDP, SessionMode.PURE_CDP}:
        assert Capability.CAPTCHA_AUTO in resolved

    for cap, strategy in resolved.items():
        key = (strategy.row.owner, strategy.row.candidate)
        assert key in present_keys, f"{key} not present in static_report()"
        expected_row = next(
            row
            for row in STRATEGY_TABLE
            if row.capability == cap.value
            and mode in row.modes
            and (row.owner, row.candidate) in present_keys
            and _matches_target(target, row, mode)
        )
        assert strategy.row == expected_row, (
            f"Capability {cap.value} in {mode.value} resolved to {strategy.row}, "
            f"expected first static-present valid row {expected_row}"
        )


def _snapshot_sb_config() -> dict[str, object]:
    from seleniumbase import config as sb_config

    return dict(sb_config.__dict__)


def _restore_sb_config(saved: dict[str, object]) -> None:
    from seleniumbase import config as sb_config

    for key in list(sb_config.__dict__):
        if key not in saved:
            delattr(sb_config, key)
    for key, value in saved.items():
        if sb_config.__dict__.get(key) is not value:
            setattr(sb_config, key, value)


def test_runtime_probe_all_four_session_types(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB, Driver, sb_cdp

    saved_config = _snapshot_sb_config()
    try:
        present_keys = _present_keys()
        url = f"{fixture_server.base_url}/adapter/no_challenge/index.html"

        with SB(uc=True, headless=True) as sb:
            # Use sb.driver.get() to stay in UC mode; SB 4.60.4's sb.open()
            # auto-activates CDP mode in UC (base_case.py L235-L247).
            sb.driver.get(url)
            _assert_live_probe(
                sb, SessionKind.SB_BASECASE, SessionMode.UC, present_keys
            )

            sb.activate_cdp_mode(url)
            _assert_live_probe(
                sb, SessionKind.SB_BASECASE, SessionMode.CDP, present_keys
            )

        driver = Driver(headless=True)
        try:
            driver.get(url)
            _assert_live_probe(
                driver, SessionKind.DRIVER, SessionMode.WEBDRIVER, present_keys
            )
        finally:
            driver.quit()

        cdp = sb_cdp.Chrome(url, headless=True)
        try:
            _assert_live_probe(
                cdp, SessionKind.PURE_CDP, SessionMode.PURE_CDP, present_keys
            )
        finally:
            cdp.quit()
    finally:
        # SB(uc=True) and sb_cdp.Chrome() mutate global seleniumbase.config
        # (sb_manager.py L1200, L1219) and do not restore it on exit.
        _restore_sb_config(saved_config)
