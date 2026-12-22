"""Shared fixtures and condition-based helpers for headless E2E tests."""

from __future__ import annotations

import io
import json
import threading
import time
from collections.abc import Callable
from urllib.parse import urlsplit

import pytest
from fixtures.generate import PAGES_ROOT
from fixtures.server import FixtureServer, fixture_server  # noqa: F401
from PIL import Image

from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter


def expected_form_answer() -> str:
    """Read the known synthetic answer from ``form_image/meta.json``."""
    data = json.loads(
        (PAGES_ROOT / "adapter" / "form_image" / "meta.json").read_text(
            encoding="utf-8"
        )
    )
    return str(data["fields"]["answer"]["value"])


def wait_until(
    predicate: Callable[[], bool],
    *,
    timeout: float = 10.0,
    interval: float = 0.05,
    description: str = "condition",
) -> None:
    """Poll ``predicate`` until True using ``Event.wait`` (no ``time.sleep``)."""
    deadline = time.monotonic() + timeout
    pause = threading.Event()
    while True:
        if predicate():
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise AssertionError(f"Timed out waiting for {description}")
        pause.wait(min(interval, remaining))


def assert_adapter_contract(
    adapter: SeleniumBaseAdapter,
    server: FixtureServer,
    navigate: Callable[[str], None],
    read_result: Callable[[], str],
    *,
    expected_mode_name: str,
) -> None:
    """Exercise snapshot, crop, type_text, click, iframe, and redirect checks."""
    form_url = f"{server.base_url}/adapter/form_image/index.html?token=secret#frag"
    navigate(form_url)

    assert adapter.mode.value == expected_mode_name

    snap = adapter.snapshot()
    assert snap.mode.value == expected_mode_name
    assert snap.domain == "127.0.0.1"
    assert "?" not in snap.url
    assert "#" not in snap.url
    assert urlsplit(snap.url).path == "/adapter/form_image/index.html"
    assert snap.title == "Synthetic Form Challenge"
    assert "Count the squares" in snap.dom_summary
    assert any(
        field.field_id == "answer" and field.label_text == "Square count"
        for field in snap.inputs
    )

    png_bytes = adapter.crop("#challenge")
    with Image.open(io.BytesIO(png_bytes)) as img:
        assert img.format == "PNG"
        assert img.width > 0
        assert img.height > 0

    adapter.type_text("#answer", expected_form_answer())
    adapter.click("#submit")
    wait_until(
        lambda: read_result().strip() == "ok",
        description="#result text == 'ok'",
    )
    assert "ok" in adapter.snapshot().dom_summary.split()

    navigate(f"{server.base_url}/adapter/iframe/index.html")
    iframe_snap = adapter.snapshot()
    assert iframe_snap.domain == "127.0.0.1"
    assert iframe_snap.title == "Iframe Fixture Page"
    assert any(
        frame.name == "helper-frame" and frame.title == "Helper Frame"
        for frame in iframe_snap.iframes
    )

    navigate(f"{server.base_url}/redirect")
    wait_until(
        lambda: adapter.snapshot().domain == "localhost",
        description="redirect snapshot domain == 'localhost'",
    )
    redirect_snap = adapter.snapshot()
    assert redirect_snap.domain == "localhost"
    assert redirect_snap.title == "No Challenge Page"


@pytest.fixture(autouse=True)
def force_basecase_headless(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Force ``sb_config.headless = True`` before ``BaseCase.setUp`` runs.

    Verified in SeleniumBase ``4.60.4``:
    - ``seleniumbase/plugins/pytest_plugin.py`` L1732 assigns
      ``sb_config.headless = config.getoption("headless")``.
    - ``seleniumbase/fixtures/base_case.py`` L15857 reads
      ``self.headless = sb_config.headless`` inside ``setUp()``.
    """
    from seleniumbase import config as sb_config

    saved = dict(sb_config.__dict__)
    monkeypatch.setattr(sb_config, "headless", True)
    # Also ensure prior SB(uc=True) / sb_cdp.Chrome() calls in the same pytest
    # session do not leak global sb_config state into BaseCase.setUp()
    # (sb_manager.py L1200, L1219; base_case.py L15929, L15956).
    if request.instance is not None:
        monkeypatch.setattr(sb_config, "headless2", False)
        monkeypatch.setattr(sb_config, "undetectable", False)
        monkeypatch.setattr(sb_config, "binary_location", None)

    def _restore() -> None:
        for key in list(sb_config.__dict__):
            if key not in saved:
                delattr(sb_config, key)
        for key, value in saved.items():
            if sb_config.__dict__.get(key) is not value:
                setattr(sb_config, key, value)

    request.addfinalizer(_restore)
