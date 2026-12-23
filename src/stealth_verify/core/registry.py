"""Priority-ordered plugin registry with entry-point discovery."""

from __future__ import annotations

import importlib.metadata
import logging
from collections.abc import Callable, Iterable
from typing import Any, Protocol

from stealth_verify.contracts import BasePlugin, Capability
from stealth_verify.core import policy as _policy_mod

logger = logging.getLogger(__name__)

ENTRY_POINT_GROUP = "stealth_verify.plugins"


class EntryPointLike(Protocol):
    """Minimal entry-point protocol satisfied by ``importlib.metadata.EntryPoint``."""

    @property
    def name(self) -> str:
        """Entry-point name."""
        ...

    def load(self) -> Any:
        """Load and return the object referenced by this entry point."""
        ...


def _default_entry_points() -> Iterable[EntryPointLike]:
    return importlib.metadata.entry_points(group=ENTRY_POINT_GROUP)


def _has_valid_name(plugin: Any) -> bool:
    name = getattr(plugin, "name", None)
    return isinstance(name, str) and bool(name.strip())


def _has_valid_requires(plugin: Any) -> bool:
    requires = getattr(plugin, "requires", None)
    return isinstance(requires, frozenset) and all(
        isinstance(cap, Capability) for cap in requires
    )


class PluginRegistry:
    """Immutable, priority-ordered registry of built-in and enabled plugins."""

    def __init__(
        self,
        builtin: Iterable[BasePlugin] = (),
        *,
        enabled_plugins: Iterable[str] = (),
        entry_points_fn: Callable[[], Iterable[EntryPointLike]] | None = None,
    ) -> None:
        registered: list[BasePlugin] = []
        seen_names: set[str] = set()

        for plugin in builtin:
            if not _has_valid_name(plugin):
                raise ValueError("Built-in plugin must define a non-empty string name.")
            if not _has_valid_requires(plugin):
                raise ValueError(
                    f"Built-in plugin {plugin.name!r} must define requires as a "
                    "frozenset of Capability."
                )
            if plugin.name in seen_names:
                raise ValueError(f"Duplicate built-in plugin name: {plugin.name!r}")
            seen_names.add(plugin.name)
            registered.append(plugin)

        enabled = frozenset(enabled_plugins)
        if enabled or not _policy_mod.DEFAULT_DENY:
            discover = (
                _default_entry_points if entry_points_fn is None else entry_points_fn
            )
            for ep in discover():
                ep_name = ep.name
                if enabled and ep_name not in enabled:
                    continue
                if ep_name in seen_names:
                    if ep_name in enabled:
                        logger.warning(
                            "Skipping entry-point plugin %r: name already registered.",
                            ep_name,
                        )
                    continue
                instance = _load_entry_point(ep)
                if instance is None:
                    continue
                seen_names.add(ep_name)
                registered.append(instance)

        registered.sort(key=lambda plugin: (-plugin.priority, plugin.name))
        self._plugins: tuple[BasePlugin, ...] = tuple(registered)

    def ordered(self) -> tuple[BasePlugin, ...]:
        """Return registered plugins ordered by priority desc, then name asc."""
        return self._plugins

    def names(self) -> tuple[str, ...]:
        """Return registered plugin names in dispatch order."""
        return tuple(plugin.name for plugin in self._plugins)


def _load_entry_point(ep: EntryPointLike) -> BasePlugin | None:
    """Load, validate, and instantiate a single enabled entry-point plugin."""
    ep_name = ep.name
    try:
        loaded = ep.load()
    except Exception:
        logger.warning("Skipping entry-point plugin %r: load failed.", ep_name)
        return None

    if not (isinstance(loaded, type) and issubclass(loaded, BasePlugin)):
        logger.warning(
            "Skipping entry-point plugin %r: not a BasePlugin subclass.",
            ep_name,
        )
        return None

    class_name = getattr(loaded, "name", None)
    if isinstance(class_name, str) and class_name != ep_name:
        logger.warning(
            "Skipping entry-point plugin %r: plugin name mismatch.",
            ep_name,
        )
        return None

    try:
        instance = loaded()
    except Exception:
        logger.warning(
            "Skipping entry-point plugin %r: instantiation failed.",
            ep_name,
        )
        return None

    if getattr(instance, "name", None) != ep_name:
        logger.warning(
            "Skipping entry-point plugin %r: plugin name mismatch.",
            ep_name,
        )
        return None

    if not _has_valid_requires(instance):
        logger.warning(
            "Skipping entry-point plugin %r: invalid plugin metadata.",
            ep_name,
        )
        return None

    return instance


__all__ = ["ENTRY_POINT_GROUP", "EntryPointLike", "PluginRegistry"]
