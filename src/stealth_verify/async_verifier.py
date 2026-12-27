"""Immutable async verifier wrapping the sync pipeline on a dedicated executor."""

from __future__ import annotations

import asyncio
import contextvars
import inspect
import time
from collections.abc import Awaitable, Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from types import TracebackType
from typing import TypeVar, cast

from typing_extensions import Self

from stealth_verify.config import Settings
from stealth_verify.contracts import (
    AsyncAudioProvider,
    AsyncVisionProvider,
    AudioProvider,
    BasePlugin,
    BrowserAdapter,
    ChallengeHint,
    Policy,
    VerificationResult,
    VisionProvider,
    VisionRequest,
    VisionResponse,
)
from stealth_verify.core.audit import AuditSink
from stealth_verify.core.registry import EntryPointLike
from stealth_verify.verifier import StealthVerifier

_T = TypeVar("_T")

_CALLER_LOOP: contextvars.ContextVar[asyncio.AbstractEventLoop | None] = (
    contextvars.ContextVar("stealth_verify_caller_loop", default=None)
)


async def _to_coro(awaitable: Awaitable[_T]) -> _T:
    return await awaitable


def _require_caller_loop() -> asyncio.AbstractEventLoop:
    loop = _CALLER_LOOP.get()
    if loop is None:
        raise RuntimeError(
            "AsyncStealthVerifier caller event loop is not set in context."
        )
    return loop


class _LoopBridgedVision:
    """Sync ``VisionProvider`` proxy that dispatches async providers to the loop."""

    __slots__ = ("_inner", "_use_async")

    def __init__(self, inner: VisionProvider | AsyncVisionProvider) -> None:
        self._inner = inner
        self._use_async = inspect.iscoroutinefunction(getattr(inner, "aanalyze", None))

    def analyze(self, req: VisionRequest) -> VisionResponse:
        if self._use_async:
            loop = _require_caller_loop()
            provider = cast("AsyncVisionProvider", self._inner)
            return asyncio.run_coroutine_threadsafe(
                _to_coro(provider.aanalyze(req)), loop
            ).result()
        provider_sync = cast("VisionProvider", self._inner)
        return provider_sync.analyze(req)


class _LoopBridgedAudio:
    """Sync ``AudioProvider`` proxy that dispatches async providers to the loop."""

    __slots__ = ("_inner", "_use_async")

    def __init__(self, inner: AudioProvider | AsyncAudioProvider) -> None:
        self._inner = inner
        self._use_async = inspect.iscoroutinefunction(
            getattr(inner, "atranscribe", None)
        )

    def transcribe(self, audio: bytes, mime: str) -> str:
        if self._use_async:
            loop = _require_caller_loop()
            provider = cast("AsyncAudioProvider", self._inner)
            return asyncio.run_coroutine_threadsafe(
                _to_coro(provider.atranscribe(audio, mime)), loop
            ).result()
        provider_sync = cast("AudioProvider", self._inner)
        return provider_sync.transcribe(audio, mime)


def _make_bridged_sleep(
    async_sleep: Callable[[float], Awaitable[None]],
) -> Callable[[float], None]:
    def _bridged_sleep(delay: float) -> None:
        loop = _require_caller_loop()
        asyncio.run_coroutine_threadsafe(_to_coro(async_sleep(delay)), loop).result()

    return _bridged_sleep


class AsyncStealthVerifier:
    """Immutable async entry point reusing ``StealthVerifier`` in a thread pool.

    Native async providers (defining coroutine-function ``aanalyze`` or
    ``atranscribe``) and ``async_sleep`` are dispatched back onto the caller's
    event loop. Sync-only providers and adapter calls run on worker threads.
    """

    __slots__ = ("_sync", "_executor")

    _sync: StealthVerifier
    _executor: ThreadPoolExecutor

    def __init__(
        self,
        settings: Settings | None = None,
        policy: Policy | None = None,
        *,
        plugins: Iterable[BasePlugin] | None = None,
        vision_provider: VisionProvider | AsyncVisionProvider | None = None,
        audio_provider: AudioProvider | AsyncAudioProvider | None = None,
        audit_sinks: Sequence[AuditSink] | None = None,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], float] = time.time,
        async_sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        max_workers: int = 1,
        entry_points_fn: Callable[[], Iterable[EntryPointLike]] | None = None,
    ) -> None:
        resolved_settings = Settings() if settings is None else settings
        resolved_vision: VisionProvider | AsyncVisionProvider | None = vision_provider
        if (
            resolved_vision is None
            and resolved_settings.gemini_api_key is not None
            and resolved_settings.vision_model_primary
        ):
            from stealth_verify.providers.gemini_vision import GeminiVisionProvider

            resolved_vision = GeminiVisionProvider.from_settings(resolved_settings)

        bridged_vision: VisionProvider | None = (
            _LoopBridgedVision(resolved_vision) if resolved_vision is not None else None
        )
        bridged_audio: AudioProvider | None = (
            _LoopBridgedAudio(audio_provider) if audio_provider is not None else None
        )
        sync_verifier = StealthVerifier(
            settings=resolved_settings,
            policy=policy,
            plugins=plugins,
            vision_provider=bridged_vision,
            audio_provider=bridged_audio,
            audit_sinks=audit_sinks,
            clock=clock,
            now=now,
            sleep=_make_bridged_sleep(async_sleep),
            entry_points_fn=entry_points_fn,
        )
        executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="stealth-verify",
        )
        object.__setattr__(self, "_sync", sync_verifier)
        object.__setattr__(self, "_executor", executor)

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable.")

    def __delattr__(self, name: str) -> None:
        raise AttributeError(f"{type(self).__name__} is immutable.")

    async def averify(
        self,
        session: BrowserAdapter | object,
        hint: ChallengeHint | None = None,
    ) -> VerificationResult:
        """Detect, evaluate policy, solve, and verify a challenge on ``session``."""
        loop = asyncio.get_running_loop()
        token = _CALLER_LOOP.set(loop)
        try:
            ctx = contextvars.copy_context()
            return await loop.run_in_executor(
                self._executor,
                ctx.run,
                self._sync.verify,
                session,
                hint,
            )
        finally:
            _CALLER_LOOP.reset(token)

    async def aclose(self) -> None:
        """Shut down the worker thread pool."""
        await asyncio.to_thread(self._executor.shutdown, wait=True)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()


__all__ = ["AsyncStealthVerifier"]
