"""Headless E2E tests for TurnstilePlugin on synthetic local widgets only."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fixtures.server import FixtureServer

from stealth_verify import (
    Budget,
    Capability,
    Policy,
    SessionMode,
    Settings,
    Status,
    StealthVerifier,
)
from stealth_verify.adapters.seleniumbase import SeleniumBaseAdapter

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


def _enabled_policy() -> Policy:
    return Policy(
        allowed_domains=("127.0.0.1",),
        plugins={"turnstile": True},
    )


def _settings(max_attempts: int = 2) -> Settings:
    return Settings(
        budget=Budget(max_attempts=max_attempts, max_total_seconds=60.0),
        backoff_base_seconds=0.0,
        backoff_max_seconds=0.0,
    )


def test_turnstile_e2e_flows(fixture_server: FixtureServer) -> None:
    from seleniumbase import sb_cdp

    challenge_url = f"{fixture_server.base_url}/turnstile/challenge/index.html"
    embedded_url = f"{fixture_server.base_url}/turnstile/embedded/index.html"
    pending_url = f"{fixture_server.base_url}/turnstile/pending/index.html"
    no_challenge_url = f"{fixture_server.base_url}/turnstile/no_challenge/index.html"

    with _restore_sb_config():
        cdp = sb_cdp.Chrome(challenge_url, headless=True)
        try:
            adapter = SeleniumBaseAdapter(cdp)
            assert adapter.mode is SessionMode.PURE_CDP
            assert Capability.CAPTCHA_AUTO in adapter.capabilities()

            # Policy-enabled challenge -> SOLVED via real SB solve_captcha().
            verifier_ok = StealthVerifier(
                settings=_settings(max_attempts=2),
                policy=_enabled_policy(),
                sleep=_noop_sleep,
            )
            result_ok = verifier_ok.verify(cdp)
            assert result_ok.status is Status.SOLVED
            assert result_ok.plugin == "turnstile"
            assert cdp.get_text("#result").strip() == "ok"

            # Embedded widget keeping hidden cf-turnstile-response filled -> SOLVED.
            cdp.open(embedded_url)
            result_embedded = verifier_ok.verify(cdp)
            assert result_embedded.status is Status.SOLVED
            assert result_embedded.plugin == "turnstile"
            assert cdp.get_text("#result").strip() == "ok"
            embedded_snap = adapter.snapshot()
            token_fields = [
                f for f in embedded_snap.inputs if "cf-turnstile-response" in f.selector
            ]
            assert token_fields
            assert token_fields[0].filled is True
            assert "synthetic-local-token-ok" not in embedded_snap.model_dump_json()

            # Policy-enabled pending -> FAILED / SV_VERIFY_FAILED within max_attempts=2.
            cdp.open(pending_url)
            verifier_pending = StealthVerifier(
                settings=_settings(max_attempts=2),
                policy=_enabled_policy(),
                sleep=_noop_sleep,
            )
            result_pending = verifier_pending.verify(cdp)
            assert result_pending.status is Status.FAILED
            assert result_pending.error_code == "SV_VERIFY_FAILED"
            assert result_pending.attempts == 2

            # Plain page -> NOT_DETECTED.
            cdp.open(no_challenge_url)
            result_none = verifier_ok.verify(cdp)
            assert result_none.status is Status.NOT_DETECTED

            # Default Policy() on challenge with DEFAULT_DENY=True -> BLOCKED.
            from stealth_verify.core import policy as policy_mod

            cdp.open(challenge_url)
            verifier_blocked = StealthVerifier(
                settings=_settings(max_attempts=2),
                policy=Policy(),
                sleep=_noop_sleep,
            )
            with pytest.MonkeyPatch.context() as mp:
                mp.setattr(policy_mod, "DEFAULT_DENY", True)
                result_blocked = verifier_blocked.verify(cdp)
            assert result_blocked.status is Status.BLOCKED
            assert result_blocked.error_code == "SV_POLICY_DOMAIN"
        finally:
            cdp.quit()
