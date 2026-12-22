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


def test_case_submit_validates_meta_redirects_and_rejects_invalid_paths(
    local_server: FixtureServer,
) -> None:
    meta = json.loads(
        (PAGES_ROOT / "visual_qa" / "color_plus_number" / "meta.json").read_text(
            encoding="utf-8"
        )
    )
    expected = str(meta["fields"]["captchaInput"]["value"])
    opener = build_opener(_NoRedirectHandler())

    def post(path: str, payload: dict[str, str]) -> HTTPError:
        data = urlencode(payload).encode("utf-8")
        req = Request(
            f"{local_server.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with pytest.raises(HTTPError) as exc_info:
            opener.open(req, timeout=5)
        return exc_info.value

    ok_resp = post(
        "/submit/visual_qa/color_plus_number",
        {"captchaInput": expected},
    )
    assert ok_resp.code == 303
    assert ok_resp.headers.get("Location") == "/visual_qa/color_plus_number/done.html"

    wrong_resp = post(
        "/submit/visual_qa/color_plus_number",
        {"captchaInput": "wrong"},
    )
    assert wrong_resp.code == 303
    assert (
        wrong_resp.headers.get("Location")
        == "/visual_qa/color_plus_number/index.html?error=1"
    )

    fail_resp = post(
        "/submit/visual_qa/color_plus_number?fail=1",
        {"captchaInput": expected},
    )
    assert fail_resp.code == 303
    assert (
        fail_resp.headers.get("Location")
        == "/visual_qa/color_plus_number/index.html?error=1&fail=1"
    )

    unknown_resp = post("/submit/visual_qa/does_not_exist", {"captchaInput": expected})
    assert unknown_resp.code == 404

    no_fields_resp = post("/submit/adapter/no_challenge", {"captchaInput": expected})
    assert no_fields_resp.code == 404

    for bad_path in (
        "/submit/../adapter/form_image",
        "/submit/visual_qa/..%2Fform_image",
        "/submit/VISUAL_QA/color_plus_number",
        "/submit/visual_qa/color_plus_number/extra",
    ):
        bad_resp = post(bad_path, {"captchaInput": expected})
        assert bad_resp.code == 404


def test_grid_slider_and_audio_routes(local_server: FixtureServer) -> None:
    opener = build_opener(_NoRedirectHandler())

    def post(path: str, payload: dict[str, str]) -> HTTPError:
        data = urlencode(payload).encode("utf-8")
        req = Request(
            f"{local_server.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with pytest.raises(HTTPError) as exc_info:
            opener.open(req, timeout=5)
        return exc_info.value

    # Same-origin audio asset serves audio/wav matching committed fixture bytes.
    with urlopen(
        f"{local_server.base_url}/audio/challenge/challenge.wav", timeout=5
    ) as resp:
        assert resp.status == 200
        assert resp.headers.get_content_type() == "audio/wav"
        assert (
            resp.read()
            == (PAGES_ROOT / "audio" / "challenge" / "challenge.wav").read_bytes()
        )

    grid_meta = json.loads(
        (PAGES_ROOT / "grid" / "challenge" / "meta.json").read_text(encoding="utf-8")
    )
    grid_val = str(grid_meta["fields"]["tiles"]["value"])
    assert (
        post("/submit/grid/challenge", {"tiles": grid_val}).headers.get("Location")
        == "/grid/challenge/done.html"
    )
    assert (
        post("/submit/grid/challenge", {"tiles": "2,3"}).headers.get("Location")
        == "/grid/challenge/index.html?error=1"
    )

    slider_meta = json.loads(
        (PAGES_ROOT / "slider" / "challenge" / "meta.json").read_text(encoding="utf-8")
    )
    slider_val = str(slider_meta["fields"]["offset"]["value"])
    assert (
        post("/submit/slider/challenge", {"offset": slider_val}).headers.get("Location")
        == "/slider/challenge/done.html"
    )
    assert (
        post(
            "/submit/slider/challenge", {"offset": str(int(slider_val) + 3)}
        ).headers.get("Location")
        == "/slider/challenge/done.html"
    )
    assert (
        post("/submit/slider/challenge", {"offset": "20"}).headers.get("Location")
        == "/slider/challenge/index.html?error=1"
    )

    audio_meta = json.loads(
        (PAGES_ROOT / "audio" / "challenge" / "meta.json").read_text(encoding="utf-8")
    )
    audio_val = str(audio_meta["fields"]["audioInput"]["value"])
    assert (
        post("/submit/audio/challenge", {"audioInput": audio_val}).headers.get(
            "Location"
        )
        == "/audio/challenge/done.html"
    )
    assert (
        post("/submit/audio/challenge", {"audioInput": "9999"}).headers.get("Location")
        == "/audio/challenge/index.html?error=1"
    )
