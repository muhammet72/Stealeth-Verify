"""Headless E2E test for ``sb_cdp.Chrome(url, headless=True)``."""

from __future__ import annotations

import pytest
from fixtures.server import FixtureServer

from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.adapters.seleniumbase.session import SessionKind, recognize
from stealth_verify.contracts import SessionMode

from .conftest import assert_adapter_contract

pytestmark = pytest.mark.e2e


def test_pure_cdp_adapter_contract(fixture_server: FixtureServer) -> None:
    from seleniumbase import sb_cdp

    start_url = f"{fixture_server.base_url}/adapter/no_challenge/index.html"
    cdp = sb_cdp.Chrome(start_url, headless=True)
    try:
        assert recognize(cdp) is SessionKind.PURE_CDP
        adapter = SeleniumBaseAdapter(cdp)
        assert adapter.mode is SessionMode.PURE_CDP

        assert_adapter_contract(
            adapter,
            fixture_server,
            cdp.open,
            lambda: str(cdp.get_text("#result")),
            expected_mode_name=SessionMode.PURE_CDP.value,
        )

        # Adapter must never quit the host-owned session.
        assert "localhost" in cdp.get_current_url()
    finally:
        cdp.quit()
