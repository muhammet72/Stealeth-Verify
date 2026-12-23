# stealth-verify Reference

Detailed documentation for `stealth-verify`. For an introduction, see the [README](README.md).

## Contents

- [Responsibilities](#responsibilities)
- [Installation Details](#installation-details)
  - [Prerequisites](#prerequisites)
  - [Install the Package](#install-the-package)
  - [Optional Extras](#optional-extras)
- [Session Integration](#session-integration)
  - [`SB()` with a `Policy`](#sb-with-a-policy)
  - [Other Session Types](#other-session-types)
  - [Async API](#async-api)
  - [Concurrency and Instance Reuse](#concurrency-and-instance-reuse)
- [Handling Results](#handling-results)
  - [Status Values](#status-values)
- [Architecture](#architecture)
  - [Layers](#layers)
  - [Verification Pipeline](#verification-pipeline)
- [Built-in Plugins](#built-in-plugins)
  - [Priority and Requirements](#priority-and-requirements)
  - [Auto-Discovery and `ChallengeHint`](#auto-discovery-and-challengehint)
  - [Upstream CAPTCHA Providers](#upstream-captcha-providers)
  - [Visual Q&A](#visual-qa)
  - [Grid, Slider, and Audio](#grid-slider-and-audio)
- [Configuration](#configuration)
  - [Settings and Environment Variables](#settings-and-environment-variables)
  - [Policy Enforcement](#policy-enforcement)
  - [Budget and Retry Backoff](#budget-and-retry-backoff)
  - [Audit Logging](#audit-logging)
  - [Debug Artifacts](#debug-artifacts)
- [Extending the SDK](#extending-the-sdk)
  - [Custom Plugins](#custom-plugins)
  - [Custom Vision and Audio Providers](#custom-vision-and-audio-providers)
  - [Capabilities and Custom Adapters](#capabilities-and-custom-adapters)
- [Error Codes](#error-codes)
- [Diagnostics](#diagnostics)
- [Security and Authorized Use](#security-and-authorized-use)
- [Development](#development)
  - [Automated Updates](#automated-updates)
  - [CI/CD Workflows](#cicd-workflows)
  - [Maintainer Setup](#maintainer-setup)

## Responsibilities

SeleniumBase is consumed strictly as a PyPI dependency (`seleniumbase>=4.60,<5`). It is not forked, vendored, or copied, so upstream improvements to methods such as `solve_captcha()` arrive through a lockfile update, with no changes to plugin or host code.

| Delegated to SeleniumBase (upstream PyPI)                                                               | Added by `stealth-verify`                                                                        |
| ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Browser lifecycle, UC & CDP modes, stealth defaults                                                     | Single-pass sanitized `PageSnapshot` capture                                                     |
| Turnstile / Cloudflare solving (`solve_captcha()`, `uc_gui_click_captcha()`, `uc_gui_handle_captcha()`) | Priority-ordered challenge detection, classification, and zero-hint auto-discovery               |
| Human-speed typing (`cdp.press_keys()`, fallbacks)                                                      | Context-aware Vision Q&A and grid solving (crop-only, strict JSON schema)                        |
| Physical clicks (`cdp.gui_click_element()`, fallbacks)                                                  | Policy engine (`DEFAULT_DENY` switch, domain allowlists, per-plugin & external AI gates)         |
| Element screenshots (`cdp.save_screenshot(..., selector=)`)                                             | Execution `Budget`, retry/backoff loop, and JSONL `AuditSink` logging (hashed answers only)      |
| Session, cookie, and profile management                                                                 | Post-solve `verify()` confirmation and typed `VerificationResult` with stable `SV_*` error codes |

## Installation Details

### Prerequisites

Before installing and running `stealth-verify`, ensure the following are available on the host:

- **Python `>=3.10`** (`3.10`, `3.11`, `3.12`, or `3.13`).
- **Google Chrome or Chromium** installed locally (SeleniumBase drives the local browser binary).
  - **Linux / headless servers:** UC mode and GUI-based actions (`uc_gui_click_captcha`, `cdp.gui_click_element`, `drag_by_offset`) work most reliably with a virtual display such as **`xvfb`** (for example, `SB(uc=True, xvfb=True)`).
- **Package manager:** [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`.

### Install the Package

**With `uv` (recommended)**

```bash
uv add stealth-verify

# Optional extras:
uv add "stealth-verify[cv]"           # opencv-python-headless>=4.10, numpy>=1.26
uv add "stealth-verify[audio]"        # SpeechRecognition>=3.10
uv add "stealth-verify[audio-local]"  # faster-whisper>=1.0
uv add "stealth-verify[all]"          # all optional extras
```

**With `pip`**

```bash
pip install stealth-verify

# Optional extras:
pip install "stealth-verify[cv]"
pip install "stealth-verify[audio]"
pip install "stealth-verify[audio-local]"
pip install "stealth-verify[all]"
```

**From source**

If installing directly from a local clone or before a release is published to PyPI:

```bash
git clone https://github.com/your-org/stealth-verify.git
cd stealth-verify

uv sync                # core + dev group
uv sync --all-extras   # include [cv], [audio], and [audio-local]

# Or with pip in editable mode:
pip install -e ".[all]"
```

### Optional Extras

| Install target                | Extra packages                                                                                          | Plugins enabled / affected                           | External API / credentials required                                                                                                                         | Missing-extra behavior                                      |
| ----------------------------- | ------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| `stealth-verify` (core)       | `seleniumbase`, `google-genai`, `pillow`, `pydantic`, `pydantic-settings`, `httpx`, `typing-extensions` | `turnstile`, `upstream_captcha`, `visual_qa`, `grid` | **None** for `turnstile` and `upstream_captcha`. `visual_qa` and `grid` require a `VisionProvider` (e.g., `SV_GEMINI_API_KEY` + `SV_VISION_MODEL_PRIMARY`). | Core installs all runtime deps.                             |
| `stealth-verify[cv]`          | `opencv-python-headless>=4.10`, `numpy>=1.26`                                                           | `slider` (OpenCV gap matching)                       | None (runs 100% locally; `sends_to_external_ai = False`). Optional if you pass a custom `offset_calculator`.                                                | `TerminalError` (`SV_EXTRA_MISSING`) inside `solve()`.      |
| `stealth-verify[audio]`       | `SpeechRecognition>=3.10`                                                                               | `audio` with `SpeechRecognitionAudioProvider`        | Depends on recognizer method (default `recognize_google` calls Google's speech endpoint).                                                                   | `TerminalError` (`SV_EXTRA_MISSING`) inside `transcribe()`. |
| `stealth-verify[audio-local]` | `faster-whisper>=1.0`                                                                                   | `audio` with `LocalWhisperAudioProvider`             | None at runtime; downloads local Whisper weights on first model initialization.                                                                             | `TerminalError` (`SV_EXTRA_MISSING`) inside `transcribe()`. |
| `stealth-verify[all]`         | All of `[cv]`, `[audio]`, `[audio-local]`                                                               | All 6 built-in plugins + all built-in providers      | Same as each plugin above.                                                                                                                                  | —                                                           |

## Session Integration

All four SeleniumBase session types are detected automatically. `DEFAULT_DENY` defaults to `False`, so nothing is blocked by default; see [Policy Enforcement](#policy-enforcement).

### `SB()` with a `Policy`

```python
from seleniumbase import SB
from stealth_verify import Policy, StealthVerifier

policy = Policy(
    allowed_domains=("portal.your-org.example",),
    plugins={"turnstile": True},
)
verifier = StealthVerifier(policy=policy)

with SB(uc=True, headless=True) as sb:
    sb.open("https://portal.your-org.example")
    result = verifier.verify(sb)
```

### Other Session Types

<details>
<summary><b><code>BaseCase</code></b></summary>

```python
from seleniumbase import BaseCase
from stealth_verify import Policy, StealthVerifier


class PortalVerificationTest(BaseCase):
    def test_authorized_portal(self) -> None:
        self.open("https://portal.your-org.example")
        policy = Policy(
            allowed_domains=("portal.your-org.example",),
            plugins={"turnstile": True},
        )
        result = StealthVerifier(policy=policy).verify(self)
        assert result.status is not None
```

</details>

<details>
<summary><b><code>Driver()</code></b></summary>

```python
from seleniumbase import Driver
from stealth_verify import Policy, StealthVerifier

policy = Policy(
    allowed_domains=("portal.your-org.example",),
    plugins={"turnstile": True},
)
driver = Driver(headless=True)
try:
    driver.get("https://portal.your-org.example")
    result = StealthVerifier(policy=policy).verify(driver)
finally:
    driver.quit()
```

</details>

<details>
<summary><b><code>sb_cdp.Chrome()</code></b></summary>

```python
from seleniumbase import sb_cdp
from stealth_verify import Policy, StealthVerifier

policy = Policy(
    allowed_domains=("portal.your-org.example",),
    plugins={"turnstile": True},
)
cdp = sb_cdp.Chrome("https://portal.your-org.example", headless=True)
try:
    result = StealthVerifier(policy=policy).verify(cdp)
finally:
    cdp.quit()
```

</details>

### Async API

`AsyncStealthVerifier` (lazily exported from `stealth_verify`) wraps the immutable sync pipeline on a dedicated `ThreadPoolExecutor` (`max_workers=1` by default) while dispatching native async providers (`aanalyze` / `atranscribe`) and `async_sleep` onto the caller's event loop. Always use `async with` or call `await verifier.aclose()`.

```python
import asyncio
from seleniumbase import SB
from stealth_verify import AsyncStealthVerifier, Policy


async def run() -> None:
    policy = Policy(
        allowed_domains=("portal.your-org.example",),
        plugins={"turnstile": True},
    )
    async with AsyncStealthVerifier(policy=policy) as verifier:
        with SB(uc=True, headless=True) as sb:
            sb.open("https://portal.your-org.example")
            result = await verifier.averify(sb)
            assert result.status is not None


asyncio.run(run())
```

### Concurrency and Instance Reuse

`StealthVerifier` and `AsyncStealthVerifier` are immutable. Reuse a single instance per session (or share one safely across multiple sessions). Per-session locks (`SV_SESSION_BUSY`) are scoped to the verifier instance, so concurrent `verify()` calls on the same raw `sb` session through the **same** verifier return `Status.FAILED` with `error_code == "SV_SESSION_BUSY"`, whereas two separate verifier instances will not lock each other out.

## Handling Results

`verify()` always returns a frozen `VerificationResult` rather than raising expected operational errors:

| Field             | Type                    | Description                                                                                                   |
| ----------------- | ----------------------- | ------------------------------------------------------------------------------------------------------------- |
| `status`          | `Status`                | Terminal outcome of the verification run.                                                                     |
| `challenge_type`  | `ChallengeType`         | Detected challenge category (`none`, `turnstile`, `recaptcha`, `visual_qa`, `grid`, `slider`, `audio`, etc.). |
| `plugin`          | `str \| None`           | Name of the plugin that handled the challenge, if any.                                                        |
| `attempts`        | `int`                   | Number of solve attempts executed.                                                                            |
| `elapsed_time`    | `float`                 | Total elapsed duration in seconds.                                                                            |
| `vision_calls`    | `int`                   | Number of external Vision API calls performed.                                                                |
| `sb_version`      | `str`                   | Installed SeleniumBase version string.                                                                        |
| `session_mode`    | `SessionMode \| None`   | Active mode (`webdriver`, `uc`, `cdp`, `pure_cdp`), or `None` if unreadable.                                  |
| `error_code`      | `str \| None`           | Stable `SV_*` error code on failure/block/unsupported/budget exceeded.                                        |
| `error_message`   | `str \| None`           | Human-readable error context on failure, if any.                                                              |
| `audit_id`        | `str`                   | Unique ID linking this result to its emitted `AuditRecord`.                                                   |
| `debug_artifacts` | `DebugArtifact \| None` | Optional redacted screenshot payload when `DebugPolicy(enabled=True)` is set.                                 |

### Status Values

| `Status`          | Meaning                                                                                      |
| ----------------- | -------------------------------------------------------------------------------------------- |
| `SOLVED`          | A challenge was detected, solved, and confirmed cleared by `plugin.verify()`.                |
| `NOT_DETECTED`    | No challenge matched any registered plugin on the page snapshot.                             |
| `FAILED`          | Solving or verification failed (retryable or terminal; inspect `error_code`).                |
| `BLOCKED`         | Policy denied the domain, plugin, external AI usage, or mode switch (`DEFAULT_DENY = True`). |
| `UNSUPPORTED`     | Required adapter capability is missing (e.g., FunCaptcha `SV_CAP_MISSING`).                  |
| `BUDGET_EXCEEDED` | Elapsed time or Vision call limit in `Budget` was exhausted.                                 |

```python
from stealth_verify import Status, StealthVerifier

result = StealthVerifier().verify(sb)

if result.status is Status.SOLVED:
    pass  # Challenge cleared; continue workflow
elif result.status is Status.NOT_DETECTED:
    pass  # No challenge present; continue workflow
elif result.status is Status.BLOCKED:
    raise RuntimeError(f"Blocked by policy: {result.error_code} ({result.audit_id})")
elif result.status is Status.UNSUPPORTED:
    raise RuntimeError(f"Unsupported challenge: {result.challenge_type} ({result.error_code})")
elif result.status is Status.BUDGET_EXCEEDED:
    raise RuntimeError(f"Budget exhausted: {result.error_code} after {result.elapsed_time:.1f}s")
else:
    raise RuntimeError(f"Verification failed: {result.error_code} - {result.error_message}")
```

## Architecture

### Layers

Dependencies flow inward only and are enforced in CI by `import-linter` (`.importlinter`). The `core` layer never imports SeleniumBase, Gemini, Pillow, or HTTP clients. Outer layers (`adapters`, `providers`, `plugins`) remain strictly independent of one another and communicate exclusively through `contracts`.

```mermaid
flowchart TD
    host["Host Application (opens SB / BaseCase / Driver / sb_cdp)"]
    api["Public API: StealthVerifier / AsyncStealthVerifier"]

    subgraph core["core (no SeleniumBase or AI SDK imports)"]
        orch["Orchestrator"]
        pol["PolicyEngine (DEFAULT_DENY switch)"]
        bud["Budget & Retry Loop"]
        aud["AuditSink (JSONL, hashed answers)"]
        reg["PluginRegistry (priority ordered)"]
    end

    subgraph edges["Edge Layers (mutually independent)"]
        plugins["plugins: turnstile, upstream_captcha, visual_qa, slider, grid, audio"]
        adapter["adapters/seleniumbase: session.py, capabilities.py, patches.py"]
        providers["providers: GeminiVisionProvider, SpeechRecognition, LocalWhisper"]
    end

    contracts["contracts (Pydantic v2 models, Protocols, Capability, SV_ errors)"]
    sb[("SeleniumBase (PyPI >=4.60, <5)")]
    gemini[("Gemini API (google-genai)")]
    stt[("STT Backend (optional extras)")]

    host --> api
    api --> core
    core --> contracts
    orch --> reg
    orch --> pol
    orch --> bud
    orch --> aud
    api --> adapter
    api --> providers
    reg --> plugins
    plugins --> contracts
    adapter --> contracts
    providers --> contracts
    adapter --> sb
    providers --> gemini
    providers --> stt
    host -. "injects session" .-> adapter
```

### Verification Pipeline

Every call to `StealthVerifier.verify(session, hint=None)` executes the following deterministic pipeline while holding a per-session lock:

```mermaid
flowchart LR
    start["verify(session, hint)"] --> norm["SessionNormalizer & session_guard"]
    norm --> snap["PageSnapshot (single pass, sanitized)"]
    snap --> detect["PluginRegistry.detect (priority order)"]
    detect --> found{"Challenge detected?"}
    found -- No --> notdet["Status: NOT_DETECTED"]
    found -- Yes --> pol{"PolicyEngine allows?"}
    pol -- No --> blocked["Status: BLOCKED (SV_POLICY_*)"]
    pol -- Yes --> cap{"Required capabilities present?"}
    cap -- No --> unsup["Status: UNSUPPORTED (SV_CAP_MISSING)"]
    cap -- Yes --> budget{"Budget remaining?"}
    budget -- No --> bexc["Status: BUDGET_EXCEEDED (SV_BUDGET_*)"]
    budget -- Yes --> solve["plugin.solve(ctx, det)"]
    solve --> check["plugin.verify(ctx, det)"]
    check -- Cleared --> solved["Status: SOLVED"]
    check -- "Retryable failure" --> backoff["Exponential backoff"]
    backoff --> budget
    check -- "Terminal error" --> failed["Status: FAILED (SV_*)"]
    notdet --> audit["AuditSink & Optional DebugArtifact"]
    blocked --> audit
    unsup --> audit
    bexc --> audit
    solved --> audit
    failed --> audit
    audit --> res["VerificationResult"]
```

## Built-in Plugins

### Priority and Requirements

When `StealthVerifier(plugins=None)` is constructed, all 6 built-in plugins are registered via `default_plugins()` and dispatched in descending `priority` order (ties broken alphabetically by `name`):

| Priority | Plugin `name`      | `ChallengeType`                 | `requires` (`Capability`)                         | `sends_to_external_ai` | Extra / Provider                               |
| -------- | ------------------ | ------------------------------- | ------------------------------------------------- | ---------------------- | ---------------------------------------------- |
| `100`    | `turnstile`        | `TURNSTILE`                     | _(none)_                                          | `False`                | Core (delegates to SB `captcha.*`)             |
| `90`     | `upstream_captcha` | `UNKNOWN` (emits provider type) | _(none)_                                          | `False`                | Core (delegates to SB `captcha.*`)             |
| `50`     | `visual_qa`        | `VISUAL_QA`                     | `screenshot.element`, `type.human`, `click.plain` | `True`                 | Core + `VisionProvider`                        |
| `45`     | `slider`           | `SLIDER`                        | `screenshot.element`, `drag.offset`               | `False`                | `[cv]` (or custom `offset_calculator`)         |
| `40`     | `grid`             | `GRID`                          | `screenshot.element`, `click.plain`               | `True`                 | Core + `VisionProvider`                        |
| `35`     | `audio`            | `AUDIO`                         | `media.read`, `type.human`, `click.plain`         | `True`                 | `[audio]` or `[audio-local]` + `AudioProvider` |

Third-party plugins discovered via `[project.entry-points."stealth_verify.plugins"]` load automatically when `DEFAULT_DENY` is `False`, or when listed in `Settings.enabled_plugins` when `DEFAULT_DENY` is `True`.

### Auto-Discovery and `ChallengeHint`

When `hint=None`, `PageSnapshot` enriches a single-pass DOM capture with sanitized `images`, `buttons`, `audios`, and `controls` (`PageElement`) plus `IframeInfo.title` and `IframeInfo.data_attrs` (attribute names only). Shared scoring helpers in `stealth_verify.plugins._auto_select` then select selectors automatically:

- **`visual_qa`, `grid`, `slider`, and `audio`** auto-discover their required elements (image/container, answer input, submit button, valid-size tile group with `4`/`6`/`9`/`12`/`16` tiles, slider handle/track/background, or `<audio>` element) and emit detections at confidence **`0.75`**.
- **Explicit `ChallengeHint` override** skips auto-discovery and emits detections at confidence **`1.0`**.
- **Auto-discovery limits:** Pages lacking semantic keywords, ARIA roles, stable ancestor `id`/`data-testid`/`name` attributes, or `data-index`/`data-tile`/`data-idx` markers (e.g., deeply custom canvas puzzles or unlabeled inputs) may fall back to heuristic detection (`0.55`) or require an explicit `ChallengeHint`. Plain `<input type="range">` controls are intentionally rejected to avoid false positives.
- **Dangerous-control filtering:** `_auto_select.is_dangerous()` excludes elements matching terms such as `logout`, `log-out`, `signout`, `delete`, `remove`, `cancel`, `close`, `dismiss`, and `logo`. Known captcha-provider response token fields (`cf-turnstile-response`, `g-recaptcha-response`, `h-captcha-response`, `frc-captcha-solution`, `fc-token`, `funcaptcha-token`) and provider widget classes are never selected as free-text inputs or grid tiles.

### Upstream CAPTCHA Providers

`UpstreamCaptchaPlugin` (`priority = 90`, `sends_to_external_ai = False`) detects third-party widgets from sanitized snapshot metadata and delegates solving to SeleniumBase capabilities in `SOLVE_CHAIN` order (`captcha.auto` -> `captcha.gui_click` -> `captcha.gui_keyboard`). It contains no stealth or humanizer code.

| Provider                 | `ChallengeType`    | Detection markers                                                                                                                                                                                    | Solving behavior                                                                                                            |
| ------------------------ | ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Google reCAPTCHA         | `RECAPTCHA`        | `recaptcha.net` iframe, corroborated `google.com` / `gstatic.com` iframe (requires iframe `title`, `g-recaptcha-response` token, or `.g-recaptcha` control), token input/textarea, or `.g-recaptcha` | Delegates to `SOLVE_CHAIN`; `UNSUPPORTED` / `SV_CAP_MISSING` if session lacks captcha capabilities                          |
| hCaptcha / Incapsula     | `HCAPTCHA`         | `hcaptcha.com` iframe, `h-captcha-response` token input/textarea, or `.h-captcha` (`data-hcaptcha-widget-id` supporting)                                                                             | Delegates to `SOLVE_CHAIN`; `UNSUPPORTED` / `SV_CAP_MISSING` if unavailable                                                 |
| DataDome                 | `DATADOME`         | `captcha-delivery.com` iframe (exact or subdomain host match only)                                                                                                                                   | Delegates to `SOLVE_CHAIN`; `UNSUPPORTED` / `SV_CAP_MISSING` if unavailable                                                 |
| Friendly Captcha         | `FRIENDLY_CAPTCHA` | `friendlycaptcha.com` / `friendlycaptcha.eu` iframe, `frc-captcha-solution` token, or `.frc-captcha` (`data--frc-frame-id` supporting)                                                               | Delegates to `SOLVE_CHAIN`; `UNSUPPORTED` / `SV_CAP_MISSING` if unavailable                                                 |
| FunCaptcha (Arkose Labs) | `FUNCAPTCHA`       | `arkoselabs.com` / `funcaptcha.com` iframe, `fc-token` / `funcaptcha-token` token, or `.funcaptcha` (checked first)                                                                                  | **Not supported (F1):** raises `CapabilityMissingError(SV_CAP_MISSING)` before touching the adapter -> `Status.UNSUPPORTED` |

> **F1 — FunCaptcha `UNSUPPORTED`:** Upstream SeleniumBase `v4.60.4` contains no `funcaptcha` or `arkose` solver under `seleniumbase/`. `UpstreamCaptchaPlugin` detects FunCaptcha solely for classification and immediately returns `Status.UNSUPPORTED` with error code `SV_CAP_MISSING` (and `verify()` always returns `False`).

### Visual Q&A

`VisualQAPlugin` crops only the target challenge element (`send = "crop_only"`) and sends sanitized field context (`placeholder`, `aria-label`, `label`, each `<= 200` chars) to a `VisionProvider`. `StealthVerifier` constructs `GeminiVisionProvider` lazily only when `vision_provider` is `None` and both `Settings.gemini_api_key` and `Settings.vision_model_primary` are set.

Set environment variables via the process environment (`.env` files are **never** loaded automatically):

```bash
# bash / zsh
export SV_GEMINI_API_KEY="your-gemini-api-key"
export SV_VISION_MODEL_PRIMARY="your-primary-vision-model"
export SV_VISION_MODEL_FALLBACK="your-fallback-vision-model"  # optional (attempt >= 2)
```

```powershell
# PowerShell
$env:SV_GEMINI_API_KEY = "your-gemini-api-key"
$env:SV_VISION_MODEL_PRIMARY = "your-primary-vision-model"
$env:SV_VISION_MODEL_FALLBACK = "your-fallback-vision-model"
```

```python
from seleniumbase import SB
from stealth_verify import (
    ChallengeHint,
    ExternalAIPolicy,
    Policy,
    Settings,
    StealthVerifier,
)

settings = Settings()
policy = Policy(
    allowed_domains=("portal.your-org.example",),
    plugins={"visual_qa": True},
    external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
)
hint = ChallengeHint(
    image_selector="#captchaImage",
    input_selectors=("#captchaInput",),
    submit_selector="#submitBtn",
)
verifier = StealthVerifier(settings=settings, policy=policy)

with SB(uc=True, headless=True) as sb:
    sb.open("https://portal.your-org.example")
    result = verifier.verify(sb, hint=hint)
```

### Grid, Slider, and Audio

- **Grid (`grid`, core — no extra):** Crops the grid image/container, asks a `VisionProvider` for 1-based tile indexes, clicks them, and optionally submits.
- **Slider (`slider`, optional `[cv]` extra):** Crops the background (and optional piece) image, computes horizontal offset via OpenCV (`cv2`/`numpy`, lazy-imported; or pass `SliderPlugin(offset_calculator=...)`), and drags the handle. Runs locally (`sends_to_external_ai = False`).
- **Audio (`audio`, optional `[audio]` or `[audio-local]` extra):** Reads same-origin `<audio>` bytes via `media.read`, transcribes with an injected `AudioProvider` (`SpeechRecognitionAudioProvider` or `LocalWhisperAudioProvider`), types the answer, and submits. `sends_to_external_ai = True`.

```python
from stealth_verify import (
    ChallengeHint,
    ChallengeType,
    ExternalAIPolicy,
    Policy,
    StealthVerifier,
)
from stealth_verify.providers import (
    LocalWhisperAudioProvider,
    SpeechRecognitionAudioProvider,
)

policy = Policy(
    allowed_domains=("portal.your-org.example",),
    plugins={"grid": True, "slider": True, "audio": True},
    external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
)

# Local Whisper STT (requires [audio-local]); alternatively use SpeechRecognitionAudioProvider (requires [audio]):
local_audio = LocalWhisperAudioProvider(model_size="tiny", device="cpu", compute_type="int8")
_online_audio = SpeechRecognitionAudioProvider(language="en-US")

verifier = StealthVerifier(
    policy=policy,
    audio_provider=local_audio,
)

grid_hint = ChallengeHint(
    image_selector="#gridImage",
    tile_selectors=("#tile1", "#tile2", "#tile3", "#tile4"),
    submit_selector="#submitBtn",
)
slider_hint = ChallengeHint(
    image_selector="#sliderBg",
    track_selector="#sliderPiece",
    slider_selector="#sliderHandle",
)
audio_hint = ChallengeHint(
    challenge_type=ChallengeType.AUDIO,
    audio_selector="#challengeAudio",
    input_selectors=("#audioInput",),
    submit_selector="#submitBtn",
)
```

## Configuration

### Settings and Environment Variables

`Settings` (`pydantic-settings`, `env_prefix="SV_"`, `frozen=True`) reads **only** explicit keyword arguments and process environment variables. `.env` files and secrets directories are intentionally **never** loaded automatically. To use a `.env` file during local development, pass it explicitly with `uv run --env-file .env python your_script.py`.

| Environment variable       | `Settings` field        | Type                | Default    | Description                                                                |
| -------------------------- | ----------------------- | ------------------- | ---------- | -------------------------------------------------------------------------- |
| `SV_GEMINI_API_KEY`        | `gemini_api_key`        | `SecretStr \| None` | `None`     | API key for `GeminiVisionProvider`.                                        |
| `SV_VISION_MODEL_PRIMARY`  | `vision_model_primary`  | `str \| None`       | `None`     | Primary Vision model ID (no hard-coded default).                           |
| `SV_VISION_MODEL_FALLBACK` | `vision_model_fallback` | `str \| None`       | `None`     | Optional fallback Vision model ID used on attempt `>= 2`.                  |
| `SV_ENABLED_PLUGINS`       | `enabled_plugins`       | `tuple[str, ...]`   | `()`       | Explicit allowlist of third-party entry-point plugin names.                |
| `SV_BUDGET`                | `budget`                | `Budget`            | `Budget()` | Per-call limits (`max_attempts`, `max_total_seconds`, `max_vision_calls`). |
| `SV_BACKOFF_BASE_SECONDS`  | `backoff_base_seconds`  | `float`             | `0.5`      | Base delay for exponential retry backoff.                                  |
| `SV_BACKOFF_MAX_SECONDS`   | `backoff_max_seconds`   | `float`             | `8.0`      | Maximum delay cap for exponential retry backoff.                           |

### Policy Enforcement

Enforcement is governed by a single central switch in `stealth_verify.core.policy.DEFAULT_DENY` (default `False`). When `False`, `PolicyEngine`, `PluginRegistry` entry-point discovery, and mode switching block nothing. Set `DEFAULT_DENY = True` to enforce strict allowlist/opt-in checks via `Policy`:

- `allowed_domains`: Exact hostnames or single-leading-wildcard `*.domain.tld` patterns.
- `plugins`: Explicit `dict[str, bool]` permission flags per plugin name.
- `external_ai`: `ExternalAIPolicy(enabled=False, provider=None, send="crop_only")`.
- `allow_mode_switch`: Defaults to `False` (never silently switches a host session from UC to CDP when enforced).
- `answer_format`: Per-domain format strings for multi-part Vision answers, supporting `{parts_joined}` (falls back to `value` if `parts` is empty).
- `debug_artifacts`: `DebugPolicy(enabled=False, max_bytes=200_000, redact=True)`.

```python
from stealth_verify import (
    ChallengeHint,
    ChallengeType,
    DebugPolicy,
    ExternalAIPolicy,
    Policy,
    StealthVerifier,
)

policy = Policy(
    allowed_domains=("*.your-org.example",),
    plugins={"turnstile": True, "visual_qa": True},
    external_ai=ExternalAIPolicy(enabled=True, provider="gemini", send="crop_only"),
    allow_mode_switch=False,
    answer_format={"portal.your-org.example": "{parts_joined}"},
    debug_artifacts=DebugPolicy(enabled=True, max_bytes=200_000, redact=True),
)
# Optionally force a specific plugin via ChallengeHint.challenge_type.
hint = ChallengeHint(challenge_type=ChallengeType.TURNSTILE)
verifier = StealthVerifier(policy=policy)
```

### Budget and Retry Backoff

Every `verify()` call enforces execution limits through `Budget`:

```python
from stealth_verify import Budget, Settings, StealthVerifier

settings = Settings(
    budget=Budget(
        max_attempts=3,
        max_total_seconds=60.0,
        max_vision_calls=4,
    ),
    backoff_base_seconds=0.5,
    backoff_max_seconds=8.0,
)
verifier = StealthVerifier(settings=settings)
```

Exceeding `max_total_seconds` returns `Status.BUDGET_EXCEEDED` with `SV_BUDGET_TIME`; exceeding `max_vision_calls` returns `Status.BUDGET_EXCEEDED` with `SV_BUDGET_VISION`.

### Audit Logging

Every `verify()` call emits a deterministic single-line JSONL `AuditRecord` containing `timestamp`, `audit_id`, `domain`, `plugin`, `policy_decision`, `policy_reason`, `status`, `error_code`, `attempts`, `vision_calls`, `model`, `sb_version`, `session_mode`, `answer_hashes`, and `ambiguous_plugins`. No images, raw answers, cookies, or full URLs are ever written.

Built-in sinks:

- `LoggingAuditSink(logger_name="stealth_verify.audit", level=logging.INFO)` _(default)_
- `FileAuditSink(path, mkdir_parents=False)` _(thread-safe UTF-8 JSONL append)_
- `CallbackAuditSink(fn)` _(forwards each `AuditRecord` to a callable)_

```python
from stealth_verify import (
    AuditRecord,
    CallbackAuditSink,
    FileAuditSink,
    LoggingAuditSink,
    StealthVerifier,
)


def on_audit(record: AuditRecord) -> None:
    if record.error_code:
        print(f"audit={record.audit_id} status={record.status} code={record.error_code}")


verifier = StealthVerifier(
    audit_sinks=[
        LoggingAuditSink(),
        FileAuditSink("logs/verify_audit.jsonl", mkdir_parents=True),
        CallbackAuditSink(on_audit),
    ]
)
```

### Debug Artifacts

When `DebugPolicy(enabled=True, max_bytes=200_000, redact=True)` is configured:

- `VerificationResult.debug_artifacts` contains a sanitized URL (query strings, fragments, and userinfo stripped) and a PNG viewport screenshot with all visible input bounding boxes masked in solid black.
- Screenshots are compressed/downscaled or dropped to stay strictly within `max_bytes` (`truncated=True` when reduced/dropped).
- **Fail-closed:** if bounding-box collection fails while `redact=True`, no unmasked screenshot is attached.
- When disabled (default `enabled=False`), no screenshot work runs and `debug_artifacts` is `None`.

## Extending the SDK

### Custom Plugins

To support a custom or proprietary verification widget, subclass `BasePlugin` (`stealth_verify.contracts`) and implement `detect()`, `solve()`, and `verify()`:

```python
from typing import ClassVar

from stealth_verify import (
    BasePlugin,
    Capability,
    ChallengeHint,
    ChallengeType,
    Detection,
    PageSnapshot,
    SolveContext,
    StealthVerifier,
)


class CustomButtonPlugin(BasePlugin):
    name: ClassVar[str] = "custom_button"
    challenge_type: ClassVar[ChallengeType] = ChallengeType.UNKNOWN
    priority: ClassVar[int] = 60
    requires: ClassVar[frozenset[Capability]] = frozenset({Capability.CLICK_PLAIN})
    sends_to_external_ai: ClassVar[bool] = False

    def detect(
        self, snap: PageSnapshot, hint: ChallengeHint | None
    ) -> Detection | None:
        for btn in snap.buttons:
            if btn.element_id == "verify-human-btn":
                return Detection(
                    plugin=self.name,
                    challenge_type=self.challenge_type,
                    confidence=0.9,
                    submit_selector=btn.selector,
                )
        return None

    def solve(self, ctx: SolveContext, det: Detection) -> None:
        if det.submit_selector is not None:
            ctx.adapter.click(det.submit_selector)

    def verify(self, ctx: SolveContext, det: Detection) -> bool:
        after = ctx.adapter.snapshot()
        return all(btn.element_id != "verify-human-btn" for btn in after.buttons)


# Option A: Direct injection (replaces default_plugins(); include built-ins if desired).
verifier = StealthVerifier(plugins=[CustomButtonPlugin()])
```

> **Note on direct injection:** Passing `plugins=[...]` explicitly suppresses implicit entry-point discovery unless `Settings.enabled_plugins` or `entry_points_fn` is also supplied.

#### Packaging as an Entry-Point Plugin

Register your plugin in your own package's `pyproject.toml`:

```toml
[project.entry-points."stealth_verify.plugins"]
custom_button = "my_pkg.plugins:CustomButtonPlugin"
```

Entry-point validation rules enforced by `PluginRegistry`:

1. The target must be a `BasePlugin` subclass (instantiated with no required arguments).
2. The entry-point name must match `Plugin.name` exactly.
3. `requires` must be a `frozenset` of `Capability` enum members.
4. When `DEFAULT_DENY` is `False`, discovered valid entry points load automatically. When `DEFAULT_DENY` is `True`, only names listed in `Settings.enabled_plugins` are loaded.

### Custom Vision and Audio Providers

Replace Gemini or the built-in STT providers with any custom VLM, LLM, or speech service by implementing the corresponding protocol:

- **Vision:** `VisionProvider` (`def analyze(self, req: VisionRequest) -> VisionResponse`) and/or `AsyncVisionProvider` (`async def aanalyze(self, req: VisionRequest) -> VisionResponse`).
- **Audio:** `AudioProvider` (`def transcribe(self, audio: bytes, mime: str) -> str`) and/or `AsyncAudioProvider` (`async def atranscribe(self, audio: bytes, mime: str) -> str`).

```python
from stealth_verify import StealthVerifier
from stealth_verify.contracts import FieldAnswer, VisionRequest, VisionResponse


class CustomVisionProvider:
    def analyze(self, req: VisionRequest) -> VisionResponse:
        answers = {
            field.field_id: FieldAnswer(value="example", parts=("example",), confidence=0.95)
            for field in req.expected_fields
        }
        return VisionResponse(fields=answers, refused=False, model="custom-vlm-1")


class CustomAudioProvider:
    def transcribe(self, audio: bytes, mime: str) -> str:
        return "transcribed text"


verifier = StealthVerifier(
    vision_provider=CustomVisionProvider(),
    audio_provider=CustomAudioProvider(),
)
```

For `AsyncStealthVerifier`, implement `async def aanalyze(self, req: VisionRequest) -> VisionResponse` or `async def atranscribe(self, audio: bytes, mime: str) -> str` so calls run natively on the caller's event loop.

### Capabilities and Custom Adapters

Plugins never call SeleniumBase directly — they only declare `requires: frozenset[Capability]` and invoke methods on `BrowserAdapter`. You can also pass any `@runtime_checkable BrowserAdapter` implementation directly to `verify()` (useful for deterministic unit tests or custom browser backends).

| `Capability`           | Value                  | Purpose                                                         |
| ---------------------- | ---------------------- | --------------------------------------------------------------- |
| `CAPTCHA_AUTO`         | `captcha.auto`         | Automatic upstream captcha solving (e.g., `solve_captcha()`)    |
| `CAPTCHA_GUI_CLICK`    | `captcha.gui_click`    | GUI click captcha fallback (e.g., `uc_gui_click_captcha()`)     |
| `CAPTCHA_GUI_KEYBOARD` | `captcha.gui_keyboard` | GUI keyboard captcha fallback (e.g., `uc_gui_handle_captcha()`) |
| `TYPE_HUMAN`           | `type.human`           | Human-speed typing (e.g., `cdp.press_keys()` with fallbacks)    |
| `CLICK_PHYSICAL`       | `click.physical`       | Physical GUI click (e.g., `cdp.gui_click_element()`)            |
| `CLICK_PLAIN`          | `click.plain`          | Standard element click (`cdp.click()` / WebDriver click)        |
| `SCREENSHOT_ELEMENT`   | `screenshot.element`   | Cropped PNG screenshot for a CSS selector                       |
| `DOM_READ`             | `dom.read`             | Sanitized DOM snapshot capture and read-only inspection         |
| `DRAG_OFFSET`          | `drag.offset`          | Relative drag by `(dx, dy)` pixels for slider puzzles           |
| `MEDIA_READ`           | `media.read`           | Same-origin `<audio>` byte & MIME type extraction               |

## Error Codes

Callers and orchestrators should always branch on `result.error_code` / `exc.code`, never on human-readable message strings:

| Code                       | `Status`          | Exception                | Description                                                          |
| -------------------------- | ----------------- | ------------------------ | -------------------------------------------------------------------- |
| `SV_RETRYABLE`             | `FAILED`          | `RetryableError`         | Generic transient failure eligible for retry.                        |
| `SV_TIMEOUT`               | `FAILED`          | `RetryableError`         | Browser, adapter, or provider operation timed out.                   |
| `SV_VERIFY_FAILED`         | `FAILED`          | `RetryableError`         | Post-solve verification check did not confirm clearance.             |
| `SV_VISION_LOW_CONFIDENCE` | `FAILED`          | `RetryableError`         | Vision response failed confidence or field validation checks.        |
| `SV_VISION_UPSTREAM`       | `FAILED`          | `RetryableError`         | Transient Vision provider failure (e.g., 429, 5xx, transport error). |
| `SV_TERMINAL`              | `FAILED`          | `TerminalError`          | Generic non-retryable failure.                                       |
| `SV_CONFIG_INVALID`        | `FAILED`          | `TerminalError`          | Invalid SDK or provider configuration.                               |
| `SV_EXTRA_MISSING`         | `FAILED`          | `TerminalError`          | Required optional dependency extra is not installed.                 |
| `SV_SESSION_BUSY`          | `FAILED`          | `TerminalError`          | Concurrent `verify()` call attempted on an active session.           |
| `SV_VISION_REQUEST`        | `FAILED`          | `TerminalError`          | Invalid Vision request, schema mismatch, or 4xx/auth error.          |
| `SV_INTERNAL`              | `FAILED`          | `TerminalError`          | Unexpected internal error.                                           |
| `SV_CAP_MISSING`           | `UNSUPPORTED`     | `CapabilityMissingError` | Adapter lacks a capability required by the matched plugin.           |
| `SV_POLICY_DOMAIN`         | `BLOCKED`         | `PolicyViolationError`   | Page domain is not allowed by the policy allowlist.                  |
| `SV_POLICY_PLUGIN`         | `BLOCKED`         | `PolicyViolationError`   | Matched plugin is not explicitly permitted by policy.                |
| `SV_POLICY_EXTERNAL_AI`    | `BLOCKED`         | `PolicyViolationError`   | External AI usage is disabled or provider is not allowed.            |
| `SV_POLICY_MODE_SWITCH`    | `BLOCKED`         | `PolicyViolationError`   | Session mode switch is disallowed by policy.                         |
| `SV_BUDGET_TIME`           | `BUDGET_EXCEEDED` | `BudgetExceededError`    | Total elapsed time exceeded the configured budget.                   |
| `SV_BUDGET_VISION`         | `BUDGET_EXCEEDED` | `BudgetExceededError`    | External Vision call count exceeded the configured budget.           |

## Diagnostics

Inspect the installed SeleniumBase version, active patches, capability strategy table, and any upstream drift without launching a browser:

```bash
python -m stealth_verify doctor
python -m stealth_verify doctor --json
```

Exit codes: `0` when SeleniumBase is installed (even if drift is reported), `2` when SeleniumBase is missing.

## Security and Authorized Use

`stealth-verify` is strictly for **authorized use only**: on systems you own or are explicitly contracted to test.

- **Policy defaults:** With `DEFAULT_DENY = False` (the default), `PolicyEngine`, `PluginRegistry`, and the test network guard block nothing. See [Policy Enforcement](#policy-enforcement).
- **No own stealth code:** No fingerprint spoofing, user-agent rotation, proxy rotation, or custom mouse/keyboard humanizer is implemented.
- **Minimal external data:** Vision requests contain only cropped challenge elements and sanitized field context (`send = "crop_only"`). Audio challenges send the challenge's audio bytes to the configured `AudioProvider`; `LocalWhisperAudioProvider` transcribes them on the host, while the default `SpeechRecognitionAudioProvider` recognizer calls Google's speech endpoint.
- **Secret hygiene:** `.env` files are never auto-loaded, API keys are held as Pydantic `SecretStr`, and audit logs store answer hashes only.

## Development

Development uses `uv` and Python `3.10+`:

```bash
uv sync                                   # install, including the dev group
uv sync --all-extras                      # include [cv], [audio], and [audio-local]
uv run pytest -m "not e2e and not live"   # fast tests (unit, golden, lazy import)
uv run pytest -m e2e                      # real SeleniumBase + local fixture pages
uv run pytest tests/compatibility         # SeleniumBase contract tests
uv run ruff check . && uv run ruff format --check .
uv run mypy src
uv run lint-imports
uv run python -m stealth_verify doctor    # SB version, mode, capability report
uv run python scripts/sync_agent_config.py --check
uv run python scripts/verify.py           # full local verification suite
uv run python scripts/sync_sb_reference.py          # reference checkout on installed SB version
uv run python scripts/sync_sb_reference.py --check  # exit 1 if missing, modified, or wrong tag
```

See [docs/architecture.md](docs/architecture.md), [AGENTS.md](AGENTS.md), and [CHANGELOG.md](CHANGELOG.md) for architecture decisions, layer rules, contributor guidelines, and release history.

### Automated Updates

Compatibility with frequent SeleniumBase releases relies on runtime capability probing, contract tests, Renovate, and a nightly canary matrix:

```mermaid
flowchart LR
    rel["New SeleniumBase release on PyPI"] --> ren["Renovate PR (updates uv.lock)"]
    ren --> ci["CI: unit, contract, fixture E2E"]
    ci --> ok{"CI green?"}
    ok -- Yes --> merge["Auto-merge (minor / patch only)"]
    ok -- No --> fix["Fix inside adapter (capabilities.py / patches.py)"]
    fix --> ci
    rel -. "nightly matrix" .-> canary["Canary: locked / latest-pypi / sb-master"]
    canary -- "on failure" --> issue["GitHub issue (doctor.json + capability-diff.md)"]
    issue --> fix
```

### CI/CD Workflows

- **Renovate (`renovate.json`):** Runs daily (`before 6am`, `Europe/Istanbul`) over `pep621` (`rangeStrategy: update-lockfile`) and `github-actions` (`pinDigests: true`). Auto-merge via PR (`automergeType: pr`) is enabled **only** for `seleniumbase` and `google-genai` `minor`/`patch` updates when CI passes; majors, all other packages, and actions require manual review.
- **Nightly canary (`.github/workflows/canary.yml`):** Runs daily and on `workflow_dispatch` against `locked`, `latest-pypi`, and `sb-master` SeleniumBase. Upgrades occur in the virtualenv only (`git diff --exit-code -- uv.lock pyproject.toml`), running `tests/compatibility`, `tests/e2e`, and `tests/canary`. Failures open/comment on a GitHub issue labeled `canary` with `doctor.json` and `capability-diff.md`.
- **Weekly live Vision eval (`.github/workflows/live-eval.yml`):** Runs weekly inside the protected `live` GitHub environment using an in-memory synthetic generator and uploads an accuracy-only `eval-report.json` artifact (no answers, images, prompts, or secrets).
- **Release (`.github/workflows/release.yml`):** Triggered only on `push` of tags matching `v*`. Verifies on Python 3.10, checks tag matches `v<package-version>`, builds with `uv build`, and publishes to PyPI via OIDC Trusted Publishing (`permissions: {id-token: write}`, `environment: pypi`).

### Maintainer Setup

<details>
<summary><b>One-time repository setup</b></summary>

1. Install the **Renovate** GitHub App on the repository.
2. Protect `main` with required CI status checks from `.github/workflows/ci.yml`.
3. Create GitHub Environments named `pypi` and `live`, ideally configured with required reviewers.
4. Register a **PyPI pending trusted publisher** for `stealth-verify` bound to workflow `release.yml` and environment `pypi`.
5. Configure environment settings for `live-eval.yml`:
   - Secret `GEMINI_API_KEY` (scoped to the `live` environment)
   - Variable `SV_VISION_MODEL_PRIMARY`
   - Optional variable `SV_EVAL_MIN_ACCURACY` (when unset, live eval is report-only)

</details>
