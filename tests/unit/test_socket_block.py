"""Tests verifying the socket block denies outbound traffic and allows localhost."""

from __future__ import annotations

import socket

import pytest
from conftest import NetworkBlockedError


def test_connect_blocks_external_ipv4() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        with pytest.raises(NetworkBlockedError, match=r"192\.0\.2\.1"):
            sock.connect(("192.0.2.1", 80))


def test_connect_ex_blocks_external_ipv4() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        with pytest.raises(NetworkBlockedError, match=r"192\.0\.2\.1"):
            sock.connect_ex(("192.0.2.1", 80))


def test_create_connection_blocks_external_ipv4() -> None:
    with pytest.raises(NetworkBlockedError, match=r"192\.0\.2\.1"):
        socket.create_connection(("192.0.2.1", 80), timeout=1)


def test_getaddrinfo_blocks_external_host() -> None:
    with pytest.raises(NetworkBlockedError, match=r"example\.invalid"):
        socket.getaddrinfo("example.invalid", 80)


def test_localhost_connection_allowed() -> None:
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
