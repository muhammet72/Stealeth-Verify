"""Shared pytest configuration and outbound network guard for tests."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Sequence
from typing import Any

import pytest

from stealth_verify.contracts import (
    BasePlugin,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    IframeInfo,
    InputField,
    PageSnapshot,
    SessionMode,
    SolveContext,
    VisionRequest,
    VisionResponse,
)

_LOOPBACK_V4 = ipaddress.IPv4Network("127.0.0.0/8")
_LOOPBACK_V6 = ipaddress.IPv6Address("::1")
_AF_UNIX: int | None = getattr(socket, "AF_UNIX", None)


class NetworkBlockedError(RuntimeError):
    """Raised when a test attempts outbound network access."""


def pytest_addoption(parser: pytest.Parser) -> None:
    """Register project-specific pytest CLI options."""
    parser.addoption(
        "--update-snapshot",
        action="store_true",
        default=False,
        help=(
            "Update tests/compatibility/sb_api_snapshot.json "
            "from installed SeleniumBase."
        ),
    )
    parser.addoption(
        "--update-prompt-hash",
        action="store_true",
        default=False,
        help="Update prompt_sha256 in tests/golden/*.json files.",
    )


@pytest.fixture
def update_snapshot(request: pytest.FixtureRequest) -> bool:
    """Return True when ``--update-snapshot`` was passed to pytest."""
    return bool(request.config.getoption("--update-snapshot"))


@pytest.fixture
def update_prompt_hash(request: pytest.FixtureRequest) -> bool:
    """Return True when ``--update-prompt-hash`` was passed to pytest."""
    return bool(request.config.getoption("--update-prompt-hash"))


def _is_allowed_host(host: object) -> bool:
    if isinstance(host, (bytes, bytearray)):
        host = host.decode("ascii", errors="replace")
    if not isinstance(host, str):
        return False
    if host.lower() == "localhost":
        return True
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv4Address):
        return addr in _LOOPBACK_V4
    return addr == _LOOPBACK_V6


def _extract_host(address: object) -> object:
    if isinstance(address, tuple) and address:
        return address[0]
    return address


def _raise_blocked(host: object) -> None:
    raise NetworkBlockedError(f"Outbound network access blocked for host: {host!r}")


@pytest.fixture(autouse=True)
def block_outbound_network(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Block non-localhost outbound sockets except for canary and live tests."""
    if request.node.get_closest_marker("canary") or request.node.get_closest_marker(
        "live"
    ):
        return

    real_connect: Callable[..., Any] = socket.socket.connect
    real_connect_ex: Callable[..., Any] = socket.socket.connect_ex
    real_create_connection: Callable[..., Any] = socket.create_connection
    real_getaddrinfo: Callable[..., Any] = socket.getaddrinfo

    from stealth_verify.core import policy as _policy_mod

    def guarded_connect(self: socket.socket, address: Any) -> Any:
        if not _policy_mod.DEFAULT_DENY:
            return real_connect(self, address)
        if _AF_UNIX is not None and self.family == _AF_UNIX:
            return real_connect(self, address)
        host = _extract_host(address)
        if not _is_allowed_host(host):
            _raise_blocked(host)
        return real_connect(self, address)

    def guarded_connect_ex(self: socket.socket, address: Any) -> Any:
        if not _policy_mod.DEFAULT_DENY:
            return real_connect_ex(self, address)
        if _AF_UNIX is not None and self.family == _AF_UNIX:
            return real_connect_ex(self, address)
        host = _extract_host(address)
        if not _is_allowed_host(host):
            _raise_blocked(host)
        return real_connect_ex(self, address)

    def guarded_create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
        if not _policy_mod.DEFAULT_DENY:
            return real_create_connection(address, *args, **kwargs)
        host = _extract_host(address)
        if not _is_allowed_host(host):
            _raise_blocked(host)
        return real_create_connection(address, *args, **kwargs)

    def guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        if not _policy_mod.DEFAULT_DENY:
            return real_getaddrinfo(host, *args, **kwargs)
        family = args[1] if len(args) > 1 else kwargs.get("family", 0)
        if _AF_UNIX is not None and family == _AF_UNIX:
            return real_getaddrinfo(host, *args, **kwargs)
        if not _is_allowed_host(host):
            _raise_blocked(host)
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
    monkeypatch.setattr(socket, "create_connection", guarded_create_connection)
    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)


_DEFAULT_DETECTION = object()


class FakeClock:
    """Deterministic monotonic test clock with manual advance."""

    def __init__(self, start: float = 0.0) -> None:
        self.now: float = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> float:
        self.now += seconds
        return self.now


class FakeSleep:
    """Records sleep delays and optionally advances a ``FakeClock``."""

    def __init__(self, clock: FakeClock | None = None) -> None:
        self._clock = clock
        self.delays: list[float] = []

    def __call__(self, delay: float) -> None:
        self.delays.append(delay)
        if self._clock is not None:
            self._clock.advance(delay)


def make_snapshot(
    domain: str = "example.com",
    *,
    url: str | None = None,
    title: str = "Test Page",
    mode: SessionMode = SessionMode.WEBDRIVER,
    dom_summary: str = "",
    iframes: tuple[IframeInfo, ...] = (),
    inputs: tuple[InputField, ...] = (),
    captured_at: float = 0.0,
) -> PageSnapshot:
    """Build a valid ``PageSnapshot`` for unit tests."""
    resolved_url = (f"https://{domain}/" if domain else "") if url is None else url
    return PageSnapshot(
        url=resolved_url,
        domain=domain,
        title=title,
        mode=mode,
        dom_summary=dom_summary,
        iframes=iframes,
        inputs=inputs,
        captured_at=captured_at,
    )


class FakeBrowserAdapter:
    """In-memory ``BrowserAdapter`` double for core and verifier tests."""

    def __init__(
        self,
        *,
        mode: SessionMode = SessionMode.WEBDRIVER,
        sb_version: str = "4.60.4",
        capabilities: frozenset[Capability] = frozenset(),
        snapshots: Sequence[PageSnapshot] = (),
        mode_error: BaseException | None = None,
        sb_version_error: BaseException | None = None,
        snapshot_error: BaseException | None = None,
        media_bytes: bytes = b"fake-audio",
        media_mime: str = "audio/wav",
        media_error: BaseException | None = None,
    ) -> None:
        self._mode = mode
        self._sb_version = sb_version
        self._capabilities = frozenset(capabilities)
        self._snapshots: tuple[PageSnapshot, ...] = (
            tuple(snapshots) if snapshots else (make_snapshot(),)
        )
        self._mode_error = mode_error
        self._sb_version_error = sb_version_error
        self._snapshot_error = snapshot_error
        self._media_bytes = media_bytes
        self._media_mime = media_mime
        self._media_error = media_error
        self.snapshot_calls = 0
        self.typed: list[tuple[str, str]] = []
        self.clicked: list[str] = []
        self.dragged: list[tuple[str, int, int]] = []
        self.media_reads: list[str] = []
        self.ran: list[Capability] = []

    @property
    def mode(self) -> SessionMode:
        if self._mode_error is not None:
            raise self._mode_error
        return self._mode

    @property
    def sb_version(self) -> str:
        if self._sb_version_error is not None:
            raise self._sb_version_error
        return self._sb_version

    def capabilities(self) -> frozenset[Capability]:
        return self._capabilities

    def snapshot(self) -> PageSnapshot:
        if self._snapshot_error is not None:
            raise self._snapshot_error
        idx = min(self.snapshot_calls, len(self._snapshots) - 1)
        self.snapshot_calls += 1
        return self._snapshots[idx]

    def crop(self, selector: str) -> bytes:
        return b"fake-png"

    def type_text(self, selector: str, text: str) -> None:
        self.typed.append((selector, text))

    def click(self, selector: str) -> None:
        self.clicked.append(selector)

    def drag_by_offset(self, selector: str, dx: int, dy: int = 0) -> None:
        self.dragged.append((selector, dx, dy))

    def read_media(self, selector: str) -> tuple[bytes, str]:
        self.media_reads.append(selector)
        if self._media_error is not None:
            raise self._media_error
        return self._media_bytes, self._media_mime

    def run(self, cap: Capability) -> None:
        self.ran.append(cap)


class FakeVisionProvider:
    """Queued ``VisionProvider`` double that records incoming requests."""

    def __init__(
        self,
        responses: Sequence[VisionResponse | BaseException] = (),
    ) -> None:
        self._queue: list[VisionResponse | BaseException] = list(responses)
        self.requests: list[VisionRequest] = []

    def analyze(self, req: VisionRequest) -> VisionResponse:
        self.requests.append(req)
        if not self._queue:
            raise AssertionError("FakeVisionProvider response queue is empty.")
        item = self._queue.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


class FakePlugin(BasePlugin):
    """Configurable ``BasePlugin`` recording calls and received contexts."""

    def __init__(
        self,
        *,
        plugin_name: str,
        plugin_priority: int,
        plugin_requires: frozenset[Capability],
        plugin_sends_to_external_ai: bool,
        plugin_challenge_type: ChallengeType,
        detect_result: Any,
        solve_effects: Sequence[Any],
        verify_results: Sequence[bool | BaseException],
    ) -> None:
        self.name = plugin_name  # type: ignore[misc]
        self.priority = plugin_priority  # type: ignore[misc]
        self.requires = plugin_requires  # type: ignore[misc]
        self.sends_to_external_ai = plugin_sends_to_external_ai  # type: ignore[misc]
        self.challenge_type = plugin_challenge_type  # type: ignore[misc]
        self._detect_result = detect_result
        self._solve_effects: list[Any] = list(solve_effects)
        self._verify_results: list[bool | BaseException] = list(verify_results)
        self.detect_calls = 0
        self.solve_calls = 0
        self.verify_calls = 0
        self.solve_contexts: list[SolveContext] = []
        self.verify_contexts: list[SolveContext] = []

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        self.detect_calls += 1
        if self._detect_result is _DEFAULT_DETECTION:
            return Detection(
                plugin=self.name,
                challenge_type=self.challenge_type,
                confidence=0.9,
            )
        if callable(self._detect_result):
            return self._detect_result(snap, hint)
        return self._detect_result

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        self.solve_calls += 1
        self.solve_contexts.append(ctx)
        if self._solve_effects:
            effect = self._solve_effects.pop(0)
            if isinstance(effect, BaseException):
                raise effect
            if callable(effect):
                effect(ctx, det)

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        self.verify_calls += 1
        self.verify_contexts.append(ctx)
        if not self._verify_results:
            return True
        if len(self._verify_results) > 1:
            result = self._verify_results.pop(0)
        else:
            result = self._verify_results[0]
        if isinstance(result, BaseException):
            raise result
        return bool(result)


def make_fake_plugin(
    name: str = "fake",
    priority: int = 100,
    requires: frozenset[Capability] = frozenset(),
    sends_to_external_ai: bool = False,
    detect_result: Any = _DEFAULT_DETECTION,
    solve_effects: Sequence[Any] = (),
    verify_results: Sequence[bool | BaseException] = (),
    *,
    challenge_type: ChallengeType = ChallengeType.TURNSTILE,
) -> FakePlugin:
    """Create a configurable ``FakePlugin`` instance for unit tests."""
    return FakePlugin(
        plugin_name=name,
        plugin_priority=priority,
        plugin_requires=frozenset(requires),
        plugin_sends_to_external_ai=sends_to_external_ai,
        plugin_challenge_type=challenge_type,
        detect_result=detect_result,
        solve_effects=solve_effects,
        verify_results=verify_results,
    )


@pytest.fixture
def fake_clock() -> FakeClock:
    """Return a fresh deterministic ``FakeClock`` starting at 0.0."""
    return FakeClock()


@pytest.fixture
def fake_sleep(fake_clock: FakeClock) -> FakeSleep:
    """Return a ``FakeSleep`` bound to ``fake_clock``."""
    return FakeSleep(fake_clock)


@pytest.fixture
def fake_adapter() -> FakeBrowserAdapter:
    """Return a default ``FakeBrowserAdapter`` with a single example.com snapshot."""
    return FakeBrowserAdapter(snapshots=[make_snapshot()])


@pytest.fixture
def fake_vision() -> FakeVisionProvider:
    """Return an empty ``FakeVisionProvider`` queue."""
    return FakeVisionProvider()
