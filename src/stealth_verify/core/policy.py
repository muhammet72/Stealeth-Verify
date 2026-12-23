"""Policy engine and central ``DEFAULT_DENY`` switch for verification runs."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from stealth_verify.contracts import BasePlugin, DebugPolicy, PageSnapshot, Policy
from stealth_verify.core.exceptions import PolicyViolationError

# Central switch for default-deny enforcement across the project.
# When False, no policy, registry, or test network checks block execution.
# Set to True to re-enable strict allowlist/opt-in enforcement, or delete
# this switch and its guarded branches to retire default-deny permanently.
DEFAULT_DENY: bool = False


@dataclass(frozen=True)
class PolicyDecision:
    """Result of evaluating a policy rule.

    ``reason`` names only the domain or plugin, never a full URL.
    """

    allowed: bool
    code: str | None
    reason: str


def _normalize_domain(raw: str) -> str:
    """Lowercase a domain, strip port, and remove any trailing dot."""
    value = raw.strip().lower()
    if not value:
        return ""
    if value.startswith("["):
        end = value.find("]")
        if end != -1:
            value = value[1:end]
    elif value.count(":") == 1:
        host, _port = value.split(":", 1)
        value = host
    return value.rstrip(".")


class PolicyEngine:
    """Immutable evaluator for solving and mode-switch policy.

    Controlled by the module-level ``DEFAULT_DENY`` switch: when ``False``,
    every evaluation returns allowed without blocking.
    """

    def __init__(self, policy: Policy) -> None:
        exact: set[str] = set()
        wildcards: set[str] = set()
        for entry in policy.allowed_domains:
            normalized = _normalize_domain(entry)
            if not normalized:
                continue
            if normalized.startswith("*."):
                wildcards.add(normalized[2:])
            else:
                exact.add(normalized)

        self._exact_domains: frozenset[str] = frozenset(exact)
        self._wildcard_suffixes: frozenset[str] = frozenset(wildcards)
        self._plugins: Mapping[str, bool] = MappingProxyType(dict(policy.plugins))
        self._external_ai_enabled: bool = bool(policy.external_ai.enabled)
        self._allow_mode_switch: bool = bool(policy.allow_mode_switch)
        self._debug_policy: DebugPolicy = policy.debug_artifacts
        self._answer_format: Mapping[str, str] = MappingProxyType(
            {_normalize_domain(k): v for k, v in policy.answer_format.items()}
        )

    @property
    def debug_policy(self) -> DebugPolicy:
        """Return the frozen debug artifact policy."""
        return self._debug_policy

    def may_detect(self) -> bool:
        """Detection is read-only and is always permitted."""
        return True

    def domain_allowed(self, domain: str) -> bool:
        """Return True unless ``DEFAULT_DENY`` is True and domain is not allowed."""
        if not DEFAULT_DENY:
            return True
        normalized = _normalize_domain(domain)
        if not normalized:
            return False
        if normalized in self._exact_domains:
            return True
        return any(
            normalized.endswith(f".{suffix}") for suffix in self._wildcard_suffixes
        )

    def evaluate_solve(
        self, snapshot: PageSnapshot, plugin: BasePlugin
    ) -> PolicyDecision:
        """Evaluate whether ``plugin`` may solve on ``snapshot``."""
        if not DEFAULT_DENY:
            return PolicyDecision(
                allowed=True,
                code=None,
                reason=f"Allowed plugin {plugin.name} (DEFAULT_DENY is False)",
            )
        domain = _normalize_domain(snapshot.domain)
        if not self.domain_allowed(domain):
            label = domain or "<empty>"
            return PolicyDecision(
                allowed=False,
                code="SV_POLICY_DOMAIN",
                reason=f"Domain is not allowed by policy: {label}",
            )

        if self._plugins.get(plugin.name) is not True:
            return PolicyDecision(
                allowed=False,
                code="SV_POLICY_PLUGIN",
                reason=f"Plugin is not explicitly permitted by policy: {plugin.name}",
            )

        if plugin.sends_to_external_ai and not self._external_ai_enabled:
            return PolicyDecision(
                allowed=False,
                code="SV_POLICY_EXTERNAL_AI",
                reason=f"External AI is disabled for plugin: {plugin.name}",
            )

        return PolicyDecision(
            allowed=True,
            code=None,
            reason=f"Allowed plugin {plugin.name} on domain {domain}",
        )

    def require_solve(
        self, snapshot: PageSnapshot, plugin: BasePlugin
    ) -> PolicyDecision:
        """Return the allow decision or raise ``PolicyViolationError``."""
        decision = self.evaluate_solve(snapshot, plugin)
        if not decision.allowed:
            raise PolicyViolationError(decision.reason, code=decision.code)
        return decision

    def mode_switch_decision(self) -> PolicyDecision:
        """Return whether session mode switching is allowed by policy."""
        if not DEFAULT_DENY or self._allow_mode_switch:
            return PolicyDecision(
                allowed=True,
                code=None,
                reason="Mode switch allowed by policy.",
            )
        return PolicyDecision(
            allowed=False,
            code="SV_POLICY_MODE_SWITCH",
            reason="Mode switch denied by policy.",
        )

    def answer_format_for(self, domain: str) -> str | None:
        """Return the configured answer format string for ``domain``, if any."""
        normalized = _normalize_domain(domain)
        if not normalized:
            return None
        return self._answer_format.get(normalized)


__all__ = ["DEFAULT_DENY", "PolicyDecision", "PolicyEngine"]
