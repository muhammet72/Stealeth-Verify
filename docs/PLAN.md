# stealth-verify — Automatic CSS selector discovery & upstream captcha delegation (Option B + F1)

- **Planner Model:** `claude-opus-5-5`
- **Generated At:** `2026-12-23 18:43`
- **Global Verify Command:** `uv run python scripts/verify.py`

## Original Request

# Feature Request: Automatic CSS Selector Discovery & Upstream Captcha Delegation (Option B + F1)

## Goal
Enable zero-hint `StealthVerifier().verify(sb)` across all verification plugins while keeping 100% backward compatibility with explicit `ChallengeHint`:
1. Enrich `PageSnapshot` in a single HTML parse pass so plugins see `images`, `buttons`, `audios`, `controls`, and `IframeInfo.data_attrs`.
2. Add scored, threshold-gated automatic CSS selector discovery for `VisualQAPlugin`, `AudioPlugin`, `GridPlugin`, and `SliderPlugin` (with negative filtering against dangerous controls such as `logout`, `delete`, `cancel`, `close`, `logo`).
3. Add `UpstreamCaptchaPlugin` (`priority = 90`, `requires = frozenset()`, `sends_to_external_ai = False`) that delegates SeleniumBase's built-in standard widgets (`reCAPTCHA`, `hCaptcha / Incapsula`, `DataDome`, `Friendly Captcha`) to `SOLVE_CHAIN`, and implements **F1** for `FunCaptcha` (`Arkose Labs`): detect and classify as `ChallengeType.FUNCAPTCHA`, then raise `CapabilityMissingError("FunCaptcha (Arkose Labs) solving is not supported by upstream SeleniumBase.", code="SV_CAP_MISSING")` in `solve()` so `Orchestrator` returns `Status.UNSUPPORTED` cleanly (never faking a solve).

## Hard Boundaries & Context
- Active branch: `feat/auto-selector-discovery`, created from clean `feat/remove-default-deny` (`fcff543`).
- Central `stealth_verify.core.policy.DEFAULT_DENY` is `False` by default — preserve that exact behavior. Do NOT re-introduce separate default-deny rules.
- Zero new runtime or optional dependencies: keep all 7 core runtime deps and existing `[cv]`, `[audio]`, `[audio-local]` extras unchanged; keep version `0.1.0`; do NOT modify `uv.lock`.
- Python `>=3.10` (`stealth_verify.contracts._compat.StrEnum`, `typing_extensions.Self`, no 3.11+ syntax).
- Strict layer boundaries (`.importlinter` and `tests/unit/test_layering.py`) and lazy imports (`tests/unit/test_lazy_imports.py`).
- Zero custom stealth/humanizer code and zero SeleniumBase source copying. Upstream citations verified against `.reference/seleniumbase/` (`v4.60.4`):
  - `CDPMethods._on_a_g_recaptcha_page` (`sb_cdp.py` L2540-L2563) & `__gui_click_recaptcha` (L2565-L2611); `browser_launcher.py` (L1370-L1405, L1674, L1915-L1934)
  - `CDPMethods._on_an_incapsula_hcaptcha_page` (`sb_cdp.py` L2514-L2522) & `__cdp_click_incapsula_hcaptcha` (L2643-L2690)
  - `CDPMethods._on_a_datadome_slider_page` (`sb_cdp.py` L2523-L2532) & `__gui_slide_datadome_captcha` (L2613-L2641)
  - `CDPMethods._on_a_friendly_captcha_page` (`sb_cdp.py` L2534-L2538) & `__gui_click_friendly_captcha` (L2692-L2738)
  - `CDPMethods.solve_captcha()` -> `__click_captcha(use_cdp=True)` (`sb_cdp.py` L2742-L2774)
  - Zero `funcaptcha`/`arkose` matches anywhere in `.reference/seleniumbase/seleniumbase/**/*.py`.
- Privacy: `_SnapshotHTMLParser` must NEVER store input `value` attributes, cookies, query strings, or raw image/audio `src` URLs on `PageElement` (sanitize `text` to max 200 chars; store attribute names only in `IframeInfo.data_attrs`).
- Zero live Gemini API calls and zero external real-site access in tests.
- Every phase's `verify_cmd` MUST be `uv run python scripts/verify.py`.

## Required 5 Phases (Exact Scope)

### Phase 1: Contracts additive expansion & single-pass HTML snapshot enrichment
- Add `frozen=True, extra="forbid"` `PageElement` model in `src/stealth_verify/contracts/models.py` (exported from `contracts/__init__.py` and `stealth_verify/__init__.py`; add to `tests/unit/test_verifier.py` `EXPECTED_EXPORTS`). Fields: `selector`, `tag`, `role`, `element_id`, `name`, `classes`, `text` (max 200 chars, sanitized), `input_type`, `form_id`, `parent_group`, `width`, `height`, `data_index`.
- Add optional fields (`default=()`) on `PageSnapshot`: `images`, `buttons`, `audios`, `controls`.
- Add optional `data_attrs: tuple[str, ...] = ()` on `IframeInfo` (attribute names only).
- Add optional fields on `Detection` (`src/stealth_verify/contracts/plugin.py`): `tile_selectors: tuple[str, ...] = ()`, `slider_selector: str | None = None`, `track_selector: str | None = None`, `audio_selector: str | None = None`.
- Add additive `ChallengeType` enum members: `RECAPTCHA = "recaptcha"`, `HCAPTCHA = "hcaptcha"`, `DATADOME = "datadome"`, `FRIENDLY_CAPTCHA = "friendly_captcha"`, `FUNCAPTCHA = "funcaptcha"`.
- Extend `_SnapshotHTMLParser` in `src/stealth_verify/adapters/seleniumbase/_sanitize.py` and `SeleniumBaseAdapter.snapshot()` in `adapter.py` to collect these elements in a single HTML pass with bounded element limits and stable CSS selectors (`#id` -> `[data-testid]` -> `[name]` -> `tag:nth-of-type(n)`).
- Update `tests/unit/contracts/snapshots/model_schemas.json` & `enum_values.json` (additive only).
- Add unit tests in `tests/unit/contracts/test_models.py` and `tests/unit/adapters/test_sanitize.py` (including privacy check verifying no `value`/query-string/raw-URL leakage).

### Phase 2: Shared auto-selector engine & zero-hint `VisualQAPlugin` + `AudioPlugin`
- Create `src/stealth_verify/plugins/_auto_select.py` (imports only `stealth_verify.contracts` + stdlib) with scored, threshold-gated auto-discovery helpers and negative filtering against dangerous controls (`logout`, `delete`, `cancel`, `close`, `logo`).
- Update `src/stealth_verify/plugins/visual_qa.py` and `src/stealth_verify/plugins/audio.py` so:
  - `detect(snap, hint)` uses explicit `hint` first and auto-fills missing selectors from `PageSnapshot` into `Detection`.
  - `solve(ctx, det)` falls back to `det` selectors when `hint` is absent.
  - `verify(ctx, det)` verifies concrete clearance without requiring a hint.
- Add `tests/unit/plugins/test_auto_select.py` and extend `tests/unit/plugins/test_visual_qa.py` & `test_audio.py` with zero-hint positive and false-positive guard tests.

### Phase 3: Zero-hint `GridPlugin` + `SliderPlugin` & concrete `verify()` improvements
- Extend `src/stealth_verify/plugins/_auto_select.py` for:
  - Grid tile groups (`4/6/9/12/16` siblings in the same `parent_group`, ordered by `data_index` or DOM order, plus grid image/container and submit button).
  - Slider handles (`role="slider"`, `aria-valuenow`, `draggable`, `slider|handle|knob|thumb`, plus background/piece images).
- Update `src/stealth_verify/plugins/grid.py` and `src/stealth_verify/plugins/slider.py` `detect()`, `solve()`, and `verify()` for full zero-hint operation while preserving `ChallengeHint` precedence and `[cv]` lazy-import `SV_EXTRA_MISSING` behavior.
- Extend `tests/unit/plugins/test_auto_select.py`, `tests/unit/plugins/test_grid.py`, and `tests/unit/plugins/test_slider.py`.

### Phase 4: `UpstreamCaptchaPlugin` (`reCAPTCHA`, `hCaptcha`, `DataDome`, `Friendly Captcha` + F1 `FunCaptcha`) & registration
- Create `src/stealth_verify/plugins/upstream_captcha.py` (`UpstreamCaptchaPlugin`, `name = "upstream_captcha"`, `priority = 90`, `requires = frozenset()`, `sends_to_external_ai = False`). Keep `TurnstilePlugin` (`priority = 100`) untouched.
- Detect all 5 providers from `PageSnapshot` (`iframes`, `data_attrs`, `inputs`, `dom_summary`) and `ChallengeHint.challenge_type`:
  - `RECAPTCHA`, `HCAPTCHA`, `DATADOME`, `FRIENDLY_CAPTCHA`: delegate `solve()` to `SOLVE_CHAIN` (`captcha.auto` -> `captcha.gui_click` -> `captcha.gui_keyboard`, reusing the exact contract pattern of `TurnstilePlugin`) and verify concrete clearance (provider token input `filled=True` or provider iframe removed).
  - `FUNCAPTCHA` (F1): detect `arkoselabs.com` / `funcaptcha.com` iframe or `fc-token` / `FunCaptcha-Token` input as `ChallengeType.FUNCAPTCHA`; in `solve()` raise `CapabilityMissingError("FunCaptcha (Arkose Labs) solving is not supported by upstream SeleniumBase.", code="SV_CAP_MISSING")` so `Orchestrator` returns `Status.UNSUPPORTED` cleanly (never faking a solve).
- Register `UpstreamCaptchaPlugin` in `src/stealth_verify/plugins/__init__.py` (`default_plugins()`), `pyproject.toml` (`[project.entry-points."stealth_verify.plugins"]`), refresh installed editable metadata with `uv sync --locked` (without modifying `uv.lock`).
- Update `tests/unit/test_packaging.py`, `tests/unit/test_verifier_phase3_wiring.py`, `tests/unit/test_lazy_imports.py`, and add `tests/unit/plugins/test_upstream_captcha.py`.

### Phase 5: Zero-hint E2E tests, `upstream_captcha` synthetic fixtures & E2E, and documentation
- Add zero-hint (`hint=None`) headless E2E tests verifying `Status.SOLVED` in `tests/e2e/test_visual_qa_e2e.py`, `tests/e2e/test_grid_e2e.py`, `tests/e2e/test_slider_e2e.py`, and `tests/e2e/test_audio_e2e.py`.
- Add deterministic synthetic local fixtures under `tests/fixtures/pages/upstream_captcha/` (no external URLs, no real-site assets) and `tests/e2e/test_upstream_captcha_e2e.py` (testing detection/delegation/verify + FunCaptcha `UNSUPPORTED`).
- Update `README.md`, `src/stealth_verify/plugins/AGENTS.md` (run `uv run python scripts/sync_agent_config.py`), `CHANGELOG.md` (`## [Unreleased]` -> `Public API`), `CHANGE_HISTORY.md`, and `.agents/memory/ledger.md` (recording `v4.60.4` citations and F1 FunCaptcha decision).

## Architecture Summary

This change only adds things, on branch feat/auto-selector-discovery. It stays inside roadmap Phase 5 (Expansion), adds no dependencies, keeps version 0.1.0 and leaves uv.lock untouched. DEFAULT_DENY stays False.

Layers:
(1) contracts: a new frozen PageElement model. PageSnapshot, IframeInfo and Detection get new optional fields with defaults, and ChallengeType gets 5 new members. The JSON-schema and enum snapshots grow by addition only.
(2) adapter: the single-pass _SnapshotHTMLParser in adapters/seleniumbase/_sanitize.py keeps a tag stack so it can build correct per-parent nth-of-type selectors. The selector order is #id (or [id="..."] when the id is not CSS-safe), then [data-testid="..."], then tag[name="..."], then tag:nth-of-type(n). It collects bounded lists (at most 64 per category) of images, buttons, audios and controls, plus IframeInfo.data_attrs (attribute names only). It also records <textarea> elements as InputField entries (selector #id or textarea[name="..."]), so the token fields g-recaptcha-response and h-captcha-response get the existing boolean `filled` flag from _read_inputs_filled. That script already reads el.value, which works for textarea. The parser never stores value attributes, src URLs, query strings or cookies. Text is sanitized and capped at 200 characters.
(3) plugins: a new plugins/_auto_select.py (stdlib + stealth_verify.contracts only). It scores candidates and accepts them only above a threshold. Negative filters reject dangerous controls (logout, delete, cancel, close, logo). Provider token fields (cf-turnstile-response, g-recaptcha-response, h-captcha-response, frc-captcha-solution, fc-token) are excluded. Cross-type exclusion helpers (has_provider_widget, find_grid, find_slider, find_audio) stop VisualQA (priority 50) from claiming grid, slider, audio or third-party widget pages.
VisualQA, Audio, Grid and Slider then follow one rule: explicit ChallengeHint first, auto-fill whatever is missing into Detection, and in solve() use the hint's selector or else the Detection's. verify() checks concrete clearance on the fresh post-solve snapshot: the detected challenge elements are gone, or the URL changed.
A new UpstreamCaptchaPlugin (priority 90, requires=frozenset(), sends_to_external_ai=False) detects reCAPTCHA, hCaptcha, DataDome and Friendly Captcha. It delegates solve() to turnstile.SOLVE_CHAIN (captcha.auto, then captcha.gui_click, then captcha.gui_keyboard, imported, not duplicated). verify() succeeds when the provider token input is filled or the provider iframe is removed.
For FunCaptcha (F1), detection returns ChallengeType.FUNCAPTCHA and solve() raises CapabilityMissingError("FunCaptcha (Arkose Labs) solving is not supported by upstream SeleniumBase.", code="SV_CAP_MISSING"). The existing orchestrator except-block (core/orchestrator.py L351-L360) maps this through status_for to Status.UNSUPPORTED. The orchestrator fills `error_message` from the code's generic description, so the exact message is asserted only at unit level.
The reCAPTCHA host google.com/gstatic.com counts only with corroboration (an iframe title containing 'recaptcha', a g-recaptcha-response token or a g-recaptcha control class), so ordinary Google iframes are not claimed.
The registry order becomes turnstile(100), upstream_captcha(90), visual_qa(50), slider(45), grid(40), audio(35). No core changes. No stealth or humanizer code. SeleniumBase is cited from .reference/seleniumbase v4.60.4 only (sb_cdp.py L2514-L2774, browser_launcher.py L1370-L1405/L1674/L1915-L1934), with nothing copied.

## Tech Stack

- Python >=3.10 (contracts._compat.StrEnum, typing_extensions)
- Pydantic v2 (frozen, extra=forbid)
- stdlib html.parser.HTMLParser
- SeleniumBase 4.60.4 (PyPI dependency, adapter layer only)
- uv
- pytest (unit, golden, e2e with local fixture_server + SB(headless=True))
- ruff
- mypy
- import-linter

## Phases

### - [x] Faz 1: Contracts additive expansion & single-pass HTML snapshot enrichment

**Goal:** Show plugins images, buttons, audios, controls, textarea token fields and iframe data-attribute names in one sanitized HTML pass, with additive-only contract changes.

**Files to touch:** `src/stealth_verify/contracts/models.py`, `src/stealth_verify/contracts/plugin.py`, `src/stealth_verify/contracts/__init__.py`, `src/stealth_verify/__init__.py`, `src/stealth_verify/adapters/seleniumbase/_sanitize.py`, `src/stealth_verify/adapters/seleniumbase/adapter.py`, `tests/unit/contracts/snapshots/model_schemas.json`, `tests/unit/contracts/snapshots/enum_values.json`, `tests/unit/contracts/test_models.py`, `tests/unit/adapters/test_sanitize.py`, `tests/unit/adapters/test_adapter.py`, `tests/unit/test_verifier.py`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- models.py: add a PageElement model (frozen=True, extra='forbid', every field described). Fields: selector: str; tag: str; role, element_id, name, input_type, form_id, parent_group: str | None = None; classes: tuple[str, ...] = (); text: str = '' (a field_validator truncates it to 200 characters after sanitize); width, height, data_index: int | None = None (ge=0).
- models.py: add to PageSnapshot images, buttons, audios, controls: tuple[PageElement, ...] = Field(default=()). Add to IframeInfo data_attrs: tuple[str, ...] = () (attribute names only). Append ChallengeType members after AUDIO: RECAPTCHA='recaptcha', HCAPTCHA='hcaptcha', DATADOME='datadome', FRIENDLY_CAPTCHA='friendly_captcha', FUNCAPTCHA='funcaptcha'.
- plugin.py: add to Detection tile_selectors: tuple[str, ...] = (), slider_selector: str | None = None, track_selector: str | None = None, audio_selector: str | None = None, each with a description.
- Export PageElement from contracts/__init__.py and stealth_verify/__init__.py (__all__), and add it to EXPECTED_EXPORTS in tests/unit/test_verifier.py.
- _sanitize.py: extend _SnapshotHTMLParser with a tag stack that handles void elements and per-parent sibling tag counters, so nth-of-type indexes are correct. Selector order: #id (or [id="..."] escaped when the id is not a plain CSS identifier), then [data-testid="..."], then tag[name="..."], then tag:nth-of-type(n). Collect: images (img, canvas, picture>img, svg[role=img]); buttons (button, input[type=submit|button|image], [role=button], a[role=button]); audios (audio, audio>source parent); controls (input, select, textarea, [role=slider], [draggable], [aria-valuenow], and elements carrying data-sitekey or class g-recaptcha/h-captcha/frc-captcha). parent_group is the nearest ancestor's stable selector. form_id is the enclosing form's id or name. data_index comes from data-index/data-tile/data-idx when it is an integer. width and height come from integer attributes only. Each category is capped at 64 elements.
- _sanitize.py: record <textarea> as an InputField (field_id = id or name or textarea-N, selector #id or textarea[name="..."]) so g-recaptcha-response and h-captcha-response get the existing `filled` flag. Record IframeInfo.data_attrs as a sorted, deduplicated tuple of data-* attribute names (at most 16, no values). Never store value, src, href, srcset, poster, cookies or query strings on any PageElement.
- adapter.py: pass the new ParsedPage tuples into PageSnapshot in SeleniumBaseAdapter.snapshot(). The existing _read_inputs_filled zip still covers every InputField, including textarea entries. No new SeleniumBase calls.
- Update model_schemas.json and enum_values.json additively (new keys and members only, no existing entry changed).
- Tests: PageElement frozen, extra-forbid and text truncation. PageSnapshot/IframeInfo/Detection defaults and backward-compatible construction. Parser selector priority and per-parent nth-of-type. Bounded limits (>64 elements gets truncated). Textarea recorded as InputField. data_attrs holds names only. Privacy test: HTML with value='secret', src='https://x.test/a.png?token=abc', data-sitekey='KEY' and a cookie-like text leaks none of 'secret', 'token=abc', 'https://x.test' or 'KEY' into model_dump_json() of the snapshot elements.

**Acceptance Criteria:**
- Every new field has a default, and existing PageSnapshot, IframeInfo, Detection and ChallengeType consumers and tests pass unchanged.
- The schema and enum snapshot diffs only add entries.
- The privacy unit test proves there are no value, query-string, raw src or data-attribute values in the serialized snapshot.
- contracts imports only stdlib, pydantic and typing_extensions, and lint-imports and test_layering pass.
- No 3.11+ syntax, uv.lock unchanged, version still 0.1.0.
- uv run python scripts/verify.py exits 0.

### - [x] Faz 2: Shared auto-selector engine & zero-hint VisualQAPlugin + AudioPlugin

**Goal:** Let VisualQA and Audio work with hint=None through a scored, threshold-gated discovery helper, while keeping explicit-hint behavior identical.

**Files to touch:** `src/stealth_verify/plugins/_auto_select.py`, `src/stealth_verify/plugins/visual_qa.py`, `src/stealth_verify/plugins/audio.py`, `tests/unit/plugins/test_auto_select.py`, `tests/unit/plugins/test_visual_qa.py`, `tests/unit/plugins/test_audio.py`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create plugins/_auto_select.py (imports only stdlib + stealth_verify.contracts). It provides pure functions: is_dangerous(el), which uses casefold word matching on id, name, classes, text and aria (logout, log-out, signout, delete, remove, cancel, close, dismiss, logo); is_provider_token(field), matching cf-turnstile-response, g-recaptcha-response, h-captcha-response, frc-captcha-solution, fc-token and funcaptcha-token; has_provider_widget(snap), which looks for known provider iframe hosts, token fields or widget control classes; and score-based pickers find_challenge_image, find_answer_inputs (text-like inputs that are not tokens or dangerous, preferring those sharing form_id/parent_group with the image), find_submit_button (submit type or text such as verify/submit/check/continue, never dangerous) and find_audio (an audio element plus an answer input). Each picker returns None below a named module-level threshold constant. Same snapshot gives the same result.
- visual_qa.py detect(): an explicit hint keeps today's exact path. Auto-discovery runs only when the hint is None or hint.challenge_type is None/VISUAL_QA. It declines when has_provider_widget, find_audio or the (stub, Phase 3) grid/slider detectors match. It needs image + at least one answer input + submit above the threshold, and fills Detection.image_selector, inputs and submit_selector.
- visual_qa.py solve(): use hint.image_selector/submit_selector or else det.image_selector/det.submit_selector. When neither is available, raise the existing terminal error (unchanged code). verify(): without a hint, succeed only on concrete clearance in ctx.snapshot (the URL changed, or the detected image and answer-input selectors are gone). Never succeed on 'no error seen'.
- audio.py: the same pattern with Detection.audio_selector, inputs and submit_selector. hint.audio_selector takes precedence. Audio auto-detect also declines on has_provider_widget.
- Tests: auto-select positives, threshold gating, dangerous-control rejection (logout, delete, cancel, close and logo buttons/images are never picked), provider-token exclusion and determinism. VisualQA and Audio zero-hint detect, solve and verify with FakeBrowserAdapter and fake providers. False-positive guards: a plain login form with a logo image returns None, and a Turnstile token page is not claimed. Existing hint tests stay unchanged.

**Acceptance Criteria:**
- _auto_select.py imports only stdlib and stealth_verify.contracts, and lint-imports passes.
- VisualQA and Audio return a Detection with auto-filled selectors for a zero-hint synthetic snapshot, and None for login-only and provider-widget snapshots.
- Explicit-hint behavior and every existing plugin test pass without edits that weaken them.
- verify() returns False when the challenge elements remain and the URL is unchanged.
- uv run python scripts/verify.py exits 0.

### - [ ] Faz 3: Zero-hint GridPlugin + SliderPlugin & concrete verify()

**Goal:** Extend auto-discovery to grid tile groups and slider handles so Grid and Slider work with hint=None, keeping ChallengeHint precedence and the [cv] lazy-import behavior.

**Files to touch:** `src/stealth_verify/plugins/_auto_select.py`, `src/stealth_verify/plugins/grid.py`, `src/stealth_verify/plugins/slider.py`, `src/stealth_verify/plugins/visual_qa.py`, `tests/unit/plugins/test_auto_select.py`, `tests/unit/plugins/test_grid.py`, `tests/unit/plugins/test_slider.py`, `tests/unit/plugins/test_visual_qa.py`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- _auto_select.find_grid(snap): group image, button and control elements by parent_group. Accept a group of exactly 4, 6, 9, 12 or 16 non-dangerous siblings, ordered by data_index (all present) or else DOM order. It returns tile_selectors, the grid image/container selector (the largest image, or the shared parent) and the submit button via find_submit_button. Below the threshold it returns None.
- _auto_select.find_slider(snap): score controls on role='slider', aria-valuenow presence (from the parser's controls list), draggable, and the class/id tokens slider/handle/knob/thumb. Dangerous controls are rejected. It returns slider_selector, track_selector (a sibling or parent track/piece element when present) and the background/piece image_selector.
- Wire the real find_grid and find_slider into VisualQA's cross-type exclusion, replacing the Phase 2 stub. Add a VisualQA guard test for grid and slider snapshots.
- grid.py: detect() uses the hint first, otherwise auto-fills Detection.tile_selectors, image_selector and submit_selector. solve() uses hint.tile_selectors or else det.tile_selectors (1-based index mapping unchanged). verify() succeeds only on concrete clearance (URL changed, or the tile selectors and grid image are gone from the fresh snapshot).
- slider.py: detect() uses the hint first, otherwise auto-fills slider_selector, track_selector and image_selector. solve() falls back to the det selectors. Keep the cv2/numpy lazy import inside _cv_gap_offset() with SV_EXTRA_MISSING, and keep the offset_calculator seam. verify() succeeds only on concrete clearance (URL changed, or the handle and track are gone).
- Tests: grid group sizes (4/6/9/12/16 accepted, 5 and 7 rejected), data_index ordering, dangerous-tile rejection, slider scoring, Grid and Slider zero-hint detect/solve/verify with the fake adapter, a missing cv extra still raising SV_EXTRA_MISSING with hint=None, and hint precedence over auto-discovery.

**Acceptance Criteria:**
- Grid and Slider produce a Detection with auto-filled selectors from zero-hint synthetic snapshots, and None for navigation menus or a 5-item list.
- VisualQA does not claim grid or slider snapshots.
- No module-level import of cv2 or numpy, and test_lazy_imports passes unchanged.
- All existing grid, slider and visual_qa tests pass without weakening.
- uv run python scripts/verify.py exits 0.

### - [ ] Faz 4: UpstreamCaptchaPlugin (reCAPTCHA, hCaptcha, DataDome, Friendly Captcha + F1 FunCaptcha) & registration

**Goal:** Delegate SeleniumBase-supported standard widgets to SOLVE_CHAIN with concrete verification, classify FunCaptcha and return UNSUPPORTED cleanly, and register the plugin.

**Files to touch:** `src/stealth_verify/plugins/upstream_captcha.py`, `src/stealth_verify/plugins/__init__.py`, `pyproject.toml`, `tests/unit/plugins/test_upstream_captcha.py`, `tests/unit/plugins/test_entry_points.py`, `tests/unit/test_packaging.py`, `tests/unit/test_verifier_phase3_wiring.py`, `tests/unit/test_lazy_imports.py`, `tests/unit/core/test_registry.py`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create plugins/upstream_captcha.py with a module docstring citing the read-only upstream references: sb_cdp.py L2514-L2522/L2643-L2690 (Incapsula/hCaptcha), L2523-L2532/L2613-L2641 (DataDome), L2534-L2538/L2692-L2738 (Friendly Captcha), L2540-L2563/L2565-L2611 (reCAPTCHA), L2742-L2774 (solve_captcha -> __click_captcha), browser_launcher.py L1370-L1405, L1674 and L1915-L1934, and the absence of funcaptcha/arkose anywhere in v4.60.4. Copy no code.
- UpstreamCaptchaPlugin: name='upstream_captcha', challenge_type=ChallengeType.UNKNOWN as the ClassVar default (Detection carries the concrete type), priority=90, requires=frozenset(), sends_to_external_ai=False. Import SOLVE_CHAIN from stealth_verify.plugins.turnstile. Leave TurnstilePlugin untouched.
- A data-driven provider table (pure data) holds iframe host suffixes, token field markers and control class markers. reCAPTCHA: recaptcha.net, and google.com/gstatic.com only with corroboration (iframe title containing 'recaptcha', a g-recaptcha-response token or a g-recaptcha control). hCaptcha/Incapsula: hcaptcha.com, h-captcha-response, h-captcha. DataDome: captcha-delivery.com. Friendly Captcha: friendlycaptcha.com/.eu, frc-captcha-solution, frc-captcha. FunCaptcha: arkoselabs.com/funcaptcha.com, fc-token, FunCaptcha-Token (case-insensitive). FunCaptcha wins whenever its markers are present. data_attrs and dom_summary are supporting signals only.
- detect(): if hint.challenge_type is one of the 5 types, return Detection(confidence=1.0) of that type. Any other non-None type returns None. Otherwise run the heuristics (iframe 0.95, token 0.9, control 0.8), filling iframe_selector and inputs.
- solve(): FUNCAPTCHA raises CapabilityMissingError("FunCaptcha (Arkose Labs) solving is not supported by upstream SeleniumBase.", code="SV_CAP_MISSING") before touching the adapter. Other types run the first SOLVE_CHAIN capability present in ctx.adapter.capabilities() once, or raise the same SV_CAP_MISSING error TurnstilePlugin raises.
- verify(): FUNCAPTCHA returns False. Other types return True if a matching provider token input has filled=True, or if no provider iframe, token field or detected iframe_selector remains in ctx.snapshot. Otherwise return False (Turnstile pattern).
- Add UpstreamCaptchaPlugin to plugins/__init__.py (__all__ and default_plugins()). Add upstream_captcha = "stealth_verify.plugins.upstream_captcha:UpstreamCaptchaPlugin" under [project.entry-points."stealth_verify.plugins"] in pyproject.toml. Refresh editable metadata with `uv sync --locked`. uv.lock must stay byte-identical.
- Tests: per-provider detection positives, the Google-iframe-without-corroboration negative, hint routing, delegation order with FakeBrowserAdapter capability subsets, SV_CAP_MISSING when there are no captcha caps, verify for token filled / iframe removed / still present. F1: detect gives FUNCAPTCHA, solve raises CapabilityMissingError with the exact message and code and makes no adapter.run call, and Orchestrator/StealthVerifier returns Status.UNSUPPORTED, error_code SV_CAP_MISSING, plugin 'upstream_captcha', challenge_type FUNCAPTCHA. Update the packaging/entry-point/wiring/registry-order tests (turnstile, upstream_captcha, visual_qa, slider, grid, audio) and the lazy-import test (no seleniumbase, google.genai, cv2 or numpy pulled in).

**Acceptance Criteria:**
- The plugin attributes match exactly: priority 90, requires frozenset(), sends_to_external_ai False. turnstile.py is unchanged.
- A FunCaptcha page yields Status.UNSUPPORTED with SV_CAP_MISSING and never calls adapter.run.
- Standard providers delegate only through SOLVE_CHAIN capabilities. No stealth or humanizer code, and no SeleniumBase import in plugins.
- default_plugins() and the entry points include upstream_captcha, and uv.lock, version and dependencies are unchanged.
- uv run python scripts/verify.py exits 0.

### - [ ] Faz 5: Zero-hint E2E, upstream_captcha synthetic fixtures & E2E, documentation

**Goal:** Prove zero-hint operation end to end with real headless SeleniumBase on loopback fixtures, cover upstream_captcha detection, delegation, verify and FunCaptcha UNSUPPORTED offline, and document the change.

**Files to touch:** `tests/fixtures/generate.py`, `tests/fixtures/pages/upstream_captcha/`, `tests/unit/test_fixtures_deterministic.py`, `tests/e2e/test_visual_qa_e2e.py`, `tests/e2e/test_grid_e2e.py`, `tests/e2e/test_slider_e2e.py`, `tests/e2e/test_audio_e2e.py`, `tests/e2e/test_upstream_captcha_e2e.py`, `README.md`, `src/stealth_verify/plugins/AGENTS.md`, `.claude/skills/`, `CHANGELOG.md`, `CHANGE_HISTORY.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Add zero-hint (hint=None) E2E tests next to the existing hint tests that reuse the existing fixture pages and fake providers/offset_calculator seams, asserting Status.SOLVED for visual_qa, grid, slider and audio. If a page lacks discoverable markers, adjust it only through tests/fixtures/generate.py so it regenerates byte-identically. Keep the existing tests unchanged.
- Generate deterministic synthetic pages under tests/fixtures/pages/upstream_captcha/ from generate.py: recaptcha, hcaptcha, datadome, friendly_captcha and funcaptcha. They use local-only markers (iframes with srcdoc or no src, title and data-* attributes, token input/textarea, widget classes). They contain no external URLs or 'http' strings and no real-site assets. Inline JS fills the token after a local button click to simulate clearance. Extend test_fixtures_deterministic.py to cover them.
- tests/e2e/test_upstream_captcha_e2e.py (fixture_server, SB(headless=True), loopback only): build a real SeleniumBaseAdapter snapshot for each page and assert that UpstreamCaptchaPlugin.detect returns the right ChallengeType. Verify: assert plugin.verify is False before simulated clearance and True after the local JS fills the token, using a real snapshot. FunCaptcha: StealthVerifier().verify(sb) returns Status.UNSUPPORTED/SV_CAP_MISSING/plugin 'upstream_captcha'. Delegation in E2E asserts only that the result is UNSUPPORTED with SV_CAP_MISSING when the headless session lacks captcha capabilities. Never invoke a real GUI or CDP captcha solve against the fixtures.
- README.md: a zero-hint usage section, the auto-discovery limits and dangerous-control filtering, the upstream_captcha provider table, and the F1 FunCaptcha UNSUPPORTED note. Python blocks must stay valid for test_docs.py.
- plugins/AGENTS.md: update the status table (zero-hint VisualQA/Audio/Grid/Slider, the new upstream_captcha row, the _auto_select.py helper). Then run `uv run python scripts/sync_agent_config.py`, and `--check` must pass.
- CHANGELOG.md [Unreleased] -> Public API: PageElement, the new PageSnapshot/IframeInfo/Detection fields, the 5 ChallengeType members, the textarea InputField entries, UpstreamCaptchaPlugin, and the registry order. CHANGE_HISTORY.md and .agents/memory/ledger.md: the v4.60.4 citations, the F1 FunCaptcha decision, and the textarea and reCAPTCHA-corroboration gotchas.

**Acceptance Criteria:**
- Zero-hint E2E tests reach Status.SOLVED for visual_qa, grid, slider and audio on local fixtures. The existing hint E2E tests stay intact.
- upstream_captcha fixtures are deterministic, contain no external URLs, and the E2E runs offline on loopback with no live Gemini calls.
- FunCaptcha E2E returns UNSUPPORTED/SV_CAP_MISSING.
- sync_agent_config --check, test_docs and the CHANGELOG structure tests pass.
- uv run python scripts/verify.py exits 0.
