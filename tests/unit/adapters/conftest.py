"""Fake SeleniumBase session builders mirroring the four upstream shapes."""

from __future__ import annotations

import types
from collections.abc import Callable, Collection, Mapping
from typing import Any

from stealth_verify.adapters.seleniumbase.session import SessionKind


class FakeDriver:
    """Plain fake mirroring a SeleniumBase ``Driver()`` object."""

    def __init__(self, *, uc: bool = False, cdp: bool = False) -> None:
        self._uc_active: bool = uc
        self._cdp_active: bool = cdp
        self.cdp_error: Exception | None = None
        self.uc_error: Exception | None = None
        self.undetectable: bool = False
        self.cdp: Any = None

    def set_mode(self, *, uc: bool, cdp: bool) -> None:
        """Toggle mode probe flags to simulate mid-session transitions."""
        self._uc_active = uc
        self._cdp_active = cdp

    def is_cdp_mode_active(self) -> bool:
        if self.cdp_error is not None:
            raise self.cdp_error
        return self._cdp_active

    def is_uc_mode_active(self) -> bool:
        if self.uc_error is not None:
            raise self.uc_error
        return self._uc_active

    def execute_script(self, script: str, *args: Any) -> Any:
        return None


class FakeBaseCase:
    """Plain fake mirroring a SeleniumBase ``SB()`` / ``BaseCase`` object."""

    def __init__(self, *, uc: bool = False, cdp: bool = False) -> None:
        self.driver: FakeDriver | None = FakeDriver(uc=uc, cdp=cdp)
        self.undetectable: bool = uc
        self.cdp: types.SimpleNamespace | None = (
            types.SimpleNamespace() if cdp else None
        )

    def get_new_driver(self, *args: Any, **kwargs: Any) -> Any:
        return self.driver

    def activate_cdp_mode(self, url: str | None = None, **kwargs: Any) -> None:
        if self.driver is not None:
            self.driver.set_mode(uc=True, cdp=True)
        self.cdp = types.SimpleNamespace()


class FakePureCDP:
    """Plain fake mirroring a SeleniumBase ``sb_cdp.Chrome()`` object."""

    def __init__(self) -> None:
        self.loop: object = object()
        self.page: object = object()
        self.driver: object = object()

    def get_page_source(self, *args: Any, **kwargs: Any) -> str:
        return "<html></html>"

    def solve_captcha(self, *args: Any, **kwargs: Any) -> None:
        return None

    def execute_script(self, expression: str) -> Any:
        return None

    def activate_cdp_mode(self, url: str | None = None, **kwargs: Any) -> None:
        return None


def _attach_methods(
    target: object,
    methods: Collection[str] | Mapping[str, Callable[..., Any]] | None,
) -> None:
    if methods is None:
        return
    if isinstance(methods, Mapping):
        for name, fn in methods.items():
            setattr(target, name, fn)
        return
    for name in methods:
        setattr(target, name, lambda *args, **kwargs: None)


def fake_sb(
    kind: SessionKind | str,
    *,
    methods: Collection[str] | Mapping[str, Callable[..., Any]] | None = None,
    uc: bool = False,
    cdp: bool = False,
) -> FakeBaseCase | FakeDriver | FakePureCDP:
    """Build a fake session matching one of the four upstream SeleniumBase shapes."""
    resolved = SessionKind(kind)
    session: FakeBaseCase | FakeDriver | FakePureCDP
    if resolved is SessionKind.SB_BASECASE:
        session = FakeBaseCase(uc=uc, cdp=cdp)
    elif resolved is SessionKind.DRIVER:
        session = FakeDriver(uc=uc, cdp=cdp)
    else:
        session = FakePureCDP()
    _attach_methods(session, methods)
    return session
