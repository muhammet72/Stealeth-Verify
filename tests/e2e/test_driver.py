"""Headless E2E test for ``Driver(headless=True)``."""

from __future__ import annotations

import pytest
from fixtures.server import FixtureServer

from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.adapters.seleniumbase.session import SessionKind, recognize
from stealth_verify.contracts import SessionMode

from .conftest import assert_adapter_contract

pytestmark = pytest.mark.e2e


def test_driver_adapter_contract(fixture_server: FixtureServer) -> None:
    from seleniumbase import Driver

    driver = Driver(headless=True)
    try:
        assert recognize(driver) is SessionKind.DRIVER
        adapter = SeleniumBaseAdapter(driver)
        assert adapter.mode is SessionMode.WEBDRIVER

        assert_adapter_contract(
            adapter,
            fixture_server,
            driver.get,
            lambda: str(driver.find_element("css selector", "#result").text),
            expected_mode_name=SessionMode.WEBDRIVER.value,
        )

        # Adapter must never quit the host-owned session.
        assert "localhost" in driver.get_current_url()
    finally:
        driver.quit()
