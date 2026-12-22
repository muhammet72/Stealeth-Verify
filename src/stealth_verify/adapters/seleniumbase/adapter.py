"""SeleniumBase ``BrowserAdapter`` implementation and lazy-PIL pixel masking.

This module never imports ``seleniumbase`` or ``PIL`` at module import time.
Upstream methods invoked here are verified against SeleniumBase ``4.60.4``:

- ``BaseCase.activate_cdp_mode(url=None, **kwargs)``:
  ``seleniumbase/fixtures/base_case.py`` L5148.
- ``uc_activate_cdp_mode(driver, url=None, **kwargs)``:
  ``seleniumbase/core/browser_launcher.py`` L1033, attached onto UC ``driver``
  at L5996 (and aliased to ``driver.activate_cdp_mode`` at L6001).
- ``save_screenshot(name, folder=None, selector=None)``:
  ``seleniumbase/core/sb_cdp.py`` L3895 and
  ``seleniumbase/fixtures/base_case.py`` L4624.
"""

from __future__ import annotations

import importlib.metadata
import io
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from stealth_verify.adapters.seleniumbase._sanitize import (
    hostname_of,
    parse_html_snapshot,
    sanitize_text,
)
from stealth_verify.adapters.seleniumbase.capabilities import (
    STRATEGY_TABLE,
    probe,
    require,
)
from stealth_verify.adapters.seleniumbase.session import (
    SessionKind,
    SessionLockRegistry,
    SessionNormalizer,
)
from stealth_verify.contracts import Capability, PageSnapshot, SessionMode
from stealth_verify.contracts.errors import (
    CapabilityMissingError,
    PolicyViolationError,
)
from stealth_verify.contracts.masking import MaskRegion, clamp_regions

DEFAULT_DOM_MAX_LEN = 2000

_RUNNABLE_CAPABILITIES: frozenset[Capability] = frozenset(
    {
        Capability.CAPTCHA_AUTO,
        Capability.CAPTCHA_GUI_CLICK,
        Capability.CAPTCHA_GUI_KEYBOARD,
    }
)


def _installed_sb_version() -> str:
    try:
        return importlib.metadata.version("seleniumbase")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _resolve_attr_path(target: object, path: tuple[str, ...]) -> object | None:
    current: object | None = target
    for attr in path:
        if current is None or not hasattr(current, attr):
            return None
        current = getattr(current, attr, None)
    return current


def _read_metadata(target: object, mode: SessionMode, candidate: str) -> str:
    """Read ``get_current_url`` or ``get_title`` via ``STRATEGY_TABLE`` rows."""
    for row in STRATEGY_TABLE:
        if row.capability != "dom.read" or row.candidate != candidate:
            continue
        if mode not in row.modes:
            continue
        path = row.path
        if (
            mode is SessionMode.PURE_CDP
            and row.reach == "via_sb_cdp_namespace"
            and len(path) > 1
            and path[0] == "cdp"
        ):
            path = path[1:]
        fn = _resolve_attr_path(target, path)
        if fn is None or not callable(fn):
            continue
        value = fn()
        return "" if value is None else str(value)
    return ""


def mask_image_regions(
    png_bytes: bytes,
    regions: Sequence[MaskRegion],
) -> bytes:
    """Fill clamped ``regions`` with solid black ``(0, 0, 0)`` and return PNG bytes.

    Imports ``PIL.Image`` and ``PIL.ImageDraw`` lazily inside the function so
    importing this module never pulls in Pillow.
    """
    from PIL import Image, ImageDraw

    with Image.open(io.BytesIO(png_bytes)) as img:
        canvas = img.copy() if img.mode in ("RGB", "RGBA") else img.convert("RGB")
    clamped = clamp_regions(regions, canvas.width, canvas.height)
    if clamped:
        draw = ImageDraw.Draw(canvas)
        fill: tuple[int, ...] = (0, 0, 0, 255) if canvas.mode == "RGBA" else (0, 0, 0)
        for region in clamped:
            box = (
                region.x,
                region.y,
                region.x + region.width - 1,
                region.y + region.height - 1,
            )
            draw.rectangle(box, fill=fill)
    buf = io.BytesIO()
    canvas.save(buf, format="PNG")
    return buf.getvalue()


class SeleniumBaseAdapter:
    """``BrowserAdapter`` over a host-owned SeleniumBase session.

    Never opens, closes, or restarts the session, and never exposes the raw
    session object through any public attribute, property, or ``__repr__``.
    """

    def __init__(
        self,
        session: object,
        *,
        locks: SessionLockRegistry | None = None,
        allow_mode_switch: bool = False,
        on_event: Callable[[Mapping[str, str]], None] | None = None,
        clock: Callable[[], float] = time.time,
        dom_max_len: int = DEFAULT_DOM_MAX_LEN,
    ) -> None:
        if dom_max_len < 0:
            raise ValueError(f"dom_max_len must be non-negative, got {dom_max_len}")
        registry = SessionLockRegistry() if locks is None else locks
        self.__session: object = session
        self.__normalizer: SessionNormalizer = SessionNormalizer(session, registry)
        self._allow_mode_switch: bool = bool(allow_mode_switch)
        self._on_event: Callable[[Mapping[str, str]], None] | None = on_event
        self._clock: Callable[[], float] = clock
        self._dom_max_len: int = dom_max_len
        self._sb_version: str = _installed_sb_version()

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}("
            f"kind={self.__normalizer.kind.value!r}, "
            f"mode={self.mode.value!r})"
        )

    @property
    def mode(self) -> SessionMode:
        """Re-read the active ``SessionMode`` on every access."""
        return self.__normalizer.mode

    @property
    def sb_version(self) -> str:
        """Installed SeleniumBase version string, or ``'unknown'``."""
        return self._sb_version

    def capabilities(self) -> frozenset[Capability]:
        """Probe the live session and return currently available capabilities."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            return frozenset(probe(self.__session, mode))

    def snapshot(self) -> PageSnapshot:
        """Capture a sanitized single-pass snapshot of the current page."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            raw_url = _read_metadata(self.__session, mode, "get_current_url")
            raw_title = _read_metadata(self.__session, mode, "get_title")
            strategy = require(probe(self.__session, mode), Capability.DOM_READ)
            html = str(strategy.invoke())
            parsed = parse_html_snapshot(html, dom_max_len=self._dom_max_len)
            return PageSnapshot(
                url=raw_url,
                domain=hostname_of(raw_url),
                title=sanitize_text(raw_title, self._dom_max_len),
                mode=mode,
                dom_summary=parsed.dom_summary,
                iframes=parsed.iframes,
                inputs=parsed.inputs,
                captured_at=self._clock(),
            )

    def crop(self, selector: str) -> bytes:
        """Capture PNG bytes cropped to the element matching ``selector``."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            strategy = require(
                probe(self.__session, mode), Capability.SCREENSHOT_ELEMENT
            )
            if strategy.row.call == "screenshot_file":
                with tempfile.TemporaryDirectory(prefix="sv-crop-") as tmpdir:
                    name = "crop.png"
                    strategy.invoke(selector, tmpdir, name)
                    return (Path(tmpdir) / name).read_bytes()
            return bytes(strategy.invoke(selector))

    def type_text(self, selector: str, text: str) -> None:
        """Type ``text`` into ``selector`` via the ``type.human`` strategy."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            strategy = require(probe(self.__session, mode), Capability.TYPE_HUMAN)
            strategy.invoke(selector, text)

    def click(self, selector: str) -> None:
        """Click ``selector`` using the resolved ``click.plain`` strategy."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            strategy = require(probe(self.__session, mode), Capability.CLICK_PLAIN)
            strategy.invoke(selector)

    def run(self, cap: Capability) -> None:
        """Execute one of the supported zero-arg captcha capabilities."""
        if cap not in _RUNNABLE_CAPABILITIES:
            raise ValueError(f"run() supports only captcha capabilities, got {cap!r}")
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            strategy = require(probe(self.__session, mode), cap)
            strategy.invoke()

    def switch_to_cdp(self) -> None:
        """Explicitly switch a UC/WebDriver session to CDP when policy allows.

        Never called implicitly by ``snapshot()`` or any other adapter method.
        Uses ``BaseCase.activate_cdp_mode()`` (``base_case.py`` L5148) or UC
        ``Driver.uc_activate_cdp_mode()`` (``browser_launcher.py`` L1033, L5996)
        with no URL argument.
        """
        with self.__normalizer.hold():
            current_mode = self.__normalizer.mode
            if current_mode in {SessionMode.CDP, SessionMode.PURE_CDP}:
                return
            if not self._allow_mode_switch:
                raise PolicyViolationError(
                    "Session mode switch to CDP is disallowed by policy.",
                    code="SV_POLICY_MODE_SWITCH",
                )
            kind = self.__normalizer.kind
            if kind is SessionKind.SB_BASECASE:
                activate = getattr(self.__session, "activate_cdp_mode", None)
            elif kind is SessionKind.DRIVER:
                activate = getattr(self.__session, "uc_activate_cdp_mode", None)
            else:
                activate = None
            if not callable(activate):
                raise CapabilityMissingError(
                    "Mode switch to CDP is unsupported on this session.",
                    code="SV_CAP_MISSING",
                )
            activate()
            new_mode = self.__normalizer.mode
            if self._on_event is not None:
                self._on_event(
                    {
                        "event": "mode_switch",
                        "from": current_mode.value,
                        "to": new_mode.value,
                    }
                )


__all__ = [
    "DEFAULT_DOM_MAX_LEN",
    "SeleniumBaseAdapter",
    "mask_image_regions",
]
