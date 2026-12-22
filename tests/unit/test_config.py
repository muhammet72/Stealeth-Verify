"""Unit tests for Settings configuration and secret protection."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from stealth_verify.config import Settings
from stealth_verify.contracts import Budget

_SV_VARS = (
    "SV_GEMINI_API_KEY",
    "SV_VISION_MODEL_PRIMARY",
    "SV_VISION_MODEL_FALLBACK",
    "SV_ENABLED_PLUGINS",
    "SV_BUDGET",
    "SV_BACKOFF_BASE_SECONDS",
    "SV_BACKOFF_MAX_SECONDS",
)


@pytest.fixture(autouse=True)
def _clean_sv_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove all SV_* environment variables before each test."""
    for key in [k for k in os.environ if k.startswith("SV_")]:
        monkeypatch.delenv(key, raising=False)
    for key in _SV_VARS:
        monkeypatch.delenv(key, raising=False)


def _assert_secret_hidden(settings: Settings, secret: str) -> None:
    assert secret not in repr(settings)
    assert secret not in str(settings)
    assert secret not in settings.model_dump_json()
    assert secret not in json.dumps(settings.model_dump(mode="json"))
    assert secret not in str(settings.model_dump())


def test_defaults_and_no_policy_fields() -> None:
    settings = Settings()
    assert settings.gemini_api_key is None
    assert settings.vision_model_primary is None
    assert settings.vision_model_fallback is None
    assert settings.enabled_plugins == ()
    assert settings.budget == Budget()
    assert settings.backoff_base_seconds == 0.5
    assert settings.backoff_max_seconds == 8.0
    assert set(Settings.model_fields) == {
        "gemini_api_key",
        "vision_model_primary",
        "vision_model_fallback",
        "enabled_plugins",
        "budget",
        "backoff_base_seconds",
        "backoff_max_seconds",
    }
    assert settings.model_config.get("env_file") is None
    assert settings.model_config.get("secrets_dir") is None


def test_gemini_api_key_hidden_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    dummy = "sv-test-dummy-key"
    monkeypatch.setenv("SV_GEMINI_API_KEY", dummy)
    settings = Settings()
    assert isinstance(settings.gemini_api_key, SecretStr)
    assert settings.gemini_api_key.get_secret_value() == dummy
    _assert_secret_hidden(settings, dummy)


def test_gemini_api_key_hidden_from_kwarg() -> None:
    dummy = "sv-test-dummy-kwarg-key"
    settings = Settings(gemini_api_key=SecretStr(dummy))
    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == dummy
    _assert_secret_hidden(settings, dummy)


def test_model_names_from_env_and_kwargs(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Settings().vision_model_primary is None
    assert Settings().vision_model_fallback is None

    monkeypatch.setenv("SV_VISION_MODEL_PRIMARY", "test-primary-model")
    monkeypatch.setenv("SV_VISION_MODEL_FALLBACK", "test-fallback-model")
    from_env = Settings()
    assert from_env.vision_model_primary == "test-primary-model"
    assert from_env.vision_model_fallback == "test-fallback-model"

    from_kwargs = Settings(
        vision_model_primary="kwarg-primary",
        vision_model_fallback="kwarg-fallback",
    )
    assert from_kwargs.vision_model_primary == "kwarg-primary"
    assert from_kwargs.vision_model_fallback == "kwarg-fallback"


def test_settings_is_frozen() -> None:
    settings = Settings()
    with pytest.raises(ValidationError):
        settings.backoff_base_seconds = 1.0  # type: ignore[misc]


def test_dotenv_file_is_not_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "SV_GEMINI_API_KEY=should-not-be-loaded\n"
        "SV_VISION_MODEL_PRIMARY=dotenv-model\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    settings = Settings()
    assert settings.gemini_api_key is None
    assert settings.vision_model_primary is None


def test_enabled_plugins_parses_json_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SV_ENABLED_PLUGINS", '["alpha", "beta"]')
    settings = Settings()
    assert settings.enabled_plugins == ("alpha", "beta")


def test_backoff_validation_rejects_negative() -> None:
    with pytest.raises(ValidationError):
        Settings(backoff_base_seconds=-0.1)
    with pytest.raises(ValidationError):
        Settings(backoff_max_seconds=-1.0)
