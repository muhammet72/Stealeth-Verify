"""Runtime settings loaded from explicit kwargs or ``SV_`` env vars."""

from __future__ import annotations

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from stealth_verify.contracts import Budget


class Settings(BaseSettings):
    """Immutable SDK runtime configuration.

    Reads only explicit keyword arguments and ``SV_``-prefixed environment
    variables. ``.env`` files and secrets directories are intentionally not
    loaded. Policy rules live separately in ``Policy`` and are never set here.
    """

    model_config = SettingsConfigDict(env_prefix="SV_", frozen=True)

    gemini_api_key: SecretStr | None = Field(
        default=None,
        description="API key for the Vision provider, stored as a SecretStr.",
    )
    vision_model_primary: str | None = Field(
        default=None,
        description="Primary Vision model identifier (must be supplied explicitly).",
    )
    vision_model_fallback: str | None = Field(
        default=None,
        description="Fallback Vision model identifier (must be supplied explicitly).",
    )
    enabled_plugins: tuple[str, ...] = Field(
        default=(),
        description=(
            "Optional list of third-party plugin names to load; when empty and "
            "DEFAULT_DENY is False, discovered valid entry-point plugins load "
            "automatically."
        ),
    )
    budget: Budget = Field(
        default_factory=Budget,
        description="Per-call execution limits for attempts, time, and Vision calls.",
    )
    backoff_base_seconds: float = Field(
        default=0.5,
        ge=0,
        description="Base delay in seconds for exponential retry backoff.",
    )
    backoff_max_seconds: float = Field(
        default=8.0,
        ge=0,
        description="Maximum delay in seconds for exponential retry backoff.",
    )


__all__ = ["Settings"]
