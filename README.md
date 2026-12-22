# stealth-verify

**Status:** Phase 0 / pre-alpha (discovery and skeleton).

`stealth-verify` is a thin Python (`>=3.10`) SDK that detects verification challenges in an existing SeleniumBase session, solves them only when policy allows, verifies that they cleared, and returns a typed result.

## Built on SeleniumBase

This package is built on [SeleniumBase](https://github.com/seleniumbase/SeleniumBase), consumed as a PyPI dependency (`seleniumbase>=4.60,<5`). SeleniumBase is not forked, vendored, or copied, and this project does not implement its own stealth, fingerprinting, or humanizer code.

## Authorized use only

`stealth-verify` is intended strictly for **authorized use only** — on systems you own or are explicitly contracted to test.

- **Default-deny policy:** `PolicyEngine` denies all solving actions by default. Nothing is solved on a domain unless it is explicitly allowlisted and the plugin is enabled.
- **External AI opt-in:** Vision analysis is disabled by default; when enabled, only cropped challenge images and sanitized field context are sent.

## Development

Development uses `uv` and Python `3.10+`:

```bash
uv sync
uv run python scripts/sync_sb_reference.py
uv run python scripts/verify.py
```

See `docs/architecture.md` and `AGENTS.md` for architecture, layer boundaries, and contributor rules.
