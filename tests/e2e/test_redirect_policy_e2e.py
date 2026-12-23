"""Headless E2E tests for cross-domain redirect blocking and DebugPolicy artifacts."""

from __future__ import annotations

import io
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fixtures.server import FixtureServer
from PIL import Image

from stealth_verify import (
    AuditRecord,
    Budget,
    CallbackAuditSink,
    DebugPolicy,
    Policy,
    Settings,
    Status,
    StealthVerifier,
)
from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter

from .conftest import wait_until

pytestmark = pytest.mark.e2e


def _noop_sleep(_delay: float) -> None:
    return None


@contextmanager
def _restore_sb_config() -> Iterator[None]:
    from seleniumbase import config as sb_config

    saved = dict(sb_config.__dict__)
    try:
        yield
    finally:
        for key in list(sb_config.__dict__):
            if key not in saved:
                delattr(sb_config, key)
        for key, value in saved.items():
            if sb_config.__dict__.get(key) is not value:
                setattr(sb_config, key, value)


def test_cross_domain_redirect_blocked_and_debug_artifacts_e2e(
    fixture_server: FixtureServer,
) -> None:
    from seleniumbase import sb_cdp

    redirect_url = f"{fixture_server.base_url}/redirect-turnstile"
    form_url = (
        f"{fixture_server.base_url}/adapter/form_image/index.html?token=secret_q#frag"
    )
    settings = Settings(
        budget=Budget(max_attempts=2, max_total_seconds=60.0),
        backoff_base_seconds=0.0,
        backoff_max_seconds=0.0,
    )

    with _restore_sb_config():
        cdp = sb_cdp.Chrome(redirect_url, headless=True)
        try:
            adapter = SeleniumBaseAdapter(cdp)
            wait_until(
                lambda: adapter.snapshot().domain == "localhost",
                description="redirect snapshot domain == 'localhost'",
            )

            from stealth_verify.core import policy as policy_mod

            records: list[AuditRecord] = []
            redirect_verifier = StealthVerifier(
                settings=settings,
                policy=Policy(
                    allowed_domains=("127.0.0.1",),
                    plugins={"turnstile": True},
                ),
                audit_sinks=(CallbackAuditSink(records.append),),
                sleep=_noop_sleep,
            )
            with pytest.MonkeyPatch.context() as mp:
                mp.setattr(policy_mod, "DEFAULT_DENY", True)
                blocked = redirect_verifier.verify(cdp)
            assert blocked.status is Status.BLOCKED
            assert blocked.error_code == "SV_POLICY_DOMAIN"
            assert blocked.attempts == 0
            assert len(records) == 1
            assert records[0].domain == "localhost"
            assert records[0].policy_decision == "denied"
            assert cdp.get_text("#result").strip() == ""
            assert cdp.is_element_present("#synthetic-box")

            # DebugPolicy disabled (default) -> debug_artifacts is None.
            cdp.open(form_url)
            wait_until(
                lambda: adapter.snapshot().domain == "127.0.0.1",
                description="form page loaded on 127.0.0.1",
            )
            adapter.type_text("#answer", "4")

            no_debug_verifier = StealthVerifier(
                settings=settings,
                policy=Policy(
                    allowed_domains=("127.0.0.1",),
                    debug_artifacts=DebugPolicy(enabled=False),
                ),
                sleep=_noop_sleep,
            )
            res_no_debug = no_debug_verifier.verify(cdp)
            assert res_no_debug.debug_artifacts is None

            # DebugPolicy enabled with redact=True -> masked PNG & sanitized URL.
            debug_verifier = StealthVerifier(
                settings=settings,
                policy=Policy(
                    allowed_domains=("127.0.0.1",),
                    debug_artifacts=DebugPolicy(
                        enabled=True, max_bytes=200_000, redact=True
                    ),
                ),
                sleep=_noop_sleep,
            )
            res_debug = debug_verifier.verify(cdp)
            artifact = res_debug.debug_artifacts
            assert artifact is not None
            assert artifact.redacted is True
            assert artifact.url is not None
            assert "secret_q" not in artifact.url
            assert "?" not in artifact.url
            assert "#" not in artifact.url
            assert artifact.masked_regions >= 1
            assert artifact.screenshot_png is not None
            assert 0 < artifact.size_bytes == len(artifact.screenshot_png) <= 200_000
            with Image.open(io.BytesIO(artifact.screenshot_png)) as img:
                assert img.format == "PNG"
                colors = img.convert("RGB").getcolors(maxcolors=img.width * img.height)
                assert colors is not None
                assert any(rgb == (0, 0, 0) for _, rgb in colors)
        finally:
            cdp.quit()
