"""Immutable public verifier API wiring policy, registry, audit, and orchestrator."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Sequence

from stealth_verify.config import Settings
from stealth_verify.contracts import (
    AudioProvider,
    BasePlugin,
    BrowserAdapter,
    ChallengeHint,
    Policy,
    VerificationResult,
    VisionProvider,
)
from stealth_verify.core.audit import AuditSink, LoggingAuditSink
from stealth_verify.core.orchestrator import Orchestrator
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.registry import EntryPointLike, PluginRegistry


class StealthVerifier:
    """Immutable entry point for authorized verification challenge handling.

    In Phase 1, ``verify()`` accepts a ``BrowserAdapter`` directly. Automatic
    wrapping of raw SeleniumBase ``sb`` sessions is deferred to Phase 2.
    """

    __slots__ = (
        "_settings",
        "_policy",
        "_policy_engine",
        "_registry",
        "_orchestrator",
    )

    _settings: Settings
    _policy: Policy
    _policy_engine: PolicyEngine
    _registry: PluginRegistry
    _orchestrator: Orchestrator

    def __init__(
        self,
        settings: Settings | None = None,
        policy: Policy | None = None,
        *,
        plugins: Iterable[BasePlugin] = (),
        vision_provider: VisionProvider | None = None,
        audio_provider: AudioProvider | None = None,
        audit_sinks: Sequence[AuditSink] | None = None,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        entry_points_fn: Callable[[], Iterable[EntryPointLike]] | None = None,
    ) -> None:
        resolved_settings = Settings() if settings is None else settings
        resolved_policy = Policy() if policy is None else policy
        resolved_sinks: tuple[AuditSink, ...] = (
            (LoggingAuditSink(),) if audit_sinks is None else tuple(audit_sinks)
        )
        policy_engine = PolicyEngine(resolved_policy)
        registry = PluginRegistry(
            builtin=plugins,
            enabled_plugins=resolved_settings.enabled_plugins,
            entry_points_fn=entry_points_fn,
        )
        orchestrator = Orchestrator(
            registry=registry,
            policy_engine=policy_engine,
            budget=resolved_settings.budget,
            sinks=resolved_sinks,
            vision=vision_provider,
            audio=audio_provider,
            clock=clock,
            now=now,
            sleep=sleep,
            backoff_base=resolved_settings.backoff_base_seconds,
            backoff_max=resolved_settings.backoff_max_seconds,
        )
        object.__setattr__(self, "_settings", resolved_settings)
        object.__setattr__(self, "_policy", resolved_policy)
        object.__setattr__(self, "_policy_engine", policy_engine)
        object.__setattr__(self, "_registry", registry)
        object.__setattr__(self, "_orchestrator", orchestrator)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable.")

    def __delattr__(self, name: str) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable.")

    def verify(
        self,
        adapter: BrowserAdapter,
        hint: ChallengeHint | None = None,
    ) -> VerificationResult:
        """Detect, authorize, solve, and verify a challenge via ``adapter``."""
        if not isinstance(adapter, BrowserAdapter):
            raise TypeError(
                f"adapter must implement BrowserAdapter, got {type(adapter).__name__}."
            )
        if hint is not None and not isinstance(hint, ChallengeHint):
            raise TypeError(
                f"hint must be a ChallengeHint or None, got {type(hint).__name__}."
            )
        return self._orchestrator.run(adapter, hint)


__all__ = ["StealthVerifier"]
