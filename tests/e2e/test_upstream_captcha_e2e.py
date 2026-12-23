"""Headless loopback E2E tests for UpstreamCaptchaPlugin on synthetic fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fixtures.server import FixtureServer

from stealth_verify import (
    ChallengeType,
    Policy,
    SessionMode,
    Status,
    StealthVerifier,
)
from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter
from stealth_verify.contracts import SolveContext
from stealth_verify.plugins.turnstile import SOLVE_CHAIN
from stealth_verify.plugins.upstream_captcha import UpstreamCaptchaPlugin

pytestmark = pytest.mark.e2e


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


_TOKEN_CASES: tuple[tuple[str, ChallengeType, str, str], ...] = (
    (
        "recaptcha",
        ChallengeType.RECAPTCHA,
        "#g-recaptcha-response",
        "synthetic-recaptcha-ok",
    ),
    (
        "hcaptcha",
        ChallengeType.HCAPTCHA,
        "#h-captcha-response",
        "synthetic-hcaptcha-ok",
    ),
    (
        "friendly_captcha",
        ChallengeType.FRIENDLY_CAPTCHA,
        "#frc-captcha-solution",
        "synthetic-frc-ok",
    ),
)


def test_upstream_captcha_e2e_flows(fixture_server: FixtureServer) -> None:
    from seleniumbase import SB

    plugin = UpstreamCaptchaPlugin()
    verifier = StealthVerifier(
        policy=Policy(allowed_domains=("127.0.0.1",)),
        audit_sinks=(),
    )

    with _restore_sb_config(), SB(headless=True) as sb:
        adapter = SeleniumBaseAdapter(sb)
        assert adapter.mode is SessionMode.WEBDRIVER
        assert set(SOLVE_CHAIN).isdisjoint(adapter.capabilities())

        # Token-based providers: detect, verify False->True via real snapshots,
        # and assert UNSUPPORTED / SV_CAP_MISSING without invoking any GUI/CDP solve.
        for case, expected_type, token_selector, raw_token in _TOKEN_CASES:
            url = f"{fixture_server.base_url}/upstream_captcha/{case}/index.html"
            sb.open(url)
            pre_snap = adapter.snapshot()
            det = plugin.detect(pre_snap, None)
            assert det is not None, f"Expected detection for {case}"
            assert det.plugin == "upstream_captcha"
            assert det.challenge_type is expected_type
            assert det.confidence == 0.9
            assert det.iframe_selector is not None

            pre_ctx = SolveContext(adapter=adapter, snapshot=pre_snap, attempt=1)
            assert plugin.verify(pre_ctx, det) is False

            sb.click("#simulateClear")
            assert sb.get_text("#result").strip() == "ok"
            post_snap = adapter.snapshot()
            token_fields = [f for f in post_snap.inputs if f.selector == token_selector]
            assert token_fields
            assert token_fields[0].filled is True
            assert raw_token not in post_snap.model_dump_json()

            post_ctx = SolveContext(adapter=adapter, snapshot=post_snap, attempt=1)
            assert plugin.verify(post_ctx, det) is True

            sb.open(url)
            result = verifier.verify(sb)
            assert result.status is Status.UNSUPPORTED
            assert result.error_code == "SV_CAP_MISSING"
            assert result.plugin == "upstream_captcha"
            assert result.challenge_type is expected_type

        # DataDome: UpstreamCaptchaPlugin matches strictly by iframe.src_domain
        # ("captcha-delivery.com"). Local fixtures contain no external URLs or "http",
        # so the raw snapshot must NOT false-positive on title/data-* alone. Applying
        # the simulated src_domain onto the real captured iframe verifies detection
        # and iframe-removal verification against a fresh real post-clearance snapshot.
        dd_url = f"{fixture_server.base_url}/upstream_captcha/datadome/index.html"
        sb.open(dd_url)
        dd_raw_snap = adapter.snapshot()
        assert dd_raw_snap.iframes
        assert dd_raw_snap.iframes[0].src_domain is None
        assert dd_raw_snap.iframes[0].title == "DataDome"
        assert "data-datadome-cid" in dd_raw_snap.iframes[0].data_attrs
        assert plugin.detect(dd_raw_snap, None) is None

        dd_sim_snap = dd_raw_snap.model_copy(
            update={
                "iframes": (
                    dd_raw_snap.iframes[0].model_copy(
                        update={"src_domain": "geo.captcha-delivery.com"}
                    ),
                    *dd_raw_snap.iframes[1:],
                )
            }
        )
        dd_det = plugin.detect(dd_sim_snap, None)
        assert dd_det is not None
        assert dd_det.challenge_type is ChallengeType.DATADOME
        assert dd_det.confidence == 0.95
        assert dd_det.iframe_selector == 'iframe[id="ddFrame"]'

        dd_pre_ctx = SolveContext(adapter=adapter, snapshot=dd_sim_snap, attempt=1)
        assert plugin.verify(dd_pre_ctx, dd_det) is False

        sb.click("#simulateClear")
        assert sb.get_text("#result").strip() == "ok"
        dd_post_snap = adapter.snapshot()
        dd_post_ctx = SolveContext(adapter=adapter, snapshot=dd_post_snap, attempt=1)
        assert plugin.verify(dd_post_ctx, dd_det) is True

        # FunCaptcha (F1): detected, UNSUPPORTED / SV_CAP_MISSING, verify always False.
        fc_url = f"{fixture_server.base_url}/upstream_captcha/funcaptcha/index.html"
        sb.open(fc_url)
        fc_snap = adapter.snapshot()
        fc_det = plugin.detect(fc_snap, None)
        assert fc_det is not None
        assert fc_det.challenge_type is ChallengeType.FUNCAPTCHA
        assert fc_det.confidence == 0.9

        fc_result = verifier.verify(sb)
        assert fc_result.status is Status.UNSUPPORTED
        assert fc_result.error_code == "SV_CAP_MISSING"
        assert fc_result.plugin == "upstream_captcha"
        assert fc_result.challenge_type is ChallengeType.FUNCAPTCHA

        sb.click("#simulateClear")
        assert sb.get_text("#result").strip() == "ok"
        fc_post_snap = adapter.snapshot()
        fc_post_ctx = SolveContext(adapter=adapter, snapshot=fc_post_snap, attempt=1)
        assert plugin.verify(fc_post_ctx, fc_det) is False
