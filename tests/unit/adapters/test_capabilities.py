"""Unit tests for ``capabilities.probe()``, ``require()``, and call adapters."""

from __future__ import annotations

import types
from typing import Any

import pytest

from stealth_verify.adapters.seleniumbase import capabilities
from stealth_verify.adapters.seleniumbase.session import SessionKind
from stealth_verify.contracts import Capability, SessionMode
from stealth_verify.contracts.errors import CapabilityMissingError

from .conftest import FakeBaseCase, fake_sb


def _make_cdp_namespace(**methods: Any) -> types.SimpleNamespace:
    return types.SimpleNamespace(**methods)


def test_probe_picks_present_method_and_falls_back_when_absent() -> None:
    def press_keys(selector: str, text: str, timeout: float | None = None) -> None:
        return None

    def type_fn(selector: str, text: str, timeout: float | None = None) -> None:
        return None

    sb = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(sb, FakeBaseCase)
    sb.cdp = _make_cdp_namespace(press_keys=press_keys, type=type_fn)

    resolved = capabilities.probe(sb, SessionMode.CDP)
    assert resolved[Capability.TYPE_HUMAN].row.candidate == "press_keys"
    assert resolved[Capability.TYPE_HUMAN].row.path == ("cdp", "press_keys")

    # Remove first candidate -> falls back to cdp.type.
    sb.cdp = _make_cdp_namespace(type=type_fn)
    resolved_fallback = capabilities.probe(sb, SessionMode.CDP)
    assert resolved_fallback[Capability.TYPE_HUMAN].row.candidate == "type"
    assert resolved_fallback[Capability.TYPE_HUMAN].row.path == ("cdp", "type")


def test_probe_rejects_wrong_parameter_names_and_allows_varargs() -> None:
    def wrong_press_keys(wrong_arg: str) -> None:
        return None

    def good_type(selector: str, text: str, timeout: float | None = None) -> None:
        return None

    def varargs_click(*args: Any, **kwargs: Any) -> None:
        return None

    sb = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(sb, FakeBaseCase)
    sb.cdp = _make_cdp_namespace(press_keys=wrong_press_keys, type=good_type)

    resolved = capabilities.probe(sb, SessionMode.CDP)
    assert resolved[Capability.TYPE_HUMAN].row.candidate == "type"

    # DriverMethods uses (*args, **kwargs) and must pass signature check.
    drv = fake_sb(
        SessionKind.DRIVER,
        uc=True,
        methods={"click": varargs_click},
    )
    resolved_drv = capabilities.probe(drv, SessionMode.UC)
    assert resolved_drv[Capability.CLICK_PLAIN].row.candidate == "click"


def test_probe_rejects_cdp_only_candidate_in_uc_mode() -> None:
    def solve_captcha() -> None:
        return None

    def gui_click_element(selector: str, timeframe: float = 0.27) -> None:
        return None

    sb = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=False)
    assert isinstance(sb, FakeBaseCase)
    sb.cdp = _make_cdp_namespace(
        solve_captcha=solve_captcha,
        gui_click_element=gui_click_element,
    )

    resolved_uc = capabilities.probe(sb, SessionMode.UC)
    assert Capability.CAPTCHA_AUTO not in resolved_uc
    assert Capability.CLICK_PHYSICAL not in resolved_uc

    resolved_cdp = capabilities.probe(sb, SessionMode.CDP)
    assert resolved_cdp[Capability.CAPTCHA_AUTO].row.candidate == "solve_captcha"
    assert resolved_cdp[Capability.CLICK_PHYSICAL].row.candidate == "gui_click_element"


def test_probe_omits_missing_capability_and_require_raises_sv_cap_missing() -> None:
    empty_driver = fake_sb(SessionKind.DRIVER, uc=False, cdp=False)
    resolved = capabilities.probe(empty_driver, SessionMode.WEBDRIVER)
    assert Capability.CAPTCHA_AUTO not in resolved
    assert Capability.CLICK_PHYSICAL not in resolved
    assert Capability.SCREENSHOT_ELEMENT not in resolved

    with pytest.raises(CapabilityMissingError) as exc_info:
        capabilities.require(resolved, Capability.CAPTCHA_AUTO)
    assert exc_info.value.code == "SV_CAP_MISSING"


def test_probe_dom_read_priority_order_per_mode() -> None:
    def cdp_page_source(include_shadow_dom: bool = True) -> str:
        return "<html>cdp</html>"

    def cdp_get_html(include_shadow_dom: bool = True) -> str:
        return "<html>cdp-alias</html>"

    def wd_page_source(*args: Any, **kwargs: Any) -> str:
        return "<html>wd</html>"

    def wd_get_html(*args: Any, **kwargs: Any) -> str:
        return "<html>wd-alias</html>"

    def get_title() -> str:
        return "title"

    # CDP prefers cdp.get_page_source over get_html and metadata helpers.
    sb_cdp = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        cdp=True,
        methods={"get_page_source": wd_page_source, "get_title": get_title},
    )
    assert isinstance(sb_cdp, FakeBaseCase)
    sb_cdp.cdp = _make_cdp_namespace(
        get_page_source=cdp_page_source,
        get_html=cdp_get_html,
        get_title=get_title,
    )
    assert capabilities.probe(sb_cdp, SessionMode.CDP)[
        Capability.DOM_READ
    ].row.path == ("cdp", "get_page_source")

    # Without cdp.get_page_source, falls back to cdp.get_html.
    sb_cdp.cdp = _make_cdp_namespace(get_html=cdp_get_html, get_title=get_title)
    assert capabilities.probe(sb_cdp, SessionMode.CDP)[
        Capability.DOM_READ
    ].row.path == ("cdp", "get_html")

    # PURE_CDP uses top-level get_page_source.
    pure = fake_sb(
        SessionKind.PURE_CDP,
        methods={
            "get_page_source": cdp_page_source,
            "get_html": cdp_get_html,
            "get_title": get_title,
        },
    )
    assert capabilities.probe(pure, SessionMode.PURE_CDP)[Capability.DOM_READ].path == (
        "get_page_source",
    )

    # WEBDRIVER / UC prefer get_page_source over get_html and get_title.
    sb_uc = fake_sb(
        SessionKind.SB_BASECASE,
        uc=True,
        cdp=False,
        methods={
            "get_page_source": wd_page_source,
            "get_html": wd_get_html,
            "get_title": get_title,
        },
    )
    res_uc = capabilities.probe(sb_uc, SessionMode.UC)[Capability.DOM_READ]
    assert res_uc.row.candidate == "get_page_source"
    assert res_uc.row.owner == "seleniumbase.fixtures.base_case.BaseCase"

    # Driver() matches get_page_source via DM or BaseCase row; zero-arg works.
    drv = fake_sb(
        SessionKind.DRIVER,
        uc=False,
        cdp=False,
        methods={"get_page_source": lambda: "<html>drv</html>", "get_title": get_title},
    )
    res_drv = capabilities.probe(drv, SessionMode.WEBDRIVER)[Capability.DOM_READ]
    assert res_drv.row.candidate == "get_page_source"


def test_call_adapters_forward_expected_arguments() -> None:
    calls: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def record(name: str, ret: Any = None) -> Any:
        def _fn(*args: Any, **kwargs: Any) -> Any:
            calls.append((name, args, kwargs))
            return ret

        return _fn

    def fake_save_screenshot(
        name: str, folder: str | None = None, selector: str | None = None
    ) -> None:
        calls.append(
            ("save_screenshot", (name,), {"folder": folder, "selector": selector})
        )

    class FakeElement:
        screenshot_as_png = b"\x89PNGdata"

    def fake_find_element(selector: str) -> FakeElement:
        calls.append(("find_element", (selector,), {}))
        return FakeElement()

    def fake_cdp_source(include_shadow_dom: bool = True) -> str:
        calls.append(("cdp_source", (), {"include_shadow_dom": include_shadow_dom}))
        return "<html>shadow</html>"

    def fake_wd_source() -> str:
        calls.append(("wd_source", (), {}))
        return "<html>plain</html>"

    def fake_press_keys(selector: str, text: str, timeout: float | None = None) -> None:
        calls.append(("press_keys", (selector, text), {"timeout": timeout}))

    def fake_click(selector: str, timeout: float | None = None) -> None:
        calls.append(("click", (selector,), {"timeout": timeout}))

    sb_cdp = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(sb_cdp, FakeBaseCase)
    sb_cdp.cdp = _make_cdp_namespace(
        solve_captcha=record("solve_captcha"),
        press_keys=fake_press_keys,
        click=fake_click,
        save_screenshot=fake_save_screenshot,
        get_page_source=fake_cdp_source,
    )
    resolved = capabilities.probe(sb_cdp, SessionMode.CDP)
    capabilities.require(resolved, Capability.CAPTCHA_AUTO).invoke()
    capabilities.require(resolved, Capability.TYPE_HUMAN).invoke("#inp", "abc")
    capabilities.require(resolved, Capability.CLICK_PLAIN).invoke("#btn")
    capabilities.require(resolved, Capability.SCREENSHOT_ELEMENT).invoke(
        "#img", "/tmp", "cap.png"
    )
    html_cdp = capabilities.require(resolved, Capability.DOM_READ).invoke()
    assert html_cdp == "<html>shadow</html>"

    sb_wd = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={
            "find_element": fake_find_element,
            "get_page_source": fake_wd_source,
        },
    )
    resolved_wd = capabilities.probe(sb_wd, SessionMode.WEBDRIVER)
    png = capabilities.require(resolved_wd, Capability.SCREENSHOT_ELEMENT).invoke(
        "#img"
    )
    assert png == b"\x89PNGdata"
    html_wd = capabilities.require(resolved_wd, Capability.DOM_READ).invoke()
    assert html_wd == "<html>plain</html>"

    assert calls == [
        ("solve_captcha", (), {}),
        ("press_keys", ("#inp", "abc"), {"timeout": None}),
        ("click", ("#btn",), {"timeout": None}),
        ("save_screenshot", ("cap.png",), {"folder": "/tmp", "selector": "#img"}),
        ("cdp_source", (), {"include_shadow_dom": True}),
        ("find_element", ("#img",), {}),
        ("wd_source", (), {}),
    ]


def test_driver_screenshot_fallback_skips_basecase_save_screenshot() -> None:
    class FakeElement:
        screenshot_as_png = b"png-bytes"

    def wd_save_screenshot(filename: str) -> bool:
        return True

    def dm_find_element(by: str | None = None, value: str | None = None) -> FakeElement:
        return FakeElement()

    drv = fake_sb(
        SessionKind.DRIVER,
        uc=False,
        cdp=False,
        methods={
            "save_screenshot": wd_save_screenshot,
            "find_element": dm_find_element,
        },
    )
    resolved = capabilities.probe(drv, SessionMode.WEBDRIVER)
    strategy = capabilities.require(resolved, Capability.SCREENSHOT_ELEMENT)
    assert strategy.row.owner == "seleniumbase.core.sb_driver.DriverMethods"
    assert strategy.row.candidate == "find_element"
    assert strategy.invoke("#el") == b"png-bytes"


def test_probe_drag_offset_per_mode_and_delegates_arguments() -> None:
    calls: list[tuple[str, tuple[Any, ...]]] = []

    def fake_drag_points(
        x1: float, y1: float, x2: float, y2: float, timeframe: float = 0.35
    ) -> None:
        calls.append(("gui_drag_drop_points", (x1, y1, x2, y2)))

    def fake_drag_offset(
        selector: str, x: int, y: int, by: str = "css selector", timeout: Any = None
    ) -> None:
        calls.append(("drag_and_drop_with_offset", (selector, x, y)))

    # CDP mode resolves to cdp.gui_drag_drop_points.
    sb_cdp = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(sb_cdp, FakeBaseCase)
    sb_cdp.cdp = _make_cdp_namespace(gui_drag_drop_points=fake_drag_points)
    resolved_cdp = capabilities.probe(sb_cdp, SessionMode.CDP)
    cdp_strategy = capabilities.require(resolved_cdp, Capability.DRAG_OFFSET)
    assert cdp_strategy.row.candidate == "gui_drag_drop_points"
    assert cdp_strategy.path == ("cdp", "gui_drag_drop_points")
    cdp_strategy.invoke(10.0, 20.0, 130.0, 20.0)

    # PURE_CDP strips leading 'cdp'.
    pure = fake_sb(
        SessionKind.PURE_CDP,
        methods={"gui_drag_drop_points": fake_drag_points},
    )
    resolved_pure = capabilities.probe(pure, SessionMode.PURE_CDP)
    pure_strategy = capabilities.require(resolved_pure, Capability.DRAG_OFFSET)
    assert pure_strategy.path == ("gui_drag_drop_points",)

    # UC / WEBDRIVER BaseCase resolves to BaseCase.drag_and_drop_with_offset.
    sb_wd = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={"drag_and_drop_with_offset": fake_drag_offset},
    )
    resolved_wd = capabilities.probe(sb_wd, SessionMode.WEBDRIVER)
    wd_strategy = capabilities.require(resolved_wd, Capability.DRAG_OFFSET)
    assert wd_strategy.row.candidate == "drag_and_drop_with_offset"
    wd_strategy.invoke("#thumb", 120, 0)

    # Companion drag.center row alone never yields DRAG_OFFSET.
    only_center = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(only_center, FakeBaseCase)
    only_center.cdp = _make_cdp_namespace(
        get_gui_element_center=lambda selector, timeout=None: (10.0, 20.0)
    )
    assert Capability.DRAG_OFFSET not in capabilities.probe(
        only_center, SessionMode.CDP
    )

    # Driver without drag method omits DRAG_OFFSET.
    empty_drv = fake_sb(SessionKind.DRIVER, uc=False, cdp=False)
    assert Capability.DRAG_OFFSET not in capabilities.probe(
        empty_drv, SessionMode.WEBDRIVER
    )

    assert calls == [
        ("gui_drag_drop_points", (10.0, 20.0, 130.0, 20.0)),
        ("drag_and_drop_with_offset", ("#thumb", 120, 0)),
    ]


def test_probe_media_read_reuses_dom_read_script_strategies() -> None:
    def fake_eval(expression: str) -> str:
        return expression

    def fake_exec(script: str) -> str:
        return script

    # CDP mode resolves via cdp.evaluate.
    sb_cdp = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    assert isinstance(sb_cdp, FakeBaseCase)
    sb_cdp.cdp = _make_cdp_namespace(evaluate=fake_eval)
    resolved_cdp = capabilities.probe_media_read(sb_cdp, SessionMode.CDP)
    assert resolved_cdp is not None
    assert resolved_cdp.row.candidate == "evaluate"
    assert resolved_cdp.path == ("cdp", "evaluate")
    assert Capability.MEDIA_READ not in capabilities.probe(sb_cdp, SessionMode.CDP)

    # PURE_CDP strips leading 'cdp'.
    pure = fake_sb(SessionKind.PURE_CDP, methods={"evaluate": fake_eval})
    resolved_pure = capabilities.probe_media_read(pure, SessionMode.PURE_CDP)
    assert resolved_pure is not None
    assert resolved_pure.path == ("evaluate",)

    # WEBDRIVER / UC resolve via execute_script.
    sb_wd = fake_sb(
        SessionKind.SB_BASECASE,
        uc=False,
        cdp=False,
        methods={"execute_script": fake_exec},
    )
    resolved_wd = capabilities.probe_media_read(sb_wd, SessionMode.WEBDRIVER)
    assert resolved_wd is not None
    assert resolved_wd.row.candidate == "execute_script"

    # Without evaluate/execute_script, probe_media_read returns None.
    empty_sb = fake_sb(SessionKind.SB_BASECASE, uc=False, cdp=False)
    assert capabilities.probe_media_read(empty_sb, SessionMode.WEBDRIVER) is None
