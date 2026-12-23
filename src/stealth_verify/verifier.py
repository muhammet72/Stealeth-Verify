"""Immutable public verifier API wiring policy, registry, audit, and orchestrator."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractContextManager
from typing import TYPE_CHECKING

from stealth_verify.config import Settings
from stealth_verify.contracts import (
    AudioProvider,
    BasePlugin,
    BrowserAdapter,
    ChallengeHint,
    DebugArtifact,
    DebugPolicy,
    Policy,
    VerificationResult,
    VisionProvider,
)
from stealth_verify.core.audit import AuditSink, LoggingAuditSink
from stealth_verify.core.orchestrator import Orchestrator
from stealth_verify.core.policy import PolicyEngine
from stealth_verify.core.registry import EntryPointLike, PluginRegistry
from stealth_verify.plugins import default_plugins

if TYPE_CHECKING:
    from stealth_verify.adapters.seleniumbase.session import SessionLockRegistry


def _log_adapter_event(event: Mapping[str, str]) -> None:
    """Emit a structured adapter event record without URLs or DOM content."""
    logging.getLogger("stealth_verify.audit").info(
        "%s",
        json.dumps(dict(event), sort_keys=True, separators=(",", ":")),
    )


class StealthVerifier:
    """Immutable entry point for authorized verification challenge handling.

    ``verify()`` accepts either a ``BrowserAdapter`` directly or a recognized
    raw SeleniumBase session (``SB()``/``BaseCase``, ``Driver()``, or
    ``sb_cdp.Chrome()``), which is wrapped lazily in ``SeleniumBaseAdapter``.
    """

    __slots__ = (
        "_settings",
        "_policy",
        "_policy_engine",
        "_registry",
        "_orchestrator",
        "_session_locks",
    )

    _settings: Settings
    _policy: Policy
    _policy_engine: PolicyEngine
    _registry: PluginRegistry
    _orchestrator: Orchestrator
    _session_locks: SessionLockRegistry

    def __init__(
        self,
        settings: Settings | None = None,
        policy: Policy | None = None,
        *,
        plugins: Iterable[BasePlugin] | None = None,
        vision_provider: VisionProvider | None = None,
        audio_provider: AudioProvider | None = None,
        audit_sinks: Sequence[AuditSink] | None = None,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], float] = time.time,
        sleep: Callable[[float], None] = time.sleep,
        entry_points_fn: Callable[[], Iterable[EntryPointLike]] | None = None,
    ) -> None:
        from stealth_verify.adapters.seleniumbase.session import SessionLockRegistry

        resolved_settings = Settings() if settings is None else settings
        resolved_policy = Policy() if policy is None else policy
        resolved_sinks: tuple[AuditSink, ...] = (
            (LoggingAuditSink(),) if audit_sinks is None else tuple(audit_sinks)
        )
        resolved_plugins: Iterable[BasePlugin] = (
            default_plugins() if plugins is None else plugins
        )
        resolved_vision: VisionProvider | None = vision_provider
        if (
            resolved_vision is None
            and resolved_settings.gemini_api_key is not None
            and resolved_settings.vision_model_primary
        ):
            from stealth_verify.providers.gemini_vision import GeminiVisionProvider

            resolved_vision = GeminiVisionProvider.from_settings(resolved_settings)
        resolved_entry_points = entry_points_fn
        if (
            plugins is not None
            and resolved_entry_points is None
            and not resolved_settings.enabled_plugins
        ):

            def _no_entry_points() -> tuple[EntryPointLike, ...]:
                return ()

            resolved_entry_points = _no_entry_points
        policy_engine = PolicyEngine(resolved_policy)
        registry = PluginRegistry(
            builtin=resolved_plugins,
            enabled_plugins=resolved_settings.enabled_plugins,
            entry_points_fn=resolved_entry_points,
        )
        orchestrator = Orchestrator(
            registry=registry,
            policy_engine=policy_engine,
            budget=resolved_settings.budget,
            sinks=resolved_sinks,
            vision=resolved_vision,
            audio=audio_provider,
            clock=clock,
            now=now,
            sleep=sleep,
            backoff_base=resolved_settings.backoff_base_seconds,
            backoff_max=resolved_settings.backoff_max_seconds,
        )
        session_locks = SessionLockRegistry()
        object.__setattr__(self, "_settings", resolved_settings)
        object.__setattr__(self, "_policy", resolved_policy)
        object.__setattr__(self, "_policy_engine", policy_engine)
        object.__setattr__(self, "_registry", registry)
        object.__setattr__(self, "_orchestrator", orchestrator)
        object.__setattr__(self, "_session_locks", session_locks)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable.")

    def __delattr__(self, name: str) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable.")

    def verify(
        self,
        session: BrowserAdapter | object,
        hint: ChallengeHint | None = None,
    ) -> VerificationResult:
        """Detect, authorize, solve, and verify a challenge on ``session``."""
        adapter: BrowserAdapter
        if isinstance(session, BrowserAdapter):
            adapter = session
        else:
            from stealth_verify.adapters.seleniumbase.session import recognize

            if recognize(session) is None:
                raise TypeError(
                    "session must implement BrowserAdapter or be a recognized "
                    f"SeleniumBase session, got {type(session).__name__}."
                )
            from stealth_verify.adapters.seleniumbase.adapter import (
                SeleniumBaseAdapter,
            )

            adapter = SeleniumBaseAdapter(
                session,
                locks=self._session_locks,
                allow_mode_switch=self._policy_engine.mode_switch_decision().allowed,
                on_event=_log_adapter_event,
            )
        if hint is not None and not isinstance(hint, ChallengeHint):
            raise TypeError(
                f"hint must be a ChallengeHint or None, got {type(hint).__name__}."
            )
        guard_attr = getattr(adapter, "session_guard", None)
        session_guard: Callable[[], AbstractContextManager[None]] | None = (
            guard_attr if callable(guard_attr) else None
        )
        capture_attr = getattr(adapter, "capture_debug_artifact", None)
        debug_capture: (
            Callable[[str | None, DebugPolicy], DebugArtifact | None] | None
        ) = None
        if callable(capture_attr):

            def _capture_debug(
                url: str | None, cfg: DebugPolicy
            ) -> DebugArtifact | None:
                result: DebugArtifact | None = capture_attr(
                    url=url,
                    max_bytes=cfg.max_bytes,
                    redact=cfg.redact,
                )
                return result

            debug_capture = _capture_debug
        return self._orchestrator.run(
            adapter,
            hint,
            session_guard=session_guard,
            debug_capture=debug_capture,
        )


__all__ = ["StealthVerifier"]
