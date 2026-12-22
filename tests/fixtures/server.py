"""Local loopback HTTP fixture server for adapter and E2E tests.

Binds strictly to ``127.0.0.1:0`` in a daemon thread and serves synthetic
pages from ``tests/fixtures/pages/``. No external network access is performed.
"""

from __future__ import annotations

import json
import re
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
_CASE_SUBMIT_RE = re.compile(r"^/submit/([a-z0-9_]+)/([a-z0-9_]+)$")


@dataclass(frozen=True)
class FixtureServer:
    """Running loopback fixture server coordinates."""

    base_url: str
    alt_base_url: str
    port: int


def _expected_answer() -> str:
    data: dict[str, Any] = json.loads(FORM_META_PATH.read_text(encoding="utf-8"))
    return str(data["fields"]["answer"]["value"])


def _load_case_fields(
    plugin: str, case: str
) -> dict[str, tuple[str, int | None]] | None:
    """Load expected field values and optional int tolerance from ``meta.json``."""
    pages_root = PAGES_ROOT.resolve()
    meta_path = (pages_root / plugin / case / "meta.json").resolve()
    if not meta_path.is_relative_to(pages_root) or not meta_path.is_file():
        return None
    data: dict[str, Any] = json.loads(meta_path.read_text(encoding="utf-8"))
    fields = data.get("fields")
    if not isinstance(fields, dict) or not fields:
        return None
    expected: dict[str, tuple[str, int | None]] = {}
    for field_id, spec in fields.items():
        if not isinstance(field_id, str) or not isinstance(spec, dict):
            return None
        if "value" not in spec:
            return None
        raw_tol = spec.get("tolerance")
        tol: int | None = None
        if raw_tol is not None:
            if isinstance(raw_tol, bool) or not isinstance(raw_tol, int) or raw_tol < 0:
                return None
            tol = raw_tol
        expected[field_id] = (str(spec["value"]), tol)
    return expected


def _field_matches(submitted: str, expected_val: str, tolerance: int | None) -> bool:
    if tolerance is None:
        return submitted == expected_val
    try:
        return abs(int(submitted) - int(expected_val)) <= tolerance
    except ValueError:
        return False


class _FixtureHandler(SimpleHTTPRequestHandler):
    """Serves static fixture files plus submit and redirect routes."""

    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".wav": "audio/wav",
    }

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
        if parsed.path == "/redirect-turnstile":
            port = self.server.server_address[1]
            target = f"http://localhost:{port}/turnstile/challenge/index.html"
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", target)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        super().do_GET()

    def _read_form_body(self) -> dict[str, list[str]] | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_error(HTTPStatus.BAD_REQUEST)
            return None
        if length < 0 or length > _MAX_SUBMIT_BYTES:
            self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return None
        raw_body = self.rfile.read(length).decode("utf-8", errors="replace")
        return parse_qs(raw_body)

    def _send_see_other(self, location: str) -> None:
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self) -> None:
        parsed = urlsplit(self.path)
        query = parse_qs(parsed.query)
        force_fail = query.get("fail") == ["1"]

        if parsed.path == "/submit":
            form = self._read_form_body()
            if form is None:
                return
            submitted = form.get("answer", [""])[0].strip()
            ok = (not force_fail) and submitted == _expected_answer()

            payload = json.dumps({"ok": ok}).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        match = _CASE_SUBMIT_RE.match(parsed.path)
        if match is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        plugin, case = match.group(1), match.group(2)
        expected_fields = _load_case_fields(plugin, case)
        if expected_fields is None:
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        form = self._read_form_body()
        if form is None:
            return
        ok = (not force_fail) and all(
            _field_matches(form.get(field_id, [""])[0].strip(), expected_val, tolerance)
            for field_id, (expected_val, tolerance) in expected_fields.items()
        )
        if ok:
            self._send_see_other(f"/{plugin}/{case}/done.html")
            return
        suffix = "&fail=1" if force_fail else ""
        self._send_see_other(f"/{plugin}/{case}/index.html?error=1{suffix}")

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
