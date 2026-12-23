"""Tests verifying socket guard follows the central DEFAULT_DENY switch."""

from __future__ import annotations

import socket

import pytest
from conftest import NetworkBlockedError

from stealth_verify.core import policy as policy_mod


def test_default_deny_false_does_not_block_outbound_lookup() -> None:
    assert policy_mod.DEFAULT_DENY is False
    # Should reach OS DNS resolver instead of raising NetworkBlockedError.
    with pytest.raises(socket.gaierror):
        socket.getaddrinfo("nonexistent.invalid", 80)


def test_connect_blocks_external_ipv4_when_default_deny_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        with pytest.raises(NetworkBlockedError, match=r"192\.0\.2\.1"):
            sock.connect(("192.0.2.1", 80))


def test_connect_ex_blocks_external_ipv4_when_default_deny_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        with pytest.raises(NetworkBlockedError, match=r"192\.0\.2\.1"):
            sock.connect_ex(("192.0.2.1", 80))


def test_create_connection_blocks_external_ipv4_when_default_deny_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    with pytest.raises(NetworkBlockedError, match=r"192\.0\.2\.1"):
        socket.create_connection(("192.0.2.1", 80), timeout=1)


def test_getaddrinfo_blocks_external_host_when_default_deny_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    with pytest.raises(NetworkBlockedError, match=r"example\.invalid"):
        socket.getaddrinfo("example.invalid", 80)


def test_localhost_connection_allowed_even_when_default_deny_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        port = server.getsockname()[1]

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
            client.connect(("127.0.0.1", port))
            conn, _addr = server.accept()
            with conn:
                client.sendall(b"ping")
                assert conn.recv(4) == b"ping"
