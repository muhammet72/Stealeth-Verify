# stealth-verify

**Status:** Phase 3 (core plugins implemented; pre-alpha).

`stealth-verify` is a thin Python (`>=3.10`) SDK that detects verification challenges in an existing SeleniumBase session, solves them only when policy allows, verifies that they cleared, and returns a typed result.

## Supported challenges

Both built-in plugins are registered by default on `StealthVerifier()` (and declared under the `stealth_verify.plugins` entry-point group), yet **disabled by default** under the default-deny `Policy()`:

| Challenge | Plugin | Status | Notes |
| --- | --- | --- | --- |
| Cloudflare Turnstile | `turnstile` | Implemented | Delegates to SeleniumBase capabilities (`captcha.auto` → `captcha.gui_click` → `captcha.gui_keyboard`). Disabled by default (`Policy.plugins["turnstile"] = True` required). |
| Visual Q&A | `visual_qa` | Implemented (opt-in) | Crops only the target element and sends sanitized field context to Gemini (`GeminiVisionProvider`). Disabled by default; requires `Policy.plugins["visual_qa"] = True`, `Policy.external_ai.enabled = True`, and `ChallengeHint.image_selector` / `ChallengeHint.submit_selector`. |
| Grid / Slider / Audio | — | Deferred (Phase 5) | Pending user decision. |

`GeminiVisionProvider` is constructed lazily only when both `Settings.gemini_api_key` and `Settings.vision_model_primary` are configured (and no explicit `vision_provider` is passed).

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
