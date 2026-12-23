"""Unit tests for the priority-ordered PluginRegistry."""

from __future__ import annotations

import logging
from typing import ClassVar

import pytest

from stealth_verify.contracts import (
    BasePlugin,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    PageSnapshot,
    SolveContext,
)
from stealth_verify.core.registry import PluginRegistry


class _StubPlugin(BasePlugin):
    challenge_type: ClassVar[ChallengeType] = ChallengeType.UNKNOWN
    priority: ClassVar[int] = 10
    requires: ClassVar[frozenset[Capability]] = frozenset({Capability.DOM_READ})

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        return None

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        return None

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        return True


class _PluginAlpha(_StubPlugin):
    name: ClassVar[str] = "alpha"
    priority: ClassVar[int] = 50


class _PluginBeta(_StubPlugin):
    name: ClassVar[str] = "beta"
    priority: ClassVar[int] = 50


class _PluginHigh(_StubPlugin):
    name: ClassVar[str] = "high"
    priority: ClassVar[int] = 100


class _PluginLow(_StubPlugin):
    name: ClassVar[str] = "low"
    priority: ClassVar[int] = 1


class _ExternalOk(_StubPlugin):
    name: ClassVar[str] = "ext_ok"
    priority: ClassVar[int] = 75


class _ExternalOtherName(_StubPlugin):
    name: ClassVar[str] = "different_name"
    priority: ClassVar[int] = 80
    init_calls: ClassVar[int] = 0

    def __init__(self) -> None:
        type(self).init_calls += 1


class _ExternalBadRequires(_StubPlugin):
    name: ClassVar[str] = "ext_bad_req"
    requires: ClassVar[frozenset[Capability]] = frozenset({"not.a.cap"})  # type: ignore[assignment]


class _ExternalInitFails(_StubPlugin):
    name: ClassVar[str] = "ext_init_fails"

    def __init__(self) -> None:
        raise RuntimeError("init secret detail")


class _AbstractExternal(_StubPlugin):
    name: ClassVar[str] = "ext_abstract"

    def __init__(self) -> None:
        raise TypeError("cannot instantiate abstract class")


class _FakeEntryPoint:
    def __init__(
        self,
        name: str,
        target: object | None = None,
        exc: Exception | None = None,
    ) -> None:
        self.name = name
        self._target = target
        self._exc = exc
        self.load_calls = 0

    def load(self) -> object:
        self.load_calls += 1
        if self._exc is not None:
            raise self._exc
        return self._target


def test_priority_ordering_and_name_tie_break() -> None:
    registry = PluginRegistry(
        builtin=[_PluginLow(), _PluginBeta(), _PluginHigh(), _PluginAlpha()],
        entry_points_fn=lambda: (),
    )
    assert registry.names() == ("high", "alpha", "beta", "low")
    ordered = registry.ordered()
    assert isinstance(ordered, tuple)
    assert [plugin.name for plugin in ordered] == ["high", "alpha", "beta", "low"]


def test_disabled_entry_point_is_never_loaded() -> None:
    ep = _FakeEntryPoint("ext_ok", target=_ExternalOk)
    registry = PluginRegistry(
        builtin=[_PluginLow()],
        enabled_plugins=("other_plugin",),
        entry_points_fn=lambda: [ep],
    )
    assert ep.load_calls == 0
    assert registry.names() == ("low",)


def test_empty_enabled_plugins_follows_default_deny_switch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from stealth_verify.core import policy as policy_mod

    ep_open = _FakeEntryPoint("ext_ok", target=_ExternalOk)
    registry_open = PluginRegistry(
        builtin=[_PluginLow()],
        enabled_plugins=(),
        entry_points_fn=lambda: [ep_open],
    )
    assert ep_open.load_calls == 1
    assert registry_open.names() == ("ext_ok", "low")

    monkeypatch.setattr(policy_mod, "DEFAULT_DENY", True)
    ep_strict = _FakeEntryPoint("ext_ok", target=_ExternalOk)
    registry_strict = PluginRegistry(
        builtin=[_PluginLow()],
        enabled_plugins=(),
        entry_points_fn=lambda: [ep_strict],
    )
    assert ep_strict.load_calls == 0
    assert registry_strict.names() == ("low",)


def test_enabled_entry_point_loads_and_sorts_by_priority() -> None:
    ep = _FakeEntryPoint("ext_ok", target=_ExternalOk)
    registry = PluginRegistry(
        builtin=[_PluginLow(), _PluginHigh()],
        enabled_plugins=("ext_ok",),
        entry_points_fn=lambda: [ep],
    )
    assert ep.load_calls == 1
    assert registry.names() == ("high", "ext_ok", "low")


def test_load_exception_is_skipped_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    ep = _FakeEntryPoint("ext_boom", exc=ImportError("secret-traceback-detail"))
    with caplog.at_level(logging.WARNING, logger="stealth_verify.core.registry"):
        registry = PluginRegistry(
            builtin=[_PluginLow()],
            enabled_plugins=("ext_boom",),
            entry_points_fn=lambda: [ep],
        )
    assert ep.load_calls == 1
    assert registry.names() == ("low",)
    assert len(caplog.records) == 1
    msg = caplog.records[0].getMessage()
    assert "ext_boom" in msg
    assert "secret-traceback-detail" not in msg


def test_non_base_plugin_entry_point_is_skipped(
    caplog: pytest.LogCaptureFixture,
) -> None:
    ep_cls = _FakeEntryPoint("ext_plain_cls", target=dict)
    ep_obj = _FakeEntryPoint("ext_instance", target=_ExternalOk())
    with caplog.at_level(logging.WARNING, logger="stealth_verify.core.registry"):
        registry = PluginRegistry(
            enabled_plugins=("ext_plain_cls", "ext_instance"),
            entry_points_fn=lambda: [ep_cls, ep_obj],
        )
    assert registry.names() == ()
    assert len(caplog.records) == 2
    assert "ext_plain_cls" in caplog.records[0].getMessage()
    assert "ext_instance" in caplog.records[1].getMessage()


def test_name_mismatch_is_skipped_without_instantiation(
    caplog: pytest.LogCaptureFixture,
) -> None:
    _ExternalOtherName.init_calls = 0
    ep = _FakeEntryPoint("expected_name", target=_ExternalOtherName)
    with caplog.at_level(logging.WARNING, logger="stealth_verify.core.registry"):
        registry = PluginRegistry(
            enabled_plugins=("expected_name",),
            entry_points_fn=lambda: [ep],
        )
    assert ep.load_calls == 1
    assert _ExternalOtherName.init_calls == 0
    assert registry.names() == ()
    assert len(caplog.records) == 1
    msg = caplog.records[0].getMessage()
    assert "expected_name" in msg
    assert "different_name" not in msg


def test_instantiation_failure_and_invalid_requires_are_skipped(
    caplog: pytest.LogCaptureFixture,
) -> None:
    ep_fail = _FakeEntryPoint("ext_init_fails", target=_ExternalInitFails)
    ep_abs = _FakeEntryPoint("ext_abstract", target=_AbstractExternal)
    ep_req = _FakeEntryPoint("ext_bad_req", target=_ExternalBadRequires)
    with caplog.at_level(logging.WARNING, logger="stealth_verify.core.registry"):
        registry = PluginRegistry(
            enabled_plugins=("ext_init_fails", "ext_abstract", "ext_bad_req"),
            entry_points_fn=lambda: [ep_fail, ep_abs, ep_req],
        )
    assert registry.names() == ()
    assert len(caplog.records) == 3
    joined = "\n".join(rec.getMessage() for rec in caplog.records)
    assert "ext_init_fails" in joined
    assert "init secret detail" not in joined
    assert "ext_abstract" in joined
    assert "ext_bad_req" in joined


def test_builtin_collision_keeps_builtin_and_skips_third_party_load(
    caplog: pytest.LogCaptureFixture,
) -> None:
    builtin = _PluginHigh()
    ep = _FakeEntryPoint("high", target=_ExternalOk)
    with caplog.at_level(logging.WARNING, logger="stealth_verify.core.registry"):
        registry = PluginRegistry(
            builtin=[builtin],
            enabled_plugins=("high",),
            entry_points_fn=lambda: [ep],
        )
    assert ep.load_calls == 0
    assert registry.ordered() == (builtin,)
    assert len(caplog.records) == 1
    assert "high" in caplog.records[0].getMessage()


def test_duplicate_builtin_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Duplicate"):
        PluginRegistry(builtin=[_PluginAlpha(), _PluginAlpha()])


def test_invalid_builtin_metadata_raises_value_error() -> None:
    class _EmptyName(_StubPlugin):
        name: ClassVar[str] = "   "

    class _BadRequires(_StubPlugin):
        name: ClassVar[str] = "bad_req"
        requires: ClassVar[frozenset[Capability]] = ["dom.read"]  # type: ignore[assignment]

    with pytest.raises(ValueError, match="non-empty"):
        PluginRegistry(builtin=[_EmptyName()])

    with pytest.raises(ValueError, match="frozenset"):
        PluginRegistry(builtin=[_BadRequires()])


def test_registries_are_independent_with_no_global_state() -> None:
    first = PluginRegistry(
        builtin=[_PluginAlpha()],
        enabled_plugins=("ext_ok",),
        entry_points_fn=lambda: [_FakeEntryPoint("ext_ok", target=_ExternalOk)],
    )
    second = PluginRegistry(builtin=[_PluginLow()], entry_points_fn=lambda: ())

    assert first.names() == ("ext_ok", "alpha")
    assert second.names() == ("low",)


def test_default_plugins_registry_order() -> None:
    from stealth_verify.plugins import default_plugins

    registry = PluginRegistry(builtin=default_plugins(), entry_points_fn=lambda: ())
    assert registry.names() == (
        "turnstile",
        "upstream_captcha",
        "visual_qa",
        "slider",
        "grid",
        "audio",
    )
