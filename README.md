# stealth-verify

**Typed verification-challenge handling for SeleniumBase sessions**

[![Status: alpha](https://img.shields.io/badge/status-v0.1.0%20alpha-orange)](#roadmap)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#installation)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](#license)
[![Built on SeleniumBase](https://img.shields.io/badge/built%20on-SeleniumBase%20%E2%89%A54.60%2C%3C5-blue)](https://github.com/seleniumbase/SeleniumBase)

`stealth-verify` is a thin, typed Python SDK that detects verification challenges in a host-owned SeleniumBase session, solves them when policy permits, confirms that they cleared, and returns a typed `VerificationResult`.

> **Authorized use only.** Use `stealth-verify` only on authorized systems you own or are explicitly contracted to test.

[Installation](#installation) · [Quickstart](#quickstart) · [Plugins](#built-in-plugins) · [Configuration](#configuration) · [Full reference](REFERENCE.md)

## Features

- **All four SeleniumBase session types:** `SB()`, `BaseCase`, `Driver()`, and `sb_cdp.Chrome()` are recognized automatically.
- **Sync and async APIs:** `StealthVerifier` and `AsyncStealthVerifier`.
- **Zero-hint auto-discovery:** challenge elements are located from sanitized DOM metadata, with `ChallengeHint` for explicit overrides.
- **Typed outcomes:** a frozen `VerificationResult` with stable `SV_*` error codes.
- **Operational controls:** policy, execution budget, retry backoff, and JSONL audit logging.
- **Extensible:** custom plugins, vision and audio providers, and browser adapters.

## Installation

Requires Python 3.10+ and a local Google Chrome or Chromium. On headless Linux servers, a virtual display such as `xvfb` is the most reliable option.

```bash
uv add stealth-verify        # or: pip install stealth-verify
```

| Extra                         | Adds                                    |
| ----------------------------- | --------------------------------------- |
| `stealth-verify[cv]`          | OpenCV gap matching for `slider`        |
| `stealth-verify[audio]`       | `SpeechRecognition` backend for `audio` |
| `stealth-verify[audio-local]` | Local Whisper backend for `audio`       |
| `stealth-verify[all]`         | All optional extras                     |

## Quickstart

```python
from seleniumbase import SB
from stealth_verify import Status, StealthVerifier

verifier = StealthVerifier()

with SB(uc=True, headless=True) as sb:
    sb.open("https://portal.your-org.example")
    result = verifier.verify(sb)

    if result.status in (Status.SOLVED, Status.NOT_DETECTED):
        pass  # Continue the workflow
    else:
        raise RuntimeError(f"{result.status}: {result.error_code}")
```

| `Status`          | Meaning                                           |
| ----------------- | ------------------------------------------------- |
| `SOLVED`          | Challenge detected, solved, and confirmed cleared |
| `NOT_DETECTED`    | No challenge found on the page                    |
| `FAILED`          | Solving or verification failed                    |
| `BLOCKED`         | Denied by policy                                  |
| `UNSUPPORTED`     | A required capability is missing                  |
| `BUDGET_EXCEEDED` | Time or vision-call limit reached                 |

See the reference for [other session types and async usage](REFERENCE.md#session-integration) and [all result fields](REFERENCE.md#handling-results).

## How It Works

```mermaid
flowchart LR
    A["verify(session)"] --> B["Snapshot"]
    B --> C["Detect"]
    C --> D["Policy & budget"]
    D --> E["Solve"]
    E --> F["Verify clearance"]
    F --> G["Audit"]
    G --> H["VerificationResult"]
```

SeleniumBase owns the browser, input, and upstream CAPTCHA handling. `stealth-verify` adds detection, policy, budgets, auditing, and typed results. See [Architecture](REFERENCE.md#architecture).

## Built-in Plugins

| Plugin             | Handles                                                                      | Requires                                              |
| ------------------ | ---------------------------------------------------------------------------- | ----------------------------------------------------- |
| `turnstile`        | Cloudflare Turnstile                                                         | Core                                                  |
| `upstream_captcha` | reCAPTCHA, hCaptcha, DataDome, Friendly Captcha; FunCaptcha is detected only | Core                                                  |
| `visual_qa`        | Image questions                                                              | `VisionProvider`                                      |
| `slider`           | Slider puzzles                                                               | `[cv]` or a custom `offset_calculator`                |
| `grid`             | Tile selection                                                               | `VisionProvider`                                      |
| `audio`            | Audio challenges                                                             | `[audio]` or `[audio-local]`, plus an `AudioProvider` |

See [Built-in Plugins](REFERENCE.md#built-in-plugins) and [Extending the SDK](REFERENCE.md#extending-the-sdk).

## Configuration

Settings come from keyword arguments or process environment variables. `.env` files are never loaded automatically.

| Variable                   | Purpose                                         |
| -------------------------- | ----------------------------------------------- |
| `SV_GEMINI_API_KEY`        | API key for the built-in Gemini vision provider |
| `SV_VISION_MODEL_PRIMARY`  | Primary vision model ID                         |
| `SV_VISION_MODEL_FALLBACK` | Optional fallback vision model ID               |
| `SV_BUDGET`                | Attempt, time, and vision-call limits           |

`DEFAULT_DENY` defaults to `False`, so no domain or plugin is blocked by default; pass a `Policy()` to restrict domains, plugins, or external AI. See [Configuration](REFERENCE.md#configuration) for policy, budget, audit, and debug options.

## Diagnostics

```bash
python -m stealth_verify doctor
python -m stealth_verify doctor --json
```

Reports the installed SeleniumBase version, capabilities, and upstream drift without launching a browser. See also [Error Codes](REFERENCE.md#error-codes).

## Development

```bash
uv sync --all-extras
uv run pytest -m "not e2e and not live"   # fast tests
uv run python scripts/verify.py           # full local verification suite
```

See [Development](REFERENCE.md#development), [docs/architecture.md](docs/architecture.md), [AGENTS.md](AGENTS.md), and [CHANGELOG.md](CHANGELOG.md).

## Roadmap

- Additional vision and speech-to-text providers
- Community-maintained challenge plugins
- Optional standalone HTTP service with container packaging

## License

Released under the MIT License. Built on [SeleniumBase](https://github.com/seleniumbase/SeleniumBase).
