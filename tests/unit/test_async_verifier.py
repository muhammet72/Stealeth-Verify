"""Unit tests for AsyncStealthVerifier (stdlib asyncio.run, zero network)."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import threading
from typing import Any

import pytest
from conftest import (
    FakeBrowserAdapter,
    FakeClock,
    FakeVisionProvider,
    make_fake_plugin,
    make_snapshot,
)

from stealth_verify import (
    AuditRecord,
    BasePlugin,
    Budget,
    CallbackAuditSink,
    ChallengeHint,
    ChallengeType,
    Detection,
    ExternalAIPolicy,
    PageSnapshot,
    Policy,
    Settings,
    SolveContext,
    Status,
)
from stealth_verify.async_verifier import AsyncStealthVerifier
from stealth_verify.contracts import FieldAnswer, VisionRequest, VisionResponse

from .adapters.conftest import fake_sb


def _make_vision_response(
    value: str = "OK42", model: str = "fake-async"
) -> VisionResponse:
    return VisionResponse(
        fields={"code": FieldAnswer(value=value, parts=(value,), confidence=0.95)},
        refused=False,
        model=model,
    )


class _AsyncFakeVisionProvider:
    def __init__(self, response: VisionResponse) -> None:
        self._response = response
        self.thread_ids: list[int] = []
        self.requests: list[VisionRequest] = []

    async def aanalyze(self, req: VisionRequest) -> VisionResponse:
        await asyncio.sleep(0)
        self.thread_ids.append(threading.get_ident())
        self.requests.append(req)
        return self._response


class _AsyncFakeAudioProvider:
    def __init__(self, text: str = "hello") -> None:
        self._text = text
        self.thread_ids: list[int] = []

    async def atranscribe(self, audio: bytes, mime: str) -> str:
        await asyncio.sleep(0)
        self.thread_ids.append(threading.get_ident())
        return self._text


class _SyncFakeAudioProvider:
    def __init__(self, text: str = "sync-hello") -> None:
        self._text = text
        self.thread_ids: list[int] = []

    def transcribe(self, audio: bytes, mime: str) -> str:
        self.thread_ids.append(threading.get_ident())
        return self._text


class _ThreadRecordingAdapter(FakeBrowserAdapter):
    def __init__(self) -> None:
        super().__init__(snapshots=[make_snapshot(domain="example.com")])
        self.thread_ids: list[int] = []

    def snapshot(self) -> PageSnapshot:
        self.thread_ids.append(threading.get_ident())
        return super().snapshot()

    def crop(self, selector: str) -> bytes:
        self.thread_ids.append(threading.get_ident())
        return super().crop(selector)


def _ai_policy(plugin_name: str = "vis") -> Policy:
    return Policy(
        allowed_domains=("example.com",),
        plugins={plugin_name: True},
        external_ai=ExternalAIPolicy(enabled=True, provider="fake"),
    )


def test_async_verifier_is_immutable() -> None:
    verifier = AsyncStealthVerifier()
    with pytest.raises(AttributeError):
        verifier._sync = None  # type: ignore[misc, assignment]
    with pytest.raises(AttributeError):
        verifier.extra_attr = 123  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        del verifier._executor  # type: ignore[misc]
    asyncio.run(verifier.aclose())


def test_default_policy_blocks_when_default_deny_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    plugin = make_fake_plugin(name="permissive", verify_results=[True])
    records: list[AuditRecord] = []

    async def _run() -> Any:
        async with AsyncStealthVerifier(
            plugins=(plugin,),
            audit_sinks=(CallbackAuditSink(records.append),),
            clock=FakeClock(),
        ) as verifier:
            return await verifier.averify(
                FakeBrowserAdapter(snapshots=[make_snapshot("example.com")])
            )

    allowed = asyncio.run(_run())
    assert allowed.status is Status.SOLVED
    assert plugin.solve_calls == 1

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    result = asyncio.run(_run())
    assert result.status is Status.BLOCKED
    assert result.error_code == "SV_POLICY_DOMAIN"
    assert plugin.solve_calls == 1
    assert len(records) == 2


def test_sync_only_fake_provider_works() -> None:
    vision = FakeVisionProvider([_make_vision_response("OK42", model="sync-fake")])
    audio = _SyncFakeAudioProvider("spoken")
    adapter = _ThreadRecordingAdapter()
    audio_results: list[str] = []

    def solve(ctx: SolveContext, det: Detection) -> None:
        assert ctx.vision is not None
        assert ctx.audio is not None
        resp = ctx.vision.analyze(
            VisionRequest(image=ctx.adapter.crop("#img"), mime="image/png")
        )
        assert resp.fields["code"].value == "OK42"
        audio_results.append(ctx.audio.transcribe(b"wav", "audio/wav"))

    plugin = make_fake_plugin(
        name="vis",
        sends_to_external_ai=True,
        solve_effects=[solve],
        verify_results=[True],
    )

    async def _run() -> tuple[int, Any]:
        loop_tid = threading.get_ident()
        async with AsyncStealthVerifier(
            policy=_ai_policy("vis"),
            plugins=(plugin,),
            vision_provider=vision,
            audio_provider=audio,
            audit_sinks=(),
            clock=FakeClock(),
        ) as verifier:
            res = await verifier.averify(adapter)
        return loop_tid, res

    loop_tid, result = asyncio.run(_run())
    assert result.status is Status.SOLVED
    assert result.vision_calls == 1
    assert audio_results == ["spoken"]
    assert all(tid != loop_tid for tid in audio.thread_ids)


def test_async_provider_runs_on_caller_loop_thread_and_adapter_on_worker() -> None:
    vision = _AsyncFakeVisionProvider(_make_vision_response("OK42"))
    audio = _AsyncFakeAudioProvider("async-spoken")
    adapter = _ThreadRecordingAdapter()
    audio_results: list[str] = []

    def solve(ctx: SolveContext, det: Detection) -> None:
        assert ctx.vision is not None
        assert ctx.audio is not None
        resp = ctx.vision.analyze(
            VisionRequest(image=ctx.adapter.crop("#img"), mime="image/png")
        )
        assert resp.fields["code"].value == "OK42"
        audio_results.append(ctx.audio.transcribe(b"wav", "audio/wav"))

    plugin = make_fake_plugin(
        name="vis",
        sends_to_external_ai=True,
        solve_effects=[solve],
        verify_results=[True],
    )

    async def _run() -> tuple[int, Any]:
        loop_tid = threading.get_ident()
        async with AsyncStealthVerifier(
            policy=_ai_policy("vis"),
            plugins=(plugin,),
            vision_provider=vision,
            audio_provider=audio,
            audit_sinks=(),
            clock=FakeClock(),
        ) as verifier:
            res = await verifier.averify(adapter)
        return loop_tid, res

    loop_tid, result = asyncio.run(_run())
    assert result.status is Status.SOLVED
    assert result.vision_calls == 1
    assert audio_results == ["async-spoken"]
    assert vision.thread_ids == [loop_tid]
    assert audio.thread_ids == [loop_tid]
    assert adapter.thread_ids
    assert all(tid != loop_tid for tid in adapter.thread_ids)


def test_concurrent_averify_on_same_session_returns_sv_session_busy() -> None:
    entered_solve = threading.Event()
    release_solve = threading.Event()

    class _BlockingPlugin(BasePlugin):
        name = "blocking"
        challenge_type = ChallengeType.TURNSTILE
        priority = 10
        requires = frozenset()
        sends_to_external_ai = False

        def detect(
            self, snap: PageSnapshot, hint: ChallengeHint | None
        ) -> Detection | None:
            return Detection(
                plugin=self.name,
                challenge_type=self.challenge_type,
                confidence=1.0,
            )

        def solve(self, ctx: SolveContext, det: Detection) -> None:
            entered_solve.set()
            assert release_solve.wait(timeout=5.0), "Timed out waiting to release solve"

        def verify(self, ctx: SolveContext, det: Detection) -> bool:
            return True

    raw_sb = fake_sb(
        "sb_basecase",
        uc=True,
        methods={
            "get_current_url": lambda: "https://portal.example.test/check",
            "get_title": lambda: "Check",
            "get_page_source": lambda: "<html><body>challenge</body></html>",
        },
    )
    records: list[AuditRecord] = []

    async def _run() -> tuple[Any, Any]:
        async with AsyncStealthVerifier(
            policy=Policy(
                allowed_domains=("portal.example.test",),
                plugins={"blocking": True},
            ),
            plugins=(_BlockingPlugin(),),
            audit_sinks=(CallbackAuditSink(records.append),),
            clock=FakeClock(),
            max_workers=2,
        ) as verifier:
            task_a = asyncio.create_task(verifier.averify(raw_sb))
            assert await asyncio.to_thread(entered_solve.wait, 5.0)
            try:
                busy_result = await verifier.averify(raw_sb)
            finally:
                release_solve.set()
            solved_result = await task_a
        return solved_result, busy_result

    solved_result, busy_result = asyncio.run(_run())
    assert solved_result.status is Status.SOLVED
    assert busy_result.status is Status.FAILED
    assert busy_result.error_code == "SV_SESSION_BUSY"
    assert len(records) == 2
    assert {r.error_code for r in records} == {None, "SV_SESSION_BUSY"}


def test_audit_sink_called_on_exception() -> None:
    plugin = make_fake_plugin(
        name="boom",
        solve_effects=[RuntimeError("kaboom")],
        verify_results=[True],
    )
    records: list[AuditRecord] = []

    async def _run() -> Any:
        async with AsyncStealthVerifier(
            policy=Policy(
                allowed_domains=("example.com",),
                plugins={"boom": True},
            ),
            plugins=(plugin,),
            audit_sinks=(CallbackAuditSink(records.append),),
            clock=FakeClock(),
        ) as verifier:
            return await verifier.averify(
                FakeBrowserAdapter(snapshots=[make_snapshot("example.com")])
            )

    result = asyncio.run(_run())
    assert result.status is Status.FAILED
    assert result.error_code == "SV_INTERNAL"
    assert len(records) == 1
    assert records[0].audit_id == result.audit_id
    assert records[0].error_code == "SV_INTERNAL"


def test_backoff_uses_injected_async_sleep_on_caller_loop() -> None:
    delays: list[float] = []
    sleep_thread_ids: list[int] = []
    clock = FakeClock()

    async def fake_async_sleep(delay: float) -> None:
        await asyncio.sleep(0)
        sleep_thread_ids.append(threading.get_ident())
        delays.append(delay)
        clock.advance(delay)

    plugin = make_fake_plugin(name="retry", verify_results=[False, True])
    settings = Settings(
        budget=Budget(max_attempts=2, max_total_seconds=30.0),
        backoff_base_seconds=0.25,
        backoff_max_seconds=2.0,
    )

    async def _run() -> tuple[int, Any]:
        loop_tid = threading.get_ident()
        async with AsyncStealthVerifier(
            settings=settings,
            policy=Policy(
                allowed_domains=("example.com",),
                plugins={"retry": True},
            ),
            plugins=(plugin,),
            audit_sinks=(),
            clock=clock,
            async_sleep=fake_async_sleep,
        ) as verifier:
            res = await verifier.averify(
                FakeBrowserAdapter(snapshots=[make_snapshot("example.com")])
            )
        return loop_tid, res

    loop_tid, result = asyncio.run(_run())
    assert result.status is Status.SOLVED
    assert result.attempts == 2
    assert delays == [0.25]
    assert sleep_thread_ids == [loop_tid]


def test_aclose_shuts_executor_down() -> None:
    async def _run() -> None:
        verifier = AsyncStealthVerifier(audit_sinks=())
        await verifier.aclose()
        with pytest.raises(RuntimeError):
            await verifier.averify(FakeBrowserAdapter())

    asyncio.run(_run())


def test_import_and_construct_async_verifier_load_no_heavy_deps() -> None:
    code = (
        "import sys\n"
        "from stealth_verify import Settings\n"
        "from stealth_verify.async_verifier import AsyncStealthVerifier\n"
        "import asyncio\n"
        "async def main():\n"
        "    v = AsyncStealthVerifier(\n"
        "        Settings(\n"
        "            gemini_api_key='dummy-not-a-key',\n"
        "            vision_model_primary='test-model',\n"
        "        )\n"
        "    )\n"
        "    await v.aclose()\n"
        "asyncio.run(main())\n"
        "forbidden = ('seleniumbase', 'google', 'google.genai', 'PIL', 'httpx')\n"
        "loaded = [name for name in forbidden if name in sys.modules]\n"
        "assert not loaded, f'Unexpected heavy imports loaded: {loaded}'\n"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, (
        f"Subprocess failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    )
