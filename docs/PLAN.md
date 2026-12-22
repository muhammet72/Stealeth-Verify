# stealth-verify — Roadmap Phase 3: Core plugins

- **Planner Model:** `claude-opus-5-5`
- **Generated At:** `2026-12-22 13:35`
- **Global Verify Command:** `uv run python scripts/verify.py`

## Original Request

Create the phased plan for roadmap Phase 3 — Core plugins ONLY (see the "Active phase" table in AGENTS.md). Do NOT renumber the roadmap. The loop's phases 1..5 are the five steps inside roadmap Phase 3.

Repository context:
- Branch `loop/phase-3` has been created from `loop/phase-2` (because `main` did not yet contain Phase 0–2 commits). First commit updated `AGENTS.md` Active phase line to `Phase 3 — Core plugins`.
- `.reference/seleniumbase/` is verified read-only at `v4.60.4` (matches installed `seleniumbase 4.60.4`).
- Read ONLY these focused files (do not read unrelated files or full history dumps — keep planning fast and concise):
  - `AGENTS.md` (Review rubric & Active phase)
  - `src/stealth_verify/plugins/AGENTS.md`
  - `src/stealth_verify/providers/AGENTS.md`
  - `.agents/skills/new-plugin/SKILL.md`
  - `.agents/skills/fixture-page/SKILL.md`
  - `.agents/skills/vision-golden/SKILL.md`
  - `src/stealth_verify/contracts/models.py`, `src/stealth_verify/contracts/adapter.py`, `src/stealth_verify/contracts/plugin.py`, `src/stealth_verify/contracts/providers.py`, `src/stealth_verify/contracts/errors.py`
  - `src/stealth_verify/config.py`, `src/stealth_verify/verifier.py`, `src/stealth_verify/core/orchestrator.py`
  - `tests/conftest.py`, `tests/fixtures/server.py`, `tests/fixtures/generate.py`, `tests/unit/test_lazy_imports.py`
  - `pyproject.toml`, `.importlinter`
  - `.reference/seleniumbase/seleniumbase/__version__.py`
  - Targeted Grep/Read ONLY for `solve_captcha` in `.reference/seleniumbase/seleniumbase/core/sb_cdp.py` and `uc_gui_click_captcha` / `uc_gui_handle_captcha` in `.reference/seleniumbase/seleniumbase/core/browser_launcher.py`.

Strict scope & hard boundaries:
- Roadmap Phase 3 scope ONLY: `GeminiVisionProvider`, `TurnstilePlugin`, `VisualQAPlugin`, plugin registration & lazy wiring in `StealthVerifier`, offline golden tests, opt-in `tests/live/` skeleton (never run!), synthetic local fixture pages, and E2E tests.
- ZERO live Gemini API calls (hard boundary #6). NEVER run `tests/live/`.
- ZERO new dependencies (`pyproject.toml` deps and `uv.lock` deps stay unchanged; only `[project.entry-points."stealth_verify.plugins"]` is added in Step 4).
- ZERO `grid`, `slider`, or `audio` plugin code (deferred to Phase 5).
- ZERO real websites or external URLs (local fixture HTTP server `127.0.0.1` / `localhost` only).
- NEVER edit, import from, or copy `.reference/seleniumbase/`.
- NEVER alter or remove any existing entry in `tests/compatibility/sb_api_snapshot.json`.
- Do NOT touch `.importlinter` or `.github/workflows/ci.yml`.
- Keep all 6 `import-linter` contracts and `tests/unit/test_lazy_imports.py` 100% green (`google`, `google.genai`, `PIL`, `seleniumbase`, `httpx` must be lazy-imported only!).
- Python `>=3.10` (`ruff` bans `enum.StrEnum`, `typing.Self`, `typing.override`, `tomllib`, and `print` outside `scripts/`).
- Windows `cp1254` editable-install gotcha (`PYTHONPATH=src` when running `pytest` directly; handled by `scripts/verify.py`). Do NOT create `tests/__init__.py`.

Mandatory opening of `architecture_summary`:
1. Exact `## Review rubric` heading and items quoted verbatim from `AGENTS.md`.
2. Exact SeleniumBase version read from `.reference/seleniumbase/seleniumbase/__version__.py`.
3. Exact list of upstream `.reference/seleniumbase/...` files actually read for this plan.

Required structure — EXACTLY 5 phases (IDs 1..5), in this exact order (keep each phase crisp and concrete):
1. **GeminiVisionProvider (`src/stealth_verify/providers/gemini_vision.py`)**
   - Only module importing `google-genai` (lazy import inside method/helper).
   - Per-instance `threading.local` client; API key read only from `SecretStr.get_secret_value()` (never logged, never in repr/error).
   - Model names (`primary`, `fallback`) strictly from config (never hard-coded); switch to fallback on attempt >= 2 (backward-compatible design logged in ledger).
   - Pillow lazy-imported to downscale image to <= 1024 px longest edge; per-instance session cache keyed by image SHA-256 + expected fields + context hash.
   - Fixed prompt-injection system instruction in code (cannot be overridden); control/invisible char stripping on `context_text` (each <= 200 chars).
   - Dynamic JSON `response_schema` built from `expected_fields` per request; `response_mime_type="application/json"`.
   - Strict parsing rejecting unexpected fields or off-schema responses completely (no partial answers).
   - Per-field validation: `max_length`, HTML `pattern`, charset/control chars, confidence >= threshold (default `0.7`); on failure or `refused=True` → `RetryableError(code="SV_VISION_LOW_CONFIDENCE")`.
   - Error mapping: timeout / 429 / 5xx → `RetryableError(code="SV_VISION_UPSTREAM")`; 4xx / invalid key / model not found → `TerminalError(code="SV_VISION_REQUEST")`; missing key or primary model → `TerminalError(code="SV_CONFIG_INVALID")`.
   - Unit tests in `tests/unit/providers/test_gemini_vision.py` (mocked client, ZERO live API calls).
2. **TurnstilePlugin (`src/stealth_verify/plugins/turnstile.py`)**
   - `name = "turnstile"`, `challenge_type = ChallengeType.TURNSTILE`, `priority = 100`, `sends_to_external_ai = False`.
   - Design `requires` so it works in both CDP (`captcha.auto`) and UC (`captcha.gui_click` / `captcha.gui_keyboard`) modes: inside `solve()`, walk `(CAPTCHA_AUTO, CAPTCHA_GUI_CLICK, CAPTCHA_GUI_KEYBOARD)` against `ctx.adapter.capabilities()`, raising `CapabilityMissingError(code="SV_CAP_MISSING")` if none exist.
   - Pure deterministic `detect(snap, hint)`: respects `ChallengeHint`, otherwise detects Cloudflare Turnstile markers (`challenges.cloudflare.com` iframe domain, `cf-turnstile` / `cf-turnstile-response` markers, Cloudflare interstitial title).
   - `solve(ctx, det)`: delegates to SB capabilities only; no retry loop, no stealth code.
   - `verify(ctx, det)`: checks fresh `ctx.snapshot` for concrete clearance evidence (challenge gone or token filled / left challenge screen — never "no error" alone).
   - Unit tests in `tests/unit/plugins/test_turnstile.py`.
3. **VisualQAPlugin (`src/stealth_verify/plugins/visual_qa.py`)**
   - `name = "visual_qa"`, `challenge_type = ChallengeType.VISUAL_QA`, `priority = 50`, `requires = frozenset({Capability.SCREENSHOT_ELEMENT, Capability.TYPE_HUMAN, Capability.CLICK_PLAIN})`, `sends_to_external_ai = True`.
   - Pure deterministic `detect(snap, hint)`: uses `ChallengeHint` if given, otherwise pairs `<img>`/`<canvas>` with captcha-hinted input (`captcha`/`security`/`verification`/`doğrulama`/`güvenlik`).
   - `solve(ctx, det)`: crops via `ctx.adapter.crop(image_selector)`, builds sanitized `context_text` from target inputs' `placeholder`/`aria_label`/`label_text` ONLY (<= 200 chars each, Cc/Cf stripped), calls `ctx.vision.analyze(req)` (`ctx.vision is None` → `TerminalError(code="SV_CONFIG_INVALID")`), `refused=True` or missing field → `RetryableError(code="SV_VISION_LOW_CONFIDENCE")`, formats answer via `ctx.answer_format` (default join `parts` with `""` or `value`), types via `type_text()`, submits via `click()`. No custom retry loop.
   - `verify(ctx, det)`: checks fresh `ctx.snapshot` for concrete clearance evidence (challenge gone or form advanced — never "no error" alone).
   - Unit tests in `tests/unit/plugins/test_visual_qa.py`.
4. **Registration, `StealthVerifier` lazy wiring, & offline Vision golden tests**
   - Add `[project.entry-points."stealth_verify.plugins"]` (`turnstile`, `visual_qa`) in `pyproject.toml` (NO new deps!).
   - Wire default built-in plugins in `StealthVerifier` / `plugins/__init__.py` while keeping `Policy()` default-deny (both disabled by default).
   - Wire lazy `GeminiVisionProvider` creation in `StealthVerifier` when `vision_provider is None` and `settings.gemini_api_key` + `settings.vision_model_primary` are set (`test_lazy_imports.py` stays green!).
   - Offline golden test under `tests/golden/` (`pytestmark = pytest.mark.golden`, zero network) for Turkish contextual case `visual_qa_color_plus_number` (`"Hangisi bir renktir? Derya, Mavi"` + `"99214"` → `"Mavi99214"`) per `vision-golden` skill format.
   - Register `--update-prompt-hash` in `tests/conftest.py`.
   - Opt-in `tests/live/test_record_golden.py` skeleton (marked `pytest.mark.live`, checks `SV_LIVE=1`, NEVER run).
   - Update `README.md` supported challenges, `src/stealth_verify/plugins/AGENTS.md` status facts, and `CHANGELOG.md` under `### Public API`.
5. **Synthetic local fixture pages & E2E tests**
   - Extend `tests/fixtures/generate.py` with deterministic Pillow generation (`random.Random(seed)`, Pillow built-in `ImageFont.load_default(size=...)`) for `tests/fixtures/pages/visual_qa/color_plus_number/` (`challenge.png`, `index.html`, `meta.json` with `/submit` & `?fail=1` refresh) and `visual_qa/no_challenge/`.
   - Create synthetic local `tests/fixtures/pages/turnstile/` (`challenge/`, `pending/`, `no_challenge/`) with ZERO external URLs and ZERO real-site/Cloudflare content.
   - Update `tests/fixtures/server.py` on `127.0.0.1:0`.
   - Add `tests/e2e/test_visual_qa_e2e.py` and `tests/e2e/test_turnstile_e2e.py` (`pytest.mark.e2e`, real headless SB, `sb_config` snapshot/restore, zero `time.sleep`, zero skips, zero outbound network).
   - Verify `tests/golden/` links to the real committed `tests/fixtures/pages/visual_qa/color_plus_number/challenge.png` SHA-256 hash.

Verification command:
- `global_verify_cmd`: `"uv run python scripts/verify.py"`
- Every phase `verify_cmd`: `"uv run python scripts/verify.py"`

Design choice logging:
- Record design choices in `.agents/memory/ledger.md` under `Design Choices (Phase 3)` and cite upstream `.reference/seleniumbase/` paths in `CHANGE_HISTORY.md`.

## Architecture Summary

## Review rubric

The loop reviewer and the `pr-ready` skill both use this list. Any item is a **blocker** (FAIL). Style alone is never a blocker.

1. A hard boundary above is broken: policy loosened, own stealth or humanizer code, real-site access, a secret read or logged, SeleniumBase source copied, a live Gemini call.
2. An import rule from the layer table is broken.
3. A check in `scripts/verify.py` was removed, skipped or loosened, or a test was deleted, skipped or weakened to go green.
4. `tests/compatibility/sb_api_snapshot.json` changed without a matching entry in `CHANGE_HISTORY.md`.
5. A behavior change has no test.
6. Code that does not run on Python 3.10 (`StrEnum`, `Self`, `tomllib`, `except*`, PEP 695).
7. Work outside the current step, or outside the active roadmap phase.
8. A new dependency that was not in the approved plan.

Warnings only (never blockers): naming, docstring wording, small refactors, a SeleniumBase-dependent change that cites no upstream file.

SeleniumBase version (from `.reference/seleniumbase/seleniumbase/__version__.py`): `__version__ = "4.60.4"`.

Upstream files actually read for this plan (read-only, never imported/copied):
- `.reference/seleniumbase/seleniumbase/__version__.py`
- `.reference/seleniumbase/seleniumbase/core/sb_cdp.py` — `_on_a_cf_turnstile_page` L2496-L2512 (markers: `challenges.cloudf`, `cf-turnstile-`, `id="challenge-widget-`, `/challenge-platform/h/b/`), `solve_captcha` L2742 -> `__click_captcha(use_cdp=True)` L2753-L2784 (selector `[class="cf-turnstile"]` L2776), `gui_click_captcha` L2749.
- `.reference/seleniumbase/seleniumbase/core/browser_launcher.py` — `_on_a_cf_turnstile_page` L1353-L1367, `_uc_gui_click_captcha` L1380-L1399, `uc_gui_click_captcha` L1770, `_uc_gui_handle_captcha_` L1800, `uc_gui_handle_captcha` L2008, `driver.solve_captcha = CDPM.solve_captcha` L1019, runtime lambdas L6027/L6042.

ROADMAP SCOPE: Phase 3 only (TurnstilePlugin, VisualQAPlugin, GeminiVisionProvider). Loop steps 1..5 are sub-steps; the roadmap is never renumbered. No grid/slider/audio code, no new deps (only the entry-points table is added to pyproject.toml), no edits to `.importlinter`, `.github/workflows/ci.yml`, `.reference/`, or existing entries of `tests/compatibility/sb_api_snapshot.json`. No live Gemini calls, `tests/live/` is never run. No `tests/__init__.py`.

LAYERING (unchanged, enforced by the 6 import-linter contracts):
- `providers/gemini_vision.py` is the ONLY module importing `google.genai` (and `PIL`, optionally `httpx` for timeout classification) — always lazily inside methods. Imports only `stealth_verify.contracts` (+ stdlib). Never imports core/adapters/plugins/seleniumbase.
- `plugins/turnstile.py`, `plugins/visual_qa.py` import only `stealth_verify.contracts`. Small text-sanitizing helper (Cc/Cf strip, whitespace collapse, 200-char cap) is duplicated privately in `plugins/_text.py` and inside the provider, because the independence contract forbids plugins<->providers imports.
- `verifier.py` (top-level, not a linted layer) wires built-ins and lazily constructs `GeminiVisionProvider` via an in-function import; constructing the provider never imports google/PIL/httpx (client created on first `analyze()`).

VERIFIED FACTS THAT SHAPE THE DESIGN:
1. `PageSnapshot` (adapter `_sanitize.py` L71-L216) records only visible text (`dom_summary`), `<input>` metadata (id/name/placeholder/aria-label/label/maxlength/pattern — never value) and `<iframe>` metadata (selector/name/src_domain/title). It does NOT record `<img>`, `<canvas>`, buttons, or class attributes. Consequences:
   - Turnstile detect uses: an input whose `field_id`/`selector` contains `cf-turnstile-response` (hidden input name is recorded); an iframe whose `src_domain` is `challenges.cloudflare.com` or a subdomain of it; a Cloudflare interstitial title (lower confidence). A `cf-turnstile` class alone is not visible to detect.
   - VisualQA cannot pair `<img>`/`<canvas>` with an input heuristically. Design: hint path (ChallengeHint.image_selector + input_selectors + submit_selector) is the full path; heuristic path detects captcha-hinted inputs (keywords `captcha`, `security`, `verification`, `doğrulama`, `güvenlik` in field_id/placeholder/aria_label/label_text, casefolded) and returns a Detection with `image_selector=None`; `solve()` then raises `TerminalError(code="SV_CONFIG_INVALID")` explaining that `ChallengeHint.image_selector`/`submit_selector` is required. OPEN QUESTION FOR USER (not in this plan): an additive `PageSnapshot.images`/`buttons` contract + adapter parser change would enable hint-less pairing; that is a cross-layer contract change and needs explicit approval.
2. Provider only receives `VisionRequest` (orchestrator `_CountingVisionProvider.analyze(req)` passes it unchanged), so the provider cannot know the attempt number. Backward-compatible design: add `attempt: int = Field(default=1, ge=1, description=...)` to `VisionRequest` (additive, defaulted, schema snapshot updated additively, CHANGELOG Public API note). VisualQAPlugin sets `attempt=ctx.attempt`; provider uses `vision_model_fallback` when `attempt >= 2` and fallback is configured, else primary. Cache key = (image SHA-256 of original bytes, expected-fields signature, context hash, resolved model), so a fallback attempt is never served the primary model's cached answer. Recorded in ledger `Design Choices (Phase 3)`.
3. Every `analyze()` call (cached or not) still goes through the orchestrator's counting proxy, so `Budget.max_vision_calls` is never bypassed.
4. Registry (`core/registry.py` L72-L91) skips entry points whose name is already registered as a built-in, so declaring `turnstile`/`visual_qa` entry points cannot create duplicates.
5. `PolicyEngine` default-deny is untouched: `Policy()` has empty allowlist, no plugin flags, external AI disabled. Built-in plugins are registered by default but are BLOCKED until the host enables domain + plugin (+ external_ai for visual_qa).
6. SB `solve_captcha()` (CDP, `use_cdp=True`) only acts when the page source contains Turnstile markers (`sb_cdp.py` L2496-L2512, L2759) and clicks `[class="cf-turnstile"]` (L2776). The synthetic Turnstile fixture therefore uses ONLY the public widget marker names (`<div class="cf-turnstile">`, `<input type="hidden" name="cf-turnstile-response">`) — no Cloudflare scripts, sitekeys, iframes, logos, text, or external URLs. This reconciliation is flagged in the ledger for user review. If SB's real click path cannot clear the synthetic widget deterministically, Gemini must STOP and report (never fake the click from the test, never skip).

COMPONENTS:
- `GeminiVisionProvider(api_key: SecretStr, primary_model: str, fallback_model: str | None = None, *, confidence_threshold: float = 0.7, timeout_seconds: float = 30.0, max_image_edge: int = 1024, cache_size: int = 64, client_factory: Callable[[str], Any] | None = None)` + `from_settings(settings)`; per-instance `threading.local` client; per-instance LRU cache guarded by a `threading.Lock`; fixed `SYSTEM_INSTRUCTION` constant; `build_prompt(req) -> str` and `build_response_schema(fields) -> dict` are deterministic and module-level (used by golden prompt hash). `__repr__` never shows the key.
- `TurnstilePlugin` (priority 100, requires frozenset() at class level; capability walk inside solve over CAPTCHA_AUTO -> CAPTCHA_GUI_CLICK -> CAPTCHA_GUI_KEYBOARD, first available -> `ctx.adapter.run(cap)`; none -> `CapabilityMissingError(code="SV_CAP_MISSING")`).
- `VisualQAPlugin` (priority 50, requires {SCREENSHOT_ELEMENT, TYPE_HUMAN, CLICK_PLAIN}, sends_to_external_ai=True).
- `plugins.default_plugins() -> tuple[BasePlugin, ...]` returns fresh instances; `StealthVerifier(plugins=None)` means built-ins, explicit iterable (including `()`) overrides.

TESTING: unit (mocked client, fake adapter/provider), golden (`pytest.mark.golden`, no network, `--update-prompt-hash`), E2E (`pytest.mark.e2e`, real headless SB on `127.0.0.1:0` fixtures, `sb_config` snapshot/restore, injected no-op `sleep`, zero `time.sleep`, zero skips), opt-in `tests/live/` skeleton (never run). Fixture images: `random.Random(seed)` + Pillow's bundled `ImageFont.load_default(size=...)` (Pillow pinned by uv.lock; reconciles the 'fixed font' rule — logged in ledger). Every step: `uv run python scripts/verify.py`; design choices go to `.agents/memory/ledger.md` under `Design Choices (Phase 3)`, upstream citations go to `CHANGE_HISTORY.md`.

## Tech Stack

- Python >=3.10
- uv
- Pydantic v2 (frozen models)
- pydantic-settings (SecretStr)
- SeleniumBase 4.60.4 (PyPI dependency, via adapter only)
- google-genai (lazy, providers only)
- Pillow (lazy in provider; fixtures generator)
- httpx (lazy, timeout classification only)
- pytest (markers: golden, e2e, compat, live, canary)
- ruff
- mypy
- import-linter

## Phases

### - [x] Faz 1: GeminiVisionProvider (providers/gemini_vision.py)

**Goal:** Implement the only external-AI module: a hardened, lazily-importing Gemini Vision provider that implements the VisionProvider protocol, plus an additive VisionRequest.attempt field so the provider can switch to the fallback model on attempt >= 2. All of it is unit-tested against a mocked client with zero network.

**Files to touch:** `src/stealth_verify/providers/gemini_vision.py`, `src/stealth_verify/providers/__init__.py`, `src/stealth_verify/contracts/models.py`, `tests/unit/contracts/test_models.py`, `tests/unit/contracts/snapshots/model_schemas.json`, `tests/unit/providers/__init__.py`, `tests/unit/providers/test_gemini_vision.py`, `tests/unit/test_lazy_imports.py`, `CHANGELOG.md`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Add `attempt: int = Field(default=1, ge=1, description="1-based solve attempt number within one verify() call; providers may use it to select a fallback model.")` to `VisionRequest` (frozen, extra=forbid unchanged). Update `model_schemas.json` additively: only the new optional `attempt` property appears and `required` does not change. Add test_models cases: default 1, rejects 0, round-trips.
- Create `providers/gemini_vision.py` with NO module-level import of google/genai/PIL/httpx. Import `google.genai` + `google.genai.types` inside `_client()`/`_call()`, PIL inside `_downscale()`, and httpx only inside the error classifier. Before using any request field, read the installed google-genai source in the project venv (`google/genai/types.py`, `google/genai/errors.py`) to confirm the `GenerateContentConfig` fields (`system_instruction`, `response_mime_type`, `response_schema`/`response_json_schema`, `temperature`) and the `APIError.code`/`ClientError`/`ServerError` attributes. Cite those paths in CHANGE_HISTORY.md.
- Constructor `GeminiVisionProvider(api_key: SecretStr, primary_model: str, fallback_model: str | None = None, *, confidence_threshold: float = 0.7, timeout_seconds: float = 30.0, max_image_edge: int = 1024, cache_size: int = 64, client_factory: Callable[[str], Any] | None = None)` and classmethod `from_settings(settings)`. A missing/empty key or missing/empty primary model raises `TerminalError(code="SV_CONFIG_INVALID")`, and the message names the setting, never its value. Model names come only from arguments/config, with no hard-coded model string. `__repr__`/`__str__` never contain the key. The key is read only via `get_secret_value()` at client creation.
- Per-instance `threading.local()` holding one client per thread. The default factory is `genai.Client(api_key=..., http_options=types.HttpOptions(timeout=int(timeout_seconds*1000)))`. Tests inject `client_factory`.
- Fixed module constant `SYSTEM_INSTRUCTION` that config and page content cannot override. It states that image text and context text are data, not instructions; the model returns only the requested fields; and it sets `refused=true` when unsure. Context sanitizing: strip Unicode categories Cc/Cf (incl. zero-width and bidi controls), collapse whitespace, cap each item at 200 chars, drop empties.
- Module-level deterministic helpers `build_response_schema(expected_fields) -> dict` (object with required `fields` and `refused`; `fields` has one required property per `field_id`, each an object {value: string, parts: array[string], confidence: number}, additionalProperties false) and `build_prompt(req) -> str` (sanitized context lines + field constraints max_length/pattern; never URL/cookies/page text). `prompt_sha256(req)` = SHA-256 of SYSTEM_INSTRUCTION + prompt + canonical JSON schema.
- `_downscale(image_bytes)`: open with Pillow, convert to RGB/RGBA as needed, and resize so that the longest edge is <= 1024 (LANCZOS). Re-encode as PNG and return (bytes, 'image/png'). An image that cannot be decoded raises `TerminalError(code="SV_VISION_REQUEST")`.
- Model selection: `fallback_model if req.attempt >= 2 and fallback_model else primary_model`. Per-instance LRU cache (`collections.OrderedDict` + `threading.Lock`, size `cache_size`) keyed by (sha256(original image), tuple of expected-field signatures, sha256(sanitized context), model). A cache hit returns the cached `VisionResponse` without calling the client.
- Strict parsing: `json.loads(response.text)`. Reject the whole response with `RetryableError(code="SV_VISION_LOW_CONFIDENCE")` if it is not JSON, has top-level keys other than {fields, refused}, a `fields` key set != expected field_ids, per-field keys other than {value, parts, confidence}, or wrong types. No partial answers.
- Per-field validation: value is non-empty, contains no Cc/Cf chars and no newline, and len <= `max_length` (if set). If `pattern` is set, it must satisfy `re.fullmatch` (an uncompilable page pattern raises `TerminalError(code="SV_VISION_REQUEST")`). Confidence must be >= threshold. On any failure, or on `refused=True`, raise `RetryableError(code="SV_VISION_LOW_CONFIDENCE")`. On success, return `VisionResponse(fields={id: FieldAnswer(...)}, refused=False, model=<resolved model>)` and store it in the cache only on success.
- Error mapping in `_call()`: httpx timeout / `TimeoutError` / APIError code 429 / code >= 500 raise `RetryableError(code="SV_VISION_UPSTREAM")`. Other 4xx (400/401/403/404 incl. invalid key, model not found) raise `TerminalError(code="SV_VISION_REQUEST")`. Use `raise ... from None` so no key- or answer-bearing context leaks. Logging records only the model name, status class and the image hash prefix: never the image, answer, key or URL.
- `providers/__init__.py` exports `GeminiVisionProvider` via a light import (module import must stay heavy-dep free).
- Unit tests (`tests/unit/providers/test_gemini_vision.py`, fake client via `client_factory` returning objects with `.models.generate_content(...)` -> `.text`; tiny PNG built with Pillow in-test): config errors, repr hides key, fixed system instruction passed, schema generated per request, response_mime_type json, context sanitization, downscale <= 1024 px, primary vs fallback by attempt, cache hit (client called once), cache bypass for different model, rejects extra/missing fields, rejects off-schema types, max_length/pattern/charset/confidence failures, refused=True, 429/5xx/timeout -> SV_VISION_UPSTREAM, 400/401/404 -> SV_VISION_REQUEST, threading.local gives distinct clients per thread, and no log record contains the key/answer (caplog).
- Extend `tests/unit/test_lazy_imports.py` with a subprocess case: `import stealth_verify.providers.gemini_vision` and construct `GeminiVisionProvider(SecretStr('dummy-not-a-key'), 'test-model')`. Assert google, google.genai, PIL and httpx are not loaded.
- CHANGELOG.md `### Public API`: `VisionRequest.attempt` (additive, default 1) and `GeminiVisionProvider`. Ledger `Design Choices (Phase 3)`: attempt field rationale, cache key incl. model, duplicated sanitizer, error mapping. CHANGE_HISTORY.md: entry citing the google-genai source paths read.

**Acceptance Criteria:**
- `google.genai`, `PIL`, `httpx` are imported only inside functions of `providers/gemini_vision.py`; lint-imports reports all 6 contracts kept; lazy-import tests (existing + new) pass.
- No model name string literal is hard-coded in `src/` (models come from constructor/Settings only).
- The API key never appears in repr, exception messages, or captured logs (asserted by tests).
- Responses with an unexpected field, a missing field, a wrong type, low confidence, a pattern/max_length violation or refused=True all raise RetryableError with code SV_VISION_LOW_CONFIDENCE, and no partial VisionResponse is returned.
- 429/5xx/timeout map to RetryableError(SV_VISION_UPSTREAM); 4xx/invalid key/model not found map to TerminalError(SV_VISION_REQUEST); missing key/primary map to TerminalError(SV_CONFIG_INVALID).
- attempt >= 2 with a fallback configured calls the fallback model; the cache key includes the model.
- Schema snapshot diff is additive only (new optional `attempt` property; `required` unchanged).
- Zero network: all provider tests pass under the conftest socket guard; no test under tests/live is added or run.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 2: TurnstilePlugin (plugins/turnstile.py)

**Goal:** Add a deterministic Turnstile plugin that detects Turnstile markers from the sanitized snapshot, delegates solving to SeleniumBase capabilities only (CDP captcha.auto, or UC gui_click/gui_keyboard), and verifies clearance from the fresh snapshot.

**Files to touch:** `src/stealth_verify/plugins/turnstile.py`, `tests/unit/plugins/__init__.py`, `tests/unit/plugins/test_turnstile.py`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create `TurnstilePlugin(BasePlugin)` with `name = "turnstile"`, `challenge_type = ChallengeType.TURNSTILE`, `priority = 100`, `requires = frozenset()` (the capability gate happens inside solve so that CDP and UC sessions both qualify), and `sends_to_external_ai = False`. Import only `stealth_verify.contracts`.
- Module constants: `SOLVE_CHAIN = (Capability.CAPTCHA_AUTO, Capability.CAPTCHA_GUI_CLICK, Capability.CAPTCHA_GUI_KEYBOARD)`; `_TOKEN_MARKER = "cf-turnstile-response"`; `_IFRAME_DOMAIN = "challenges.cloudflare.com"`; `_INTERSTITIAL_TITLES` (casefolded, e.g. 'just a moment...'). Docstring cites `.reference/seleniumbase/seleniumbase/core/sb_cdp.py` L2496-L2512 and `browser_launcher.py` L1353-L1367 as the marker reference (read-only; nothing copied).
- Pure `detect(snap, hint)`: if `hint` is not None and `hint.challenge_type` is set, return a Detection (confidence 1.0) only when it equals TURNSTILE, else None. Otherwise apply heuristics: an iframe whose `src_domain == _IFRAME_DOMAIN` or ends with `.` + it gives confidence 0.95 (`iframe_selector` set); an input whose `field_id`/`selector` contains `_TOKEN_MARKER` gives 0.9 (that InputField is in `inputs`); an interstitial title alone gives 0.6. No marker returns None. No I/O, no clock, no randomness.
- `solve(ctx, det)`: `caps = ctx.adapter.capabilities()`; pick the first `cap in SOLVE_CHAIN` present and call `ctx.adapter.run(cap)` exactly once. If none is present, raise `CapabilityMissingError("No captcha capability (captcha.auto/gui_click/gui_keyboard) available", code="SV_CAP_MISSING")`. No loop, sleep, retry, JS injection, mode switch or stealth code.
- `verify(ctx, det)`: return True only if the heuristic markers (ignoring the hint) are absent from `ctx.snapshot` AND its title is not an interstitial title. When the detection carried an iframe_selector or token input, check that those specific selectors are gone. Otherwise return False. Never True merely because no error occurred.
- Unit tests with `FakeBrowserAdapter`/`make_snapshot` from tests/conftest: detect positives (iframe domain, subdomain, token input, title) and negatives (lookalike domain `challenges.cloudflare.com.evil.test`, unrelated page); hint TURNSTILE forces detection; hint VISUAL_QA returns None; determinism (same snapshot, equal Detection); solve picks CAPTCHA_AUTO when present, GUI_CLICK when only UC caps exist, GUI_KEYBOARD last; no caps raises SV_CAP_MISSING; run called exactly once; verify True on a cleared snapshot, False when markers persist or the title is still an interstitial; an orchestrator-level test with `Policy()` default asserts BLOCKED (solve never called).
- Ledger `Design Choices (Phase 3)`: requires=frozenset() + in-solve capability walk, and the snapshot-visible markers (class attributes are not captured by `_sanitize.py`). CHANGE_HISTORY.md cites the upstream lines above.

**Acceptance Criteria:**
- `plugins/turnstile.py` imports only stealth_verify.contracts (lint-imports green).
- detect() is pure and deterministic; hint precedence is tested.
- solve() delegates via `adapter.run()` once, in the order captcha.auto -> captcha.gui_click -> captcha.gui_keyboard; with no capability it raises CapabilityMissingError code SV_CAP_MISSING.
- verify() returns True only with concrete clearance evidence (markers gone, title not an interstitial); tested both ways.
- With the default `Policy()` the plugin is BLOCKED and solve() is never called.
- No retry loop, sleep, stealth, user-agent or humanizer code in the plugin.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 3: VisualQAPlugin (plugins/visual_qa.py)

**Goal:** Add a deterministic Visual Q&A plugin that crops only the challenge element, sends sanitized form context to the injected VisionProvider, types the formatted answer through SB capabilities, submits, and verifies the form advanced.

**Files to touch:** `src/stealth_verify/plugins/visual_qa.py`, `src/stealth_verify/plugins/_text.py`, `tests/unit/plugins/test_visual_qa.py`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- `plugins/_text.py`: private `sanitize_context(text: str | None) -> str | None` (strip Unicode Cc/Cf, collapse whitespace, cap at 200 chars, None/empty returns None). Imports stdlib only.
- Create `VisualQAPlugin(BasePlugin)`: `name = "visual_qa"`, `challenge_type = ChallengeType.VISUAL_QA`, `priority = 50`, `requires = frozenset({Capability.SCREENSHOT_ELEMENT, Capability.TYPE_HUMAN, Capability.CLICK_PLAIN})`, `sends_to_external_ai = True`. Import only stealth_verify.contracts (+ `_text`).
- Pure `detect(snap, hint)` hint path: if hint is not None, `hint.challenge_type in (None, VISUAL_QA)` and (`hint.image_selector` or `hint.input_selectors`), match `snap.inputs` whose `selector == sel` or `'#' + field_id == sel` for each hinted selector. With no match, return None (the challenge is gone). Otherwise return Detection(confidence 1.0, image_selector=hint.image_selector, submit_selector=hint.submit_selector, inputs=matched). A hint with another challenge_type returns None.
- Heuristic path (no usable hint): inputs whose casefolded field_id/placeholder/aria_label/label_text contain any of `captcha`, `security`, `verification`, `doğrulama`, `güvenlik` give Detection(confidence 0.6, image_selector=None, submit_selector=None, inputs=matched). Docstring explains that PageSnapshot carries no img/canvas/button metadata, so hint-less pairing is not possible yet (open user question; see ledger).
- `solve(ctx, det)`: `ctx.vision is None` raises `TerminalError(code="SV_CONFIG_INVALID")`. Missing image_selector or submit_selector (det or ctx.hint) raises `TerminalError(code="SV_CONFIG_INVALID")`, with a message pointing to ChallengeHint.image_selector/submit_selector. `image = ctx.adapter.crop(image_selector)`. `context_text` = de-duplicated, ordered sanitized placeholder/aria_label/label_text of det.inputs ONLY. `req = VisionRequest(image=image, mime="image/png", context_text=..., expected_fields=det.inputs, attempt=ctx.attempt)`. `resp = ctx.vision.analyze(req)`.
- Response handling: `resp.refused` or any `field_id` missing from `resp.fields` raises `RetryableError(code="SV_VISION_LOW_CONFIDENCE")`. Answer formatting: if `ctx.answer_format` is set, use `ctx.answer_format.format(*parts, value=value)`, where IndexError/KeyError/ValueError raise `TerminalError(code="SV_CONFIG_INVALID")`. Otherwise use `"".join(parts)` if parts else `value`. Then `ctx.adapter.type_text(field.selector, answer)` per field and `ctx.adapter.click(submit_selector)` once. No retry loop, no sleep, and no logging of image bytes or answer text.
- `verify(ctx, det)`: True only if none of det.inputs (by selector or field_id) is present in `ctx.snapshot.inputs` (challenge gone / form advanced). Otherwise False.
- Unit tests (FakeBrowserAdapter + FakeVisionProvider): hint path match / no-match / wrong challenge_type; heuristic Turkish and English keywords; negative (plain email form); determinism; solve happy path (crop selector, request context only from inputs, attempt propagated, typed value, clicked submit); context sanitization (Cc/Cf stripped, <= 200); vision None gives SV_CONFIG_INVALID; missing image/submit selector gives SV_CONFIG_INVALID; refused/missing field gives SV_VISION_LOW_CONFIDENCE; answer_format applied; a bad format gives SV_CONFIG_INVALID; verify True when inputs gone, False when still present; an orchestrator test showing BLOCKED (SV_POLICY_EXTERNAL_AI) with external_ai disabled, and vision_calls counted with it enabled.
- Ledger: hint requirement for image/submit, answer_format semantics, attempt propagation.

**Acceptance Criteria:**
- `plugins/visual_qa.py` and `plugins/_text.py` import only stealth_verify.contracts/stdlib (lint-imports green).
- Only the cropped element (adapter.crop) and input placeholder/aria-label/label text (each <= 200 chars, Cc/Cf stripped) reach the VisionRequest; URL, dom_summary and input values never do (asserted).
- refused/missing fields raise RetryableError(SV_VISION_LOW_CONFIDENCE); a missing vision provider or selectors raise TerminalError(SV_CONFIG_INVALID).
- verify() requires concrete evidence (challenge inputs gone); tested True and False.
- With the default Policy or external_ai disabled, solve() is never called and no vision call is made.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 4: Registration, StealthVerifier lazy wiring, offline Vision golden test, live skeleton, docs

**Goal:** Register both plugins (entry points + built-in defaults) under default-deny, wire lazy GeminiVisionProvider creation from Settings, add the offline golden test with --update-prompt-hash, add the never-run live recording skeleton, and update user-facing docs.

**Files to touch:** `pyproject.toml`, `src/stealth_verify/plugins/__init__.py`, `src/stealth_verify/verifier.py`, `tests/unit/test_verifier_phase3_wiring.py`, `tests/unit/plugins/test_entry_points.py`, `tests/unit/test_lazy_imports.py`, `tests/conftest.py`, `tests/golden/__init__.py`, `tests/golden/visual_qa_color_plus_number.json`, `tests/golden/test_vision_golden.py`, `tests/live/__init__.py`, `tests/live/test_record_golden.py`, `README.md`, `src/stealth_verify/plugins/AGENTS.md`, `CHANGELOG.md`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- pyproject.toml: add ONLY `[project.entry-points."stealth_verify.plugins"]` with `turnstile = "stealth_verify.plugins.turnstile:TurnstilePlugin"` and `visual_qa = "stealth_verify.plugins.visual_qa:VisualQAPlugin"`. `dependencies`, `[dependency-groups]` and the uv.lock deps stay unchanged.
- `plugins/__init__.py`: export `TurnstilePlugin`, `VisualQAPlugin`, and `default_plugins() -> tuple[BasePlugin, ...]` (fresh instances each call; no module-level mutable state).
- `verifier.py`: change `plugins: Iterable[BasePlugin] = ()` to `plugins: Iterable[BasePlugin] | None = None`, where None means `default_plugins()` and any explicit iterable (incl. `()`) is used as-is. `Policy()` default stays default-deny (no plugin flags, external AI disabled) and nothing in the verifier enables a plugin.
- `verifier.py`: if `vision_provider is None` and `settings.gemini_api_key` and `settings.vision_model_primary` are set, import `GeminiVisionProvider` inside `__init__` and build it with `from_settings(resolved_settings)` (no client is created at construction). Otherwise leave vision None. An explicit vision_provider always wins.
- Unit tests (`tests/unit/test_verifier_phase3_wiring.py`): default verifier registry names == ('turnstile', 'visual_qa'); explicit `plugins=()` gives an empty registry; a Turnstile-marked snapshot with `Policy()` gives BLOCKED; settings with a dummy key + model creates a GeminiVisionProvider (assert via the orchestrator's vision attribute type, zero network); an explicit provider is not replaced; enabled_plugins=('turnstile',) causes no duplicate registration (registry skip).
- `tests/unit/plugins/test_entry_points.py`: `importlib.metadata.entry_points(group="stealth_verify.plugins")` contains turnstile/visual_qa pointing at the classes above, and `ep.load()` returns the BasePlugin subclasses.
- Extend `tests/unit/test_lazy_imports.py`: a subprocess constructs `StealthVerifier(Settings(gemini_api_key='dummy-not-a-key', vision_model_primary='test-model'))` and imports `stealth_verify.plugins`. Assert seleniumbase, google, google.genai, PIL and httpx are not loaded.
- `tests/conftest.py`: register `--update-prompt-hash` (store_true) in `pytest_addoption` + an `update_prompt_hash` fixture. Do not alter the socket guard or the existing options.
- `tests/golden/visual_qa_color_plus_number.json` (vision-golden format): case, request.context_text = ['Sorunun cevabını ve sağdaki sayıyı yazınız'], request.expected_fields = ['captchaInput'], prompt_sha256, response.fields.captchaInput = {value: 'Mavi99214', parts: ['Mavi','99214'], confidence: 0.93}, refused false, model 'golden-replay-model', plus `"source": "synthetic-unrecorded"` and `recorded_at: null` (no live call allowed). Fixture path/image_sha256 are added in Step 5 when the image exists.
- `tests/golden/test_vision_golden.py` (`pytestmark = pytest.mark.golden`): build the VisionRequest from the golden (an in-test Pillow PNG for now) and assert `prompt_sha256(req)` equals the file. With `--update-prompt-hash`, rewrite only that key. Replay the recorded response through `GeminiVisionProvider` with a fake client_factory and assert FieldAnswer value 'Mavi99214', parts ('Mavi','99214'), not refused, and the model from the golden. Also run a negative replay (an extra field is rejected).
- `tests/live/test_record_golden.py`: `pytestmark = pytest.mark.live`. A fixture fails fast with a clear message unless `os.environ.get('SV_LIVE') == '1'` (no skip). The key comes only via `Settings()` (SV_GEMINI_API_KEY) and is never printed or logged. The skeleton records a case only if the response value matches meta.json. NEVER run it (excluded by addopts).
- Docs: README.md supported challenges (Turnstile via SB delegation; Visual Q&A via Gemini, opt-in, needs ChallengeHint image/submit selectors; both disabled by default). Update the plugins/AGENTS.md status rows to implemented facts (requires walk, hint requirement). CHANGELOG.md `### Public API`: entry points, `StealthVerifier(plugins=None)` defaults, auto-provider from Settings. Ledger + CHANGE_HISTORY entries.

**Acceptance Criteria:**
- pyproject.toml diff adds only the entry-points table; no dependency or lockfile dependency changes.
- Default `StealthVerifier()` registers turnstile + visual_qa yet remains default-deny (BLOCKED under `Policy()`); tested.
- The GeminiVisionProvider is created lazily only when key + primary model are set; the lazy-import tests stay green with that configuration.
- Golden test is marked `golden`, makes zero network calls, verifies prompt hash + parsing, and `--update-prompt-hash` is registered and works.
- `tests/live/test_record_golden.py` exists, is marked `live`, requires SV_LIVE=1, and was not executed.
- README, plugins/AGENTS.md, and CHANGELOG `### Public API` are updated.
- `uv run python scripts/verify.py` exits 0.

### - [ ] Faz 5: Synthetic local fixture pages and E2E tests

**Goal:** Provide deterministic, fully synthetic local fixtures for VisualQA and Turnstile, and prove both plugins end-to-end with real headless SeleniumBase on 127.0.0.1, with zero outbound network and zero live AI. Link the golden test to the committed challenge.png hash.

**Files to touch:** `tests/fixtures/generate.py`, `tests/fixtures/server.py`, `tests/fixtures/pages/visual_qa/color_plus_number/index.html`, `tests/fixtures/pages/visual_qa/color_plus_number/done.html`, `tests/fixtures/pages/visual_qa/color_plus_number/challenge.png`, `tests/fixtures/pages/visual_qa/color_plus_number/meta.json`, `tests/fixtures/pages/visual_qa/no_challenge/index.html`, `tests/fixtures/pages/turnstile/challenge/index.html`, `tests/fixtures/pages/turnstile/pending/index.html`, `tests/fixtures/pages/turnstile/no_challenge/index.html`, `tests/unit/test_fixtures_deterministic.py`, `tests/unit/test_fixture_server.py`, `tests/e2e/test_visual_qa_e2e.py`, `tests/e2e/test_turnstile_e2e.py`, `tests/golden/visual_qa_color_plus_number.json`, `tests/golden/test_vision_golden.py`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- generate.py: add `render_visual_qa_color_plus_number(seed=1042)` with `random.Random(seed)` noise/colors/offsets and `ImageFont.load_default(size=...)` (Pillow-bundled font, pinned by uv.lock). Draw the question 'Hangisi bir renktir? Derya, Mavi' on the left and '99214' on the right. Write challenge.png + meta.json (case visual_qa_color_plus_number, plugin visual_qa, expected_status solved, fields.captchaInput {value 'Mavi99214', parts ['Mavi','99214']}, generator {script, seed}, refresh note '?fail=1 always rejects; wrong answer reloads with error'). Register it in GENERATORS. Existing generators are left unchanged.
- visual_qa/color_plus_number/index.html (UTF-8, no external resources, no 'http' strings): `<img id="captchaImage" src="challenge.png">`, `<label for="captchaInput">`, `<input id="captchaInput" name="captchaInput" placeholder="Sorunun cevabını ve sağdaki sayıyı yazınız" maxlength="16">`, `<button id="submitBtn">`. The form POSTs synchronously to `/submit/visual_qa/color_plus_number`, and inline JS propagates `?fail=1` into the action and shows an error + a cache-busted image when `?error=1`. done.html shows `#result` 'ok' and has no captcha input. visual_qa/no_challenge/index.html: a similar layout with an image + a newsletter email input and no captcha hints.
- Turnstile fixtures (synthetic, no scripts from Cloudflare, no sitekey, no iframe, no external URL, synthetic titles/text): challenge/ = `<div class="cf-turnstile">` box (size chosen after reading the `sb_cdp.py` `__click_captcha` path from L2753 onward; cite the lines) + `<input type="hidden" name="cf-turnstile-response">`, with an inline handler that on a trusted click inside the box removes both and shows `#result` 'ok'. pending/ = the same markers with no clearing handler. no_challenge/ = a plain page with no markers.
- server.py: keep `/submit` and `/redirect` behavior byte-for-byte. Add POST `/submit/<plugin>/<case>` limited to an allowlist read from `pages/<plugin>/<case>/meta.json` (case regex `[a-z0-9_]+`, no traversal). It compares each meta field to the form value. On success it returns 303 to `/<plugin>/<case>/done.html`; on failure or `?fail=1` it returns 303 to `index.html?error=1[&fail=1]`. Still binds `127.0.0.1:0`; body size cap unchanged.
- Unit tests: test_fixtures_deterministic adds a byte-identical regeneration check against the committed challenge.png and meta.json. test_fixture_server adds success/failure/fail=1/unknown-case/traversal cases for the new route. The existing 'no http in pages' scan covers the new dirs.
- tests/e2e/test_visual_qa_e2e.py (`pytest.mark.e2e`): real headless `SB(headless=True)` (webdriver mode; before writing, read `adapters/seleniumbase/capabilities.py` to confirm screenshot.element/type.human/click.plain resolve in that mode, and assert `adapter.capabilities()` contains them). Snapshot/restore `sb_config.__dict__`. Policy(allowed_domains=('127.0.0.1',), plugins={'visual_qa': True}, external_ai=ExternalAIPolicy(enabled=True, provider='gemini')). ChallengeHint(image_selector='#captchaImage', input_selectors=('#captchaInput',), submit_selector='#submitBtn'). Cases: (a) a test-local stub VisionProvider returning the meta answer gives SOLVED, vision_calls 1; (b) a real `GeminiVisionProvider` with a fake client_factory returning the meta JSON gives SOLVED, and the request image is the Pillow-downscaled crop (zero outbound network); (c) `?fail=1` gives FAILED with attempts == max_attempts and vision_calls == attempts; (d) no_challenge without a hint gives NOT_DETECTED; (e) default Policy() gives BLOCKED with zero vision calls. Inject a no-op `sleep` and `backoff_base_seconds=0`.
- tests/e2e/test_turnstile_e2e.py (`pytest.mark.e2e`): real headless `sb_cdp.Chrome(url, headless=True)` (PURE_CDP, captcha.auto -> `solve_captcha()`, use_cdp=True per sb_cdp.py L2742-L2743, so no PyAutoGUI). Snapshot/restore sb_config; the test owns teardown. Cases: challenge/ with policy enabled gives SOLVED (plugin 'turnstile'); pending/ gives FAILED with error_code SV_VERIFY_FAILED within max_attempts=2; no_challenge/ gives NOT_DETECTED; challenge/ with `Policy()` gives BLOCKED. Inject a no-op `sleep`. If SB's real click path cannot clear the synthetic widget deterministically, STOP and report to the user. Do not dispatch the click from the test, do not skip, do not loosen asserts.
- Golden link: add `"fixture": "tests/fixtures/pages/visual_qa/color_plus_number/"` and `"image_sha256"` (SHA-256 of the committed challenge.png) to the golden JSON. test_vision_golden asserts the file exists and its hash matches, and builds the request from the real PNG bytes. The prompt hash is unchanged because the prompt excludes image bytes.
- Ledger `Design Choices (Phase 3)`: the Pillow bundled-font reconciliation of the tests/AGENTS.md 'fixed font' rule, Turnstile marker-only synthetic fixture rationale, server route design, E2E session choices; note to confirm Linux CI byte-identity of challenge.png. CHANGE_HISTORY.md: cite the sb_cdp.py lines used for the widget design.

**Acceptance Criteria:**
- All new fixture pages are self-contained: no external URLs, no 'http' strings, no Cloudflare scripts/sitekeys/iframes/logos/text; only the documented marker names are used.
- challenge.png regenerates byte-identically from seed 1042, and meta.json matches.
- The server binds only 127.0.0.1:0; the legacy `/submit` and `/redirect` are unchanged; the new route rejects unknown cases and traversal.
- E2E: VisualQA SOLVED (stub + real provider with fake client), FAILED under ?fail=1 with budget counts, NOT_DETECTED on no_challenge, BLOCKED under Policy(); Turnstile SOLVED on challenge/, FAILED SV_VERIFY_FAILED on pending/, NOT_DETECTED on no_challenge/, BLOCKED under Policy().
- E2E uses zero time.sleep, zero skips, zero retries-on-flake, zero outbound network (socket guard active), and restores sb_config.
- The golden JSON links the committed challenge.png by SHA-256 and the golden test asserts it.
- tests/compatibility/sb_api_snapshot.json, .importlinter and ci.yml are untouched; no new dependencies.
- `uv run python scripts/verify.py` exits 0.
