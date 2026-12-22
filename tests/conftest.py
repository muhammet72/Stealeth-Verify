"""Shared pytest configuration and outbound network guard for tests."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable
from typing import Any

import pytest

_LOOPBACK_V4 = ipaddress.IPv4Network("127.0.0.0/8")
_LOOPBACK_V6 = ipaddress.IPv6Address("::1")
_AF_UNIX: int | None = getattr(socket, "AF_UNIX", None)


class NetworkBlockedError(RuntimeError):
    """Raised when a test attempts outbound network access."""


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register project-specific pytest CLI options."""
    parser.addoption(
        "--update-snapshot",
        action="store_true",
        default=False,
        help=(
            "Update tests/compatibility/sb_api_snapshot.json "
            "from installed SeleniumBase."
        ),
    )


@pytest.fixture
def update_snapshot(request: pytest.FixtureRequest) -> bool:
    """Return True when ``--update-snapshot`` was passed to pytest."""
    return bool(request.config.getoption("--update-snapshot"))


def _is_allowed_host(host: object) -> bool:
    if isinstance(host, (bytes, bytearray)):
        host = host.decode("ascii", errors="replace")
    if not isinstance(host, str):
        return False
    if host.lower() == "localhost":
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv4Address):
        return addr in _LOOPBACK_V4
    return addr == _LOOPBACK_V6


def _extract_host(address: object) -> object:
    if isinstance(address, tuple) and address:
        return address[0]
    return address


def _raise_blocked(host: object) -> None:
    raise NetworkBlockedError(f"Outbound network access blocked for host: {host!r}")


@pytest.fixture(autouse=True)
def block_outbound_network(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Block non-localhost outbound sockets except for canary and live tests."""
    if request.node.get_closest_marker("canary") or request.node.get_closest_marker(
        "live"
    ):
        return

    real_connect: Callable[..., Any] = socket.socket.connect
    real_connect_ex: Callable[..., Any] = socket.socket.connect_ex
    real_create_connection: Callable[..., Any] = socket.create_connection
    real_getaddrinfo: Callable[..., Any] = socket.getaddrinfo

    def guarded_connect(self: socket.socket, address: Any) -> Any:
        if _AF_UNIX is not None and self.family == _AF_UNIX:
            return real_connect(self, address)
        host = _extract_host(address)
        if not _is_allowed_host(host):
            _raise_blocked(host)
        return real_connect(self, address)

    def guarded_connect_ex(self: socket.socket, address: Any) -> Any:
        if _AF_UNIX is not None and self.family == _AF_UNIX:
            return real_connect_ex(self, address)
        host = _extract_host(address)
        if not _is_allowed_host(host):
            _raise_blocked(host)
        return real_connect_ex(self, address)

    def guarded_create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
        host = _extract_host(address)
        if not _is_allowed_host(host):
            _raise_blocked(host)
        return real_create_connection(address, *args, **kwargs)

    def guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        family = args[1] if len(args) > 1 else kwargs.get("family", 0)
        if _AF_UNIX is not None and family == _AF_UNIX:
            return real_getaddrinfo(host, *args, **kwargs)
        if not _is_allowed_host(host):
            _raise_blocked(host)
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
    monkeypatch.setattr(socket, "create_connection", guarded_create_connection)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)
