"""Nightly CI canary tests for Cloudflare Turnstile test sitekeys.

Never run locally; nightly CI only (excluded by default pytest addopts).

SeleniumBase reference citations (v4.60.4):
- ``.reference/seleniumbase/seleniumbase/core/sb_cdp.py``:
  - ``CDPMethods.evaluate`` (L1463-L1472) for reading live input ``.value``.
  - ``CDPMethods.get_text`` (L1709-L1712) for reading ``#result`` text.
  - ``CDPMethods.quit`` (L2480-L2494) for closing pure-CDP Chrome sessions.
  - ``CDPMethods.solve_captcha`` (L2742-L2743) calling
    ``__click_captcha(use_cdp=True)`` (L2753-L2780).
  - ``CDPMethods.wait_for_text`` (L3267-L3301) for bounded text waits.
  - ``CDPMethods.wait_for_element_present`` (L3324) for waiting on the widget div.
  - ``Chrome(CDPMethods)`` (L4052-L4089) delegating startup to
    ``cdp_util.start_sync``.
- ``.reference/seleniumbase/seleniumbase/undetected/cdp_driver/cdp_util.py``:
  - ``start_sync`` (L817) used by ``sb_cdp.Chrome``.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.contracts import Capability

pytestmark = pytest.mark.canary

SITEKEY_PASS = "1x00000000000000000000AA"
SITEKEY_BLOCK = "2x00000000000000000000AB"
SITEKEY_INTERACTIVE = "3x00000000000000000000FF"
ALLOWED_SITEKEYS: frozenset[str] = frozenset(
    {SITEKEY_PASS, SITEKEY_BLOCK, SITEKEY_INTERACTIVE}
)

WAIT_TIMEOUT_SECONDS = 30


def _render_page(sitekey: str) -> bytes:
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Turnstile Canary</title>
  <script
    src="https://challenges.cloudflare.com/turnstile/v0/api.js"
    async
    defer
  ></script>
</head>
<body>
  <div class="cf-turnstile"
       data-sitekey="{sitekey}"
       data-callback="svOk"
       data-error-callback="svErr"></div>
  <p id="result"></p>
  <script>
    function svOk() {{
      document.getElementById("result").textContent = "ok";
    }}
    function svErr() {{
      document.getElementById("result").textContent = "error";
    }}
  </script>
</body>
</html>
"""
    return html.encode("utf-8")


class _TurnstileCanaryHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        prefix = "/turnstile/"
        if not self.path.startswith(prefix):
            self.send_error(404)
            return
        sitekey = self.path[len(prefix) :]
        if sitekey not in ALLOWED_SITEKEYS:
            self.send_error(404)
            return
        body = _render_page(sitekey)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return None


@pytest.fixture(scope="module")
def canary_base_url() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _TurnstileCanaryHandler)
    host, port = server.server_address[:2]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_turnstile_always_pass(canary_base_url: str) -> None:
    from seleniumbase import sb_cdp

    cdp = sb_cdp.Chrome(
        f"{canary_base_url}/turnstile/{SITEKEY_PASS}",
        headless=True,
    )
    try:
        # sb_cdp.py L3267-L3301: wait_for_text
        cdp.wait_for_text("ok", selector="#result", timeout=WAIT_TIMEOUT_SECONDS)
        assert cdp.get_text("#result").strip() == "ok"
        # sb_cdp.py L1463-L1472: evaluate
        token = cdp.evaluate(
            "(() => {"
            " const el = document.querySelector('[name=\"cf-turnstile-response\"]');"
            " return el ? el.value : '';"
            " })()"
        )
        assert isinstance(token, str) and token.strip() != ""
    finally:
        cdp.quit()


def test_turnstile_forced_interaction(canary_base_url: str) -> None:
    from seleniumbase import sb_cdp

    cdp = sb_cdp.Chrome(
        f"{canary_base_url}/turnstile/{SITEKEY_INTERACTIVE}",
        headless=True,
    )
    try:
        # sb_cdp.py L3324: wait_for_element_present
        cdp.wait_for_element_present(
            '[class="cf-turnstile"]',
            timeout=WAIT_TIMEOUT_SECONDS,
        )
        adapter = SeleniumBaseAdapter(cdp)
        cap = Capability("captcha.auto")
        assert cap in adapter.capabilities()
        # sb_cdp.py L2742-L2743, L2753-L2780: solve_captcha -> __click_captcha
        adapter.run(cap)
        # sb_cdp.py L3267-L3301: wait_for_text
        cdp.wait_for_text("ok", selector="#result", timeout=WAIT_TIMEOUT_SECONDS)
        assert cdp.get_text("#result").strip() == "ok"
    finally:
        cdp.quit()


def test_turnstile_always_block(canary_base_url: str) -> None:
    from seleniumbase import sb_cdp

    cdp = sb_cdp.Chrome(
        f"{canary_base_url}/turnstile/{SITEKEY_BLOCK}",
        headless=True,
    )
    try:
        # sb_cdp.py L3267-L3301: wait_for_text
        cdp.wait_for_text("error", selector="#result", timeout=WAIT_TIMEOUT_SECONDS)
        result_text = cdp.get_text("#result").strip()
        assert result_text == "error"
        assert result_text != "ok"
    finally:
        cdp.quit()
