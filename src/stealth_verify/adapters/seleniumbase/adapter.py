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
- ``BaseCase.drag_and_drop_with_offset(selector, x, y, by=..., timeout=None)``:
  ``seleniumbase/fixtures/base_case.py`` L3066.
- ``CDPMethods.gui_drag_drop_points(x1, y1, x2, y2, timeframe=0.35)``:
  ``seleniumbase/core/sb_cdp.py`` L2977, assigned onto ``sb.cdp`` at
  ``browser_launcher.py`` L882.
- ``CDPMethods.get_gui_element_center(selector, timeout=None)``:
  ``seleniumbase/core/sb_cdp.py`` L1951, assigned onto ``sb.cdp`` at
  ``browser_launcher.py`` L910.
  (Note: ``CDPMethods.drag_and_drop`` at ``sb_cdp.py`` L1024 takes two CSS
  selectors, not coordinates.)
- ``CDPMethods.evaluate(expression)``:
  ``seleniumbase/core/sb_cdp.py`` L1463.
- ``BaseCase.execute_script(script, *args, **kwargs)``:
  ``seleniumbase/fixtures/base_case.py`` L3547.
"""

from __future__ import annotations

import base64
import binascii
import importlib.metadata
import io
import json
import tempfile
import time
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

from stealth_verify.adapters.seleniumbase._sanitize import (
    hostname_of,
    parse_html_snapshot,
    sanitize_text,
)
from stealth_verify.adapters.seleniumbase.capabilities import (
    STRATEGY_TABLE,
    probe,
    probe_media_read,
    require,
)
from stealth_verify.adapters.seleniumbase.session import (
    SessionKind,
    SessionLockRegistry,
    SessionNormalizer,
)
from stealth_verify.contracts import (
    Capability,
    DebugArtifact,
    PageSnapshot,
    SessionMode,
)
from stealth_verify.contracts.errors import (
    CapabilityMissingError,
    PolicyViolationError,
    RetryableError,
    TerminalError,
)
from stealth_verify.contracts.masking import MaskRegion, clamp_regions

DEFAULT_DOM_MAX_LEN = 2000
DEFAULT_MEDIA_MAX_BYTES = 5 * 1024 * 1024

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


def _resolve_drag_center(
    target: object, mode: SessionMode
) -> Callable[..., Any] | None:
    """Resolve the companion ``drag.center`` helper for CDP ``drag.offset``."""
    for row in STRATEGY_TABLE:
        if row.capability != "drag.center" or mode not in row.modes:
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
        if fn is not None and callable(fn):
            return fn
    return None


def _eval_js(target: object, mode: SessionMode, script: str) -> Any:
    """Evaluate ``script`` via ``STRATEGY_TABLE`` JS helpers, or return ``None``."""
    for row in STRATEGY_TABLE:
        if row.capability != "dom.read" or row.candidate not in (
            "evaluate",
            "execute_script",
        ):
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
        try:
            return fn(script)
        except Exception:
            return None
    fallback = getattr(target, "execute_script", None)
    if callable(fallback):
        try:
            return fallback(script)
        except Exception:
            return None
    return None


def _build_read_media_script(selector: str, max_bytes: int) -> str:
    """Build a single-line JS snippet reading same-origin media as base64 + MIME."""
    selector_json = json.dumps(selector)
    return (
        "return JSON.stringify((function(sel,maxB){"
        "var el=document.querySelector(sel);"
        'if(!el){return {error:"missing_element"};}'
        'var raw=el.currentSrc||el.getAttribute("src")||el.src||"";'
        'if(!raw){return {error:"missing_src"};}'
        "var parsed;"
        "try{parsed=new URL(raw,window.location.href);}catch(e){"
        'return {error:"invalid_url"};}'
        'if(parsed.protocol!=="http:"&&parsed.protocol!=="https:"){'
        'return {error:"unsupported_scheme"};}'
        "if(parsed.origin!==window.location.origin){"
        'return {error:"cross_origin"};}'
        "var xhr=new XMLHttpRequest();"
        'try{xhr.open("GET",parsed.href,false);'
        'xhr.overrideMimeType("text/plain; charset=x-user-defined");'
        "xhr.send(null);}catch(e){"
        'return {error:"fetch_failed"};}'
        "if(xhr.status<200||xhr.status>=300){"
        'return {error:"http_error",status:xhr.status};}'
        'var cl=parseInt(xhr.getResponseHeader("Content-Length")||"",10);'
        "if(!isNaN(cl)&&cl>maxB){"
        'return {error:"too_large"};}'
        'var body=xhr.responseText||"";'
        'if(body.length>maxB){return {error:"too_large"};}'
        'var bin="";'
        "for(var i=0;i<body.length;i++){"
        "bin+=String.fromCharCode(body.charCodeAt(i)&0xff);}"
        'var ct=xhr.getResponseHeader("Content-Type")||"";'
        'var mime=ct.split(";")[0].trim().toLowerCase()'
        '||"application/octet-stream";'
        "return {b64:btoa(bin),mime:mime};"
        f"}})({selector_json},{max_bytes}))"
    )


def _decode_media_payload(raw: Any, max_bytes: int) -> tuple[bytes, str]:
    """Parse, validate, and decode a ``_build_read_media_script`` result."""
    parsed: Any
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except ValueError as exc:
            raise TerminalError(
                "Media read returned malformed JSON payload.",
                code="SV_TERMINAL",
            ) from exc
    elif isinstance(raw, Mapping):
        parsed = raw
    else:
        raise TerminalError(
            "Media read returned an unexpected payload type.",
            code="SV_TERMINAL",
        )

    if not isinstance(parsed, Mapping):
        raise TerminalError(
            "Media read returned a non-object payload.",
            code="SV_TERMINAL",
        )

    error = parsed.get("error")
    if error is not None:
        if error in ("cross_origin", "unsupported_scheme"):
            raise PolicyViolationError(
                "Media URL must be same-origin http(s).",
                code="SV_POLICY_DOMAIN",
            )
        if error == "too_large":
            raise TerminalError(
                "Media payload exceeds maximum allowed size.",
                code="SV_TERMINAL",
            )
        if error in ("fetch_failed", "http_error"):
            raise RetryableError(
                "Failed to fetch same-origin media bytes in browser.",
                code="SV_RETRYABLE",
            )
        raise TerminalError(
            f"Media read failed ({error!r}).",
            code="SV_TERMINAL",
        )

    b64 = parsed.get("b64")
    if not isinstance(b64, str):
        raise TerminalError(
            "Media read payload is missing base64 data.",
            code="SV_TERMINAL",
        )
    max_b64_len = ((max_bytes + 2) // 3) * 4
    if len(b64) > max_b64_len:
        raise TerminalError(
            "Media payload exceeds maximum allowed size.",
            code="SV_TERMINAL",
        )
    try:
        data = base64.b64decode(b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise TerminalError(
            "Media read payload contains invalid base64.",
            code="SV_TERMINAL",
        ) from exc
    if len(data) > max_bytes:
        raise TerminalError(
            "Media payload exceeds maximum allowed size.",
            code="SV_TERMINAL",
        )

    raw_mime = parsed.get("mime")
    if isinstance(raw_mime, str):
        mime = raw_mime.split(";", 1)[0].strip().lower() or "application/octet-stream"
    else:
        mime = "application/octet-stream"
    return data, mime


def _read_inputs_filled(
    target: object, mode: SessionMode, selectors: Sequence[str]
) -> list[bool] | None:
    """Return non-empty boolean flags for ``selectors`` without reading raw values."""
    if not selectors:
        return []
    selectors_json = json.dumps(list(selectors))
    script = (
        "return JSON.stringify((function(sels){return sels.map(function(s){"
        "try{var el=document.querySelector(s);"
        'return Boolean(el&&typeof el.value==="string"&&el.value.trim().length>0);'
        "}catch(e){return false;}});})(" + selectors_json + "))"
    )
    raw = _eval_js(target, mode, script)
    if raw is None:
        return None
    parsed: Any
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except ValueError:
            return None
    elif isinstance(raw, list):
        parsed = raw
    else:
        return None
    if not isinstance(parsed, list) or len(parsed) != len(selectors):
        return None
    return [bool(item) for item in parsed]


def _collect_input_mask_regions(
    target: object, mode: SessionMode
) -> tuple[MaskRegion, ...] | None:
    """Collect visible input element bounding boxes scaled by ``devicePixelRatio``."""
    script = (
        "return JSON.stringify((function(){"
        "var dpr=window.devicePixelRatio||1;"
        "var out=[];"
        'var els=document.querySelectorAll("input,textarea,select,[contenteditable]");'
        "for(var i=0;i<els.length;i++){"
        "var r=els[i].getBoundingClientRect();"
        "if(r.width>0&&r.height>0){"
        "out.push([Math.floor(r.left*dpr),Math.floor(r.top*dpr),"
        "Math.ceil(r.width*dpr),Math.ceil(r.height*dpr)]);"
        "}}return out;})())"
    )
    raw = _eval_js(target, mode, script)
    if raw is None:
        return None
    parsed: Any
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except ValueError:
            return None
    elif isinstance(raw, list):
        parsed = raw
    else:
        return None
    if not isinstance(parsed, list):
        return None
    regions: list[MaskRegion] = []
    for item in parsed:
        if not isinstance(item, (list, tuple)) or len(item) != 4:
            return None
        try:
            raw_x, raw_y, raw_w, raw_h = (int(v) for v in item)
        except (TypeError, ValueError):
            return None
        right = raw_x + raw_w
        bottom = raw_y + raw_h
        if right <= 0 or bottom <= 0 or raw_w <= 0 or raw_h <= 0:
            continue
        x = max(0, raw_x)
        y = max(0, raw_y)
        regions.append(MaskRegion(x=x, y=y, width=right - x, height=bottom - y))
    return tuple(regions)


def _capture_viewport_png(target: object, mode: SessionMode) -> bytes | None:
    """Capture a viewport PNG via ``STRATEGY_TABLE`` or WebDriver fallbacks."""
    for row in STRATEGY_TABLE:
        if row.capability != "screenshot.element" or row.call != "screenshot_file":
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
        try:
            with tempfile.TemporaryDirectory(prefix="sv-debug-") as tmpdir:
                name = "debug.png"
                fn(name, folder=tmpdir)
                out_path = Path(tmpdir) / name
                if out_path.is_file():
                    return out_path.read_bytes()
        except Exception:
            return None

    png_fn = getattr(target, "get_screenshot_as_png", None)
    if callable(png_fn):
        try:
            return bytes(png_fn())
        except Exception:
            return None

    save_fn = getattr(target, "save_screenshot", None)
    if callable(save_fn):
        try:
            with tempfile.TemporaryDirectory(prefix="sv-debug-") as tmpdir:
                out_path = Path(tmpdir) / "debug.png"
                save_fn(str(out_path))
                if out_path.is_file():
                    return out_path.read_bytes()
        except Exception:
            return None
    return None


def _encode_png(image: Any) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def fit_png_to_max_bytes(png_bytes: bytes, max_bytes: int) -> tuple[bytes | None, bool]:
    """Ensure PNG bytes fit within ``max_bytes`` via lossless/lossy shrinking or drop.

    Imports ``PIL.Image`` lazily inside the function. Returns ``(data, truncated)``.
    """
    if max_bytes <= 0:
        return None, True
    if len(png_bytes) <= max_bytes:
        return png_bytes, False

    from PIL import Image

    with Image.open(io.BytesIO(png_bytes)) as img:
        base = img.copy() if img.mode in ("RGB", "RGBA") else img.convert("RGB")

    data = _encode_png(base)
    if len(data) <= max_bytes:
        return data, True

    rgb = base if base.mode == "RGB" else base.convert("RGB")
    quantized = rgb.quantize(colors=64)
    data = _encode_png(quantized)
    if len(data) <= max_bytes:
        return data, True

    current = rgb
    for _ in range(8):
        new_w = max(1, int(current.width * 0.75))
        new_h = max(1, int(current.height * 0.75))
        if (new_w, new_h) == current.size:
            break
        current = current.resize((new_w, new_h), Image.Resampling.LANCZOS)
        data = _encode_png(current)
        if len(data) <= max_bytes:
            return data, True
        q_data = _encode_png(current.quantize(colors=64))
        if len(q_data) <= max_bytes:
            return q_data, True
        if new_w == 1 and new_h == 1:
            break

    return None, True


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
        max_media_bytes: int = DEFAULT_MEDIA_MAX_BYTES,
    ) -> None:
        if dom_max_len < 0:
            raise ValueError(f"dom_max_len must be non-negative, got {dom_max_len}")
        if max_media_bytes <= 0:
            raise ValueError(f"max_media_bytes must be positive, got {max_media_bytes}")
        registry = SessionLockRegistry() if locks is None else locks
        self.__session: object = session
        self.__normalizer: SessionNormalizer = SessionNormalizer(session, registry)
        self._allow_mode_switch: bool = bool(allow_mode_switch)
        self._on_event: Callable[[Mapping[str, str]], None] | None = on_event
        self._clock: Callable[[], float] = clock
        self._dom_max_len: int = dom_max_len
        self._max_media_bytes: int = max_media_bytes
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

    def session_guard(self) -> AbstractContextManager[None]:
        """Hold this session's lock for a whole verify() call (reentrant per thread)."""
        return self.__normalizer.hold()

    def capabilities(self) -> frozenset[Capability]:
        """Probe the live session and return currently available capabilities."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            resolved = probe(self.__session, mode)
            drag_strategy = resolved.get(Capability.DRAG_OFFSET)
            if (
                drag_strategy is not None
                and drag_strategy.row.call == "drag_points"
                and _resolve_drag_center(self.__session, mode) is None
            ):
                resolved.pop(Capability.DRAG_OFFSET, None)
            caps = set(resolved)
            if probe_media_read(self.__session, mode) is not None:
                caps.add(Capability.MEDIA_READ)
            return frozenset(caps)

    def snapshot(self) -> PageSnapshot:
        """Capture a sanitized single-pass snapshot of the current page."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            raw_url = _read_metadata(self.__session, mode, "get_current_url")
            raw_title = _read_metadata(self.__session, mode, "get_title")
            strategy = require(probe(self.__session, mode), Capability.DOM_READ)
            html = str(strategy.invoke())
            parsed = parse_html_snapshot(html, dom_max_len=self._dom_max_len)
            inputs = parsed.inputs
            if inputs:
                filled_flags = _read_inputs_filled(
                    self.__session,
                    mode,
                    [field.selector for field in inputs],
                )
                if filled_flags is not None:
                    inputs = tuple(
                        field.model_copy(update={"filled": flag}) if flag else field
                        for field, flag in zip(inputs, filled_flags, strict=True)
                    )
            return PageSnapshot(
                url=raw_url,
                domain=hostname_of(raw_url),
                title=sanitize_text(raw_title, self._dom_max_len),
                mode=mode,
                dom_summary=parsed.dom_summary,
                iframes=parsed.iframes,
                inputs=inputs,
                images=parsed.images,
                buttons=parsed.buttons,
                audios=parsed.audios,
                controls=parsed.controls,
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

    def capture_debug_artifact(
        self,
        *,
        url: str | None = None,
        max_bytes: int = 200_000,
        redact: bool = True,
    ) -> DebugArtifact:
        """Capture an optional redacted debug screenshot bounded by ``max_bytes``."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            raw_url = (
                url
                if url is not None
                else _read_metadata(self.__session, mode, "get_current_url")
            )
            png_bytes = _capture_viewport_png(self.__session, mode)
            masked_count = 0
            if png_bytes is not None and redact:
                regions = _collect_input_mask_regions(self.__session, mode)
                if regions is None:
                    # Fail closed: never emit unmasked pixels when redact=True.
                    png_bytes = None
                else:
                    from PIL import Image

                    with Image.open(io.BytesIO(png_bytes)) as img:
                        img_w, img_h = img.size
                    clamped = clamp_regions(regions, img_w, img_h)
                    masked_count = len(clamped)
                    png_bytes = mask_image_regions(png_bytes, clamped)

            if png_bytes is not None:
                final_png, truncated = fit_png_to_max_bytes(png_bytes, max_bytes)
            else:
                final_png, truncated = None, False

            return DebugArtifact(
                screenshot_png=final_png,
                size_bytes=len(final_png) if final_png is not None else 0,
                redacted=redact,
                url=raw_url or None,
                masked_regions=masked_count,
                truncated=truncated,
            )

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

    def drag_by_offset(self, selector: str, dx: int, dy: int = 0) -> None:
        """Drag ``selector`` by ``(dx, dy)`` via the ``drag.offset`` strategy."""
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            strategy = require(probe(self.__session, mode), Capability.DRAG_OFFSET)
            if strategy.row.call == "drag_offset":
                strategy.invoke(selector, dx, dy)
                return
            center_fn = _resolve_drag_center(self.__session, mode)
            if center_fn is None:
                raise CapabilityMissingError(
                    "Required capability is unavailable: drag.offset "
                    "(missing get_gui_element_center)",
                    code="SV_CAP_MISSING",
                )
            cx, cy = center_fn(selector)
            strategy.invoke(cx, cy, cx + dx, cy + dy)

    def read_media(self, selector: str) -> tuple[bytes, str]:
        """Read same-origin media bytes and MIME type via ``media.read`` JS eval.

        Reuses the existing ``dom.read`` script-evaluation strategies
        (``CDPMethods.evaluate`` / ``BaseCase.execute_script``). Refuses
        non-same-origin URLs and enforces ``max_media_bytes``. Never logs the
        media URL or payload bytes.
        """
        if not selector or not selector.strip():
            raise TerminalError(
                "read_media requires a non-empty selector.",
                code="SV_CONFIG_INVALID",
            )
        with self.__normalizer.hold():
            mode = self.__normalizer.mode
            strategy = probe_media_read(self.__session, mode)
            if strategy is None:
                raise CapabilityMissingError(
                    "Required capability is unavailable: media.read",
                    code="SV_CAP_MISSING",
                )
            script = _build_read_media_script(selector, self._max_media_bytes)
            try:
                raw = strategy.invoke(script)
            except Exception as exc:
                raise RetryableError(
                    "Media read script evaluation failed.",
                    code="SV_RETRYABLE",
                ) from exc
            return _decode_media_payload(raw, self._max_media_bytes)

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
    "DEFAULT_MEDIA_MAX_BYTES",
    "SeleniumBaseAdapter",
    "fit_png_to_max_bytes",
    "mask_image_regions",
]
