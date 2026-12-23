# stealth-verify

**Status:** `v0.1.0` (alpha)

`stealth-verify` is a thin Python (`>=3.10`) SDK that detects verification challenges in a host-owned SeleniumBase session, solves them only when policy allows, verifies that they cleared, and returns a typed `VerificationResult`.

## Installation

```bash
uv add stealth-verify
```

Optional extras (`cv`, `audio`, `audio-local`, and `all`) install the dependencies for slider OpenCV matching and audio speech-to-text providers only when needed:

```bash
uv add "stealth-verify[cv]"           # opencv-python-headless>=4.10, numpy>=1.26
uv add "stealth-verify[audio]"        # SpeechRecognition>=3.10
uv add "stealth-verify[audio-local]"  # faster-whisper>=1.0
uv add "stealth-verify[all]"          # all optional extras
```

## Quickstart

Every session is passed directly to `StealthVerifier.verify(session, hint=...)`. The central switch `stealth_verify.core.policy.DEFAULT_DENY` defaults to `False`, so `StealthVerifier().verify(session)` blocks nothing by default. Set `DEFAULT_DENY = True` only if you want strict allowlist/opt-in enforcement via `Policy(...)`.

```python
from seleniumbase import SB
from stealth_verify import Status, StealthVerifier

with SB(uc=True, headless=True) as sb:
    sb.open("https://portal.your-org.example")
    # DEFAULT_DENY is False by default: no domain or plugin is blocked.
    result = StealthVerifier().verify(sb)
    assert result.status is not Status.BLOCKED
```

### `SB()` context manager (explicit allowlist)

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

### `BaseCase`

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

### `Driver()`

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

### `sb_cdp.Chrome()`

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

### Visual Q&A with `GeminiVisionProvider`

`VisualQAPlugin` supports zero-hint auto-discovery for standard discoverable challenge pages and accepts an explicit `ChallengeHint` override when needed. It requires:

1. `Policy.plugins["visual_qa"] = True` and an allowlisted domain (when `DEFAULT_DENY = True`).
2. `ExternalAIPolicy(enabled=True, provider="gemini")` (only the cropped challenge element and sanitized field context leave the host).
3. Optional `ChallengeHint` with `image_selector`, `input_selectors`, and `submit_selector` (required only when auto-discovery cannot identify custom or unlabeled markup).
4. `Settings` environment variables (`.env` files and secrets directories are never loaded automatically; supply them via the process environment or explicit `Settings(...)` kwargs):
   - `SV_GEMINI_API_KEY`: API key stored as a Pydantic `SecretStr`
   - `SV_VISION_MODEL_PRIMARY`: primary Vision model identifier (no hard-coded default)
   - `SV_VISION_MODEL_FALLBACK`: optional fallback model identifier used on retry attempt `>= 2`

```python
from seleniumbase import SB
from stealth_verify import (
    ChallengeHint,
    ExternalAIPolicy,
    Policy,
    Settings,
    StealthVerifier,
)

# Reads SV_GEMINI_API_KEY, SV_VISION_MODEL_PRIMARY, and optional SV_VISION_MODEL_FALLBACK
# from the process environment (never from a .env file).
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

`StealthVerifier` constructs `GeminiVisionProvider` lazily only when `vision_provider` is `None` and both `Settings.gemini_api_key` and `Settings.vision_model_primary` are set.

### Async API (`AsyncStealthVerifier`)

`AsyncStealthVerifier` wraps the immutable sync pipeline on a dedicated thread pool while running native async providers (`aanalyze` / `atranscribe`) and `async_sleep` on the caller's event loop. Always call `await verifier.aclose()` or use `async with`.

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

### Zero-hint auto-discovery

When `hint=None`, `StealthVerifier().verify(sb)` enriches a single-pass `PageSnapshot` with sanitized `images`, `buttons`, `audios`, and `controls` metadata (`PageElement`) plus `IframeInfo.title` and `IframeInfo.data_attrs`, then runs the shared scoring helpers in `stealth_verify.plugins._auto_select`:

- **`visual_qa`, `grid`, `slider`, and `audio`** auto-discover their required selectors (image/container, input fields, submit button, valid-size tile group with `4`/`6`/`9`/`12`/`16` tiles, slider handle/track/background, or `<audio>` element) and emit detections at confidence `0.75`. Pass an explicit `ChallengeHint` to override auto-discovery (`confidence = 1.0`).
- **Auto-discovery limits**: pages whose widgets lack semantic keywords, ARIA roles, stable ancestor `id`/`data-testid`/`name` attributes, or recognizable `data-index`/`data-tile`/`data-idx` markers (for example, deeply custom canvas puzzles or unlabeled inputs) may fall back to heuristic detection (`0.55`) or require an explicit `ChallengeHint`. Plain `<input type="range">` controls are intentionally rejected to avoid false positives.
- **Dangerous-control filtering**: `_auto_select.is_dangerous()` excludes elements matching action/logo terms such as `logout`, `log-out`, `signout`, `delete`, `remove`, `cancel`, `close`, `dismiss`, and `logo`. Known captcha-provider response token fields (`cf-turnstile-response`, `g-recaptcha-response`, `h-captcha-response`, `frc-captcha-solution`, `fc-token`, `funcaptcha-token`) and provider widget classes are never chosen as free-text answer inputs or grid tiles.

```python
from seleniumbase import SB
from stealth_verify import StealthVerifier

with SB(headless=True) as sb:
    sb.open("https://portal.your-org.example")
    # hint=None runs auto-discovery across all registered default_plugins().
    result = StealthVerifier().verify(sb)
    assert result.status is not None
```

### Upstream CAPTCHA providers (`upstream_captcha`)

`UpstreamCaptchaPlugin` (`priority = 90`, `sends_to_external_ai = False`, `requires = frozenset()`) detects third-party widgets from sanitized snapshot metadata and delegates solving to SeleniumBase capabilities in `SOLVE_CHAIN` order (`captcha.auto` → `captcha.gui_click` → `captcha.gui_keyboard`). It contains no stealth or humanizer code.

| Provider | `ChallengeType` | Detection markers | Solving behavior |
| --- | --- | --- | --- |
| Google reCAPTCHA | `RECAPTCHA` | `recaptcha.net` iframe, corroborated `google.com` / `gstatic.com` iframe (requires iframe `title`, `g-recaptcha-response` token, or `.g-recaptcha` control), token input/textarea, or `.g-recaptcha` | Delegates to `SOLVE_CHAIN`; `UNSUPPORTED` / `SV_CAP_MISSING` if session lacks captcha capabilities |
| hCaptcha / Incapsula | `HCAPTCHA` | `hcaptcha.com` iframe, `h-captcha-response` token input/textarea, or `.h-captcha` (`data-hcaptcha-widget-id` supporting) | Delegates to `SOLVE_CHAIN`; `UNSUPPORTED` / `SV_CAP_MISSING` if unavailable |
| DataDome | `DATADOME` | `captcha-delivery.com` iframe (exact or subdomain host match only) | Delegates to `SOLVE_CHAIN`; `UNSUPPORTED` / `SV_CAP_MISSING` if unavailable |
| Friendly Captcha | `FRIENDLY_CAPTCHA` | `friendlycaptcha.com` / `friendlycaptcha.eu` iframe, `frc-captcha-solution` token, or `.frc-captcha` (`data--frc-frame-id` supporting) | Delegates to `SOLVE_CHAIN`; `UNSUPPORTED` / `SV_CAP_MISSING` if unavailable |
| FunCaptcha (Arkose Labs) | `FUNCAPTCHA` | `arkoselabs.com` / `funcaptcha.com` iframe, `fc-token` / `funcaptcha-token` token, or `.funcaptcha` (checked first) | **Not supported (F1):** raises `CapabilityMissingError(SV_CAP_MISSING)` before touching the adapter → `Status.UNSUPPORTED` |

> **F1 — FunCaptcha `UNSUPPORTED`:** Upstream SeleniumBase `v4.60.4` contains no `funcaptcha` or `arkose` solver under `seleniumbase/`. `UpstreamCaptchaPlugin` detects FunCaptcha solely for classification and immediately returns `Status.UNSUPPORTED` with error code `SV_CAP_MISSING` (and `verify()` always returns `False`).

### Grid, Slider, and Audio plugins (opt-in)

All six built-in plugins (`turnstile`, `upstream_captcha`, `visual_qa`, `grid`, `slider`, `audio`) are registered by default via `default_plugins()` and are allowed when `DEFAULT_DENY` is `False` (the default). When `DEFAULT_DENY = True`, explicit `Policy(...)` opt-in applies:

- **Grid (`grid`, core — no extra)**: crops the grid image, asks a `VisionProvider` for 1-based tile indexes, clicks them, and optionally clicks submit. Requires `Policy.plugins["grid"] = True` and `external_ai.enabled = True`.
- **Slider (`slider`, optional `[cv]` extra)**: crops the background (and optional piece) image, computes horizontal offset via OpenCV (`cv2`/`numpy`, lazy-imported; or pass `SliderPlugin(offset_calculator=...)`), and drags the handle. Runs locally (`sends_to_external_ai = False`). Requires `Policy.plugins["slider"] = True`.
- **Audio (`audio`, optional `[audio]` or `[audio-local]` extra)**: reads same-origin `<audio>` bytes via `media.read`, transcribes with an injected `AudioProvider` (`SpeechRecognitionAudioProvider` or `LocalWhisperAudioProvider` from `stealth_verify.providers`), types the answer, and submits. Currently `sends_to_external_ai = True`, so both `Policy.plugins["audio"] = True` and `external_ai.enabled = True` are required.

```python
from stealth_verify import (
    ChallengeHint,
    ChallengeType,
    ExternalAIPolicy,
    Policy,
    StealthVerifier,
)
from stealth_verify.providers import LocalWhisperAudioProvider

policy = Policy(
    allowed_domains=("portal.your-org.example",),
    plugins={"grid": True, "slider": True, "audio": True},
    external_ai=ExternalAIPolicy(enabled=True, provider="gemini"),
)
verifier = StealthVerifier(
    policy=policy,
    audio_provider=LocalWhisperAudioProvider(),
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

Install the matching optional extra before using OpenCV matching or STT backends (missing extras raise `TerminalError` with code `SV_EXTRA_MISSING`):

```bash
pip install "stealth-verify[cv]"
pip install "stealth-verify[audio]"
pip install "stealth-verify[audio-local]"
```

### Policy options, `ChallengeHint`, and `DebugPolicy`

`Policy` supports exact hostnames and single-leading-wildcard `*.domain` patterns, per-domain `answer_format` templates (including `{parts_joined}`), explicit `allow_mode_switch` (default `False`), and opt-in redacted `DebugPolicy` artifacts (default `enabled=False`, `max_bytes=200_000`, `redact=True`):

```python
from stealth_verify import (
    ChallengeHint,
    ChallengeType,
    DebugPolicy,
    Policy,
    StealthVerifier,
)

policy = Policy(
    allowed_domains=("*.your-org.example",),
    plugins={"turnstile": True, "visual_qa": True},
    allow_mode_switch=False,
    answer_format={"portal.your-org.example": "{parts_joined}"},
    debug_artifacts=DebugPolicy(enabled=True, max_bytes=200_000, redact=True),
)
# Optionally force a specific plugin via ChallengeHint.challenge_type.
hint = ChallengeHint(challenge_type=ChallengeType.TURNSTILE)
verifier = StealthVerifier(policy=policy)
```

Reuse a single immutable `StealthVerifier` instance per session (or share one safely across multiple sessions). Per-session locks (`SV_SESSION_BUSY`) are scoped to the verifier instance, so two separate `StealthVerifier` instances operating concurrently on the same raw `sb` session will not block each other.

When `DebugPolicy(enabled=True, redact=True)` is set, `VerificationResult.debug_artifacts` contains a sanitized URL (query strings, fragments, and userinfo removed) and a PNG viewport screenshot with all visible input bounding boxes masked in solid black and compressed/dropped to stay strictly within `max_bytes`. If bounding-box collection fails while `redact=True`, no unmasked screenshot is attached.

## Diagnostics (`doctor`)

Inspect the installed SeleniumBase version, capability strategy table, and any drift against expected upstream definitions without launching a browser:

```bash
python -m stealth_verify doctor
python -m stealth_verify doctor --json
```

Exits `0` when SeleniumBase is installed (even if drift is reported) and `2` if it is missing.

## Supported challenges

Built-in plugins (`turnstile`, `upstream_captcha`, `visual_qa`, `grid`, `slider`, `audio`) are registered automatically via `default_plugins()` when `StealthVerifier(plugins=None)` is constructed and are allowed when `DEFAULT_DENY` is `False`. Third-party plugins are discovered via `[project.entry-points."stealth_verify.plugins"]` and load automatically when `DEFAULT_DENY` is `False` (or when listed in `Settings.enabled_plugins`).

| Challenge | Plugin | Status | Notes |
| --- | --- | --- | --- |
| Cloudflare Turnstile | `turnstile` | Implemented | Delegates to SeleniumBase capabilities (`captcha.auto` → `captcha.gui_click` → `captcha.gui_keyboard`). Requires `Policy.plugins["turnstile"] = True`. |
| Upstream CAPTCHAs (reCAPTCHA, hCaptcha, DataDome, Friendly Captcha, FunCaptcha) | `upstream_captcha` | Implemented (FunCaptcha `UNSUPPORTED`) | Priority `90`. Delegates reCAPTCHA/hCaptcha/DataDome/Friendly Captcha to `SOLVE_CHAIN`; FunCaptcha raises `SV_CAP_MISSING` (`Status.UNSUPPORTED`) before touching the adapter. |
| Visual Q&A | `visual_qa` | Implemented (opt-in) | Zero-hint auto-discovery + optional `ChallengeHint` override. Crops only the target element and sends sanitized field context to `GeminiVisionProvider`. Requires `Policy.plugins["visual_qa"] = True` and `Policy.external_ai.enabled = True`. |
| Grid selection | `grid` | Implemented (opt-in) | Core (no extra). Zero-hint auto-discovery + concrete `verify()`. Crops the grid image/container, requests 1-based tile indexes from a `VisionProvider`, clicks tiles (+ optional submit). Requires `Policy.plugins["grid"] = True` and `Policy.external_ai.enabled = True`. |
| Slider puzzle | `slider` | Implemented (opt-in) | Optional `[cv]` extra (lazy `cv2`/`numpy` import, or custom `offset_calculator`). Zero-hint auto-discovery + concrete `verify()`. Local only (`sends_to_external_ai = False`). Requires `Policy.plugins["slider"] = True`. |
| Audio challenge | `audio` | Implemented (opt-in) | Optional `[audio]` / `[audio-local]` extras via `stealth_verify.providers`. Zero-hint auto-discovery + same-origin `media.read` + STT + type + submit. Requires `Policy.plugins["audio"] = True` and `Policy.external_ai.enabled = True`. |

## Automated update pipeline

- **Renovate (`renovate.json`)**: Runs daily (`before 6am`, `Europe/Istanbul`) over `pep621` (`rangeStrategy: update-lockfile`) and `github-actions` (`pinDigests: true`). Auto-merge via PR (`automergeType: pr`) is enabled **only** for `seleniumbase` and `google-genai` `minor`/`patch` updates when CI passes; majors, all other packages, and actions require manual review.
- **Nightly canary (`.github/workflows/canary.yml`)**: Runs daily and on `workflow_dispatch` against `locked`, `latest-pypi`, and `sb-master` SeleniumBase. Upgrades happen in the virtualenv only (guarded by `git diff --exit-code -- uv.lock pyproject.toml` and `uv run --no-sync`), running `tests/compatibility`, `tests/e2e`, and `tests/canary`. On failure, `report-failure` only creates or comments on a GitHub issue labeled `canary` with `doctor.json` and `capability-diff.md` (no PRs or merges).
- **Weekly live Vision eval (`.github/workflows/live-eval.yml`)**: Runs weekly and on `workflow_dispatch` strictly inside the protected `live` GitHub environment. Executes `tests/live/test_vision_eval.py -m live` using an in-memory synthetic generator and uploads an accuracy-only `eval-report.json` artifact containing no answers, images, prompts, or secrets.
- **Release (`.github/workflows/release.yml`)**: Triggered only on `push` of tags matching `v*`. Runs full verification on Python 3.10, verifies the tag equals `v<package-version>`, builds with `uv build`, and publishes to PyPI using OIDC Trusted Publishing (`permissions: {id-token: write}`, `environment: pypi`) with no stored tokens or passwords.

## Maintainer setup (one-time, user-run)

1. Install the **Renovate** GitHub App on the repository.
2. Protect `main` with required CI status checks from `.github/workflows/ci.yml`.
3. Create GitHub Environments named `pypi` and `live`, ideally configured with required reviewers.
4. Register a **PyPI pending trusted publisher** for `stealth-verify` bound to workflow `release.yml` and environment `pypi`.
5. Configure repository / environment settings for `live-eval.yml`:
   - Secret `GEMINI_API_KEY` (scoped to the `live` environment)
   - Variable `SV_VISION_MODEL_PRIMARY`
   - Optional variable `SV_EVAL_MIN_ACCURACY` (when unset, live eval is report-only)

## Authorized use & security boundaries

`stealth-verify` is strictly for **authorized use only** — on systems you own or are explicitly contracted to test.

- **Central `DEFAULT_DENY` switch:** `stealth_verify.core.policy.DEFAULT_DENY` defaults to `False`, so `PolicyEngine`, `PluginRegistry`, and the test network guard block nothing by default. Set `DEFAULT_DENY = True` to re-enable strict allowlist/opt-in enforcement with `Policy()`.
- **No own stealth code:** No fingerprint spoofing, user-agent rotation, proxy rotation, or custom mouse/keyboard humanizer is implemented.
- **SeleniumBase not forked:** Upstream SeleniumBase is used strictly as a PyPI dependency (`seleniumbase>=4.60,<5`).
- **Minimal external AI data:** When Vision analysis runs, only the cropped challenge element and sanitized field context (`send = "crop_only"`) are transmitted, and answers are never logged or stored in plain text in audit records.

## Development

Development uses `uv` and Python `3.10+`:

```bash
uv sync                                   # install, including the dev group
uv sync --all-extras                      # include [cv] and [audio]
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

See `docs/architecture.md` and `AGENTS.md` for architecture, layer boundaries, and contributor rules.

## Built on SeleniumBase

This package is built on [SeleniumBase](https://github.com/seleniumbase/SeleniumBase), consumed as a PyPI dependency (`seleniumbase>=4.60,<5`). SeleniumBase is not forked, vendored, or copied.
