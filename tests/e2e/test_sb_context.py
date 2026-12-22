"""Headless E2E test for ``SB(uc=True, headless=True)`` and UC -> CDP switch."""

from __future__ import annotations

import pytest
from fixtures.server import FixtureServer

from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.adapters.seleniumbase.session import SessionKind, recognize
from stealth_verify.contracts import SessionMode

from .conftest import assert_adapter_contract

pytestmark = pytest.mark.e2e


def test_sb_uc_and_cdp_switch(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    events: list[dict[str, str]] = []
    with SB(uc=True, headless=True) as sb:
        assert recognize(sb) is SessionKind.SB_BASECASE
        adapter = SeleniumBaseAdapter(
            sb,
            allow_mode_switch=True,
            on_event=lambda payload: events.append(dict(payload)),
        )
        assert adapter.mode is SessionMode.UC

        # Use sb.driver.get() to stay in UC mode; SB 4.60.4's sb.open()
        # auto-activates CDP mode in UC (base_case.py L235-L247).
        assert_adapter_contract(
            adapter,
            fixture_server,
            sb.driver.get,
            lambda: str(sb.driver.find_element("css selector", "#result").text),
            expected_mode_name=SessionMode.UC.value,
        )

        # Explicit policy-gated switch UC -> CDP.
        sb.driver.get(f"{fixture_server.base_url}/adapter/form_image/index.html")
        adapter.switch_to_cdp()
        assert adapter.mode is SessionMode.CDP
        assert events == [{"event": "mode_switch", "from": "uc", "to": "cdp"}]

        assert_adapter_contract(
            adapter,
            fixture_server,
            sb.cdp.open,
            lambda: str(sb.cdp.get_text("#result")),
            expected_mode_name=SessionMode.CDP.value,
        )

        # Adapter must never quit the host-owned session.
        assert "localhost" in sb.cdp.get_current_url()
