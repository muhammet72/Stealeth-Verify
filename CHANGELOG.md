# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Public API

- Added frozen Pydantic v2 model `PageElement` (`stealth_verify.contracts`, re-exported from `stealth_verify.__all__`) capturing sanitized metadata for candidate page elements (`selector`, `tag`, `role`, `element_id`, `name`, `input_type`, `form_id`, `parent_group`, `classes`, `text`, `width`, `height`, `data_index`).
- Added additive fields on `PageSnapshot` (`images`, `buttons`, `audios`, `controls`: `tuple[PageElement, ...]`), `IframeInfo` (`title: str | None`, `data_attrs: tuple[str, ...]`, attribute names only), and `Detection` (`submit_selector`, `tile_selectors`, `slider_selector`, `track_selector`, `audio_selector`).
- Added 5 `ChallengeType` members: `RECAPTCHA = "recaptcha"`, `HCAPTCHA = "hcaptcha"`, `DATADOME = "datadome"`, `FRIENDLY_CAPTCHA = "friendly_captcha"`, and `FUNCAPTCHA = "funcaptcha"`.
- Extended single-pass HTML snapshot parsing to record `<textarea>` elements as `InputField` entries inside `PageSnapshot.inputs` (without reading raw textarea body text) so provider response tokens such as `g-recaptcha-response` and `h-captcha-response` are detected and checked via `filled`.
- Added `stealth_verify.plugins.upstream_captcha.UpstreamCaptchaPlugin` (`priority = 90`, `ClassVar challenge_type = UNKNOWN`, `requires = frozenset()`, `sends_to_external_ai = False`) and registered it under `[project.entry-points."stealth_verify.plugins"]` as `upstream_captcha`. Delegates reCAPTCHA, hCaptcha/Incapsula, DataDome, and Friendly Captcha to `SOLVE_CHAIN`; classifies FunCaptcha (Arkose Labs) and rejects it with `CapabilityMissingError(SV_CAP_MISSING)` (`Status.UNSUPPORTED`) before touching the adapter because upstream SeleniumBase `v4.60.4` has no FunCaptcha solver.
- Updated `stealth_verify.plugins.default_plugins()` order to `turnstile`, `upstream_captcha`, `visual_qa`, `grid`, `slider`, `audio` (registry priority order: `turnstile`, `upstream_captcha`, `visual_qa`, `slider`, `grid`, `audio`).
- Added zero-hint auto-discovery (`stealth_verify.plugins._auto_select`) for `VisualQAPlugin`, `GridPlugin`, `SliderPlugin`, and `AudioPlugin` (with `ChallengeHint` remaining as an explicit override) plus concrete `verify()` implementations for `GridPlugin` and `SliderPlugin`.
- Added central `DEFAULT_DENY: bool = False` switch in `stealth_verify.core.policy` (re-exported from `stealth_verify.__all__`). When `False`, `PolicyEngine`, `PluginRegistry` entry-point discovery, `StealthVerifier` mode switching, and `tests/conftest.py` outbound socket guard block nothing; set `stealth_verify.core.policy.DEFAULT_DENY = True` to re-enable strict allowlist/opt-in enforcement.
- Exported `AsyncStealthVerifier` lazily from the package root (`stealth_verify.__all__`) without eagerly importing heavy dependencies.
- Registered built-in `grid`, `slider`, and `audio` plugins in `stealth_verify.plugins.default_plugins()` (ordered `turnstile`, `visual_qa`, `slider`, `grid`, `audio`) and under `[project.entry-points."stealth_verify.plugins"]`; all remain denied by default under `Policy()`.
- Populated optional extras in `pyproject.toml` (`cv = ["opencv-python-headless>=4.10", "numpy>=1.26"]`, `audio = ["SpeechRecognition>=3.10"]`, `audio-local = ["faster-whisper>=1.0"]`, `all`) and refreshed `uv.lock` without modifying the 7 runtime dependencies or version `0.1.0`.
- Added `Capability.MEDIA_READ = "media.read"` and `BrowserAdapter.read_media(selector) -> tuple[bytes, str]` (implemented on `SeleniumBaseAdapter` by reusing `dom.read` script-evaluation strategies with same-origin enforcement and `max_media_bytes`, without logging URLs or bytes).
- Added `ChallengeType.AUDIO = "audio"` and additive optional `ChallengeHint.audio_selector: str | None = None` (frozen, `extra="forbid"`).
- Added `stealth_verify.providers.audio_stt` (`SpeechRecognitionAudioProvider` for `[audio]` and `LocalWhisperAudioProvider` for `[audio-local]`, exported from `stealth_verify.providers`) with lazy imports, exact `SV_EXTRA_MISSING` messages, offline injectable seams, instance-level model caching, and `asyncio.to_thread` `atranscribe()`.
- Added `stealth_verify.plugins.audio.AudioPlugin` (`requires = {media.read, type.human, click.plain}`, `sends_to_external_ai = True`, priority `35`).
- Added `Capability.DRAG_OFFSET = "drag.offset"` and `BrowserAdapter.drag_by_offset(selector, dx, dy=0)` (delegated to `BaseCase.drag_and_drop_with_offset` on WebDriver/UC and `CDPMethods.get_gui_element_center` + `CDPMethods.gui_drag_drop_points` on CDP/PURE_CDP).
- Added `ChallengeType.SLIDER = "slider"` and additive optional `ChallengeHint.slider_selector: str | None = None` and `ChallengeHint.track_selector: str | None = None` (frozen, `extra="forbid"`).
- Added `stealth_verify.plugins.slider.SliderPlugin` (optional `[cv]` extra with lazy `cv2`/`numpy` imports inside `solve()`, raising `TerminalError(SV_EXTRA_MISSING)` when absent; injectable `offset_calculator` seam; `sends_to_external_ai = False`, priority `45`).
- Added `ChallengeType.GRID = "grid"` and additive optional `ChallengeHint.tile_selectors: tuple[str, ...] = ()` (frozen, `extra="forbid"`).
- Added `stealth_verify.plugins.grid.GridPlugin` (core, no extra; Vision-backed, `sends_to_external_ai = True`, priority `40`).
- Added `AsyncVisionProvider` (`async def aanalyze(req)`) and `AsyncAudioProvider` (`async def atranscribe(audio, mime)`) protocols to `stealth_verify.contracts`, keeping `VisionProvider` and `AudioProvider` unchanged.
- Added `GeminiVisionProvider.aanalyze(req)` sharing request preparation, caching, validation, and error classification with `analyze()`.
- Added `stealth_verify.async_verifier.AsyncStealthVerifier` (`averify`, `aclose`, async context manager) reusing `StealthVerifier` in a dedicated thread pool while running native async providers and `async_sleep` on the caller's event loop (now also lazily exported from `stealth_verify`).
- Added optional `InputField.filled: bool = False` (boolean only; never exposes raw input values) so embedded widgets that retain hidden token inputs can be verified.
- Added additive optional fields on `DebugArtifact`: `url: str | None = None` (automatically stripped of query strings, fragments, and userinfo), `masked_regions: int = 0`, and `truncated: bool = False`.

### Added

- Added zero-hint (`hint=None`) headless E2E tests for `visual_qa`, `grid`, `slider`, and `audio` on local loopback fixtures alongside the existing hint-based tests, generated deterministic `grid/challenge/index.html` (`#gridTiles`) and `audio/challenge/index.html` (discoverable input placeholder) from `tests/fixtures/generate.py`, added deterministic local-only synthetic fixtures under `tests/fixtures/pages/upstream_captcha/` (`recaptcha`, `hcaptcha`, `datadome`, `friendly_captcha`, `funcaptcha`) with zero external URLs or `http` strings, extended `tests/unit/test_fixtures_deterministic.py`, and added `tests/e2e/test_upstream_captcha_e2e.py`.
- Added deterministic synthetic fixtures (positive, wrong-answer refresh, and no-challenge pages, zero `http` references) for `grid`, `slider`, and `audio` in `tests/fixtures/generate.py` and `tests/fixtures/pages/`, deterministic `.wav` MIME and optional integer tolerance validation in `tests/fixtures/server.py`, offline golden replay test `tests/golden/test_grid_golden.py`, and headless loopback E2E suites for grid, slider, audio, and `AsyncStealthVerifier`.
- Implemented `DebugPolicy(enabled=True)` end-to-end: when enabled, `VerificationResult.debug_artifacts` captures a sanitized URL and viewport PNG with visible input bounding boxes masked solid black (`redact=True`, fail-closed when JS geometry is unavailable) and enforces `max_bytes` via compression/downscaling or drop. When disabled (default), no screenshot work runs and `debug_artifacts` remains `None`.
- Added synthetic embedded Turnstile fixture (`tests/fixtures/pages/turnstile/embedded/index.html`) and headless E2E coverage for embedded Turnstile verification, cross-domain redirect blocking (`tests/e2e/test_redirect_policy_e2e.py`), and `DebugPolicy` artifacts.

### Fixed

- Added the documented `{parts_joined}` placeholder in `VisualQAPlugin._format_answer` (falling back to `value` when `parts` is empty) and caught `AttributeError` on invalid format strings as `TerminalError(SV_CONFIG_INVALID)`.
- Held the per-session lock across the full `StealthVerifier.verify()` execution via `SeleniumBaseAdapter.session_guard()` and `Orchestrator.run(..., session_guard=...)` so concurrent `verify()` calls on the same session return `FAILED` / `SV_SESSION_BUSY` instead of interleaving.
- Hardened `GeminiVisionProvider` error classification against `genai_errors.APIError` with `code=None` (preventing `TypeError` -> `SV_INTERNAL`) and mapped `httpx.TransportError` to retryable `SV_VISION_UPSTREAM`.
- Updated `TurnstilePlugin.verify()` to treat a filled `cf-turnstile-response` input (`InputField.filled=True`) as solved on non-interstitial pages in addition to widget disappearance.
- Added `if: always()` to both doctor report steps in `.github/workflows/ci.yml` so diagnostics are uploaded on failing CI runs.

### Changed

- Updated `README.md` with zero-hint auto-discovery documentation, dangerous-control filtering limits, the `upstream_captcha` provider table, the F1 FunCaptcha `UNSUPPORTED` note, and updated `default_plugins()` order (`turnstile`, `upstream_captcha`, `visual_qa`, `grid`, `slider`, `audio`), and refreshed `src/stealth_verify/plugins/AGENTS.md`.
- Updated `README.md` with `AsyncStealthVerifier` usage, Grid/Slider/Audio policy-enable examples, optional extras install commands, and the finalized built-in plugins table.
- Extended `python -m stealth_verify doctor` (JSON and human output) to report `session_mode` (`null` / `n/a (static check)` for static inspection) and `active_patches`.
- Updated `README.md` to accurately distinguish `default_plugins()` from third-party entry points and document `*.domain` patterns, `answer_format`, `allow_mode_switch`, `ChallengeHint.challenge_type`, `DebugPolicy`, and per-verifier session locking.

## [0.1.0] - 2026-12-22

### Added

- Added `stealth_verify.contracts` stable surface:
  - Python 3.10-compatible `StrEnum` in `_compat.py`.
  - Enums: `SessionMode`, `Status`, `ChallengeType`, `Capability` (8 dotted capabilities including `dom.read`).
  - Frozen Pydantic v2 models (`extra="forbid"`, field descriptions): `InputField`, `IframeInfo`, `PageSnapshot`, `FieldAnswer`, `VisionRequest`, `VisionResponse`, `Budget`, `DebugArtifact`, `VerificationResult`, `ChallengeHint`, `ExternalAIPolicy`, `DebugPolicy`, `Policy`, `Detection`.
  - Protocols and plugin base: `@runtime_checkable BrowserAdapter`, `VisionProvider`, `AudioProvider`, frozen dataclass `SolveContext`, and abstract `BasePlugin`.
  - Added schema and enum backward-compatibility snapshot tests under `tests/unit/contracts/snapshots/`.
- Added `stealth_verify.contracts.errors` and `stealth_verify.contracts.masking` as the canonical homes for the exception hierarchy / `SV_` error code registry and masking geometry (`MaskRegion`, `clamp_regions`), with no breaking change (`stealth_verify.core.exceptions` and `stealth_verify.core.redaction` re-export the identical objects).
- Added `stealth_verify.core.exceptions`:
  - Base exception `StealthVerifyError` and subclasses `RetryableError`, `TerminalError`, `CapabilityMissingError(TerminalError)`, `PolicyViolationError`, and `BudgetExceededError`.
  - Frozen `ErrorCodeInfo`, immutable `ERROR_CODES` (`MappingProxyType`), and `status_for(code)` covering all 18 `SV_` error codes (`SV_RETRYABLE`, `SV_TIMEOUT`, `SV_VERIFY_FAILED`, `SV_VISION_LOW_CONFIDENCE`, `SV_VISION_UPSTREAM`, `SV_TERMINAL`, `SV_CONFIG_INVALID`, `SV_EXTRA_MISSING`, `SV_SESSION_BUSY`, `SV_VISION_REQUEST`, `SV_INTERNAL`, `SV_CAP_MISSING`, `SV_POLICY_DOMAIN`, `SV_POLICY_PLUGIN`, `SV_POLICY_EXTERNAL_AI`, `SV_POLICY_MODE_SWITCH`, `SV_BUDGET_TIME`, `SV_BUDGET_VISION`).
- Added `stealth_verify.config.Settings` (`pydantic-settings`, `SV_` prefix, frozen, no `.env`/secrets loading, `SecretStr` `gemini_api_key`, no hard-coded model names, no policy fields).
- Added `stealth_verify.core.audit`:
  - Frozen `AuditRecord` dataclass with single-line sorted JSON serialization (`to_json()`), storing answer hashes only (no images, raw answers, cookies, or full URLs).
  - `AuditSink` protocol, `FileAuditSink` (thread-safe UTF-8 JSONL append, `mkdir_parents=False` by default), `LoggingAuditSink`, `CallbackAuditSink`, and fault-isolating `write_all()`.
- Added `stealth_verify.core.registry`:
  - `ENTRY_POINT_GROUP`, `EntryPointLike` protocol, and immutable priority-ordered `PluginRegistry` with default-deny entry-point filtering before `.load()`.
- Added `stealth_verify.core.orchestrator.Orchestrator`, `stealth_verify.verifier.StealthVerifier` (`verify()`), and root re-exports in `stealth_verify.__all__`:
  - `StealthVerifier`, `Settings`, `Policy`, `ExternalAIPolicy`, `DebugPolicy`, `ChallengeHint`, `VerificationResult`, `Status`, `ChallengeType`, `SessionMode`, `Budget`, `Capability`, `BrowserAdapter`, `VisionProvider`, `AudioProvider`, `BasePlugin`, `Detection`, `SolveContext`, `PageSnapshot`, `InputField`, `StealthVerifyError`, `RetryableError`, `TerminalError`, `CapabilityMissingError`, `PolicyViolationError`, `BudgetExceededError`, `AuditRecord`, `FileAuditSink`, `LoggingAuditSink`, and `CallbackAuditSink`.
- Added `stealth_verify.adapters.seleniumbase.SeleniumBaseAdapter` (`BrowserAdapter` implementation over host-owned SeleniumBase sessions with lazy-PIL `mask_image_regions`, policy-gated `switch_to_cdp()`, and per-session locking via `SessionLockRegistry`).
- Updated `StealthVerifier.verify(session, hint=None)` (first parameter renamed from `adapter` to `session`) to accept recognized raw SeleniumBase sessions (`SB()`/`BaseCase`, `Driver()`, or `sb_cdp.Chrome()`) alongside `BrowserAdapter` implementations, wrapping them lazily without eager heavy imports.
- Added optional `VisionRequest.attempt` field (`int`, default `1`, `>= 1`) so Vision providers can select a fallback model on retry attempts (backward-compatible additive schema change).
- Added `stealth_verify.providers.GeminiVisionProvider` (`SYSTEM_INSTRUCTION`, `build_response_schema`, `build_prompt`, `prompt_sha256`, `sanitize_context`) implementing `VisionProvider` with lazy `google.genai`, `PIL`, and `httpx` imports, per-thread clients, LRU caching, strict JSON schema validation, and `SV_` error mapping.
- Declared `[project.entry-points."stealth_verify.plugins"]` for `turnstile` (`TurnstilePlugin`) and `visual_qa` (`VisualQAPlugin`), and exported `TurnstilePlugin`, `VisualQAPlugin`, and `default_plugins()` from `stealth_verify.plugins`.
- Updated `StealthVerifier(plugins=None, ...)`: `None` registers fresh `default_plugins()` (`('turnstile', 'visual_qa')`) while remaining default-deny under `Policy()`; passing an explicit iterable (including `()`) registers exactly what is provided.
- Wired lazy `GeminiVisionProvider.from_settings(settings)` auto-construction inside `StealthVerifier.__init__` when `vision_provider is None` and both `Settings.gemini_api_key` and `Settings.vision_model_primary` are set (no client or heavy library is imported at construction).
- Added initial PyPI release metadata in `pyproject.toml` (`version = "0.1.0"`, `authors`, `keywords`, and `classifiers` including `Typing :: Typed`), with `uv.lock` updated to match and no dependency changes.
- Added `renovate.json` with daily updates and auto-merge restricted to `seleniumbase` and `google-genai` minor/patch updates when CI passes.
- Added GitHub Actions update and release pipeline workflows:
  - `.github/workflows/canary.yml` (nightly SeleniumBase matrix across `locked`, `latest-pypi`, and `sb-master`, with read-only `scripts/capability_diff.py` and issue-only failure reporting, plus `tests/canary/`).
  - `.github/workflows/live-eval.yml` (weekly protected-environment `live` Vision evaluation with `tests/live/test_vision_eval.py` and accuracy-only report artifacts).
  - `.github/workflows/release.yml` (tag-triggered `v*` verification, build, and OIDC PyPI Trusted Publishing).
- Rewrote `README.md` for `v0.1.0` covering installation, all four SeleniumBase session quickstarts, default-deny `Policy()`, `ChallengeHint`, `GeminiVisionProvider` environment variables, `doctor --json`, supported challenges, update pipeline, maintainer setup, and authorized-use boundaries.
