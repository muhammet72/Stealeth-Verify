"""Headless E2E test for a ``BaseCase`` subclass session."""

from __future__ import annotations

import pytest
from fixtures.server import FixtureServer
from seleniumbase import BaseCase

from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.adapters.seleniumbase.session import SessionKind, recognize
from stealth_verify.contracts import SessionMode

from .conftest import assert_adapter_contract

pytestmark = pytest.mark.e2e


@pytest.fixture(autouse=True)
def _attach_fixture_server(
    request: pytest.FixtureRequest, fixture_server: FixtureServer
) -> None:
    if request.instance is not None:
        request.instance._fixture_server = fixture_server


class TestBaseCaseAdapter(BaseCase):
    _fixture_server: FixtureServer

    def test_basecase_adapter_contract(self) -> None:
        assert self.headless is True
        assert recognize(self) is SessionKind.SB_BASECASE
        adapter = SeleniumBaseAdapter(self)
        assert adapter.mode is SessionMode.WEBDRIVER

        assert_adapter_contract(
            adapter,
            self._fixture_server,
            self.open,
            lambda: str(self.get_text("#result")),
            expected_mode_name=SessionMode.WEBDRIVER.value,
        )

        # Adapter must never quit the host-owned session.
        assert "localhost" in self.get_current_url()
