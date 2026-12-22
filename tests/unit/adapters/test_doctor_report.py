"""Unit tests for ``stealth_verify.adapters.seleniumbase.capabilities``."""

from __future__ import annotations

import builtins
import importlib
import types
from typing import Any

import pytest

from stealth_verify.adapters.seleniumbase import capabilities


def test_static_report_on_installed_package() -> None:
    report = capabilities.static_report()

    assert report["installed"] is True
    assert isinstance(report["sb_version"], str)
    assert report["sb_version"].strip() != ""

    methods = {(row["owner"], row["candidate"]): row for row in report["methods"]}
    dom_reads = {
        (row["owner"], row["candidate"]): row for row in report["dom_read_candidates"]
    }
    all_rows = {**methods, **dom_reads}

    for expected in capabilities.EXPECTED_TABLE:
        key = (expected.owner, expected.candidate)
        assert key in all_rows, f"Missing expected row: {key}"
        row = all_rows[key]
        assert row["present"] is True, f"Row not present: {key}"
        assert row["defined_in"] == expected.defined_in
        assert isinstance(row["signature"], str) and row["signature"].startswith("(")
        assert isinstance(row["parameters"], list)
        if row["reach"] == "via_sb_cdp_namespace":
            assert row["cdp_namespace_note"] == capabilities.CDP_NAMESPACE_NOTE
        if row["reach"] == "runtime_assignment":
            assert row["assignment_confirmed"] is True

    solve_row = methods[("seleniumbase.core.sb_cdp.CDPMethods", "solve_captcha")]
    assert solve_row["assignment_confirmed"] is True

    required_methods = {
        ("seleniumbase.core.sb_cdp.CDPMethods", "solve_captcha"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "gui_click_element"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "press_keys"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "type"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "click"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "save_screenshot"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "activate_cdp_mode"),
        ("seleniumbase.core.browser_launcher", "uc_gui_click_captcha"),
        ("seleniumbase.core.browser_launcher", "uc_gui_handle_captcha"),
        ("seleniumbase.fixtures.base_case.BaseCase", "activate_cdp_mode"),
        ("seleniumbase.fixtures.base_case.BaseCase", "press_keys"),
        ("seleniumbase.fixtures.base_case.BaseCase", "save_screenshot"),
    }
    assert required_methods.issubset(methods.keys())

    required_dom_reads = {
        ("seleniumbase.core.sb_cdp.CDPMethods", "get_page_source"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "get_html"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "get_element_html"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "evaluate"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "get_title"),
        ("seleniumbase.core.sb_cdp.CDPMethods", "get_current_url"),
        ("seleniumbase.fixtures.base_case.BaseCase", "get_page_source"),
        ("seleniumbase.fixtures.base_case.BaseCase", "get_html"),
        ("seleniumbase.fixtures.base_case.BaseCase", "get_title"),
        ("seleniumbase.fixtures.base_case.BaseCase", "get_current_url"),
        ("seleniumbase.fixtures.base_case.BaseCase", "execute_script"),
        ("seleniumbase.core.sb_driver.DriverMethods", "get_page_source"),
    }
    assert required_dom_reads.issubset(dom_reads.keys())


def test_static_report_reports_missing_method_in_drift(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import_module = importlib.import_module
    real_sb_cdp = real_import_module("seleniumbase.core.sb_cdp")

    class FakeCDPMethods:
        """Fake owner mirroring CDPMethods except without gui_click_element."""

    for name in (
        "activate_cdp_mode",
        "click",
        "evaluate",
        "get_current_url",
        "get_element_html",
        "get_html",
        "get_page_source",
        "get_title",
        "press_keys",
        "save_screenshot",
        "solve_captcha",
        "type",
    ):
        setattr(FakeCDPMethods, name, getattr(real_sb_cdp.CDPMethods, name))

    fake_sb_cdp = types.SimpleNamespace(CDPMethods=FakeCDPMethods)

    def fake_import_module(name: str, package: str | None = None) -> Any:
        if name == "seleniumbase.core.sb_cdp":
            return fake_sb_cdp
        return real_import_module(name, package)

    monkeypatch.setattr(importlib, "import_module", fake_import_module)

    report = capabilities.static_report()
    gui_click_row = next(
        row for row in report["methods"] if row["candidate"] == "gui_click_element"
    )
    assert gui_click_row["present"] is False
    assert gui_click_row["defined_in"] is None
    assert gui_click_row["signature"] is None

    assert any(
        item["candidate"] == "gui_click_element"
        and item["owner"] == "seleniumbase.core.sb_cdp.CDPMethods"
        and item["field"] == "present"
        and item["expected"] is True
        and item["actual"] is False
        for item in report["drift"]
    )


def test_static_report_handles_missing_seleniumbase(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import = builtins.__import__

    def fake_import(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "seleniumbase":
            raise ImportError("No module named 'seleniumbase'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    report = capabilities.static_report()
    assert report["installed"] is False
    assert report["sb_version"] is None
    assert all(row["present"] is False for row in report["methods"])
    assert all(row["present"] is False for row in report["dom_read_candidates"])
    assert len(report["drift"]) == len(capabilities.EXPECTED_TABLE)


def test_static_report_has_no_drift_on_installed_package() -> None:
    report = capabilities.static_report()
    assert report["installed"] is True
    assert report["drift"] == []


def test_static_report_includes_every_strategy_table_row() -> None:
    report = capabilities.static_report()
    all_entries = [*report["methods"], *report["dom_read_candidates"]]
    assert len(all_entries) == len(capabilities.STRATEGY_TABLE)

    actual_keys = [
        (
            entry["capability"],
            entry["owner"],
            entry["candidate"],
            tuple(entry["modes"]),
            tuple(entry["path"]),
            entry["call"],
        )
        for entry in all_entries
    ]
    expected_keys = [
        (
            row.capability,
            row.owner,
            row.candidate,
            tuple(sorted(mode.value for mode in row.modes)),
            row.path,
            row.call,
        )
        for row in capabilities.STRATEGY_TABLE
    ]
    assert actual_keys == expected_keys
