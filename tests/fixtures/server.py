"""Local loopback HTTP fixture server for adapter and E2E tests.

Binds strictly to ``127.0.0.1:0`` in a daemon thread and serves synthetic
pages from ``tests/fixtures/pages/``. No external network access is performed.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

PAGES_ROOT = Path(__file__).resolve().parent / "pages"
FORM_META_PATH = PAGES_ROOT / "adapter" / "form_image" / "meta.json"
_MAX_SUBMIT_BYTES = 4096


@dataclass(frozen=True)
class FixtureServer:
    """Running loopback fixture server coordinates."""

    base_url: str
    alt_base_url: str
    port: int


def _expected_answer() -> str:
    data: dict[str, Any] = json.loads(FORM_META_PATH.read_text(encoding="utf-8"))
    return str(data["fields"]["answer"]["value"])


class _FixtureHandler(SimpleHTTPRequestHandler):
    """Serves static fixture files plus ``/submit`` and ``/redirect``."""

    def do_GET(self) -> None:
        parsed = urlsplit(self.path)
        if parsed.path == "/redirect":
            port = self.server.server_address[1]
            target = f"http://localhost:{port}/adapter/no_challenge/index.html"
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", target)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        super().do_GET()

    def do_POST(self) -> None:
        parsed = urlsplit(self.path)
        if parsed.path != "/submit":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        query = parse_qs(parsed.query)
        force_fail = query.get("fail") == ["1"]

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(HTTPStatus.BAD_REQUEST)
            return
        if length < 0 or length > _MAX_SUBMIT_BYTES:
            self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return

        raw_body = self.rfile.read(length).decode("utf-8", errors="replace")
        form = parse_qs(raw_body)
        submitted = form.get("answer", [""])[0].strip()
        ok = (not force_fail) and submitted == _expected_answer()

        payload = json.dumps({"ok": ok}).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def start_fixture_server() -> tuple[
    ThreadingHTTPServer, FixtureServer, threading.Thread
]:
    """Start a ``ThreadingHTTPServer`` bound to ``127.0.0.1:0``."""
    handler = partial(_FixtureHandler, directory=str(PAGES_ROOT))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    info = FixtureServer(
        base_url=f"http://127.0.0.1:{port}",
        alt_base_url=f"http://localhost:{port}",
        port=port,
    )
    return httpd, info, thread


@pytest.fixture
def fixture_server() -> Iterator[FixtureServer]:
    """Yield a local loopback ``FixtureServer`` and shut it down on teardown."""
    httpd, info, thread = start_fixture_server()
    try:
        yield info
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)
