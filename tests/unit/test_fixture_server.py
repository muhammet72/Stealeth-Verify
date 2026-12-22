"""Unit tests for the local loopback fixture HTTP server."""

from __future__ import annotations

import json
from collections.abc import Iterator
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

import pytest
from fixtures.generate import PAGES_ROOT
from fixtures.server import FixtureServer, start_fixture_server


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(  # type: ignore[override]
        self, req: object, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> None:
        return None


@pytest.fixture
def local_server() -> Iterator[FixtureServer]:
    httpd, info, thread = start_fixture_server()
    try:
        yield info
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_serves_static_fixture_pages(local_server: FixtureServer) -> None:
    assert urlsplit(local_server.base_url).hostname == "127.0.0.1"
    assert urlsplit(local_server.alt_base_url).hostname == "localhost"

    with urlopen(
        f"{local_server.base_url}/adapter/form_image/index.html", timeout=5
    ) as resp:
        assert resp.status == 200
        body = resp.read().decode("utf-8")
        assert 'id="challenge"' in body

    with urlopen(
        f"{local_server.base_url}/adapter/no_challenge/index.html", timeout=5
    ) as resp:
        assert resp.status == 200
        assert "No Challenge Page" in resp.read().decode("utf-8")

    with urlopen(
        f"{local_server.base_url}/adapter/iframe/index.html", timeout=5
    ) as resp:
        assert resp.status == 200
        assert 'name="helper-frame"' in resp.read().decode("utf-8")


def test_submit_validates_answer_and_respects_fail_query(
    local_server: FixtureServer,
) -> None:
    meta = json.loads(
        (PAGES_ROOT / "adapter" / "form_image" / "meta.json").read_text(
            encoding="utf-8"
        )
    )
    expected = str(meta["fields"]["answer"]["value"])

    def post(path: str, answer: str) -> dict[str, object]:
        data = urlencode({"answer": answer}).encode("utf-8")
        req = Request(
            f"{local_server.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            return json.loads(resp.read().decode("utf-8"))

    assert post("/submit", expected) == {"ok": True}
    assert post("/submit", "wrong") == {"ok": False}
    assert post("/submit?fail=1", expected) == {"ok": False}


def test_redirect_points_to_localhost_same_port(local_server: FixtureServer) -> None:
    opener = build_opener(_NoRedirectHandler())
    with pytest.raises(HTTPError) as exc_info:
        opener.open(f"{local_server.base_url}/redirect", timeout=5)
    exc = exc_info.value
    assert exc.code == 302
    location = exc.headers.get("Location")
    assert location is not None
    parsed = urlsplit(location)
    assert parsed.hostname == "localhost"
    assert parsed.port == local_server.port
    assert parsed.path == "/adapter/no_challenge/index.html"
