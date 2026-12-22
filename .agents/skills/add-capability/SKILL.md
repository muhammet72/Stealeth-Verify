---
name: add-capability
description: Adds a new capability to the SeleniumBase adapter, or adds a new SeleniumBase method to an existing capability's strategy chain. Use when a plugin needs a browser operation that is not supported yet, or when SeleniumBase ships a better method.
---

# Adding a capability

A capability is an abstract ability that lets plugins ask "can I do this?" without knowing SeleniumBase directly (for example `type.human`, `captcha.auto`). Concrete SeleniumBase methods are written only in the `adapters/seleniumbase/capabilities.py` table.

## Decide first

- A new way to do an existing capability? → Add a candidate to the chain (step 3).
- A genuinely new ability? → First add it to the `Capability` enum (step 2). This is a public API change; ask the user.
- Is the request stealth, fingerprint, or humanizer logic? → Do not add it. It is outside this project's hard boundaries.

## 1. Verify the method

Read the method's implementation in `.reference/seleniumbase/` (on the installed version; run `uv run python scripts/sync_sb_reference.py --check` first) and note the file path. Check whether it is defined on a class or attached to `sb` at runtime. Then confirm the signature in the installed package:

```bash
uv run python - <<'EOF'
import inspect, seleniumbase
from seleniumbase import BaseCase
print(seleniumbase.__version__)
print(inspect.signature(BaseCase.<method_name>))
EOF
```

For CDP methods (`sb.cdp.*`), use the signature from the docs and confirm it in the Phase 2 E2E test.

## 2. If it is a new capability

1. Add it to the `Capability` enum in `src/stealth_verify/contracts/adapter.py` with a dotted name (`category.action`).
2. Update the enum snapshot test under `tests/unit/contracts/`.
3. Add a note under "Public API" in `CHANGELOG.md`.

## 3. Add it to the strategy chain

In the `capabilities.py` table, add it to the relevant capability's candidate list in the right priority order. Each candidate carries:

- The session modes it is valid in (`modes={SessionMode.CDP, SessionMode.PURE_CDP}`).
- A `probe` check: the method exists and has the expected parameter names.
- A call adapter: a small function that maps our arguments to the SeleniumBase signature.

## 4. Tests

1. `tests/unit/adapters/test_capabilities.py`: with `fake_sb(methods=[...])`, test that the method is chosen when present, that it falls back to the next candidate when absent, and that the capability is not in the set when none exist.
2. `tests/compatibility/sb_api_snapshot.json`: add the new method's signature (`--update-snapshot`, asks for permission).
3. If a plugin will use this capability, add it to the plugin's `requires` set and update the plugin's test.

## 5. doctor output

Check that the new capability shows up in `uv run python -m stealth_verify doctor`.

## Definition of done

- `uv run pytest -m "not live and not canary"` is green.
- `uv run lint-imports` is green (plugins still do not import the adapter).
- `git diff --stat` shows only contracts, adapters, tests, and (if needed) the relevant plugin.
