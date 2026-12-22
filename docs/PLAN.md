# stealth-verify — Roadmap Phase 5 (Expansion): AsyncStealthVerifier, GridPlugin, SliderPlugin, AudioPlugin

- **Planner Model:** `claude-opus-5-5`
- **Generated At:** `2026-12-22 19:44`
- **Global Verify Command:** `uv run python scripts/verify.py`

## Original Request

# Roadmap Phase 5 — Expansion (`AsyncStealthVerifier`, `GridPlugin`, `SliderPlugin`, `AudioPlugin`)

Create an ordered execution plan with **EXACTLY 5 phases** (`id` 1..5). Every phase MUST use:
- `verify_cmd`: `"uv run python scripts/verify.py"`
- `global_verify_cmd`: `"uv run python scripts/verify.py"`

## Context & Hard Boundaries (Never Relax)
- Base branch/commit: `loop/phase-4` @ `3cebaff`, working on `loop/phase-5`.
- Python `>=3.10` strictly (NO `enum.StrEnum`, `typing.Self`, `typing.override`, `tomllib`, `except*`, or PEP 695 syntax — `ruff` bans them).
- Layer import rules enforced by `.importlinter` and `tests/unit/test_layering.py`:
  - `contracts`: stdlib, pydantic, typing_extensions only.
  - `core`: `contracts` only (100% I/O-free; NO pydantic, NO config, NO verifier, NO adapters/providers/plugins, NO external SDKs — even inside `TYPE_CHECKING`).
  - `adapters`, `providers`, `plugins`: mutually independent (`outer-layers-independence`).
- Zero live API calls (NO live Gemini or live STT network requests; all tests run offline under `block_outbound_network`).
- Zero real-site access; zero custom stealth/humanizer code; zero edits to SeleniumBase source; zero secrets read/logged.
- Zero changes to the 7 core runtime dependencies in `pyproject.toml` (`seleniumbase`, `google-genai`, `pillow`, `pydantic`, `pydantic-settings`, `httpx`, `typing-extensions`) and keep package version `0.1.0`.
- Preserve ALL 33 existing entries in `tests/compatibility/sb_api_snapshot.json` untouched; only additive entries are permitted, and any snapshot update MUST include a matching entry in `CHANGE_HISTORY.md` (Rubric #4).
- Windows cp1254 gotcha: run `uv run` with `PYTHONUTF8=1` when invoking pytest directly; `scripts/verify.py` already handles `PYTHONPATH`.
- `tests/unit/test_fixtures_deterministic.py` scans every `.html` and `.json` under `tests/fixtures/pages/` for the substring `http` — keep all fixture HTML/JSON completely free of `http`.
- `tests/unit/test_packaging.py` pins `Version == "0.1.0"`, the exact 7 `EXPECTED_RUNTIME_DEPS`, and `EXPECTED_ENTRY_POINTS`.
- `tests/unit/test_docs.py` runs `ast.parse` on every `python` fenced block in `README.md` and requires `## [Unreleased]` above `## [0.1.0] - 2026-12-22` in `CHANGELOG.md`.

## Mandatory Decide-and-Build Audit (Verified on `.reference/seleniumbase/` v4.60.4)
- **Grid → BUILD (`GridPlugin`, `core`)**: `CDPMethods.solve_captcha()` (`seleniumbase/core/sb_cdp.py` L2742–L2938, copied onto `sb.cdp` at `browser_launcher.py` L873) only clicks single checkboxes (Turnstile, reCAPTCHA checkbox L2565, hCaptcha checkbox L2643, Friendly Captcha L2692). Reuse upstream `click.physical` (`CDPMethods.gui_click_element` L2432, `browser_launcher.py` L879) / `click.plain` (`CDPMethods.click` L939, `BaseCase.click` L420, `DriverMethods.click` L217) + `VisionProvider`.
- **Slider → BUILD (`SliderPlugin`, `[cv]` extra)**: `CDPMethods.__gui_slide_datadome_captcha()` (`sb_cdp.py` L2613–L2641) is DataDome-specific and PyAutoGUI-only (non-headless). Build generic CV gap-matching plugin with strict lazy imports (`cv2`/`numpy` inside `solve()` only) and delegate dragging via additive `Capability.DRAG_OFFSET` (`drag.offset`) backed by upstream `BaseCase.drag_and_drop_with_offset` (`base_case.py` L3066) and `CDPMethods.drag_and_drop` / `CDPMethods.get_element_rect` (`sb_cdp.py` L1024, L1881; `browser_launcher.py` L836, L906).
- **Audio → BUILD (`AudioPlugin` + lightweight `AudioProvider`, `[audio]` / `[audio-local]` extras)**: Zero audio-captcha or STT support exists in SeleniumBase `4.60.4`. Keep `torch`/Whisper isolated in `[audio-local]` (`faster-whisper>=1.0`), lightweight STT in `[audio]` (`SpeechRecognition>=3.10`), strict lazy imports raising `TerminalError(SV_EXTRA_MISSING)`.

## Required 5 Phases

### Phase 1: AsyncStealthVerifier & async provider support
- `src/stealth_verify/contracts/providers.py`: add async `AsyncVisionProvider` protocol (`async def aanalyze(self, req: VisionRequest) -> VisionResponse`) and optional `AsyncAudioProvider` protocol (`async def atranscribe(self, audio: bytes, mime: str) -> str`), keeping existing sync `VisionProvider` and `AudioProvider` backwards-compatible for sync fakes.
- `src/stealth_verify/providers/gemini_vision.py`: implement `async def aanalyze(self, req: VisionRequest) -> VisionResponse` using `client.aio.models.generate_content(...)` (verified available on installed `google-genai 2.33.0`). Reuse ALL existing prompt-injection defenses (`SYSTEM_INSTRUCTION`, `sanitize_context`, dynamic `response_json_schema`), `_downscale` (offloaded via `asyncio.to_thread`), LRU cache (protected under the existing lock), fallback model switching, and `_classify_call_error`. Keep module import and construction free of `google`, `PIL`, and `httpx`.
- `src/stealth_verify/async_verifier.py`: implement immutable `AsyncStealthVerifier` (`__slots__`, frozen config/policy, `__setattr__`/`__delattr__` raising `AttributeError`, per-session `SessionLockRegistry` / `SV_SESSION_BUSY`, audit emission in `finally`, `DebugPolicy` support, async backoff via `asyncio.sleep` or injected async sleep). Run synchronous `SeleniumBaseAdapter` calls in a dedicated `ThreadPoolExecutor` (never invoke SeleniumBase CDP methods directly on the caller's asyncio event loop), while calling `aanalyze()` / `atranscribe()` natively on the caller's event loop when supported (falling back to executor for sync-only providers). Keep `core/` 100% I/O-free and `.importlinter` + `tests/unit/test_layering.py` green.
- Add thorough async unit tests in `tests/unit/test_async_verifier.py` and `tests/unit/providers/test_gemini_vision.py` using stdlib `asyncio.run` (zero new test dependencies, zero live API calls).

### Phase 2: GridPlugin (`core`, no extra)
- Additive contract updates in `src/stealth_verify/contracts/models.py`: add `ChallengeType.GRID = "grid"`, optional `ChallengeHint.tile_selectors: tuple[str, ...] = ()` (and any optional `Detection` field needed, keeping `frozen=True, extra="forbid"` and field descriptions). Update `tests/unit/contracts/snapshots/{enum_values.json,model_schemas.json}` and `tests/unit/contracts/test_models.py` as needed.
- Implement `src/stealth_verify/plugins/grid.py` (`GridPlugin`):
  - Pure `detect(snap, hint)` (zero browser/network access, deterministic; honors `ChallengeHint` with `challenge_type=ChallengeType.GRID` or `image_selector` + `tile_selectors`, plus pure snapshot heuristic).
  - `sends_to_external_ai = True` (default-deny enforced by `PolicyEngine` before `solve()`).
  - `requires = frozenset({Capability.SCREENSHOT_ELEMENT, Capability.CLICK_PLAIN})`.
  - `solve(ctx, det)`: crops challenge image via `ctx.adapter.crop(...)`, queries `ctx.vision.analyze(...)` with strict `InputField` definitions for tile index selection (reusing provider validation & budget counting proxy), clicks matching tile selectors (preferring `click.physical` via adapter when available or `click.plain`), and clicks optional `submit_selector`. Never writes its own retry loop.
  - Concrete `verify(ctx, det)` on fresh snapshot (verifying challenge markers cleared / page advanced).
- Add unit tests in `tests/unit/plugins/test_grid.py` covering detect (positive, negative, hint), solve (success, policy blocked, refusal/RetryableError, missing vision/hint, missing capability), and verify (passed, not passed).

### Phase 3: SliderPlugin (`[cv]` extra) & `drag.offset` adapter capability
- Additive `Capability.DRAG_OFFSET = "drag.offset"` and `BrowserAdapter.drag_by_offset(self, selector: str, dx: int, dy: int = 0) -> None` in `src/stealth_verify/contracts/adapter.py`. Update `tests/unit/contracts/snapshots/enum_values.json`, `tests/unit/contracts/test_protocols.py`, and `tests/conftest.py` (`FakeBrowserAdapter`).
- Additive `ChallengeType.SLIDER = "slider"` and optional `ChallengeHint` fields (`slider_selector: str | None = None`, `track_selector: str | None = None`) in `src/stealth_verify/contracts/models.py` (update snapshots & `test_models.py`).
- Add `drag.offset` strategy chain in `src/stealth_verify/adapters/seleniumbase/capabilities.py` and `SeleniumBaseAdapter.drag_by_offset` in `src/stealth_verify/adapters/seleniumbase/adapter.py`, delegating to upstream SeleniumBase (`BaseCase.drag_and_drop_with_offset` `base_case.py:3066`, `CDPMethods.drag_and_drop` / `CDPMethods.get_element_rect` `sb_cdp.py:1024,1881`). Preserve ALL 33 existing entries in `tests/compatibility/sb_api_snapshot.json` untouched; add new entries via `uv run pytest tests/compatibility --update-snapshot` and add a matching snapshot-change entry in `CHANGE_HISTORY.md` (Rubric #4). Zero custom humanizer code.
- Implement `src/stealth_verify/plugins/slider.py` (`SliderPlugin`):
  - Pure `detect(snap, hint)`.
  - `sends_to_external_ai = False`.
  - `requires = frozenset({Capability.SCREENSHOT_ELEMENT, Capability.DRAG_OFFSET})`.
  - Strict lazy import of `cv2` and `numpy` ONLY inside `solve()` (or a helper called solely by `solve()`); if either is missing, raise `TerminalError('SliderPlugin requires optional [cv] dependencies. Install with: pip install "stealth-verify[cv]"', code="SV_EXTRA_MISSING")`.
  - CV gap-offset calculation (Canny/template matching on background/piece crops) + `ctx.adapter.drag_by_offset(slider_selector, dx, 0)`. Optional injectable offset calculator seam for deterministic headless E2E without `[cv]`.
  - Concrete `verify(ctx, det)` on fresh snapshot.
- Add unit tests in `tests/unit/plugins/test_slider.py`, `tests/unit/adapters/test_capabilities.py`, and `tests/unit/test_lazy_imports.py` (confirming zero import-time loading of `cv2`/`numpy` and exact `SV_EXTRA_MISSING` error when uninstalled).

### Phase 4: AudioPlugin & lightweight AudioProvider (`[audio]` / `[audio-local]` extras)
- Additive `ChallengeType.AUDIO = "audio"` and optional `ChallengeHint.audio_selector: str | None = None` in `src/stealth_verify/contracts/models.py`, and additive `Capability.MEDIA_READ = "media.read"` + `BrowserAdapter.read_media(self, selector: str) -> tuple[bytes, str]` in `src/stealth_verify/contracts/adapter.py` (reads same-origin `<audio>` bytes via browser session JS/DOM fetch so plugins never import `httpx` or touch the network). Update snapshots, `test_protocols.py`, `FakeBrowserAdapter`, `capabilities.py`, and `adapter.py`. (Note: if `media.read` reuses existing `dom.read` JS evaluation methods like `evaluate`/`execute_script`, no snapshot breakage.)
- Implement `src/stealth_verify/providers/audio_stt.py`:
  - `SpeechRecognitionAudioProvider` for `[audio]` (strict lazy import of `speech_recognition` inside `transcribe()`/`atranscribe()`; raises `TerminalError('... pip install "stealth-verify[audio]"', code="SV_EXTRA_MISSING")` when missing).
  - `LocalWhisperAudioProvider` for `[audio-local]` (strict lazy import of `faster_whisper` inside `transcribe()`/`atranscribe()`; raises `TerminalError('... pip install "stealth-verify[audio-local]"', code="SV_EXTRA_MISSING")` when missing; NEVER pulls `torch` into core or `[audio]`).
  - Never log audio bytes, transcripts, or secrets. Map errors cleanly to `RetryableError` / `TerminalError`.
- Implement `src/stealth_verify/plugins/audio.py` (`AudioPlugin`):
  - Pure `detect(snap, hint)`.
  - `sends_to_external_ai = True` (default-deny enforced by `PolicyEngine`).
  - `requires = frozenset({Capability.MEDIA_READ, Capability.TYPE_HUMAN, Capability.CLICK_PLAIN})`.
  - `solve(ctx, det)`: requires `ctx.audio` (otherwise `TerminalError(SV_CONFIG_INVALID)` or `SV_EXTRA_MISSING`), reads `(audio_bytes, mime)` via `ctx.adapter.read_media(audio_selector)`, transcribes via `ctx.audio.transcribe(audio_bytes, mime)`, types with `ctx.adapter.type_text(...)`, clicks `submit_selector`. Never logs audio bytes or transcript.
  - Concrete `verify(ctx, det)` on fresh snapshot.
- Add unit tests in `tests/unit/providers/test_audio_stt.py`, `tests/unit/plugins/test_audio.py`, and `tests/unit/test_lazy_imports.py` (verifying `SV_EXTRA_MISSING`, zero import-time loading of `torch`/`whisper`/`faster_whisper`/`speech_recognition`, and zero live STT/API calls).

### Phase 5: Registration, optional extras, offline golden tests, synthetic local fixtures, E2E & docs
- Update `pyproject.toml`: populate optional extras:
  - `cv = ["opencv-python-headless>=4.10", "numpy>=1.26"]`
  - `audio = ["SpeechRecognition>=3.10"]`
  - `audio-local = ["faster-whisper>=1.0"]`
  - Keep ALL 7 core runtime dependencies and `version = "0.1.0"` untouched.
  - Register `grid`, `slider`, and `audio` under `[project.entry-points."stealth_verify.plugins"]`.
  - Refresh `uv.lock` via `uv lock` (do NOT run `uv sync --all-extras` — keep default venv lightweight so `SV_EXTRA_MISSING` remains naturally exercised).
- Update `src/stealth_verify/plugins/__init__.py` (`default_plugins()` includes `GridPlugin`, `SliderPlugin`, `AudioPlugin` — all disabled by default in `Policy()`).
- Export `AsyncStealthVerifier` in `src/stealth_verify/__init__.py` (`__all__`) while keeping `tests/unit/test_lazy_imports.py` green.
- Update `tests/unit/test_packaging.py` `EXPECTED_ENTRY_POINTS` (keep `EXPECTED_RUNTIME_DEPS` and `0.1.0` unchanged).
- Add offline golden test (`pytest.mark.golden`) under `tests/golden/` for `GridPlugin` Vision schema/response parsing (zero network).
- Add deterministic synthetic local fixtures under `tests/fixtures/pages/{grid,slider,audio}/` via `tests/fixtures/generate.py` (`random.Random(seed)` Pillow PNGs + stdlib `wave` synthetic WAV; positive, wrong-answer refresh, and no-challenge pages; zero `http` substrings anywhere in HTML/JSON) and wire routes in `tests/fixtures/server.py`, verified by `tests/unit/test_fixtures_deterministic.py`.
- Add offline headless E2E tests running strictly against loopback `fixture_server` under `block_outbound_network`:
  - `tests/e2e/test_grid_e2e.py`
  - `tests/e2e/test_slider_e2e.py` (deterministic offset seam when `[cv]` is absent, real browser drag against `fixture_server`)
  - `tests/e2e/test_audio_e2e.py` (mocked `AudioProvider`, real browser `<audio>` read + form submit)
  - `tests/e2e/test_async_verifier_e2e.py` (real `SB(headless=True)` via `AsyncStealthVerifier`)
- Update `src/stealth_verify/plugins/AGENTS.md` (and run `uv run python scripts/sync_agent_config.py`), `README.md`, and `CHANGELOG.md` (`## [Unreleased]` above `## [0.1.0] - 2026-12-22`), keeping `tests/unit/test_docs.py` green.

## Architecture Summary

Roadmap Phase 5 is split into 5 loop steps on `loop/phase-5`. Every change is additive. Nothing in contracts is renamed or removed, the 7 runtime deps and version 0.1.0 stay the same, and all 33 existing `sb_api_snapshot.json` entries are kept.

(1) Async. The plan reuses the existing synchronous pipeline instead of forking the orchestrator. `AsyncStealthVerifier` (new top-level module `src/stealth_verify/async_verifier.py`, a sibling of `verifier.py`) builds a private `StealthVerifier` and runs `verify()` in a dedicated `ThreadPoolExecutor` it owns. It calls `loop.run_in_executor(executor, contextvars.copy_context().run, ...)`, so SeleniumBase/CDP calls never run on the caller's event loop. A loop-bridged vision proxy (and an audio proxy) is passed in as the sync `vision_provider`/`audio_provider`. When the wrapped provider has a coroutine `aanalyze`/`atranscribe`, the proxy runs it on the caller's loop with `asyncio.run_coroutine_threadsafe(...).result()`. Otherwise it calls the sync method in the worker thread. Backoff sleep is bridged the same way to `asyncio.sleep`, or to an injected async sleep. Because of this, `SessionLockRegistry`/`SV_SESSION_BUSY`, audit-in-finally, `DebugPolicy`, budget counting and policy default-deny all come from the existing tested code. `core/` stays unchanged and I/O-free. `GeminiVisionProvider.aanalyze` reuses all the sync defenses and uses `client.aio.models.generate_content`, with `_downscale` run through `asyncio.to_thread`. The cache lock is held only for the cache get/put and never across an await.

(2–4) Plugins import only `stealth_verify.contracts`.
- GridPlugin (core, no extra, `sends_to_external_ai=True`) gets its tile selectors from `ChallengeHint.tile_selectors`. `PageSnapshot` has no img/button metadata, which is the same limitation VisualQAPlugin has. It sends the crop and one strict `InputField` to `ctx.vision`, then clicks the tiles and submit through `ctx.adapter.click`. The adapter's resolved `click.plain`/`click.physical` strategy is reused and no new click method is added.
- SliderPlugin (`[cv]`, `sends_to_external_ai=False`) imports cv2/numpy lazily inside a solve-only helper. It has an injectable offset-calculator seam and drags through a new `Capability.DRAG_OFFSET` plus `BrowserAdapter.drag_by_offset`. The adapter's strategy chain uses upstream `BaseCase.drag_and_drop_with_offset` (base_case.py:3066) and `CDPMethods.get_element_rect` + `CDPMethods.drag_and_drop` (sb_cdp.py:1881, 1024; assigned in browser_launcher.py:906/836). There is no custom humanizer.
- AudioPlugin (`sends_to_external_ai=True`, kept conservative for local STT too) reads same-origin `<audio>` bytes through a new `Capability.MEDIA_READ`/`BrowserAdapter.read_media`. This runs as in-browser JS fetch→base64 on the existing `dom.read` script strategies, so plugins never touch httpx or the network. It then transcribes through `ctx.audio`, types with `type_text`, and submits. Providers in `providers/audio_stt.py` import `speech_recognition`/`faster_whisper` lazily inside `transcribe`/`atranscribe` only and raise `TerminalError(SV_EXTRA_MISSING)` when the extra is missing. `torch` is never pulled into core or `[audio]`.

Each plugin's row in `plugins/AGENTS.md` changes from "Deferred" to "Implemented" in the step that builds it. That records the user decision, since the current text forbids implementing them without one. The edit is followed by `scripts/sync_agent_config.py`.

(5) Registration, extras in `pyproject.toml` + `uv lock` (no `--all-extras` sync), the `default_plugins()` and `__all__` export, packaging/entry-point/registry test updates, offline grid golden, deterministic synthetic fixtures (no `http` substring), loopback-only E2E, and docs. The extras dependencies (opencv-python-headless, numpy, SpeechRecognition, faster-whisper) are the only new dependencies, and they are explicitly approved in this plan.

## Tech Stack

- Python >=3.10 (no StrEnum/Self/override/tomllib/except*/PEP 695)
- uv (package manager, uv lock)
- pydantic v2 (frozen contracts)
- asyncio + concurrent.futures.ThreadPoolExecutor + contextvars (stdlib)
- SeleniumBase 4.60.4 (PyPI dependency, read-only reference checkout)
- google-genai 2.33 (client.aio.models.generate_content)
- Pillow (fixtures and downscale)
- opencv-python-headless + numpy ([cv] extra, lazy)
- SpeechRecognition ([audio] extra, lazy)
- faster-whisper ([audio-local] extra, lazy)
- pytest, ruff, mypy, import-linter

## Phases

### - [x] Faz 1: AsyncStealthVerifier & async provider support

**Goal:** Provide an immutable async verifier that reuses the existing sync pipeline in a dedicated thread pool. Native async providers run on the caller's event loop. The sync API, core/ and the layer rules stay unchanged.

**Files to touch:** `src/stealth_verify/contracts/providers.py`, `src/stealth_verify/contracts/__init__.py`, `src/stealth_verify/providers/gemini_vision.py`, `src/stealth_verify/async_verifier.py`, `tests/unit/test_async_verifier.py`, `tests/unit/providers/test_gemini_vision.py`, `tests/unit/contracts/test_protocols.py`, `CHANGELOG.md`, `CHANGE_HISTORY.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- contracts/providers.py: add `AsyncVisionProvider(Protocol)` with `async def aanalyze(self, req: VisionRequest) -> VisionResponse` and `AsyncAudioProvider(Protocol)` with `async def atranscribe(self, audio: bytes, mime: str) -> str`. Keep `VisionProvider`/`AudioProvider` unchanged, do not add runtime_checkable unless a test needs it, and export both from `contracts/__init__.py` and `__all__`. Fix the AudioProvider docstring, which still says the plugin is deferred.
- providers/gemini_vision.py: add `async def aanalyze(self, req)` that mirrors `analyze()`. Use the same SYSTEM_INSTRUCTION, `sanitize_context`, dynamic `response_json_schema`, cache key, primary→fallback model switch and `_classify_call_error` mapping. Factor the shared request-building and response-parsing into private helpers so sync and async cannot drift. Call `await client.aio.models.generate_content(...)` and `await asyncio.to_thread(_downscale, ...)`. Take `self._cache_lock` only around the cache get/put, never across an await. Keep the google, PIL and httpx imports lazy (not at module import or construction).
- async_verifier.py: create `AsyncStealthVerifier` with `__slots__` and `__setattr__`/`__delattr__` raising AttributeError. Its constructor takes the same arguments as `StealthVerifier`, plus `vision_provider` accepting a sync or async provider, `audio_provider` accepting a sync or async provider, `async_sleep: Callable[[float], Awaitable[None]] = asyncio.sleep`, and `max_workers: int = 1`. When no vision provider is given and settings carry a key and model, build `GeminiVisionProvider.from_settings` lazily, as verifier.py does, so it can be bridged.
- async_verifier.py: add private `_LoopBridgedVision` / `_LoopBridgedAudio` sync proxies and a bridged sleep. A module `ContextVar` holds the caller loop. If the inner provider has a coroutine-function `aanalyze`/`atranscribe` (checked with `inspect.iscoroutinefunction`), run it on that loop with `asyncio.run_coroutine_threadsafe(...).result()`. Otherwise call the sync method directly in the worker thread. The sleep proxy runs `async_sleep(delay)` on the loop the same way.
- async_verifier.py: `async def averify(self, session, hint=None) -> VerificationResult` sets the ContextVar to `asyncio.get_running_loop()`, then awaits `loop.run_in_executor(self._executor, contextvars.copy_context().run, self._sync.verify, session, hint)`. The private `StealthVerifier` is built once in `__init__` with the bridged providers and sleep, so SessionLockRegistry/SV_SESSION_BUSY, audit-in-finally, DebugPolicy and PolicyEngine default-deny are reused unchanged. Add `aclose()` (executor shutdown) and `__aenter__`/`__aexit__`. Do not export it from the package root yet (that happens in step 5).
- tests/unit/test_async_verifier.py (stdlib `asyncio.run`, FakeBrowserAdapter, no new test deps): immutability; default policy blocks; a sync-only fake provider works; an async fake provider's `aanalyze` runs on the caller loop's thread (assert `threading.get_ident()`) while adapter calls run on a worker thread; concurrent `averify` on the same session gives SV_SESSION_BUSY; audit sink is called on exception; backoff uses the injected async sleep; `aclose` shuts the executor down.
- tests/unit/providers/test_gemini_vision.py: add `aanalyze` tests with a fake client exposing `aio.models.generate_content` as an async fake. Cover success parity with `analyze`, cache hit with no second call, fallback model on a primary retryable error, error classification, prompt-injection context sanitized, and no google/PIL/httpx import at construction. No live calls.
- tests/unit/contracts/test_protocols.py: structural tests confirming that the async protocols accept fakes and that the sync protocols are unchanged.
- Add an `## [Unreleased]` Public API note in CHANGELOG.md (above `## [0.1.0] - 2026-12-22`), and add CHANGE_HISTORY.md and ledger entries.

**Acceptance Criteria:**
- `uv run python scripts/verify.py` exits 0: ruff, mypy, lint-imports 6/6, test_layering and all pre-existing tests green with no test removed or skipped.
- `core/` has no diff, and the existing `StealthVerifier` public signature and behavior are unchanged.
- A unit test proves that `aanalyze` runs on the caller's event-loop thread and that adapter methods run on a non-loop worker thread.
- `GeminiVisionProvider.aanalyze` is covered for success, cache, fallback and error mapping with zero network (block_outbound_network active).
- Importing `stealth_verify.async_verifier` and constructing GeminiVisionProvider loads none of google, PIL or httpx (lazy-import test still green).
- No 3.11+ syntax; no new dependency.

### - [ ] Faz 2: GridPlugin (core, no extra)

**Goal:** Add an additive GRID contract and a policy-gated, Vision-backed GridPlugin. It detects purely, solves through the adapter and vision protocols only, and verifies on a fresh snapshot.

**Files to touch:** `src/stealth_verify/contracts/models.py`, `tests/unit/contracts/snapshots/enum_values.json`, `tests/unit/contracts/snapshots/model_schemas.json`, `tests/unit/contracts/test_models.py`, `src/stealth_verify/plugins/grid.py`, `tests/unit/plugins/test_grid.py`, `src/stealth_verify/plugins/AGENTS.md`, `CHANGELOG.md`, `CHANGE_HISTORY.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- contracts/models.py: add `ChallengeType.GRID = "grid"`, and `ChallengeHint.tile_selectors: tuple[str, ...] = Field(default=(), description=...)`. Keep frozen=True and extra=forbid, and do not change existing fields. Do not change Detection: the plugin reads tile selectors from `ctx.hint`.
- Regenerate or update `enum_values.json` and `model_schemas.json` additively. In test_models.py, assert the default `tile_selectors == ()`, that it is frozen, and that the old schema keys are still present.
- plugins/grid.py `GridPlugin`: name='grid', challenge_type=GRID, a priority below visual_qa/turnstile collisions (documented), `requires = frozenset({Capability.SCREENSHOT_ELEMENT, Capability.CLICK_PLAIN})`, `sends_to_external_ai = True`. Imports only `stealth_verify.contracts` and stdlib.
- `detect(snap, hint)` is pure and deterministic. When a hint is present it is authoritative: it detects if `hint.challenge_type == GRID`, or if `image_selector` and non-empty `tile_selectors` are both set, and otherwise returns None. Without a hint it uses a conservative heuristic on existing PageSnapshot fields (for example generic grid-challenge text/iframe markers) and returns lower confidence. It never touches the adapter.
- `solve(ctx, det)`: TerminalError(SV_CONFIG_INVALID) when ctx.hint lacks image_selector or tile_selectors; TerminalError when ctx.vision is None (should be unreachable under the policy); `png = ctx.adapter.crop(image_selector)`; build a VisionRequest with one strict InputField (field_id='tiles', 1-based comma-separated indexes, range 1..len(tiles)) through the existing sanitized-context path. Parse and validate the answer; an empty, out-of-range or refused answer raises RetryableError with an existing SV_ code. Click each selected tile with `ctx.adapter.click(...)`, then click `hint.submit_selector` if set. No retry loop and no logging of the image or answer.
- `verify(ctx, det)` takes a fresh `ctx.adapter.snapshot()` and returns True only on concrete evidence: the grid markers are gone or the URL/path advanced. 'No error' alone is not enough.
- tests/unit/plugins/test_grid.py with FakeBrowserAdapter and a fake VisionProvider: detect positive (hint), negative, hint-overrides-heuristic and determinism; solve success (clicks the exact tiles in order, then submit); policy blocks external AI through the orchestrator with plugin never solved; refusal/invalid gives RetryableError; missing vision/hint gives TerminalError; missing capability gives UNSUPPORTED/SV_CAP_MISSING through the orchestrator; verify passed and not passed.
- plugins/AGENTS.md: change the grid row to 'Implemented (user decision, roadmap Phase 5)' with a one-line description. Then run `uv run python scripts/sync_agent_config.py`.
- Add the CHANGELOG [Unreleased] Public API note (ChallengeType.GRID, ChallengeHint.tile_selectors), plus CHANGE_HISTORY and ledger entries.

**Acceptance Criteria:**
- `uv run python scripts/verify.py` exits 0, including the schema snapshot and `sync_agent_config.py --check`.
- Existing ChallengeType values and ChallengeHint fields are unchanged; snapshots changed only additively.
- plugins/grid.py imports nothing outside stdlib and stealth_verify.contracts (lint-imports green).
- With the default `Policy()`, GridPlugin never reaches solve() (proven by a test).
- test_grid.py covers all detect/solve/verify cases listed in the tasks.

### - [ ] Faz 3: SliderPlugin ([cv] extra) & drag.offset adapter capability

**Goal:** Add the drag.offset capability, delegated to upstream SeleniumBase, and a lazily-imported CV SliderPlugin with an injectable offset seam, without breaking existing snapshot entries.

**Files to touch:** `src/stealth_verify/contracts/adapter.py`, `src/stealth_verify/contracts/models.py`, `tests/unit/contracts/snapshots/enum_values.json`, `tests/unit/contracts/snapshots/model_schemas.json`, `tests/unit/contracts/test_models.py`, `tests/unit/contracts/test_protocols.py`, `tests/conftest.py`, `src/stealth_verify/adapters/seleniumbase/capabilities.py`, `src/stealth_verify/adapters/seleniumbase/adapter.py`, `tests/unit/adapters/test_capabilities.py`, `tests/unit/adapters/test_adapter.py`, `tests/compatibility/sb_api_snapshot.json`, `src/stealth_verify/plugins/slider.py`, `tests/unit/plugins/test_slider.py`, `tests/unit/test_lazy_imports.py`, `src/stealth_verify/plugins/AGENTS.md`, `CHANGELOG.md`, `CHANGE_HISTORY.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- contracts/adapter.py: add `Capability.DRAG_OFFSET = "drag.offset"` and `def drag_by_offset(self, selector: str, dx: int, dy: int = 0) -> None` to the BrowserAdapter protocol. contracts/models.py: add `ChallengeType.SLIDER = "slider"`, `ChallengeHint.slider_selector: str | None = None` and `ChallengeHint.track_selector: str | None = None`, both with descriptions. Update the snapshots, test_models.py and test_protocols.py additively.
- tests/conftest.py FakeBrowserAdapter: implement `drag_by_offset`, recording `(selector, dx, dy)` calls, and include DRAG_OFFSET in configurable capabilities.
- capabilities.py: add `drag.offset` StrategyRow entries, citing the upstream files in comments. The WebDriver/BaseCase path uses `BaseCase.drag_and_drop_with_offset(selector, x, y)` (base_case.py:3066). The CDP path uses `cdp.get_element_rect` + `cdp.drag_and_drop` (sb_cdp.py:1881/1024, assigned in browser_launcher.py:906/836). Add argument shims only, no movement logic and no humanizer.
- adapter.py `SeleniumBaseAdapter.drag_by_offset`: resolve the strategy through the existing probe/require path, and raise CapabilityMissingError(SV_CAP_MISSING) when it is unavailable. For CDP, compute the target point from the element rect center plus dx/dy and delegate to upstream drag_and_drop.
- Compatibility snapshot: run `uv run pytest tests/compatibility --update-snapshot` so only the new drag.offset entries are added. Confirm all 33 existing entries are byte-identical, and add a matching snapshot-change entry to CHANGE_HISTORY.md (Rubric #4).
- plugins/slider.py `SliderPlugin`: name='slider', challenge_type=SLIDER, `requires = frozenset({Capability.SCREENSHOT_ELEMENT, Capability.DRAG_OFFSET})`, `sends_to_external_ai = False`. The constructor takes an optional `offset_calculator: Callable[[bytes, bytes | None], int] | None = None` seam. `detect` is pure and hint-authoritative (`challenge_type == SLIDER`, or slider_selector + image_selector).
- `solve`: crop the background (`image_selector`) and optionally the piece/track. The offset comes from the injected calculator, or else from `_cv_gap_offset()`, which is the only place `cv2`/`numpy` are imported (inside the function). On ImportError it raises `TerminalError('SliderPlugin requires optional [cv] dependencies. Install with: pip install "stealth-verify[cv]"', code='SV_EXTRA_MISSING')`. It uses Canny + matchTemplate gap matching; an undecodable image or low match raises RetryableError. Then `ctx.adapter.drag_by_offset(slider_selector, dx, 0)`. No retry loop.
- `verify` uses a fresh snapshot and needs concrete evidence: the slider markers are gone or the page advanced.
- Tests: test_slider.py covers detect pos/neg/hint, solve through the seam (asserts the exact drag call), missing hint gives SV_CONFIG_INVALID, and cv missing gives SV_EXTRA_MISSING with the exact message (simulate by monkeypatching `sys.modules['cv2'] = None`), plus verify pass/fail. test_capabilities.py and test_adapter.py add drag.offset resolution and delegation with fake SB targets. test_lazy_imports.py asserts that importing stealth_verify and stealth_verify.plugins.slider does not load cv2 or numpy.
- plugins/AGENTS.md: change the slider row to Implemented, then run `scripts/sync_agent_config.py`. Add CHANGELOG [Unreleased] and ledger entries.

**Acceptance Criteria:**
- `uv run python scripts/verify.py` exits 0, including the compatibility contract tests and the `sync_sb_reference --check`.
- All 33 pre-existing `sb_api_snapshot.json` entries are unchanged; only drag.offset entries are added, and CHANGE_HISTORY.md has the matching entry.
- No custom movement, easing or humanizer code: the adapter only resolves and calls upstream SeleniumBase methods.
- cv2/numpy are never imported at module import time, and a missing extra produces the exact SV_EXTRA_MISSING message.
- plugins/slider.py imports only stdlib and contracts at module level.

### - [ ] Faz 4: AudioPlugin & lightweight AudioProviders ([audio] / [audio-local])

**Goal:** Add the media.read capability, offline-safe lazy STT providers and a policy-gated AudioPlugin that never logs audio or transcripts and never touches the network directly.

**Files to touch:** `src/stealth_verify/contracts/adapter.py`, `src/stealth_verify/contracts/models.py`, `tests/unit/contracts/snapshots/enum_values.json`, `tests/unit/contracts/snapshots/model_schemas.json`, `tests/unit/contracts/test_models.py`, `tests/unit/contracts/test_protocols.py`, `tests/conftest.py`, `src/stealth_verify/adapters/seleniumbase/capabilities.py`, `src/stealth_verify/adapters/seleniumbase/adapter.py`, `tests/unit/adapters/test_capabilities.py`, `tests/unit/adapters/test_adapter.py`, `tests/compatibility/sb_api_snapshot.json`, `src/stealth_verify/providers/audio_stt.py`, `src/stealth_verify/providers/__init__.py`, `src/stealth_verify/plugins/audio.py`, `tests/unit/providers/test_audio_stt.py`, `tests/unit/plugins/test_audio.py`, `tests/unit/test_lazy_imports.py`, `src/stealth_verify/plugins/AGENTS.md`, `CHANGELOG.md`, `CHANGE_HISTORY.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Contracts: add `ChallengeType.AUDIO = "audio"` and `ChallengeHint.audio_selector: str | None = None` (with a description), plus `Capability.MEDIA_READ = "media.read"` and `BrowserAdapter.read_media(self, selector: str) -> tuple[bytes, str]`. Update the snapshots, test_models.py, test_protocols.py and FakeBrowserAdapter (configurable canned bytes and MIME) additively.
- capabilities.py/adapter.py: implement `media.read` by reusing the existing `dom.read` script-evaluation strategies (execute_script/evaluate). A fixed in-page JS snippet reads the element's `currentSrc`/`src`, refuses non-same-origin URLs, fetches the bytes in-browser and returns base64 plus the content-type. The adapter decodes it and enforces a max size. It never logs the URL or bytes. Only if a new upstream method is referenced: run `--update-snapshot` so it is additive only (33 entries untouched) and add a CHANGE_HISTORY entry; otherwise the snapshot stays unchanged.
- providers/audio_stt.py: `SpeechRecognitionAudioProvider` (`[audio]`) imports `speech_recognition` lazily inside `transcribe`, and its `atranscribe` uses `asyncio.to_thread`. When the import fails it raises `TerminalError('SpeechRecognitionAudioProvider requires optional [audio] dependencies. Install with: pip install "stealth-verify[audio]"', code='SV_EXTRA_MISSING')`. The recognizer backend is injectable via a constructor callable so tests stay offline. `LocalWhisperAudioProvider` (`[audio-local]`) imports `faster_whisper` lazily inside `transcribe`/`atranscribe`, caches the model on the instance (not globally) and raises the same style of error for `[audio-local]`. Neither provider imports torch at module level. Map recognizer 'unknown value' errors to RetryableError and backend/config errors to TerminalError. Never log bytes, transcripts or keys.
- plugins/audio.py `AudioPlugin`: name='audio', challenge_type=AUDIO, `requires = frozenset({Capability.MEDIA_READ, Capability.TYPE_HUMAN, Capability.CLICK_PLAIN})`, `sends_to_external_ai = True`. `detect` is pure and hint-authoritative (`challenge_type == AUDIO`, or audio_selector + input_selectors).
- `solve`: ctx.audio None gives TerminalError(SV_CONFIG_INVALID); a missing audio_selector or input gives SV_CONFIG_INVALID. Then `data, mime = ctx.adapter.read_media(sel)`, `text = ctx.audio.transcribe(data, mime)`, normalize/strip it, and raise RetryableError if it is empty. Then `ctx.adapter.type_text(input, text)` and `ctx.adapter.click(submit)`. No retry loop and no logging of the transcript or bytes. `verify` uses a fresh snapshot and needs concrete evidence.
- Tests: test_audio_stt.py covers missing extras giving the exact SV_EXTRA_MISSING messages (via `sys.modules[...] = None`), the injected fake backend success path, error mapping, `atranscribe` via asyncio.run, and no network. test_audio.py covers detect/solve/verify with fakes, policy default-deny, missing provider and an empty transcript. test_capabilities.py and test_adapter.py cover media.read resolution, size limit and base64 decoding with fake SB targets. test_lazy_imports.py asserts that importing stealth_verify, providers.audio_stt and plugins.audio loads none of torch, whisper, faster_whisper or speech_recognition.
- plugins/AGENTS.md: change the audio row to Implemented, then run `scripts/sync_agent_config.py`. Add CHANGELOG [Unreleased] and ledger entries.

**Acceptance Criteria:**
- `uv run python scripts/verify.py` exits 0 with lint-imports 6/6. plugins/audio.py imports neither providers nor httpx, and providers/audio_stt.py imports neither plugins nor seleniumbase.
- There is no live STT or network call in any test (block_outbound_network active).
- torch/whisper/faster_whisper/speech_recognition are never loaded at import, and the exact SV_EXTRA_MISSING messages are asserted.
- Existing snapshot entries are unchanged, and any additive snapshot change has a CHANGE_HISTORY entry.
- No transcript, audio bytes or full URL appears in logs (asserted with caplog in at least one test).

### - [ ] Faz 5: Registration, extras, golden, synthetic fixtures, offline E2E & docs

**Goal:** Wire the new plugins and the async API into the package, declare the approved optional extras, and prove everything end to end with deterministic local fixtures and offline tests. Then update the user docs.

**Files to touch:** `pyproject.toml`, `uv.lock`, `src/stealth_verify/plugins/__init__.py`, `src/stealth_verify/__init__.py`, `tests/unit/test_packaging.py`, `tests/unit/plugins/test_entry_points.py`, `tests/unit/test_verifier_phase3_wiring.py`, `tests/unit/test_lazy_imports.py`, `tests/golden/test_grid_golden.py`, `tests/golden/grid/`, `tests/fixtures/generate.py`, `tests/fixtures/server.py`, `tests/fixtures/pages/grid/`, `tests/fixtures/pages/slider/`, `tests/fixtures/pages/audio/`, `tests/unit/test_fixtures_deterministic.py`, `tests/unit/test_fixture_server.py`, `tests/e2e/test_grid_e2e.py`, `tests/e2e/test_slider_e2e.py`, `tests/e2e/test_audio_e2e.py`, `tests/e2e/test_async_verifier_e2e.py`, `src/stealth_verify/plugins/AGENTS.md`, `README.md`, `CHANGELOG.md`, `CHANGE_HISTORY.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- pyproject.toml: set `cv = ["opencv-python-headless>=4.10", "numpy>=1.26"]`, `audio = ["SpeechRecognition>=3.10"]`, `audio-local = ["faster-whisper>=1.0"]` and keep `all`. Add the entry points `grid`, `slider` and `audio` under `stealth_verify.plugins`. Leave the 7 runtime deps and version 0.1.0 byte-identical. Run `uv lock` only (no `uv sync --all-extras`).
- plugins/__init__.py: `default_plugins()` returns Turnstile, VisualQA, Grid, Slider and Audio, all denied by the default `Policy()`. Update `__all__`. In stealth_verify/__init__.py, export `AsyncStealthVerifier` in `__all__`, using the same lazy pattern so test_lazy_imports stays green.
- Update the expectations (do not weaken them) in test_packaging.py `EXPECTED_ENTRY_POINTS`, test_entry_points.py and test_verifier_phase3_wiring.py for the registry names order. Keep EXPECTED_RUNTIME_DEPS and 0.1.0. Add a test that the default Policy blocks every new plugin.
- tests/golden/test_grid_golden.py (`pytest.mark.golden`): a recorded offline response JSON runs through the GeminiVisionProvider parsing/schema path with a fake client, and GridPlugin tile parsing yields the expected clicks. No network.
- tests/fixtures/generate.py: deterministic generators using `random.Random(seed)`. Grid: Pillow tile PNGs with a known answer. Slider: a background PNG with a gap at a known x plus a piece PNG. Audio: a synthetic WAV from stdlib `wave` with a known answer recorded only in the test-side metadata. For each type, build a positive page, a wrong-answer refresh page and a no-challenge page. All HTML/JSON contains no `http` substring (relative URLs only). server.py gets loopback routes, including the same-origin audio file and submit endpoints. Extend test_fixtures_deterministic.py and test_fixture_server.py.
- E2E (`pytest.mark.e2e`, `fixture_server` + `block_outbound_network`, `SB(headless=True)`): test_grid_e2e (fake VisionProvider returning the known tiles, real clicks, verify passes, and the wrong answer refreshes); test_slider_e2e (deterministic offset seam when cv is absent, real drag_by_offset on the fixture, verify passes); test_audio_e2e (fake AudioProvider, real `<audio>` read_media plus typing and submit); test_async_verifier_e2e (real SB session through `AsyncStealthVerifier.averify` inside `asyncio.run`, plus aclose).
- Docs: in plugins/AGENTS.md, finalize the status table and the extras note, then run `uv run python scripts/sync_agent_config.py`. In README.md, add Async usage, Grid/Slider/Audio sections with a policy-enable example and extras install commands; every python block must pass `ast.parse` and contain no token patterns. CHANGELOG.md: under `## [Unreleased]` (kept above `## [0.1.0] - 2026-12-22`), add the plugins, async API and extras. Add CHANGE_HISTORY and ledger entries, including the open question of whether AudioPlugin should stay `sends_to_external_ai=True` for local Whisper.

**Acceptance Criteria:**
- `uv run python scripts/verify.py` exits 0 (unit, golden, docs, packaging, lazy imports, ruff, mypy, lint-imports, sync checks).
- `uv run pytest -m e2e` passes the new grid, slider, audio and async E2E tests against loopback fixtures only, with no outbound network.
- pyproject keeps version 0.1.0 and exactly the 7 runtime deps; extras and entry points match the plan; uv.lock is refreshed and the default venv has no cv/audio extras installed.
- The fixture determinism test passes and no fixture HTML/JSON contains `http`.
- The default `Policy()` denies grid, slider and audio (tested); README python blocks parse; CHANGELOG heading order is kept.
