"""Static SeleniumBase capability table and introspection report for ``doctor``."""

from __future__ import annotations

import importlib
import inspect
import logging
from dataclasses import dataclass
from typing import Any, Literal

logger = logging.getLogger(__name__)

Reach = Literal["class_method", "via_sb_cdp_namespace", "runtime_assignment"]

CDP_NAMESPACE_NOTE = (
    "sb.cdp is a types.SimpleNamespace built in browser_launcher.uc_open_with_cdp_mode"
)

_CDP_METHODS = "seleniumbase.core.sb_cdp.CDPMethods"
_BASE_CASE = "seleniumbase.fixtures.base_case.BaseCase"
_BROWSER_LAUNCHER = "seleniumbase.core.browser_launcher"
_DRIVER_METHODS = "seleniumbase.core.sb_driver.DriverMethods"


@dataclass(frozen=True)
class StrategyRow:
    """One capability candidate entry stored as data."""

    capability: str
    candidate: str
    owner: str
    reach: Reach


@dataclass(frozen=True)
class ExpectedRow:
    """Expected contract mirroring ``adapters/seleniumbase/AGENTS.md``."""

    capability: str
    candidate: str
    owner: str
    defined_in: str
    reach: Reach


@dataclass(frozen=True)
class AssignmentCheck:
    """Static source check confirming a runtime assignment site."""

    source_owner: str
    source_attr: str
    needle: str


STRATEGY_TABLE: tuple[StrategyRow, ...] = (
    StrategyRow("captcha.auto", "solve_captcha", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow(
        "captcha.gui_click",
        "uc_gui_click_captcha",
        _BROWSER_LAUNCHER,
        "runtime_assignment",
    ),
    StrategyRow(
        "captcha.gui_keyboard",
        "uc_gui_handle_captcha",
        _BROWSER_LAUNCHER,
        "runtime_assignment",
    ),
    StrategyRow("type.human", "press_keys", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("type.human", "type", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("type.human", "press_keys", _BASE_CASE, "class_method"),
    StrategyRow("type.human", "type", _BASE_CASE, "class_method"),
    StrategyRow(
        "click.physical", "gui_click_element", _CDP_METHODS, "via_sb_cdp_namespace"
    ),
    StrategyRow("click.plain", "click", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("click.plain", "click", _BASE_CASE, "class_method"),
    StrategyRow(
        "screenshot.element", "save_screenshot", _CDP_METHODS, "via_sb_cdp_namespace"
    ),
    StrategyRow("screenshot.element", "save_screenshot", _BASE_CASE, "class_method"),
    # Upstream browser_launcher.uc_open_with_cdp_mode does not copy
    # activate_cdp_mode onto driver.cdp; it lives on CDPMethods / sb_cdp.Chrome.
    StrategyRow("mode.cdp", "activate_cdp_mode", _CDP_METHODS, "class_method"),
    StrategyRow("mode.cdp", "activate_cdp_mode", _BASE_CASE, "class_method"),
    StrategyRow("dom.read", "get_page_source", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("dom.read", "get_html", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("dom.read", "get_element_html", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("dom.read", "evaluate", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("dom.read", "get_title", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("dom.read", "get_current_url", _CDP_METHODS, "via_sb_cdp_namespace"),
    StrategyRow("dom.read", "get_page_source", _BASE_CASE, "class_method"),
    StrategyRow("dom.read", "get_html", _BASE_CASE, "class_method"),
    StrategyRow("dom.read", "get_title", _BASE_CASE, "class_method"),
    StrategyRow("dom.read", "get_current_url", _BASE_CASE, "class_method"),
    StrategyRow("dom.read", "execute_script", _BASE_CASE, "class_method"),
    StrategyRow("dom.read", "get_page_source", _DRIVER_METHODS, "runtime_assignment"),
)

# Mirrors the "Read upstream first" table in adapters/seleniumbase/AGENTS.md.
# Note: AGENTS.md groups CDPMethods.activate_cdp_mode under "As sb.cdp.*",
# so static_report() surfaces that drift rather than silently masking it.
_EXPECTED_REACH_OVERRIDES: dict[tuple[str, str], Reach] = {
    (_CDP_METHODS, "activate_cdp_mode"): "via_sb_cdp_namespace",
}


def _expected_defined_in(owner: str, candidate: str) -> str:
    if owner == _BROWSER_LAUNCHER:
        return f"{owner}:{candidate}"
    module_name, qualname = owner.rsplit(".", 1)
    return f"{module_name}:{qualname}.{candidate}"


EXPECTED_TABLE: tuple[ExpectedRow, ...] = tuple(
    ExpectedRow(
        capability=row.capability,
        candidate=row.candidate,
        owner=row.owner,
        defined_in=_expected_defined_in(row.owner, row.candidate),
        reach=_EXPECTED_REACH_OVERRIDES.get((row.owner, row.candidate), row.reach),
    )
    for row in STRATEGY_TABLE
)

_ASSIGNMENT_CHECKS: dict[tuple[str, str], AssignmentCheck] = {
    (_BROWSER_LAUNCHER, "uc_gui_click_captcha"): AssignmentCheck(
        _BASE_CASE, "get_new_driver", "self.uc_gui_click_captcha ="
    ),
    (_BROWSER_LAUNCHER, "uc_gui_handle_captcha"): AssignmentCheck(
        _BASE_CASE, "get_new_driver", "self.uc_gui_handle_captcha ="
    ),
    (_CDP_METHODS, "solve_captcha"): AssignmentCheck(
        _BASE_CASE, "activate_cdp_mode", "self.solve_captcha = self.cdp.solve_captcha"
    ),
    (_DRIVER_METHODS, "get_page_source"): AssignmentCheck(
        _BROWSER_LAUNCHER,
        "extend_driver",
        "driver.get_page_source = DM.get_page_source",
    ),
}


def _resolve_owner(owner: str) -> object | None:
    """Resolve a module or ``module.Class`` owner string via importlib + getattr."""
    try:
        return importlib.import_module(owner)
    except ModuleNotFoundError:
        module_name, sep, attr_name = owner.rpartition(".")
        if not sep:
            return None
        try:
            module = importlib.import_module(module_name)
        except ImportError:
            return None
        return getattr(module, attr_name, None)


def _format_defined_in(attr: object) -> str:
    module_name = getattr(attr, "__module__", "")
    qualname = getattr(attr, "__qualname__", getattr(attr, "__name__", ""))
    if module_name and qualname:
        return f"{module_name}:{qualname}"
    return qualname or module_name or repr(type(attr).__name__)


def _extract_signature_and_params(
    attr: object,
) -> tuple[str | None, list[dict[str, str | None]]]:
    try:
        sig = inspect.signature(attr)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None, []
    params: list[dict[str, str | None]] = []
    for param in sig.parameters.values():
        default = (
            None if param.default is inspect.Parameter.empty else repr(param.default)
        )
        params.append(
            {
                "default": default,
                "kind": param.kind.name,
                "name": param.name,
            }
        )
    return str(sig), params


def _confirm_assignment(
    check: AssignmentCheck,
    owner_cache: dict[str, object | None],
    source_cache: dict[tuple[str, str], str | None],
) -> bool:
    key = (check.source_owner, check.source_attr)
    if key not in source_cache:
        if check.source_owner not in owner_cache:
            owner_cache[check.source_owner] = _resolve_owner(check.source_owner)
        source_owner = owner_cache[check.source_owner]
        source_obj = (
            getattr(source_owner, check.source_attr, None)
            if source_owner is not None
            else None
        )
        if source_obj is None:
            source_cache[key] = None
        else:
            try:
                source_cache[key] = inspect.getsource(source_obj)
            except (OSError, TypeError):
                logger.debug("Could not read source for %s.%s", *key)
                source_cache[key] = None
    source_text = source_cache[key]
    return source_text is not None and check.needle in source_text


def _inspect_row(
    row: StrategyRow,
    installed: bool,
    owner_cache: dict[str, object | None],
    source_cache: dict[tuple[str, str], str | None],
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "candidate": row.candidate,
        "capability": row.capability,
        "defined_in": None,
        "owner": row.owner,
        "parameters": [],
        "present": False,
        "reach": row.reach,
        "signature": None,
    }
    if row.reach == "via_sb_cdp_namespace":
        entry["cdp_namespace_note"] = CDP_NAMESPACE_NOTE

    check = _ASSIGNMENT_CHECKS.get((row.owner, row.candidate))
    if not installed:
        if check is not None or row.reach == "runtime_assignment":
            entry["assignment_confirmed"] = False
        return entry

    if row.owner not in owner_cache:
        owner_cache[row.owner] = _resolve_owner(row.owner)
    owner_obj = owner_cache[row.owner]
    attr = getattr(owner_obj, row.candidate, None) if owner_obj is not None else None
    if attr is not None:
        signature, params = _extract_signature_and_params(attr)
        entry["present"] = True
        entry["defined_in"] = _format_defined_in(attr)
        entry["signature"] = signature
        entry["parameters"] = params

    if check is not None:
        entry["assignment_confirmed"] = _confirm_assignment(
            check, owner_cache, source_cache
        )
    elif row.reach == "runtime_assignment":
        entry["assignment_confirmed"] = False

    return entry


def _collect_drift(
    entries: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    drift: list[dict[str, Any]] = []
    for entry, expected in zip(entries, EXPECTED_TABLE, strict=True):
        base = {
            "candidate": expected.candidate,
            "capability": expected.capability,
            "owner": expected.owner,
        }
        if not entry["present"]:
            drift.append(
                {
                    **base,
                    "actual": False,
                    "expected": True,
                    "field": "present",
                    "reason": "missing",
                }
            )
            continue
        if entry["defined_in"] != expected.defined_in:
            drift.append(
                {
                    **base,
                    "actual": entry["defined_in"],
                    "expected": expected.defined_in,
                    "field": "defined_in",
                    "reason": "defined_in mismatch",
                }
            )
        if entry["reach"] != expected.reach:
            drift.append(
                {
                    **base,
                    "actual": entry["reach"],
                    "expected": expected.reach,
                    "field": "reach",
                    "reason": "reach mismatch",
                }
            )
        if (
            "assignment_confirmed" in entry
            and entry["assignment_confirmed"] is not True
        ):
            drift.append(
                {
                    **base,
                    "actual": entry["assignment_confirmed"],
                    "expected": True,
                    "field": "assignment_confirmed",
                    "reason": "runtime assignment site not confirmed",
                }
            )
    return drift


def static_report() -> dict[str, Any]:
    """Introspect the installed SeleniumBase package without starting a browser."""
    try:
        import seleniumbase
    except ImportError:
        installed = False
        sb_version: str | None = None
    else:
        installed = True
        sb_version = getattr(seleniumbase, "__version__", None)

    owner_cache: dict[str, object | None] = {}
    source_cache: dict[tuple[str, str], str | None] = {}
    entries = [
        _inspect_row(row, installed, owner_cache, source_cache)
        for row in STRATEGY_TABLE
    ]
    methods = [entry for entry in entries if entry["capability"] != "dom.read"]
    dom_read_candidates = [
        entry for entry in entries if entry["capability"] == "dom.read"
    ]
    return {
        "dom_read_candidates": dom_read_candidates,
        "drift": _collect_drift(entries),
        "installed": installed,
        "methods": methods,
        "sb_version": sb_version,
    }
