"""Data-driven SeleniumBase capability table, live ``probe()``, and ``doctor``."""

from __future__ import annotations

import importlib
import inspect
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from stealth_verify.contracts import Capability, SessionMode
from stealth_verify.contracts.errors import CapabilityMissingError

logger = logging.getLogger(__name__)

Reach = Literal["class_method", "via_sb_cdp_namespace", "runtime_assignment"]

CDP_NAMESPACE_NOTE = (
    "sb.cdp is a types.SimpleNamespace built in browser_launcher.uc_open_with_cdp_mode"
)

_CDP_METHODS = "seleniumbase.core.sb_cdp.CDPMethods"
_BASE_CASE = "seleniumbase.fixtures.base_case.BaseCase"
_BROWSER_LAUNCHER = "seleniumbase.core.browser_launcher"
_DRIVER_METHODS = "seleniumbase.core.sb_driver.DriverMethods"

_CAPABILITY_BY_VALUE: dict[str, Capability] = {cap.value: cap for cap in Capability}

_MODES_CDP_BOTH = frozenset({SessionMode.CDP, SessionMode.PURE_CDP})
_MODES_PURE_CDP = frozenset({SessionMode.PURE_CDP})
_MODES_UC_CDP = frozenset({SessionMode.UC, SessionMode.CDP})
_MODES_WD_UC = frozenset({SessionMode.WEBDRIVER, SessionMode.UC})


@dataclass(frozen=True)
class StrategyRow:
    """One capability candidate entry stored as data."""

    capability: str
    candidate: str
    owner: str
    reach: Reach
    modes: frozenset[SessionMode]
    path: tuple[str, ...]
    defined_as: str | None
    call: str
    expected_params: tuple[str, ...]


@dataclass(frozen=True)
class ResolvedStrategy:
    """Live strategy selected by ``probe()`` for one ``Capability``."""

    row: StrategyRow
    fn: Callable[..., Any]
    call_adapter: Callable[..., Any]
    path: tuple[str, ...] = ()

    def invoke(self, *args: Any, **kwargs: Any) -> Any:
        """Invoke the resolved upstream callable through its call adapter."""
        return self.call_adapter(self.fn, *args, **kwargs)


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


def _call_type(fn: Callable[..., Any], selector: str, text: str) -> Any:
    """Map ``(selector, text)`` onto CDP, BaseCase, or DriverMethods typing."""
    return fn(selector, text)


def _call_click(fn: Callable[..., Any], selector: str) -> Any:
    """Map ``(selector)`` onto CDP, BaseCase, or DriverMethods click methods."""
    return fn(selector)


def _call_drag_offset(
    fn: Callable[..., Any], selector: str, dx: int, dy: int = 0
) -> Any:
    """Map ``(selector, dx, dy)`` onto ``BaseCase.drag_and_drop_with_offset``."""
    return fn(selector, dx, dy)


def _call_drag_points(
    fn: Callable[..., Any], x1: float, y1: float, x2: float, y2: float
) -> Any:
    """Map ``(x1, y1, x2, y2)`` onto ``CDPMethods.gui_drag_drop_points``."""
    return fn(x1, y1, x2, y2)


def _call_element_center(fn: Callable[..., Any], selector: str) -> Any:
    """Read element screen center via ``CDPMethods.get_gui_element_center``."""
    return fn(selector)


def _call_screenshot_file(
    fn: Callable[..., Any], selector: str, folder: str, name: str
) -> Any:
    """Map ``(selector, folder, name)`` onto ``save_screenshot(...)``."""
    return fn(name, folder=folder, selector=selector)


def _call_screenshot_png(fn: Callable[..., Any], selector: str) -> bytes:
    """Find an element via WebDriver and return its ``screenshot_as_png`` bytes."""
    element = fn(selector)
    return bytes(element.screenshot_as_png)


def _call_dom_html(fn: Callable[..., Any]) -> str:
    """Call ``get_page_source(include_shadow_dom=True)`` on CDP or no args otherwise."""
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return str(fn())
    if "include_shadow_dom" in sig.parameters:
        return str(fn(include_shadow_dom=True))
    return str(fn())


def _call_element_html(fn: Callable[..., Any], selector: str) -> str:
    """Read element-scoped HTML via ``get_element_html(selector)``."""
    return str(fn(selector))


def _call_script(fn: Callable[..., Any], expression: str) -> Any:
    """Evaluate a JS expression via ``evaluate`` or ``execute_script``."""
    return fn(expression)


def _call_zero_arg(fn: Callable[..., Any]) -> Any:
    """Invoke a zero-argument strategy such as ``captcha.*`` or metadata reads."""
    return fn()


CALL_ADAPTERS: dict[str, Callable[..., Any]] = {
    "type": _call_type,
    "click": _call_click,
    "drag_offset": _call_drag_offset,
    "drag_points": _call_drag_points,
    "element_center": _call_element_center,
    "screenshot_file": _call_screenshot_file,
    "screenshot_png": _call_screenshot_png,
    "dom_html": _call_dom_html,
    "element_html": _call_element_html,
    "script": _call_script,
    "zero_arg": _call_zero_arg,
}


# Single source of truth for both live probe() and static doctor reporting.
# Row order defines candidate priority; one row per unique (owner, candidate)
# matches sb_api_snapshot.json 1-to-1. All upstream paths/lines verified
# against SeleniumBase 4.60.4 under .reference/seleniumbase/.
# For ``via_sb_cdp_namespace`` rows, ``path`` holds ``('cdp', '<name>')`` for
# CDP mode; ``_effective_path`` strips the leading ``'cdp'`` for PURE_CDP.
STRATEGY_TABLE: tuple[StrategyRow, ...] = (
    # captcha.auto — sb_cdp.py L2742; browser_launcher.py L873; base_case.py L5174
    StrategyRow(
        "captcha.auto",
        "solve_captcha",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "solve_captcha"),
        None,
        "zero_arg",
        (),
    ),
    # captcha.gui_click — browser_launcher.py L1770/L6027 (driver lambda);
    # copied onto BaseCase at base_case.py L4587 and retained into CDP mode.
    StrategyRow(
        "captcha.gui_click",
        "uc_gui_click_captcha",
        _BROWSER_LAUNCHER,
        "runtime_assignment",
        _MODES_UC_CDP,
        ("uc_gui_click_captcha",),
        None,
        "zero_arg",
        (),
    ),
    # captcha.gui_keyboard — browser_launcher.py L2008/L6042 (driver lambda);
    # copied onto BaseCase at base_case.py L4593 and retained into CDP mode.
    StrategyRow(
        "captcha.gui_keyboard",
        "uc_gui_handle_captcha",
        _BROWSER_LAUNCHER,
        "runtime_assignment",
        _MODES_UC_CDP,
        ("uc_gui_handle_captcha",),
        None,
        "zero_arg",
        (),
    ),
    # type.human — CDP press_keys/type (sb_cdp.py L1350/L1361; browser_launcher.py
    # L844/L845), then BaseCase/DriverMethods press_keys (base_case.py L1151;
    # sb_driver.py L232; browser_launcher.py L249), then BaseCase.type (base_case.py
    # L1113) and DriverMethods.update_text assigned as driver.type (sb_driver.py L235;
    # browser_launcher.py L250).
    StrategyRow(
        "type.human",
        "press_keys",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "press_keys"),
        None,
        "type",
        ("selector", "text"),
    ),
    StrategyRow(
        "type.human",
        "type",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "type"),
        None,
        "type",
        ("selector", "text"),
    ),
    StrategyRow(
        "type.human",
        "press_keys",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("press_keys",),
        None,
        "type",
        ("selector", "text"),
    ),
    StrategyRow(
        "type.human",
        "press_keys",
        _DRIVER_METHODS,
        "runtime_assignment",
        _MODES_WD_UC,
        ("press_keys",),
        None,
        "type",
        ("selector", "text"),
    ),
    StrategyRow(
        "type.human",
        "type",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("type",),
        None,
        "type",
        ("selector", "text"),
    ),
    StrategyRow(
        "type.human",
        "type",
        _DRIVER_METHODS,
        "runtime_assignment",
        _MODES_WD_UC,
        ("type",),
        "update_text",
        "type",
        ("selector", "text"),
    ),
    # click.physical — sb_cdp.py L2432; browser_launcher.py L879
    StrategyRow(
        "click.physical",
        "gui_click_element",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "gui_click_element"),
        None,
        "click",
        ("selector",),
    ),
    # click.plain — sb_cdp.py L939; browser_launcher.py L830; base_case.py L420;
    # sb_driver.py L217; browser_launcher.py L244
    StrategyRow(
        "click.plain",
        "click",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "click"),
        None,
        "click",
        ("selector",),
    ),
    StrategyRow(
        "click.plain",
        "click",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("click",),
        None,
        "click",
        ("selector",),
    ),
    StrategyRow(
        "click.plain",
        "click",
        _DRIVER_METHODS,
        "runtime_assignment",
        _MODES_WD_UC,
        ("click",),
        None,
        "click",
        ("selector",),
    ),
    # screenshot.element — CDP save_screenshot (sb_cdp.py L3895; browser_launcher.py
    # L997), BaseCase.save_screenshot (base_case.py L4624), then WebDriver element
    # screenshot fallback via find_element + screenshot_as_png (base_case.py L10648;
    # sb_driver.py L24; browser_launcher.py L165).
    StrategyRow(
        "screenshot.element",
        "save_screenshot",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "save_screenshot"),
        None,
        "screenshot_file",
        ("name", "folder", "selector"),
    ),
    StrategyRow(
        "screenshot.element",
        "save_screenshot",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("save_screenshot",),
        None,
        "screenshot_file",
        ("name", "folder", "selector"),
    ),
    StrategyRow(
        "screenshot.element",
        "find_element",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("find_element",),
        None,
        "screenshot_png",
        ("selector",),
    ),
    StrategyRow(
        "screenshot.element",
        "find_element",
        _DRIVER_METHODS,
        "runtime_assignment",
        _MODES_WD_UC,
        ("find_element",),
        None,
        "screenshot_png",
        ("by", "value"),
    ),
    # mode.cdp (static doctor metadata only; excluded from Capability enum).
    # Upstream browser_launcher.uc_open_with_cdp_mode does not copy
    # activate_cdp_mode onto driver.cdp; it lives on CDPMethods / sb_cdp.Chrome.
    StrategyRow(
        "mode.cdp",
        "activate_cdp_mode",
        _CDP_METHODS,
        "class_method",
        _MODES_PURE_CDP,
        ("activate_cdp_mode",),
        None,
        "zero_arg",
        ("url",),
    ),
    StrategyRow(
        "mode.cdp",
        "activate_cdp_mode",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("activate_cdp_mode",),
        None,
        "zero_arg",
        ("url",),
    ),
    # drag.offset — CDP uses gui_drag_drop_points (sb_cdp.py L2977;
    # browser_launcher.py L882) paired with get_gui_element_center (sb_cdp.py
    # L1951; browser_launcher.py L910), because CDPMethods.drag_and_drop
    # (sb_cdp.py L1024; browser_launcher.py L836) accepts two CSS selectors
    # rather than coordinates. WebDriver/UC uses BaseCase.drag_and_drop_with_offset
    # (base_case.py L3066).
    StrategyRow(
        "drag.offset",
        "gui_drag_drop_points",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "gui_drag_drop_points"),
        None,
        "drag_points",
        ("x1", "y1", "x2", "y2"),
    ),
    StrategyRow(
        "drag.offset",
        "drag_and_drop_with_offset",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("drag_and_drop_with_offset",),
        None,
        "drag_offset",
        ("selector", "x", "y"),
    ),
    # drag.center (companion helper for CDP drag.offset; excluded from
    # Capability enum like mode.cdp so probe() never selects it standalone).
    StrategyRow(
        "drag.center",
        "get_gui_element_center",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "get_gui_element_center"),
        None,
        "element_center",
        ("selector",),
    ),
    # dom.read — ordered per accepted ADR 0001:
    # 1. CDPMethods.get_page_source(include_shadow_dom=True) (CDP / PURE_CDP)
    # 2. BaseCase.get_page_source() (WEBDRIVER / UC)
    # 3. DriverMethods.get_page_source() (Driver())
    # Followed by get_html aliases and targeted helpers (element HTML, JS, metadata).
    StrategyRow(
        "dom.read",
        "get_page_source",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "get_page_source"),
        None,
        "dom_html",
        ("include_shadow_dom",),
    ),
    StrategyRow(
        "dom.read",
        "get_page_source",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("get_page_source",),
        None,
        "dom_html",
        (),
    ),
    StrategyRow(
        "dom.read",
        "get_page_source",
        _DRIVER_METHODS,
        "runtime_assignment",
        _MODES_WD_UC,
        ("get_page_source",),
        None,
        "dom_html",
        (),
    ),
    StrategyRow(
        "dom.read",
        "get_html",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "get_html"),
        None,
        "dom_html",
        ("include_shadow_dom",),
    ),
    StrategyRow(
        "dom.read",
        "get_html",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("get_html",),
        None,
        "dom_html",
        (),
    ),
    # Targeted dom.read helpers (element HTML, JS evaluation, title/URL metadata).
    StrategyRow(
        "dom.read",
        "get_element_html",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "get_element_html"),
        None,
        "element_html",
        ("selector",),
    ),
    StrategyRow(
        "dom.read",
        "evaluate",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "evaluate"),
        None,
        "script",
        ("expression",),
    ),
    StrategyRow(
        "dom.read",
        "execute_script",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("execute_script",),
        None,
        "script",
        ("script",),
    ),
    StrategyRow(
        "dom.read",
        "get_title",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "get_title"),
        None,
        "zero_arg",
        (),
    ),
    StrategyRow(
        "dom.read",
        "get_title",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("get_title",),
        None,
        "zero_arg",
        (),
    ),
    # sb_driver.py L209; browser_launcher.py L302
    StrategyRow(
        "dom.read",
        "get_title",
        _DRIVER_METHODS,
        "runtime_assignment",
        _MODES_WD_UC,
        ("get_title",),
        None,
        "zero_arg",
        (),
    ),
    StrategyRow(
        "dom.read",
        "get_current_url",
        _CDP_METHODS,
        "via_sb_cdp_namespace",
        _MODES_CDP_BOTH,
        ("cdp", "get_current_url"),
        None,
        "zero_arg",
        (),
    ),
    StrategyRow(
        "dom.read",
        "get_current_url",
        _BASE_CASE,
        "class_method",
        _MODES_WD_UC,
        ("get_current_url",),
        None,
        "zero_arg",
        (),
    ),
    # sb_driver.py L197; browser_launcher.py L300
    StrategyRow(
        "dom.read",
        "get_current_url",
        _DRIVER_METHODS,
        "runtime_assignment",
        _MODES_WD_UC,
        ("get_current_url",),
        None,
        "zero_arg",
        (),
    ),
)


def _effective_path(row: StrategyRow, mode: SessionMode) -> tuple[str, ...]:
    if (
        mode is SessionMode.PURE_CDP
        and row.reach == "via_sb_cdp_namespace"
        and len(row.path) > 1
        and row.path[0] == "cdp"
    ):
        return row.path[1:]
    return row.path


def _resolve_path(target: object, path: tuple[str, ...]) -> object | None:
    current: object | None = target
    for attr in path:
        if current is None or not hasattr(current, attr):
            return None
        current = getattr(current, attr, None)
    return current


def _signature_matches(
    fn: Callable[..., Any], expected_params: tuple[str, ...]
) -> bool:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    if not expected_params:
        return True
    kinds = {param.kind for param in sig.parameters.values()}
    if (
        inspect.Parameter.VAR_POSITIONAL in kinds
        and inspect.Parameter.VAR_KEYWORD in kinds
    ):
        return True
    return set(expected_params).issubset(sig.parameters.keys())


def probe_media_read(target: object, mode: SessionMode) -> ResolvedStrategy | None:
    """Resolve a ``media.read`` JS-eval strategy by reusing ``dom.read`` rows."""
    for row in STRATEGY_TABLE:
        if row.capability != "dom.read" or row.candidate not in (
            "evaluate",
            "execute_script",
        ):
            continue
        if mode not in row.modes:
            continue
        path = _effective_path(row, mode)
        attr = _resolve_path(target, path)
        if attr is None or not callable(attr):
            continue
        if not _signature_matches(attr, row.expected_params):
            continue
        return ResolvedStrategy(
            row=row,
            fn=attr,
            call_adapter=CALL_ADAPTERS[row.call],
            path=path,
        )
    return None


def probe(target: object, mode: SessionMode) -> dict[Capability, ResolvedStrategy]:
    """Probe a live session target and pick the first matching strategy per capability.

    Uses only ``hasattr``, ``getattr``, ``callable``, and ``inspect.signature``.
    Capabilities without a matching strategy are omitted rather than raising.
    """
    resolved: dict[Capability, ResolvedStrategy] = {}
    for row in STRATEGY_TABLE:
        cap = _CAPABILITY_BY_VALUE.get(row.capability)
        if cap is None or cap in resolved:
            continue
        if mode not in row.modes:
            continue
        path = _effective_path(row, mode)
        attr = _resolve_path(target, path)
        if attr is None or not callable(attr):
            continue
        if not _signature_matches(attr, row.expected_params):
            continue
        resolved[cap] = ResolvedStrategy(
            row=row,
            fn=attr,
            call_adapter=CALL_ADAPTERS[row.call],
            path=path,
        )
    return resolved


def require(
    resolved: Mapping[Capability, ResolvedStrategy],
    cap: Capability,
) -> ResolvedStrategy:
    """Return the resolved strategy for ``cap`` or raise ``CapabilityMissingError``."""
    strategy = resolved.get(cap)
    if strategy is None:
        raise CapabilityMissingError(
            f"Required capability is unavailable: {cap.value}",
            code="SV_CAP_MISSING",
        )
    return strategy


def _expected_defined_in(owner: str, lookup_name: str) -> str:
    if owner == _BROWSER_LAUNCHER:
        return f"{owner}:{lookup_name}"
    module_name, qualname = owner.rsplit(".", 1)
    return f"{module_name}:{qualname}.{lookup_name}"


EXPECTED_TABLE: tuple[ExpectedRow, ...] = tuple(
    ExpectedRow(
        capability=row.capability,
        candidate=row.candidate,
        owner=row.owner,
        defined_in=_expected_defined_in(row.owner, row.defined_as or row.candidate),
        reach=row.reach,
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
    (_DRIVER_METHODS, "click"): AssignmentCheck(
        _BROWSER_LAUNCHER,
        "extend_driver",
        "driver.click = DM.click",
    ),
    (_DRIVER_METHODS, "press_keys"): AssignmentCheck(
        _BROWSER_LAUNCHER,
        "extend_driver",
        "driver.press_keys = DM.press_keys",
    ),
    (_DRIVER_METHODS, "update_text"): AssignmentCheck(
        _BROWSER_LAUNCHER,
        "extend_driver",
        "driver.type = DM.update_text",
    ),
    (_DRIVER_METHODS, "get_title"): AssignmentCheck(
        _BROWSER_LAUNCHER,
        "extend_driver",
        "driver.get_title = DM.get_title",
    ),
    (_DRIVER_METHODS, "get_current_url"): AssignmentCheck(
        _BROWSER_LAUNCHER,
        "extend_driver",
        "driver.get_current_url = DM.get_current_url",
    ),
    (_DRIVER_METHODS, "find_element"): AssignmentCheck(
        _BROWSER_LAUNCHER,
        "extend_driver",
        "driver.find_element = DM.find_element",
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
    lookup_name = row.defined_as or row.candidate
    entry: dict[str, Any] = {
        "call": row.call,
        "candidate": row.candidate,
        "capability": row.capability,
        "defined_in": None,
        "modes": sorted(mode.value for mode in row.modes),
        "owner": row.owner,
        "parameters": [],
        "path": list(row.path),
        "present": False,
        "reach": row.reach,
        "signature": None,
    }
    if row.reach == "via_sb_cdp_namespace":
        entry["cdp_namespace_note"] = CDP_NAMESPACE_NOTE

    check = _ASSIGNMENT_CHECKS.get((row.owner, lookup_name))
    if not installed:
        if check is not None or row.reach == "runtime_assignment":
            entry["assignment_confirmed"] = False
        return entry

    if row.owner not in owner_cache:
        owner_cache[row.owner] = _resolve_owner(row.owner)
    owner_obj = owner_cache[row.owner]
    attr = getattr(owner_obj, lookup_name, None) if owner_obj is not None else None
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


def _copy_params(params: list[dict[str, Any]]) -> list[dict[str, str | None]]:
    return [
        {
            "default": p.get("default"),
            "kind": p.get("kind"),
            "name": p.get("name"),
        }
        for p in params
    ]


def api_snapshot(report: dict[str, Any]) -> dict[str, Any]:
    """Extract the stable API signature snapshot from a ``static_report()`` dict."""
    methods: dict[str, dict[str, Any]] = {}
    all_rows = [
        *report.get("methods", []),
        *report.get("dom_read_candidates", []),
    ]
    for row in all_rows:
        key = f"{row['owner']}.{row['candidate']}"
        methods[key] = {
            "defined_in": row.get("defined_in"),
            "parameters": _copy_params(row.get("parameters", [])),
            "present": bool(row.get("present")),
            "reach": row.get("reach"),
        }
    return {
        "methods": dict(sorted(methods.items())),
        "sb_version": report.get("sb_version"),
    }


def _diff_parameters(
    old_params: list[dict[str, Any]],
    new_params: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    old_by_name = {p["name"]: (idx, p) for idx, p in enumerate(old_params)}
    new_by_name = {p["name"]: (idx, p) for idx, p in enumerate(new_params)}

    removed_by_pos: dict[int, dict[str, Any]] = {}
    added_by_pos: dict[int, dict[str, Any]] = {}
    kind_changed: list[dict[str, Any]] = []
    default_changed: list[dict[str, Any]] = []

    for idx, p in enumerate(old_params):
        name = p["name"]
        if name not in new_by_name:
            removed_by_pos[idx] = p
        else:
            _, new_p = new_by_name[name]
            if p.get("kind") != new_p.get("kind"):
                kind_changed.append(
                    {
                        "name": name,
                        "new": new_p.get("kind"),
                        "old": p.get("kind"),
                    }
                )
            if p.get("default") != new_p.get("default"):
                default_changed.append(
                    {
                        "name": name,
                        "new": new_p.get("default"),
                        "old": p.get("default"),
                    }
                )

    for idx, p in enumerate(new_params):
        if p["name"] not in old_by_name:
            added_by_pos[idx] = p

    renamed: list[dict[str, Any]] = []
    matched_positions = sorted(set(removed_by_pos) & set(added_by_pos))
    for pos in matched_positions:
        old_p = removed_by_pos.pop(pos)
        new_p = added_by_pos.pop(pos)
        renamed.append(
            {
                "new": new_p["name"],
                "old": old_p["name"],
                "position": pos,
            }
        )
        if old_p.get("kind") != new_p.get("kind"):
            kind_changed.append(
                {
                    "name": new_p["name"],
                    "new": new_p.get("kind"),
                    "old": old_p.get("kind"),
                }
            )
        if old_p.get("default") != new_p.get("default"):
            default_changed.append(
                {
                    "name": new_p["name"],
                    "new": new_p.get("default"),
                    "old": old_p.get("default"),
                }
            )

    added = [added_by_pos[pos] for pos in sorted(added_by_pos)]
    removed = [removed_by_pos[pos] for pos in sorted(removed_by_pos)]

    return {
        "added": added,
        "default_changed": default_changed,
        "kind_changed": kind_changed,
        "removed": removed,
        "renamed": renamed,
    }


def diff_api_snapshots(
    old: dict[str, Any],
    new: dict[str, Any],
) -> dict[str, Any]:
    """Compare two API snapshots, ignoring ``sb_version`` for pass/fail."""
    old_methods: dict[str, dict[str, Any]] = old.get("methods", {})
    new_methods: dict[str, dict[str, Any]] = new.get("methods", {})

    old_keys = set(old_methods)
    new_keys = set(new_methods)

    added = {k: new_methods[k] for k in sorted(new_keys - old_keys)}
    removed = {k: old_methods[k] for k in sorted(old_keys - new_keys)}
    changed: dict[str, dict[str, Any]] = {}

    for key in sorted(old_keys & new_keys):
        old_entry = old_methods[key]
        new_entry = new_methods[key]
        field_changes: dict[str, dict[str, Any]] = {}
        for field in ("defined_in", "present", "reach"):
            if old_entry.get(field) != new_entry.get(field):
                field_changes[field] = {
                    "new": new_entry.get(field),
                    "old": old_entry.get(field),
                }
        param_diff = _diff_parameters(
            old_entry.get("parameters", []),
            new_entry.get("parameters", []),
        )
        has_param_changes = any(param_diff.values())
        if field_changes or has_param_changes:
            changed[key] = {
                "fields": field_changes,
                "parameters": param_diff,
            }

    version_change: dict[str, str | None] | None = None
    if old.get("sb_version") != new.get("sb_version"):
        version_change = {
            "new": new.get("sb_version"),
            "old": old.get("sb_version"),
        }

    return {
        "added": added,
        "changed": changed,
        "removed": removed,
        "version_change": version_change,
    }


def _format_param(param: dict[str, Any]) -> str:
    name = param.get("name")
    kind = param.get("kind")
    default = param.get("default")
    if default is None:
        return f"{name} ({kind})"
    return f"{name}={default} ({kind})"


def format_snapshot_diff(diff: dict[str, Any]) -> str:
    """Render a ``diff_api_snapshots()`` result as human-readable text."""
    lines: list[str] = []
    version_change = diff.get("version_change")
    if version_change is not None:
        lines.append(
            f"SeleniumBase version changed: {version_change['old']} -> "
            f"{version_change['new']} (informational only)"
        )

    for key in sorted(diff.get("added", {})):
        lines.append(f"+ added method: {key}")

    for key in sorted(diff.get("removed", {})):
        lines.append(f"- removed method: {key}")

    for key in sorted(diff.get("changed", {})):
        entry = diff["changed"][key]
        lines.append(f"~ changed method: {key}")
        for field, change in sorted(entry.get("fields", {}).items()):
            lines.append(f"    field {field}: {change['old']!r} -> {change['new']!r}")
        params = entry.get("parameters", {})
        for param in params.get("added", []):
            lines.append(f"    parameter added: {_format_param(param)}")
        for param in params.get("removed", []):
            lines.append(f"    parameter removed: {_format_param(param)}")
        for item in params.get("renamed", []):
            lines.append(
                f"    parameter renamed (pos {item['position']}): "
                f"{item['old']} -> {item['new']}"
            )
        for item in params.get("kind_changed", []):
            lines.append(
                f"    parameter kind changed: {item['name']} "
                f"({item['old']} -> {item['new']})"
            )
        for item in params.get("default_changed", []):
            lines.append(
                f"    parameter default changed: {item['name']} "
                f"({item['old']!r} -> {item['new']!r})"
            )

    if not lines:
        return "No API snapshot differences."
    return "\n".join(lines)
