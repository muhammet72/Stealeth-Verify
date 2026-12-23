---
name: new-plugin
description: Adds a new challenge plugin to stealth-verify (file, class, registry entry, fixture page, unit and E2E tests). Use when a new challenge type needs support. Grid, slider, and audio plugins are deferred to Phase 5 and need a user decision first.
---

# Adding a new plugin

## 0. Pre-check

- Does the active phase allow this plugin? Root `AGENTS.md` → "Active phase". If not, stop and ask.
- Does SeleniumBase already solve this challenge (`solve_captcha()` etc.)? If so, the plugin only delegates and its real contribution is `verify()`.
- Is the plugin specific to one site? If so, it is not a plugin; it is the host application's job. Stop and ask.

## 1. File skeleton

`src/stealth_verify/plugins/<name>.py`:

```python
from __future__ import annotations

from stealth_verify.contracts.adapter import Capability
from stealth_verify.contracts.models import ChallengeType
from stealth_verify.contracts.plugin import BasePlugin, Detection, SolveContext


class <Name>Plugin(BasePlugin):
    name = "<name>"
    challenge_type = ChallengeType.<TYPE>
    priority = 50
    requires = frozenset({Capability.<...>})
    sends_to_external_ai = False

    def detect(self, snap, hint):
        # Pure function. Look only at snap and hint. Never touch the browser.
        ...

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        # Work through ctx.adapter and ctx.provider. Do not write a retry loop.
        ...

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        # Look for concrete evidence of success on ctx.fresh_snapshot().
        ...
```

If needed, add a new `ChallengeType` value (public API; ask the user).

## 2. Registration

- Add it under `[project.entry-points."stealth_verify.plugins"]` in `pyproject.toml` (asks for permission).
- Registering in `default_plugins()` makes it available immediately when `DEFAULT_DENY` is `False`; strict opt-in applies only when `DEFAULT_DENY` is `True`.

## 3. Fixture

With the `fixture-page` skill, generate at least these pages under `tests/fixtures/pages/<name>/`:

- A page with the challenge (passable with the correct answer).
- A page that refreshes after a wrong answer.
- A similar page without the challenge (false positive check).

## 4. Tests

| File | Coverage |
| --- | --- |
| `tests/unit/plugins/test_<name>.py` | detect: positive, negative, hint. solve: success, `RetryableError`, missing capability. verify: passed, not passed |
| `tests/e2e/test_<name>_e2e.py` | Real SeleniumBase, local fixture, `verifier.verify(sb)` returns `SOLVED` |
| `tests/unit/test_lazy_imports.py` | If it needs an extra: `SV_EXTRA_MISSING` when the extra is absent |

## 5. Documentation

- Add a row to the "Current status" table in `src/stealth_verify/plugins/AGENTS.md` (asks for permission).
- `README.md` → list of supported challenges.

## Definition of done

Run the `pr-ready` skill.
