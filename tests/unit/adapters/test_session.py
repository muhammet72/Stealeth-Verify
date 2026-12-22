"""Unit tests for ``stealth_verify.adapters.seleniumbase.session``."""

from __future__ import annotations

import gc
import threading
import types
from typing import Any

import pytest

from stealth_verify.adapters.seleniumbase.session import (
    SessionKind,
    SessionLockRegistry,
    SessionNormalizer,
    read_mode,
    recognize,
)
from stealth_verify.contracts import SessionMode
from stealth_verify.contracts.errors import TerminalError

from .conftest import FakeBaseCase, FakeDriver, FakePureCDP, fake_sb


def test_recognize_all_four_upstream_shapes() -> None:
    sb_uc = fake_sb(SessionKind.SB_BASECASE, uc=True)
    sb_cdp = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=True)
    driver = fake_sb(SessionKind.DRIVER)
    pure_cdp = fake_sb(SessionKind.PURE_CDP)

    assert recognize(sb_uc) is SessionKind.SB_BASECASE
    assert recognize(sb_cdp) is SessionKind.SB_BASECASE
    assert recognize(driver) is SessionKind.DRIVER
    assert recognize(pure_cdp) is SessionKind.PURE_CDP


def test_recognize_rejects_unrelated_and_partial_objects() -> None:
    partial_basecase = types.SimpleNamespace(get_new_driver=lambda: None)
    driver_with_get_new_driver = types.SimpleNamespace(
        get_new_driver=lambda: None,
        is_cdp_mode_active=lambda: False,
        execute_script=lambda _s: None,
    )
    pure_cdp_with_is_cdp_mode_active = types.SimpleNamespace(
        loop=object(),
        page=object(),
        get_page_source=lambda: "",
        solve_captcha=lambda: None,
        is_cdp_mode_active=lambda: True,
    )
    pure_cdp_missing_page = types.SimpleNamespace(
        loop=object(),
        get_page_source=lambda: "",
        solve_captcha=lambda: None,
    )
    non_callable_driver = types.SimpleNamespace(
        is_cdp_mode_active=True,
        execute_script=lambda _s: None,
    )

    for candidate in (
        None,
        object(),
        "not a session",
        {},
        partial_basecase,
        driver_with_get_new_driver,
        pure_cdp_with_is_cdp_mode_active,
        pure_cdp_missing_page,
        non_callable_driver,
    ):
        assert recognize(candidate) is None
        with pytest.raises(TypeError):
            SessionNormalizer(candidate, SessionLockRegistry())


def test_mode_detection_for_all_shapes_and_mid_session_transition() -> None:
    registry = SessionLockRegistry()

    sb_wd = fake_sb(SessionKind.SB_BASECASE, uc=False, cdp=False)
    assert SessionNormalizer(sb_wd, registry).mode is SessionMode.WEBDRIVER

    sb_uc = fake_sb(SessionKind.SB_BASECASE, uc=True, cdp=False)
    assert isinstance(sb_uc, FakeBaseCase)
    normalizer = SessionNormalizer(sb_uc, registry)
    assert normalizer.kind is SessionKind.SB_BASECASE
    assert normalizer.mode is SessionMode.UC

    # Transition mid-session UC -> CDP without rebuilding the normalizer.
    assert sb_uc.driver is not None
    sb_uc.driver.set_mode(uc=True, cdp=True)
    sb_uc.cdp = types.SimpleNamespace()
    assert normalizer.mode is SessionMode.CDP

    # Transition CDP -> WEBDRIVER to confirm nothing is cached.
    sb_uc.driver.set_mode(uc=False, cdp=False)
    sb_uc.cdp = None
    sb_uc.undetectable = False
    assert normalizer.mode is SessionMode.WEBDRIVER

    driver = fake_sb(SessionKind.DRIVER, uc=True, cdp=False)
    assert isinstance(driver, FakeDriver)
    driver_norm = SessionNormalizer(driver, registry)
    assert driver_norm.kind is SessionKind.DRIVER
    assert driver_norm.mode is SessionMode.UC
    driver.set_mode(uc=True, cdp=True)
    assert driver_norm.mode is SessionMode.CDP
    driver.set_mode(uc=False, cdp=False)
    assert driver_norm.mode is SessionMode.WEBDRIVER

    pure = fake_sb(SessionKind.PURE_CDP)
    pure_norm = SessionNormalizer(pure, registry)
    assert pure_norm.kind is SessionKind.PURE_CDP
    assert pure_norm.mode is SessionMode.PURE_CDP


def test_mode_probe_falls_back_when_probe_raises_and_ignores_private_attrs() -> None:
    registry = SessionLockRegistry()

    class NoPrivateDriver(FakeDriver):
        def __getattribute__(self, name: str) -> Any:
            if name.startswith("_is_using_"):
                raise AssertionError(f"Must not read private attribute {name}")
            return super().__getattribute__(name)

    sb = FakeBaseCase(uc=True, cdp=False)
    driver = NoPrivateDriver(uc=True, cdp=False)
    driver.cdp_error = RuntimeError("disconnected")
    sb.driver = driver
    norm = SessionNormalizer(sb, registry)
    assert norm.mode is SessionMode.UC

    # If CDP probe raises but obj.cdp is truthy, fall back to obj.cdp -> CDP.
    sb.cdp = types.SimpleNamespace()
    assert norm.mode is SessionMode.CDP

    # If both driver probes raise and obj.cdp is cleared, fall back to undetectable.
    sb.cdp = None
    driver.uc_error = RuntimeError("disconnected")
    assert norm.mode is SessionMode.UC

    sb.undetectable = False
    assert norm.mode is SessionMode.WEBDRIVER

    # Driver property itself raising should fall back cleanly.
    class BrokenDriverBaseCase:
        @property
        def driver(self) -> object:
            raise RuntimeError("driver gone")

        cdp: Any = None
        undetectable: bool = False

        def get_new_driver(self) -> None:
            return None

        def activate_cdp_mode(self) -> None:
            return None

    broken = BrokenDriverBaseCase()
    assert read_mode(broken, SessionKind.SB_BASECASE) is SessionMode.WEBDRIVER

    # Driver() probes raising should fall back cleanly to WEBDRIVER.
    drv = NoPrivateDriver(uc=False, cdp=False)
    drv.cdp_error = RuntimeError("closed")
    drv.uc_error = RuntimeError("closed")
    assert read_mode(drv, SessionKind.DRIVER) is SessionMode.WEBDRIVER


def test_reentrant_hold_on_same_thread() -> None:
    registry = SessionLockRegistry()
    sb = fake_sb(SessionKind.SB_BASECASE, uc=True)
    norm = SessionNormalizer(sb, registry)

    with norm.hold():
        with norm.hold():
            with norm.hold():
                pass

    # Lock is completely released after exiting nested holds.
    errors: list[BaseException] = []

    def other_thread() -> None:
        try:
            with norm.hold():
                pass
        except BaseException as exc:  # pragma: no cover - assertion path
            errors.append(exc)

    thread = threading.Thread(target=other_thread)
    thread.start()
    thread.join(timeout=5)
    assert not thread.is_alive()
    assert errors == []


def test_second_thread_gets_session_busy_and_releases_on_exit() -> None:
    registry = SessionLockRegistry()
    sb = fake_sb(SessionKind.SB_BASECASE, uc=True)
    norm = SessionNormalizer(sb, registry)

    entered = threading.Event()
    release = threading.Event()
    caught: list[TerminalError] = []
    other_errors: list[BaseException] = []

    def holder() -> None:
        with norm.hold():
            entered.set()
            assert release.wait(timeout=5)

    def contender() -> None:
        try:
            with norm.hold():
                pass
        except TerminalError as exc:
            caught.append(exc)
        except BaseException as exc:  # pragma: no cover - unexpected path
            other_errors.append(exc)

    t1 = threading.Thread(target=holder)
    t1.start()
    assert entered.wait(timeout=5)

    t2 = threading.Thread(target=contender)
    t2.start()
    t2.join(timeout=5)
    assert not t2.is_alive()

    release.set()
    t1.join(timeout=5)
    assert not t1.is_alive()

    assert other_errors == []
    assert len(caught) == 1
    assert caught[0].code == "SV_SESSION_BUSY"

    # After holder exits, another thread can acquire cleanly.
    reacquired = threading.Event()

    def after_release() -> None:
        with norm.hold():
            reacquired.set()

    t3 = threading.Thread(target=after_release)
    t3.start()
    t3.join(timeout=5)
    assert reacquired.is_set()


def test_lock_released_after_exception_inside_hold() -> None:
    registry = SessionLockRegistry()
    sb = fake_sb(SessionKind.DRIVER)
    norm = SessionNormalizer(sb, registry)

    with pytest.raises(RuntimeError, match="boom"):
        with norm.hold():
            with norm.hold():
                raise RuntimeError("boom")

    acquired = threading.Event()

    def worker() -> None:
        with norm.hold():
            acquired.set()

    t = threading.Thread(target=worker)
    t.start()
    t.join(timeout=5)
    assert acquired.is_set()


def test_weakref_entry_removed_after_gc() -> None:
    registry = SessionLockRegistry()
    sb: FakeBaseCase | None = FakeBaseCase(uc=True)
    with registry.hold(sb):
        assert len(registry) == 1

    assert len(registry) == 1
    del sb
    gc.collect()
    assert len(registry) == 0


def test_equal_basecase_objects_get_distinct_locks() -> None:
    class EqualBaseCase(FakeBaseCase):
        def __eq__(self, other: object) -> bool:
            return True

        def __hash__(self) -> int:
            return 42

    sb1 = EqualBaseCase(uc=True)
    sb2 = EqualBaseCase(uc=True)
    assert sb1 == sb2
    assert hash(sb1) == hash(sb2)

    registry = SessionLockRegistry()
    n1 = SessionNormalizer(sb1, registry)
    n2 = SessionNormalizer(sb2, registry)

    t1_entered = threading.Event()
    t2_entered = threading.Event()
    errors: list[BaseException] = []

    def hold_first() -> None:
        try:
            with n1.hold():
                t1_entered.set()
                assert t2_entered.wait(timeout=5)
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)

    def hold_second() -> None:
        try:
            assert t1_entered.wait(timeout=5)
            with n2.hold():
                t2_entered.set()
        except BaseException as exc:  # pragma: no cover
            errors.append(exc)

    t1 = threading.Thread(target=hold_first)
    t2 = threading.Thread(target=hold_second)
    t1.start()
    t2.start()
    t1.join(timeout=5)
    t2.join(timeout=5)

    assert errors == []
    assert t1_entered.is_set()
    assert t2_entered.is_set()
    assert len(registry) == 2


def test_non_weakref_object_uses_caller_owned_fallback_lock() -> None:
    class SlottedPureCDP:
        __slots__ = ("loop", "page", "driver")

        def __init__(self) -> None:
            self.loop = object()
            self.page = object()
            self.driver = object()

        def get_page_source(self) -> str:
            return "<html></html>"

        def solve_captcha(self) -> None:
            return None

    target = SlottedPureCDP()
    registry = SessionLockRegistry()

    with pytest.raises(TypeError, match="weak references"):
        with registry.hold(target):
            pass

    norm = SessionNormalizer(target, registry)
    entered = threading.Event()
    release = threading.Event()
    caught: list[TerminalError] = []

    def holder() -> None:
        with norm.hold():
            with norm.hold():  # Reentrant on same thread
                entered.set()
                assert release.wait(timeout=5)

    def contender() -> None:
        try:
            with norm.hold():
                pass
        except TerminalError as exc:
            caught.append(exc)

    t1 = threading.Thread(target=holder)
    t1.start()
    assert entered.wait(timeout=5)

    t2 = threading.Thread(target=contender)
    t2.start()
    t2.join(timeout=5)

    release.set()
    t1.join(timeout=5)

    assert len(caught) == 1
    assert caught[0].code == "SV_SESSION_BUSY"
    assert len(registry) == 0


def test_normalizer_never_calls_lifecycle_methods() -> None:
    calls: list[str] = []

    def _spy(name: str) -> Any:
        def _inner(*args: Any, **kwargs: Any) -> None:
            calls.append(name)

        return _inner

    class SpyDriver(FakeDriver):
        def quit(self) -> None:
            calls.append("driver.quit")

        def close(self) -> None:
            calls.append("driver.close")

        def stop(self) -> None:
            calls.append("driver.stop")

        def open(self, *_args: Any, **_kwargs: Any) -> None:
            calls.append("driver.open")

        def connect(self) -> None:
            calls.append("driver.connect")

    class SpyBaseCase(FakeBaseCase):
        def __init__(self, *, uc: bool, cdp: bool) -> None:
            super().__init__(uc=uc, cdp=cdp)
            self.driver = SpyDriver(uc=uc, cdp=cdp)

        def get_new_driver(self, *args: Any, **kwargs: Any) -> Any:
            calls.append("get_new_driver")
            return self.driver

        def quit(self) -> None:
            calls.append("quit")

        def close(self) -> None:
            calls.append("close")

        def open(self, *_args: Any, **_kwargs: Any) -> None:
            calls.append("open")

        def connect(self) -> None:
            calls.append("connect")

    class SpyPureCDP(FakePureCDP):
        def quit(self) -> None:
            calls.append("quit")

        def close(self) -> None:
            calls.append("close")

        def open(self, *_args: Any, **_kwargs: Any) -> None:
            calls.append("open")

        def connect(self) -> None:
            calls.append("connect")

    spy_driver = SpyDriver(uc=True)
    for name in ("quit", "close", "open", "connect"):
        setattr(spy_driver, name, _spy(f"driver.{name}"))

    registry = SessionLockRegistry()
    sessions: list[object] = [
        SpyBaseCase(uc=True, cdp=False),
        SpyBaseCase(uc=True, cdp=True),
        spy_driver,
        SpyPureCDP(),
    ]
    for session in sessions:
        norm = SessionNormalizer(session, registry)
        _ = norm.kind
        _ = norm.mode
        with norm.hold():
            _ = norm.mode

    assert calls == []
