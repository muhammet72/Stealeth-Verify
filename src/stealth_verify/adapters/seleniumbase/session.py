"""Duck-typed session recognition, live mode reading, and per-session locking.

This module never imports ``seleniumbase`` and never opens, closes, or restarts
a host session. All upstream attribute rules are cited against SeleniumBase
``4.60.4`` under ``.reference/seleniumbase/``.
"""

from __future__ import annotations

import threading
import weakref
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from typing import Any

from stealth_verify.contracts import SessionMode
from stealth_verify.contracts._compat import StrEnum
from stealth_verify.contracts.errors import TerminalError


class SessionKind(StrEnum):
    """Supported upstream SeleniumBase session object shapes."""

    SB_BASECASE = "sb_basecase"
    DRIVER = "driver"
    PURE_CDP = "pure_cdp"


def _has_callable(obj: object, name: str) -> bool:
    """Return True if ``obj`` exposes a callable attribute named ``name``."""
    return hasattr(obj, name) and callable(getattr(obj, name, None))


def recognize(obj: object) -> SessionKind | None:
    """Identify a SeleniumBase session shape using duck typing only.

    Uses only ``hasattr`` and ``callable`` (never ``isinstance`` against
    ``seleniumbase`` classes). Rules verified against SeleniumBase ``4.60.4``:

    - ``SessionKind.SB_BASECASE``: callable ``get_new_driver`` and
      ``activate_cdp_mode`` (``seleniumbase/fixtures/base_case.py`` L4118,
      L5148; ``seleniumbase/plugins/sb_manager.py`` L1273, L1436).
    - ``SessionKind.DRIVER``: callable ``is_cdp_mode_active`` and
      ``execute_script``, and no ``get_new_driver``
      (``seleniumbase/plugins/driver_manager.py`` L962, L1022;
      ``seleniumbase/core/browser_launcher.py`` L284).
    - ``SessionKind.PURE_CDP``: has ``loop`` and ``page``, callable
      ``get_page_source`` and ``solve_captcha``, and no ``get_new_driver`` or
      ``is_cdp_mode_active`` (``seleniumbase/core/sb_cdp.py`` L24-L27,
      L192, L1474, L4052-L4089). Note ``CDPMethods`` defines
      ``execute_script`` (L1474) and ``activate_cdp_mode`` (L192).
    - Anything else: returns ``None``.
    """
    if obj is None:
        return None
    if _has_callable(obj, "get_new_driver") and _has_callable(obj, "activate_cdp_mode"):
        return SessionKind.SB_BASECASE
    if (
        not hasattr(obj, "get_new_driver")
        and _has_callable(obj, "is_cdp_mode_active")
        and _has_callable(obj, "execute_script")
    ):
        return SessionKind.DRIVER
    if (
        not hasattr(obj, "get_new_driver")
        and not hasattr(obj, "is_cdp_mode_active")
        and hasattr(obj, "loop")
        and hasattr(obj, "page")
        and _has_callable(obj, "get_page_source")
        and _has_callable(obj, "solve_captcha")
    ):
        return SessionKind.PURE_CDP
    return None


def _probe_call(target: object, attr: str) -> bool:
    try:
        method = getattr(target, attr, None)
        if callable(method):
            return bool(method())
    except Exception:
        return False
    return False


def _probe_truthy(target: object, attr: str) -> bool:
    try:
        return bool(getattr(target, attr, None))
    except Exception:
        return False


def _probe_attr(target: object, attr: str) -> Any:
    try:
        return getattr(target, attr, None)
    except Exception:
        return None


def read_mode(obj: object, kind: SessionKind) -> SessionMode:
    """Read the current ``SessionMode`` using public attributes only.

    Never reads private ``_is_using_*`` attributes. Each probe is wrapped in a
    narrow ``except Exception`` fallback so a disconnected driver cannot crash
    ``snapshot()``.

    - ``PURE_CDP``: always ``SessionMode.PURE_CDP``.
    - ``SB_BASECASE``: ``CDP`` if ``obj.driver.is_cdp_mode_active()`` or
      ``obj.cdp`` is truthy (``base_case.py`` L5172); ``UC`` if
      ``obj.driver.is_uc_mode_active()`` (``sb_driver.py`` L371, assigned at
      ``browser_launcher.py`` L283) or ``obj.undetectable`` is truthy;
      otherwise ``WEBDRIVER``.
    - ``DRIVER``: the same checks evaluated directly on ``obj``.
    """
    if kind is SessionKind.PURE_CDP:
        return SessionMode.PURE_CDP

    driver: object | None
    if kind is SessionKind.SB_BASECASE:
        driver = _probe_attr(obj, "driver")
    else:
        driver = obj

    if driver is not None and _probe_call(driver, "is_cdp_mode_active"):
        return SessionMode.CDP
    if _probe_truthy(obj, "cdp"):
        return SessionMode.CDP
    if driver is not None and _probe_call(driver, "is_uc_mode_active"):
        return SessionMode.UC
    if _probe_truthy(obj, "undetectable"):
        return SessionMode.UC
    return SessionMode.WEBDRIVER


@dataclass
class _LockState:
    """Per-session reentrant thread ownership state."""

    owner: int | None = None
    depth: int = 0


@dataclass
class _LockEntry:
    """Weakref-backed registry entry keyed by ``id(obj)``."""

    ref: weakref.ReferenceType[object]
    state: _LockState


class SessionLockRegistry:
    """Instance-owned, identity-keyed, weakref-cleaned per-session lock table.

    Entries are keyed by ``id(obj)`` so ``unittest.TestCase.__eq__`` collisions
    between ``BaseCase`` instances never share a lock. No strong reference to
    any session object is retained.
    """

    def __init__(self) -> None:
        self._guard = threading.Lock()
        self._entries: dict[int, _LockEntry] = {}

    def __len__(self) -> int:
        with self._guard:
            return len(self._entries)

    def _get_or_create_state(
        self, obj: object, fallback: _LockState | None
    ) -> _LockState:
        obj_id = id(obj)
        entry = self._entries.get(obj_id)
        if entry is not None and entry.ref() is obj:
            return entry.state

        def _on_dead(dead_ref: weakref.ReferenceType[object]) -> None:
            with self._guard:
                current = self._entries.get(obj_id)
                if current is not None and current.ref is dead_ref:
                    del self._entries[obj_id]

        try:
            ref = weakref.ref(obj, _on_dead)
        except TypeError as exc:
            if fallback is not None:
                return fallback
            raise TypeError(
                f"Session object of type {type(obj).__name__} does not support "
                "weak references; supply a caller-owned fallback lock state."
            ) from exc

        state = _LockState()
        self._entries[obj_id] = _LockEntry(ref=ref, state=state)
        return state

    @contextmanager
    def hold(
        self, obj: object, *, fallback: _LockState | None = None
    ) -> Iterator[None]:
        """Acquire the per-session lock for the current thread.

        Reentrant for the owning thread. Raises
        ``TerminalError(code='SV_SESSION_BUSY')`` immediately if another thread
        currently holds the lock for ``obj``.
        """
        tid = threading.get_ident()
        with self._guard:
            state = self._get_or_create_state(obj, fallback)
            if state.owner is None:
                state.owner = tid
                state.depth = 1
            elif state.owner == tid:
                state.depth += 1
            else:
                raise TerminalError(
                    "Session is already in use by another thread.",
                    code="SV_SESSION_BUSY",
                )
        try:
            yield
        finally:
            with self._guard:
                state.depth -= 1
                if state.depth == 0:
                    state.owner = None


class SessionNormalizer:
    """Thin wrapper normalizing a host SeleniumBase session without owning it.

    Never calls ``quit``, ``close``, ``driver.stop``, ``get_new_driver``,
    ``open``, or ``connect``.
    """

    def __init__(self, obj: object, registry: SessionLockRegistry) -> None:
        kind = recognize(obj)
        if kind is None:
            raise TypeError(
                f"Unrecognized SeleniumBase session object: {type(obj).__name__}"
            )
        self._target: object = obj
        self._kind: SessionKind = kind
        self._registry: SessionLockRegistry = registry
        self._fallback_state: _LockState = _LockState()

    @property
    def kind(self) -> SessionKind:
        """Detected upstream session shape."""
        return self._kind

    @property
    def mode(self) -> SessionMode:
        """Re-read the active ``SessionMode`` on every access."""
        return read_mode(self._target, self._kind)

    def hold(self) -> AbstractContextManager[None]:
        """Return a context manager holding the per-session lock."""
        return self._registry.hold(self._target, fallback=self._fallback_state)


__all__ = [
    "SessionKind",
    "SessionLockRegistry",
    "SessionNormalizer",
    "read_mode",
    "recognize",
]
