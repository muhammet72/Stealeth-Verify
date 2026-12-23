"""Unit tests for ``SeleniumBaseAdapter`` and ``mask_image_regions``."""

from __future__ import annotations

import io
import logging
import threading
import types
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from stealth_verify.adapters.seleniumbase import (
    SeleniumBaseAdapter,
    mask_image_regions,
)
from stealth_verify.adapters.seleniumbase.session import (
    SessionKind,
    SessionLockRegistry,
)
from stealth_verify.contracts import BrowserAdapter, Capability, SessionMode
from stealth_verify.contracts.errors import (
    CapabilityMissingError,
    PolicyViolationError,
    TerminalError,
)
from stealth_verify.contracts.masking import MaskRegion

from .conftest import FakeBaseCase, FakeDriver, fake_sb


def _make_png(
    width: int = 10, height: int = 10, color: tuple[int, int, int] = (255, 0, 0)
) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def test_adapter_implements_protocol_and_hides_raw_session() -> None:
    raw = fake_sb(SessionKind.SB_BASECASE, uc=True)
    adapter = SeleniumBaseAdapter(raw)

    assert isinstance(adapter, BrowserAdapter)
    assert isinstance(adapter.sb_version, str) and adapter.sb_version
    assert adapter.mode is SessionMode.UC

    rep = repr(adapter)
    assert "sb_basecase" in rep
    assert "uc" in rep
    assert repr(raw) not in rep

    for name in dir(adapter):
        if name.startswith("_"):
            continue
        assert getattr(adapter, name) is not raw


def test_snapshot_sanitizes_fields_and_rereads_mode_after_transition(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    raw_url = "https://user:pass@Portal.Example.Test:8443/verify?tok=secret#hash"
    raw_html = (
        "<html><body><p>Hello\u200b "
        + ("world " * 20)
        + '</p><label for="ans">Code</label>'
        '<input id="ans" value="DO_NOT_LOG" placeholder="abc">'
        '<iframe name="cf" src="https://challenges.example.test/x?k=1"></iframe>'
        "</body></html>"
    )

    def cdp_source(include_shadow_dom: bool = True) -> str:
        assert include_shadow_dom is True
        return raw_html

    sb = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        cdp=False,
        methods={
            "get_current_url": lambda: raw_url,
            "get_title": lambda: "My\x00 Title\u200b Long",
            "get_page_source": lambda: raw_html,
        },
    )
    assert isinstance(sb, FakeBaseCase)
    adapter = SeleniumBaseAdapter(sb, clock=lambda: 1234.5, dom_max_len=24)
    snap_uc = adapter.snapshot()

    assert snap_uc.mode is SessionMode.UC
    assert snap_uc.url == "https://portal.example.test:8443/verify"
    assert snap_uc.domain == "portal.example.test"
    assert snap_uc.title == "My Title Long"
    assert snap_uc.captured_at == 1234.5
    assert len(snap_uc.dom_summary) <= 24
    assert "\u200b" not in snap_uc.dom_summary
    assert snap_uc.inputs[0].field_id == "ans"
    assert snap_uc.inputs[0].label_text == "Code"
    assert snap_uc.iframes[0].src_domain == "challenges.example.test"

    # Transition mid-session UC -> CDP and confirm snapshot re-reads mode + strategy.
    assert sb.driver is not None
    sb.driver.set_mode(uc=True, cdp=True)
    sb.cdp = types.SimpleNamespace(
        get_current_url=lambda: raw_url,
        get_title=lambda: "CDP\x00 Title",
        get_page_source=cdp_source,
    )
    snap_cdp = adapter.snapshot()
    assert snap_cdp.mode is SessionMode.CDP
    assert snap_cdp.title == "CDP Title"

    log_text = caplog.text
    assert "tok=secret" not in log_text
    assert "DO_NOT_LOG" not in log_text
    assert raw_html not in log_text


def test_snapshot_dom_read_chain_order_and_all_four_shapes() -> None:
    calls: list[str] = []

    def make_source(label: str, *, shadow: bool = False) -> Any:
        if shadow:

            def _fn(include_shadow_dom: bool = True) -> str:
                calls.append(f"{label}:{include_shadow_dom}")
                return f"<html><body>{label}</body></html>"

            return _fn

        def _plain() -> str:
            calls.append(label)
            return f"<html><body>{label}</body></html>"

        return _plain

    # 1. SB WEBDRIVER uses BaseCase.get_page_source over get_html
    sb_wd = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={
            "get_current_url": lambda: "https://wd.example.test/",
            "get_title": lambda: "wd",
            "get_page_source": make_source("basecase_source"),
            "get_html": make_source("basecase_html"),
        },
    )
    assert SeleniumBaseAdapter(sb_wd).snapshot().dom_summary == "basecase_source"

    # 2. SB CDP prefers cdp.get_page_source(include_shadow_dom=True)
    sb_cdp = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        cdp=True,
        methods={
            "get_current_url": lambda: "https://cdp.example.test/",
            "get_title": lambda: "cdp",
            "get_page_source": make_source("basecase_source"),
        },
    )
    assert isinstance(sb_cdp, FakeBaseCase)
    sb_cdp.cdp = types.SimpleNamespace(
        get_current_url=lambda: "https://cdp.example.test/",
        get_title=lambda: "cdp",
        get_page_source=make_source("cdp_source", shadow=True),
        get_html=make_source("cdp_html", shadow=True),
    )
    assert SeleniumBaseAdapter(sb_cdp).snapshot().dom_summary == "cdp_source"

    # 3. Driver() uses get_page_source
    drv = fake_sb(
        SessionKind.DRIVER,
        uc=False,
        cdp=False,
        methods={
            "get_current_url": lambda: "https://drv.example.test/",
            "get_title": lambda: "drv",
            "get_page_source": make_source("driver_source"),
        },
    )
    assert SeleniumBaseAdapter(drv).snapshot().dom_summary == "driver_source"

    # 4. Pure CDP uses top-level get_page_source(include_shadow_dom=True)
    pure = fake_sb(
        SessionKind.PURE_CDP,
        methods={
            "get_current_url": lambda: "https://pure.example.test/",
            "get_title": lambda: "pure",
            "get_page_source": make_source("pure_source", shadow=True),
        },
    )
    assert SeleniumBaseAdapter(pure).snapshot().dom_summary == "pure_source"

    assert calls == [
        "basecase_source",
        "cdp_source:True",
        "driver_source",
        "pure_source:True",
    ]


def test_crop_file_based_cleans_tempdir_and_png_fallback_works() -> None:
    png = _make_png(4, 4, (10, 20, 30))
    seen_dirs: list[Path] = []

    def fake_save_screenshot(
        name: str, folder: str | None = None, selector: str | None = None
    ) -> None:
        assert folder is not None
        assert selector == "#cap"
        seen_dirs.append(Path(folder))
        (Path(folder) / name).write_bytes(png)

    sb_cdp = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(sb_cdp, FakeBaseCase)
    sb_cdp.cdp = types.SimpleNamespace(save_screenshot=fake_save_screenshot)
    assert SeleniumBaseAdapter(sb_cdp).crop("#cap") == png
    assert len(seen_dirs) == 1
    assert not seen_dirs[0].exists()

    class FakeElement:
        screenshot_as_png = png

    def dm_find_element(by: str | None = None, value: str | None = None) -> FakeElement:
        assert by == "#cap"
        return FakeElement()

    drv = fake_sb(
        SessionKind.DRIVER,
        uc=False,
        cdp=False,
        methods={"find_element": dm_find_element},
    )
    assert SeleniumBaseAdapter(drv).crop("#cap") == png


def test_type_text_click_run_and_missing_capability() -> None:
    calls: list[tuple[str, tuple[Any, ...]]] = []

    def record(name: str) -> Any:
        def _fn(*args: Any, **kwargs: Any) -> None:
            calls.append((name, args))

        return _fn

    def press_keys(selector: str, text: str) -> None:
        calls.append(("press_keys", (selector, text)))

    def click(selector: str) -> None:
        calls.append(("click", (selector,)))

    sb = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        cdp=True,
        methods={
            "uc_gui_click_captcha": record("uc_gui_click_captcha"),
            "uc_gui_handle_captcha": record("uc_gui_handle_captcha"),
        },
    )
    assert isinstance(sb, FakeBaseCase)
    sb.cdp = types.SimpleNamespace(
        solve_captcha=record("solve_captcha"),
        press_keys=press_keys,
        click=click,
    )
    adapter = SeleniumBaseAdapter(sb)
    adapter.type_text("#inp", "hello")
    adapter.click("#btn")
    adapter.run(Capability.CAPTCHA_AUTO)
    adapter.run(Capability.CAPTCHA_GUI_CLICK)
    adapter.run(Capability.CAPTCHA_GUI_KEYBOARD)

    assert calls == [
        ("press_keys", ("#inp", "hello")),
        ("click", ("#btn",)),
        ("solve_captcha", ()),
        ("uc_gui_click_captcha", ()),
        ("uc_gui_handle_captcha", ()),
    ]

    with pytest.raises(ValueError, match="captcha"):
        adapter.run(Capability.CLICK_PLAIN)

    empty_drv = fake_sb(SessionKind.DRIVER, uc=False, cdp=False)
    empty_adapter = SeleniumBaseAdapter(empty_drv)
    with pytest.raises(CapabilityMissingError) as exc_info:
        empty_adapter.run(Capability.CAPTCHA_AUTO)
    assert exc_info.value.code == "SV_CAP_MISSING"


def test_mask_image_regions_blacks_out_clamped_regions_only() -> None:
    src = _make_png(10, 10, (255, 0, 0))
    # Region extends beyond image bounds; must be clamped cleanly.
    out = mask_image_regions(
        src,
        [
            MaskRegion(x=2, y=3, width=4, height=2),
            MaskRegion(x=8, y=8, width=10, height=10),
        ],
    )
    with Image.open(io.BytesIO(out)) as img:
        assert img.size == (10, 10)
        assert img.getpixel((2, 3)) == (0, 0, 0)
        assert img.getpixel((5, 4)) == (0, 0, 0)
        assert img.getpixel((6, 4)) == (255, 0, 0)
        assert img.getpixel((5, 5)) == (255, 0, 0)
        assert img.getpixel((9, 9)) == (0, 0, 0)
        assert img.getpixel((0, 0)) == (255, 0, 0)
        assert img.getpixel((7, 7)) == (255, 0, 0)


def test_switch_to_cdp_blocked_allowed_and_noop_when_already_cdp() -> None:
    events: list[Mapping[str, str]] = []
    activate_calls = 0

    class TrackingBaseCase(FakeBaseCase):
        def activate_cdp_mode(self, url: str | None = None, **kwargs: Any) -> None:
            nonlocal activate_calls
            assert url is None
            activate_calls += 1
            super().activate_cdp_mode(url=url, **kwargs)

    sb = TrackingBaseCase(uc=True, cdp=False)
    blocked = SeleniumBaseAdapter(sb, allow_mode_switch=False, on_event=events.append)
    with pytest.raises(PolicyViolationError) as exc_info:
        blocked.switch_to_cdp()
    assert exc_info.value.code == "SV_POLICY_MODE_SWITCH"
    assert activate_calls == 0
    assert events == []

    allowed = SeleniumBaseAdapter(sb, allow_mode_switch=True, on_event=events.append)
    allowed.switch_to_cdp()
    assert activate_calls == 1
    assert allowed.mode is SessionMode.CDP
    assert events == [{"event": "mode_switch", "from": "uc", "to": "cdp"}]

    # Already CDP -> no-op, no extra call or event.
    allowed.switch_to_cdp()
    assert activate_calls == 1
    assert len(events) == 1

    # PURE_CDP -> no-op even when allow_mode_switch=False.
    pure = fake_sb(SessionKind.PURE_CDP)
    SeleniumBaseAdapter(pure, allow_mode_switch=False).switch_to_cdp()


def test_switch_to_cdp_driver_uses_uc_activate_cdp_mode() -> None:
    events: list[Mapping[str, str]] = []
    calls = 0

    class UCDriverWithSwitch(FakeDriver):
        def uc_activate_cdp_mode(self, url: str | None = None, **kwargs: Any) -> None:
            nonlocal calls
            assert url is None
            calls += 1
            self.set_mode(uc=True, cdp=True)

    drv = UCDriverWithSwitch(uc=True, cdp=False)
    adapter = SeleniumBaseAdapter(drv, allow_mode_switch=True, on_event=events.append)
    adapter.switch_to_cdp()
    assert calls == 1
    assert adapter.mode is SessionMode.CDP
    assert events == [{"event": "mode_switch", "from": "uc", "to": "cdp"}]

    # Driver without uc_activate_cdp_mode raises SV_CAP_MISSING.
    plain_drv = fake_sb(SessionKind.DRIVER, uc=True, cdp=False)
    with pytest.raises(CapabilityMissingError) as exc_info:
        SeleniumBaseAdapter(plain_drv, allow_mode_switch=True).switch_to_cdp()
    assert exc_info.value.code == "SV_CAP_MISSING"


def test_second_thread_gets_sv_session_busy() -> None:
    registry = SessionLockRegistry()
    sb = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        methods={
            "get_current_url": lambda: "https://example.test/",
            "get_title": lambda: "t",
            "get_page_source": lambda: "<html></html>",
        },
    )
    adapter = SeleniumBaseAdapter(sb, locks=registry)
    caught: list[TerminalError] = []

    def contender() -> None:
        try:
            adapter.snapshot()
        except TerminalError as exc:
            caught.append(exc)

    with registry.hold(sb):
        t = threading.Thread(target=contender)
        t.start()
        t.join(timeout=5)
        assert not t.is_alive()

    assert len(caught) == 1
    assert caught[0].code == "SV_SESSION_BUSY"


def test_snapshot_populates_input_filled_flag_without_raw_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    raw_html = (
        "<html><body>"
        '<input id="empty_box" value="">'
        '<input id="cf-turnstile-response" type="hidden" value="SECRET_TOKEN_123">'
        "</body></html>"
    )
    seen_scripts: list[str] = []

    def fake_exec(script: str) -> str:
        seen_scripts.append(script)
        assert "el.value.trim().length>0" in script
        return "[false, true]"

    sb = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        methods={
            "get_current_url": lambda: "https://portal.example.test/form",
            "get_title": lambda: "Form",
            "get_page_source": lambda: raw_html,
            "execute_script": fake_exec,
        },
    )
    snap = SeleniumBaseAdapter(sb).snapshot()

    assert len(seen_scripts) == 1
    assert [f.field_id for f in snap.inputs] == ["empty_box", "cf-turnstile-response"]
    assert [f.filled for f in snap.inputs] == [False, True]
    assert "SECRET_TOKEN_123" not in snap.model_dump_json()
    assert "SECRET_TOKEN_123" not in caplog.text


def test_snapshot_populates_elements_textarea_filled_and_iframe_data_attrs() -> None:
    raw_html = (
        "<html><body>"
        '<form id="f">'
        '<img id="cap-img" src="https://x.test/c.png?t=1" width="120" height="40" />'
        '<button id="go">Submit</button>'
        '<audio id="aud" src="https://x.test/a.wav?t=1"></audio>'
        '<textarea id="g-recaptcha-response">SECRET_TA_TOKEN</textarea>'
        '<div class="g-recaptcha" data-sitekey="KEY"></div>'
        '<iframe id="cf" data-sitekey="KEY" src="https://c.example.test/x"></iframe>'
        "</form></body></html>"
    )
    seen_scripts: list[str] = []

    def fake_exec(script: str) -> str:
        seen_scripts.append(script)
        return "[true]"

    sb = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        methods={
            "get_current_url": lambda: "https://portal.example.test/verify",
            "get_title": lambda: "Verify",
            "get_page_source": lambda: raw_html,
            "execute_script": fake_exec,
        },
    )
    snap = SeleniumBaseAdapter(sb).snapshot()

    assert len(seen_scripts) == 1
    assert "#g-recaptcha-response" in seen_scripts[0]
    assert [f.field_id for f in snap.inputs] == ["g-recaptcha-response"]
    assert [f.filled for f in snap.inputs] == [True]
    assert [e.selector for e in snap.images] == ["#cap-img"]
    assert [e.selector for e in snap.buttons] == ["#go"]
    assert [e.selector for e in snap.audios] == ["#aud"]
    assert {e.selector for e in snap.controls} == {
        "#g-recaptcha-response",
        "div:nth-of-type(1)",
        "#cf",
    }
    assert snap.iframes[0].data_attrs == ("data-sitekey",)
    dumped = snap.model_dump_json()
    assert "SECRET_TA_TOKEN" not in dumped
    assert "https://x.test" not in dumped
    assert "KEY" not in dumped


def test_capture_debug_artifact_redacts_inputs_and_strips_url() -> None:
    img = Image.new("RGB", (40, 40), (200, 100, 50))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    raw_png = buf.getvalue()

    sb = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        methods={
            "get_current_url": lambda: "https://user:pw@portal.example.test/p?tok=s#h",
            "save_screenshot": lambda name, folder=None: (
                (Path(folder) / name).write_bytes(raw_png) if folder else None
            ),
            "execute_script": lambda script: "[[5, 5, 10, 10]]",
        },
    )
    adapter = SeleniumBaseAdapter(sb)

    redacted = adapter.capture_debug_artifact(max_bytes=200_000, redact=True)
    assert redacted.redacted is True
    assert redacted.url == "https://portal.example.test/p"
    assert redacted.masked_regions == 1
    assert redacted.truncated is False
    assert redacted.screenshot_png is not None
    assert redacted.size_bytes == len(redacted.screenshot_png)
    with Image.open(io.BytesIO(redacted.screenshot_png)) as out_img:
        assert out_img.getpixel((8, 8)) == (0, 0, 0)
        assert out_img.getpixel((30, 30)) == (200, 100, 50)

    unredacted = adapter.capture_debug_artifact(max_bytes=200_000, redact=False)
    assert unredacted.redacted is False
    assert unredacted.masked_regions == 0
    assert unredacted.screenshot_png is not None
    with Image.open(io.BytesIO(unredacted.screenshot_png)) as raw_out:
        assert raw_out.getpixel((8, 8)) == (200, 100, 50)


def test_capture_debug_artifact_fails_closed_when_js_regions_unavailable() -> None:
    raw_png = _make_png(20, 20, (200, 100, 50))
    sb = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        methods={
            "get_current_url": lambda: "https://portal.example.test/p?tok=s",
            "save_screenshot": lambda name, folder=None: (
                (Path(folder) / name).write_bytes(raw_png) if folder else None
            ),
            "execute_script": lambda script: (_ for _ in ()).throw(
                RuntimeError("js failed")
            ),
        },
    )
    artifact = SeleniumBaseAdapter(sb).capture_debug_artifact(
        max_bytes=200_000, redact=True
    )
    assert artifact.redacted is True
    assert artifact.screenshot_png is None
    assert artifact.size_bytes == 0
    assert artifact.masked_regions == 0
    assert artifact.url == "https://portal.example.test/p"


def test_capture_debug_artifact_enforces_max_bytes() -> None:
    import random

    rng = random.Random(42)
    img = Image.new("RGB", (180, 180))
    img.putdata(
        [
            (rng.randrange(256), rng.randrange(256), rng.randrange(256))
            for _ in range(180 * 180)
        ]
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    noisy_png = buf.getvalue()
    assert len(noisy_png) > 10_000

    sb = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        methods={
            "get_current_url": lambda: "https://portal.example.test/p",
            "save_screenshot": lambda name, folder=None: (
                (Path(folder) / name).write_bytes(noisy_png) if folder else None
            ),
            "execute_script": lambda script: "[]",
        },
    )
    adapter = SeleniumBaseAdapter(sb)

    shrunk = adapter.capture_debug_artifact(max_bytes=5_000, redact=True)
    assert shrunk.truncated is True
    assert shrunk.screenshot_png is not None
    assert shrunk.size_bytes == len(shrunk.screenshot_png)
    assert shrunk.size_bytes <= 5_000

    dropped = adapter.capture_debug_artifact(max_bytes=16, redact=True)
    assert dropped.truncated is True
    assert dropped.screenshot_png is None
    assert dropped.size_bytes == 0

    zero_cap = adapter.capture_debug_artifact(max_bytes=0, redact=True)
    assert zero_cap.truncated is True
    assert zero_cap.screenshot_png is None
    assert zero_cap.size_bytes == 0


def test_drag_by_offset_delegates_per_mode_and_fails_when_missing() -> None:
    calls: list[tuple[str, tuple[Any, ...]]] = []

    def fake_drag_offset(
        selector: str, x: int, y: int, by: str = "css selector", timeout: Any = None
    ) -> None:
        calls.append(("drag_and_drop_with_offset", (selector, x, y)))

    def fake_center(selector: str, timeout: Any = None) -> tuple[float, float]:
        calls.append(("get_gui_element_center", (selector,)))
        return (50.0, 80.0)

    def fake_drag_points(
        x1: float, y1: float, x2: float, y2: float, timeframe: float = 0.35
    ) -> None:
        calls.append(("gui_drag_drop_points", (x1, y1, x2, y2)))

    # WebDriver BaseCase path.
    sb_wd = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={"drag_and_drop_with_offset": fake_drag_offset},
    )
    adapter_wd = SeleniumBaseAdapter(sb_wd)
    assert Capability.DRAG_OFFSET in adapter_wd.capabilities()
    adapter_wd.drag_by_offset("#slider", 140)

    # CDP path computes target from element center + (dx, dy).
    sb_cdp = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(sb_cdp, FakeBaseCase)
    sb_cdp.cdp = types.SimpleNamespace(
        get_gui_element_center=fake_center,
        gui_drag_drop_points=fake_drag_points,
    )
    adapter_cdp = SeleniumBaseAdapter(sb_cdp)
    assert Capability.DRAG_OFFSET in adapter_cdp.capabilities()
    adapter_cdp.drag_by_offset("#thumb", 125, -5)

    # PURE_CDP path uses top-level CDPMethods.
    pure = fake_sb(
        SessionKind.PURE_CDP,
        methods={
            "get_gui_element_center": fake_center,
            "gui_drag_drop_points": fake_drag_points,
        },
    )
    adapter_pure = SeleniumBaseAdapter(pure)
    assert Capability.DRAG_OFFSET in adapter_pure.capabilities()
    adapter_pure.drag_by_offset("#pure-thumb", 60, 0)

    # CDP missing get_gui_element_center drops DRAG_OFFSET and raises SV_CAP_MISSING.
    incomplete_cdp = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(incomplete_cdp, FakeBaseCase)
    incomplete_cdp.cdp = types.SimpleNamespace(gui_drag_drop_points=fake_drag_points)
    adapter_incomplete = SeleniumBaseAdapter(incomplete_cdp)
    assert Capability.DRAG_OFFSET not in adapter_incomplete.capabilities()
    with pytest.raises(CapabilityMissingError) as exc_info:
        adapter_incomplete.drag_by_offset("#thumb", 50)
    assert exc_info.value.code == "SV_CAP_MISSING"

    # Driver without drag capability raises SV_CAP_MISSING.
    empty_drv = fake_sb(SessionKind.DRIVER, uc=False, cdp=False)
    with pytest.raises(CapabilityMissingError) as exc_drv:
        SeleniumBaseAdapter(empty_drv).drag_by_offset("#thumb", 50)
    assert exc_drv.value.code == "SV_CAP_MISSING"

    assert calls == [
        ("drag_and_drop_with_offset", ("#slider", 140, 0)),
        ("get_gui_element_center", ("#thumb",)),
        ("gui_drag_drop_points", (50.0, 80.0, 175.0, 75.0)),
        ("get_gui_element_center", ("#pure-thumb",)),
        ("gui_drag_drop_points", (50.0, 80.0, 110.0, 80.0)),
    ]


def test_read_media_decodes_base64_and_enforces_limits_without_logging(
    caplog: pytest.LogCaptureFixture,
) -> None:
    import base64
    import json

    from stealth_verify.contracts.errors import RetryableError

    caplog.set_level(logging.DEBUG)
    payload = b"RIFFSECRET_AUDIO_1234"
    b64 = base64.b64encode(payload).decode("ascii")
    seen_scripts: list[str] = []

    def fake_exec_ok(script: str) -> str:
        seen_scripts.append(script)
        return json.dumps({"b64": b64, "mime": "audio/wav; charset=binary"})

    sb_wd = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={"execute_script": fake_exec_ok},
    )
    adapter = SeleniumBaseAdapter(sb_wd, max_media_bytes=64)
    assert Capability.MEDIA_READ in adapter.capabilities()
    data, mime = adapter.read_media("#audio-el")
    assert data == payload
    assert mime == "audio/wav"
    assert len(seen_scripts) == 1
    assert "parsed.origin!==window.location.origin" in seen_scripts[0]
    assert "currentSrc" in seen_scripts[0]
    assert "SECRET_AUDIO_1234" not in caplog.text
    assert b64 not in caplog.text

    # CDP mode accepts dict return value from cdp.evaluate.
    sb_cdp = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(sb_cdp, FakeBaseCase)
    sb_cdp.cdp = types.SimpleNamespace(
        evaluate=lambda expression: {"b64": b64, "mime": "audio/mpeg"}
    )
    assert SeleniumBaseAdapter(sb_cdp, max_media_bytes=64).read_media("#aud") == (
        payload,
        "audio/mpeg",
    )

    # Size limit enforced on decoded bytes even if JS ignores maxB.
    small_adapter = SeleniumBaseAdapter(sb_wd, max_media_bytes=4)
    with pytest.raises(TerminalError) as too_big:
        small_adapter.read_media("#audio-el")
    assert too_big.value.code == "SV_TERMINAL"

    # Cross-origin rejected as PolicyViolationError.
    sb_cross = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={
            "execute_script": lambda script: json.dumps({"error": "cross_origin"})
        },
    )
    with pytest.raises(PolicyViolationError) as cross_exc:
        SeleniumBaseAdapter(sb_cross).read_media("#audio-el")
    assert cross_exc.value.code == "SV_POLICY_DOMAIN"

    # Transient fetch error -> RetryableError.
    sb_fetch_err = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={
            "execute_script": lambda script: json.dumps({"error": "fetch_failed"})
        },
    )
    with pytest.raises(RetryableError) as fetch_exc:
        SeleniumBaseAdapter(sb_fetch_err).read_media("#audio-el")
    assert fetch_exc.value.code == "SV_RETRYABLE"

    # JS evaluation failure -> RetryableError.
    sb_js_err = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={
            "execute_script": lambda script: (_ for _ in ()).throw(
                RuntimeError("https://secret.example/audio.wav?tok=1")
            )
        },
    )
    with pytest.raises(RetryableError) as js_exc:
        SeleniumBaseAdapter(sb_js_err).read_media("#audio-el")
    assert js_exc.value.code == "SV_RETRYABLE"
    assert "secret.example" not in str(js_exc.value)
    assert "tok=1" not in str(js_exc.value)

    # Invalid base64 / malformed JSON -> TerminalError.
    sb_bad_b64 = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={
            "execute_script": lambda script: json.dumps(
                {"b64": "!!!not-base64!!!", "mime": "audio/wav"}
            )
        },
    )
    with pytest.raises(TerminalError) as bad_b64_exc:
        SeleniumBaseAdapter(sb_bad_b64).read_media("#audio-el")
    assert bad_b64_exc.value.code == "SV_TERMINAL"

    sb_bad_json = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={"execute_script": lambda script: "{not json"},
    )
    with pytest.raises(TerminalError) as bad_json_exc:
        SeleniumBaseAdapter(sb_bad_json).read_media("#audio-el")
    assert bad_json_exc.value.code == "SV_TERMINAL"

    # Empty selector -> SV_CONFIG_INVALID; missing capability -> SV_CAP_MISSING.
    with pytest.raises(TerminalError) as empty_sel:
        adapter.read_media("   ")
    assert empty_sel.value.code == "SV_CONFIG_INVALID"

    empty_sb = fake_sb(SessionKind.SB_BASECASE, uc=False, cdp=False)
    with pytest.raises(CapabilityMissingError) as missing_cap:
        SeleniumBaseAdapter(empty_sb).read_media("#audio-el")
    assert missing_cap.value.code == "SV_CAP_MISSING"
