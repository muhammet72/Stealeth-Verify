# stealth-verify — Roadmap Phase 2: SeleniumBase adapter

- **Planner Model:** `claude-opus-5-5`
- **Generated At:** `2026-12-22 12:15`
- **Global Verify Command:** `uv run python scripts/verify.py`

## Original Request

Create the phased plan for roadmap Phase 2 — SeleniumBase adapter ONLY (see the "Active phase" table in AGENTS.md). Do NOT renumber the roadmap. The loop's phases 1..5 are the five steps inside roadmap Phase 2.

Repository context:
- Branch `loop/phase-2` has already been created from `loop/phase-1` (because `main` did not yet contain the Phase 0/1 checkpoint commits). Working tree is clean.
- `.reference/seleniumbase/` is verified read-only at `v4.60.4` (matches installed `seleniumbase 4.60.4`).
- Local Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`) and SeleniumBase `chromedriver.exe` are present in the environment.
- Because `.reference/` is gitignored, Glob/Grep may skip it. Use the Read tool directly on these exact upstream paths:
  - `.reference/seleniumbase/seleniumbase/__version__.py`
  - `.reference/seleniumbase/seleniumbase/__init__.py`
  - `.reference/seleniumbase/seleniumbase/core/sb_cdp.py`
  - `.reference/seleniumbase/seleniumbase/core/browser_launcher.py`
  - `.reference/seleniumbase/seleniumbase/core/sb_driver.py`
  - `.reference/seleniumbase/seleniumbase/fixtures/base_case.py`
  - `.reference/seleniumbase/seleniumbase/plugins/sb_manager.py`
  - `.reference/seleniumbase/seleniumbase/plugins/driver_manager.py`
  - `.reference/seleniumbase/examples/cdp_mode/ReadMe.md`
  - `.reference/seleniumbase/help_docs/cdp_mode_methods.md`
  - `.reference/seleniumbase/help_docs/method_summary.md`
  - `.reference/seleniumbase/help_docs/uc_mode.md`
- Also read these repo files:
  - `AGENTS.md`
  - `CLAUDE.md`
  - `docs/architecture.md`
  - `src/stealth_verify/contracts/AGENTS.md`
  - `src/stealth_verify/adapters/seleniumbase/AGENTS.md`
  - `tests/AGENTS.md`
  - `.github/AGENTS.md`
  - `.importlinter`
  - `.github/workflows/ci.yml`
  - `pyproject.toml`
  - `scripts/verify.py`
  - `src/stealth_verify/core/exceptions.py`
  - `src/stealth_verify/core/redaction.py`
  - `src/stealth_verify/core/audit.py`
  - `src/stealth_verify/core/orchestrator.py`
  - `src/stealth_verify/verifier.py`
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `tests/conftest.py`
  - `tests/compatibility/sb_api_snapshot.json`
  - `tests/unit/test_lazy_imports.py`
  - `tests/unit/test_layering.py`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `docs/decisions/0001-dom-read-capability.md`
  - `docs/decisions/0002-package-name.md`
  - `.agents/skills/add-capability/SKILL.md`
  - `.agents/skills/fixture-page/SKILL.md`

Strict scope:
- Roadmap Phase 2 scope ONLY: SeleniumBase adapter, session normalizer, capabilities, patches, contract tests, fixture pages, E2E for all 4 session types.
- NO Gemini provider and NO plugins (those are Phase 3).
- `seleniumbase` is imported ONLY inside `src/stealth_verify/adapters/seleniumbase/` (and lazily, so `test_lazy_imports.py` stays green).
- Never edit, import from, or copy code out of `.reference/`.
- NO new dependencies (everything needed is already in `pyproject.toml`).
- NEVER alter or remove any existing entry in `tests/compatibility/sb_api_snapshot.json` (only adding new entries for newly used methods is approved).
- NO real-site access: tests use ONLY the local fixture HTTP server (`127.0.0.1` / `localhost`).

Mandatory opening of `architecture_summary`:
1. The exact `## Review rubric` heading and items quoted verbatim from `AGENTS.md`.
2. The exact SeleniumBase version read from `.reference/seleniumbase/seleniumbase/__version__.py`.
3. The exact list of upstream `.reference/seleniumbase/...` files you actually read for this plan.

Required structure — EXACTLY 5 phases (IDs 1..5), in this exact order (you may refine details, NOT scope):
1. **Resolve open Phase 1 items**
   - (a) Exceptions boundary: move the exception classes (`StealthVerifyError`, `RetryableError`, `TerminalError`, `CapabilityMissingError`, `PolicyViolationError`, `BudgetExceededError`), `ErrorCodeInfo`, `ERROR_CODES`, and `status_for` to `src/stealth_verify/contracts/errors.py` (stdlib + `contracts.models.Status` only). Keep `src/stealth_verify/core/exceptions.py` re-exporting all of them so existing imports stay compatible. Also apply the same boundary principle to `MaskRegion` (and `clamp_regions`) so `adapter.py` can pixel-mask Phase 1 mask regions without importing `core` — re-export from `core/redaction.py`. Update `.importlinter` `adapters-layer` ONLY to remove `PIL` from `forbidden_modules` (user explicitly approved PIL in `adapter.py` for pixel masking; keep `PIL` forbidden in `contracts` and `core`). Update the contracts file table in `src/stealth_verify/contracts/AGENTS.md` and the directory tree in `docs/architecture.md`. Log the decision in `.agents/memory/ledger.md`. Note: remember `tests/unit/contracts/test_schema_snapshot.py` only snapshots Pydantic models in `contracts.__all__`, so keep `ErrorCodeInfo`/`MaskRegion` as frozen dataclasses.
   - (b) Apply the `dom.read` priority chain from `docs/decisions/0001-dom-read-capability.md` as approved: mark ADR 0001 `Accepted` and update the `dom.read` row in `src/stealth_verify/adapters/seleniumbase/AGENTS.md`.
   - (c) Fix the drifted rows in the `"Read upstream first"` table in `src/stealth_verify/adapters/seleniumbase/AGENTS.md` so they match `.reference/seleniumbase/` at `4.60.4`, with exact upstream file paths and line/symbol refs (facts only, no rule changes). Align `EXPECTED_TABLE` in `capabilities.py` so `doctor` reports 0 drift against the corrected table.
   - (d) Change the `"Active phase"` line in `AGENTS.md` to `**Active phase: Phase 2 — SeleniumBase adapter.**`.
   - Run `scripts/sync_agent_config.py --check` (part of `verify.py`) to confirm dual-agent config stays green.
2. **Session normalizer**
   - `src/stealth_verify/adapters/seleniumbase/session.py`: recognize `SB()`/`BaseCase`, `Driver()`, and `sb_cdp.Chrome()` by their real upstream shapes (read from `.reference/seleniumbase/` — e.g. `sb_manager.py`, `driver_manager.py`, `base_case.py`, `sb_cdp.py`, `browser_launcher.py`).
   - Track `SessionMode` (`WEBDRIVER`, `UC`, `CDP`, `PURE_CDP`) and re-read it on every `snapshot()`.
   - Hold a per-session lock (using e.g. `WeakKeyDictionary` or identity-safe lock registry with cleanup — no strong refs leaking host sessions!) that raises `TerminalError(code="SV_SESSION_BUSY")` on concurrent access.
   - Never open, close, or restart the host's session.
   - Unit tests (`tests/unit/adapters/test_session.py`) with fake `sb` objects mirroring all 4 upstream shapes (`SB()`/`BaseCase` in UC and CDP, `Driver()`, `sb_cdp.Chrome()`), mode transitions mid-session, concurrent lock busy raising `SV_SESSION_BUSY`, and release on error/exit.
3. **Capabilities and patches**
   - `src/stealth_verify/adapters/seleniumbase/capabilities.py`: strategy-chain table AS DATA (every row of the adapter `AGENTS.md` table + `dom.read` approved chain), with `probe(session_obj, mode)` using `hasattr`, `callable`, and `inspect.signature` on the live object, candidates scoped per `SessionMode`, and small call adapters mapping adapter args to each SeleniumBase signature.
   - `doctor` (`static_report()`) MUST read the same table (single source of truth — no duplicate table).
   - `src/stealth_verify/adapters/seleniumbase/patches.py`: establish the `applies_to` version-range + upstream issue/PR link docstring + expiry-test convention (`tests/compatibility/test_patch_expiry.py`), with NO active patches unless a real upstream bug forces one.
   - Unit tests (`tests/unit/adapters/test_capabilities.py`): method present, absent, fallback to next candidate, none available → capability dropped / `CapabilityMissingError(code="SV_CAP_MISSING")`. Also verify `doctor` still returns 0 drift and valid JSON.
   - If any new SeleniumBase method is added to the strategy table and needed in `tests/compatibility/sb_api_snapshot.json`, follow `add-capability`: only ADD new entries (NEVER change or remove existing entries) and record in `CHANGE_HISTORY.md`.
4. **SeleniumBaseAdapter and `StealthVerifier` seam**
   - `src/stealth_verify/adapters/seleniumbase/adapter.py`: `SeleniumBaseAdapter` implementing `BrowserAdapter`:
     - `snapshot()`: re-reads session mode, captures sanitized URL (query/fragment/userinfo stripped via `contracts` or pure helper — remember adapters must NOT import `core`!), domain, title, truncated/sanitized DOM summary (via `dom.read` chain), `IframeInfo` iframes, `InputField` inputs, `captured_at`.
     - `crop(selector)`: captures element PNG bytes via `screenshot.element`.
     - `type_text(selector, text)`: uses `type.human` chain.
     - `click(selector)`: uses `click.plain` (or documented chain).
     - `run(cap)`: executes zero-arg capability strategies (e.g. `captcha.auto`, `captcha.gui_click`, `captcha.gui_keyboard`).
     - Pixel masking helper (e.g. `mask_image_regions(png_bytes, regions: Sequence[MaskRegion]) -> bytes`) using lazily imported `PIL` (fills mask boxes with black) for debug artifacts.
     - UC→CDP switch (`activate_cdp_mode`) happens ONLY when `allow_mode_switch=True`, never silently, and emits a structured record via an audit callback/sink (or orchestrator-visible hook documented cleanly).
     - The raw `sb` object NEVER leaves the adapter.
   - Wire the Phase 1 seam in `src/stealth_verify/verifier.py`: `StealthVerifier.verify(session, hint=None)` accepts either a `BrowserAdapter` or a raw SeleniumBase `sb` object, lazily importing `SeleniumBaseAdapter` only when wrapping a raw `sb` object (so `import stealth_verify`, `import stealth_verify.core.orchestrator`, and `StealthVerifier()` load zero `seleniumbase`/`PIL`/`google`/`httpx`, keeping `test_lazy_imports.py` green!).
   - Unit tests (`tests/unit/adapters/test_adapter.py`): fake `sb` objects covering `snapshot`, `crop`, `type_text`, `click`, `run`, `mask_image_regions` (verifying masked pixels are black), mode switch blocked when `allow_mode_switch=False`, mode switch logged when `allow_mode_switch=True`, session busy lock (`SV_SESSION_BUSY`), and `sb` never exposed; plus `tests/unit/test_verifier.py` updates proving raw-`sb` seam wrapping without breaking `TypeError` for invalid objects.
   - Note on `contracts` / `core` / `adapters` boundary: `adapter.py` cannot import `stealth_verify.core`, so share pure URL/text helpers cleanly via stdlib or contracts if needed (document choice in ledger).
5. **Fixture pages, E2E, runtime contract tests, and CI**
   - `tests/fixtures/server.py`: local HTTP server pytest fixture bound to `127.0.0.1:0` (plus a second host/port or `localhost` redirect target so redirect-to-another-local-host stays strictly loopback and satisfies `tests/conftest.py`'s socket block).
   - Synthetic deterministic pages under `tests/fixtures/pages/` (zero real-site content, zero external resources; follow `fixture-page` layout where appropriate):
     1. Form with a deterministic Pillow-generated image + text input + submit endpoint (`#result` shows `ok`).
     2. Page with no challenge.
     3. Page with a local iframe.
     4. Page that redirects to another local host (`127.0.0.1` -> `localhost` or alternate local host/port).
   - `tests/e2e/` (marked `pytest.mark.e2e`): headless runs of `snapshot`, `crop`, `type_text`, `click`, and the `dom.read` chain against those local fixture pages for ALL FOUR session types: `SB()`, `BaseCase`, `Driver()`, `sb_cdp.Chrome()`. Note: ensure each session type handles Windows + headless cleanly and verify any flakiness; record any flakiness seen in `.agents/memory/ledger.md`.
   - `tests/compatibility/` (marked `pytest.mark.compat`): runtime `probe()` results on live headless objects for ALL FOUR session types (`SB()`, `BaseCase`, `Driver()`, `sb_cdp.Chrome()`), compared against `doctor`'s static report (`static_report()`). Note: keep default `pytest` fast by checking how `e2e` and live-object compat tests interact with CI and `scripts/verify.py` (recall `tests/AGENTS.md` says `compat` and `e2e` run on every PR, and `verify.py` runs `pytest` with default `addopts` excluding only `canary` and `live` — verify total runtime and Chrome headless stability!).
   - `.github/workflows/ci.yml`: add Chrome / `xvfb` setup if needed for headless E2E on `ubuntu-latest` (all actions pinned to full 40-char commit SHAs verified on `github.com` via `git ls-remote --tags`, `permissions: contents: read`, no `pull_request_target`, no `continue-on-error`).

Verification command:
- Set `global_verify_cmd` to `"uv run python scripts/verify.py"`.
- Set EVERY phase's `verify_cmd` to `"uv run python scripts/verify.py"`.

Design choices & citations:
- For every step touching SeleniumBase, name exact `.reference/seleniumbase/` files and classes/methods verified by reading the source.
- Record all design choices (where docs are silent), upstream drift findings, and any E2E flakiness in `.agents/memory/ledger.md` under `Design Choices (Phase 2)`.
- Cite upstream file paths in `CHANGE_HISTORY.md`.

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

**SeleniumBase version** (from `.reference/seleniumbase/seleniumbase/__version__.py`): `__version__ = "4.60.4"`.

**Upstream files I actually opened for this plan** (with Read or targeted Grep):
- `.reference/seleniumbase/seleniumbase/__version__.py`
- `.reference/seleniumbase/seleniumbase/core/sb_cdp.py`: `CDPMethods.__init__(loop, page, driver)` L24-27; `activate_cdp_mode` L192; `click` L939; `press_keys` L1350; `type` L1361; `evaluate` L1463; `get_title` L1714; `get_current_url` L1729; `get_page_source` L1744; `get_element_html` L2004; `gui_click_element` L2432; `solve_captcha` L2742; `save_screenshot(name, folder=None, selector=None)` L3895, which writes a file; `class Chrome(CDPMethods)` L4052-4089
- `.reference/seleniumbase/seleniumbase/core/browser_launcher.py`: `extend_driver` L152 assigns `driver.click=DM.click` L244, `press_keys` L249, `driver.type=DM.update_text` L250, `is_connected` L282, `is_uc_mode_active` L283, `is_cdp_mode_active` L284, `get_current_url` L300, `get_page_source` L301, `get_title` L302. `uc_open_with_cdp_mode` L661 builds `cdp=types.SimpleNamespace()` L783 and copies `click` L830, `press_keys` L844, `type` L845, `evaluate` L851, `solve_captcha` L873, `gui_click_element` L879, `get_page_source` L912, `get_title` L921, `get_current_url` L923, `save_screenshot` L997; then `driver.cdp=cdp` L1018 and `driver._is_using_cdp=True` L1023. Also `uc_gui_click_captcha` L1770 and `uc_gui_handle_captcha` L2008, attached to the driver as lambdas at L6027 and L6042; `_is_using_uc` is set at L5966 and L6069.
- `.reference/seleniumbase/seleniumbase/core/sb_driver.py`: `DriverMethods.get_current_url` L197, `get_page_source` L204, `get_title` L209, `click(*args, **kwargs)` L217, `press_keys` L232, `update_text` L235, `is_connected` L353, `is_uc_mode_active` L371, `is_cdp_mode_active` L378
- `.reference/seleniumbase/seleniumbase/fixtures/base_case.py`: `click` L420, `type` L1113, `press_keys` L1151, `get_current_url` L1339, `get_page_source` L1362, `get_title` L1381, `execute_script` L3547, `get_new_driver` L4118 (copies `uc_gui_click_captcha` L4587 and `uc_gui_handle_captcha` L4593), `save_screenshot` L4624, `activate_cdp_mode` L5148-5174 (`self.cdp = self.driver.cdp` L5172, `self.solve_captcha = self.cdp.solve_captcha` L5174), `__is_cdp_swap_needed` L12071
- `.reference/seleniumbase/seleniumbase/fixtures/shared_utils.py`: `is_cdp_swap_needed` L211
- `.reference/seleniumbase/seleniumbase/plugins/sb_manager.py`: `SB()` L33 returns `Generator[BaseCase]` L144; `sb = BaseCase()` L1273; `sb.setUp()` L1429; `yield sb` L1436
- `.reference/seleniumbase/seleniumbase/plugins/driver_manager.py`: `Driver()` L67; `browser_launcher.get_driver(...)` L962; `return driver` L1022
- `.reference/seleniumbase/seleniumbase/plugins/pytest_plugin.py`: `pytest_configure` L1691; `sb_config.headless = config.getoption("headless")` L1732

I did not open these, although the request listed them: `seleniumbase/__init__.py`, `examples/cdp_mode/ReadMe.md`, `help_docs/cdp_mode_methods.md`, `help_docs/method_summary.md`, `help_docs/uc_mode.md`. The implementer must read them before relying on anything they describe.

## Design

**Layers.** The layering stays as it is: contracts ← core, and contracts ← adapters. Adapters may import contracts, seleniumbase and (newly) PIL, but never core. Phase 1 of this plan moves the error classes into `contracts/errors.py`, and `MaskRegion`/`clamp_regions` into a pure stdlib module in contracts. With that, the adapter can raise `TerminalError(code="SV_SESSION_BUSY")`, `CapabilityMissingError`, and `PolicyViolationError(code="SV_POLICY_MODE_SWITCH")` without importing core. The core modules re-export these names, so the existing code and tests that import them keep working.

**Session recognition (duck-typed, no seleniumbase import).** No isinstance checks, so unit fakes work. Note that `unittest.TestCase.__eq__` compares type and method name, so `BaseCase` objects can compare equal; this is why locks are keyed by `id()` rather than by equality.
- **SB()/BaseCase:** has a callable `get_new_driver` and a callable `activate_cdp_mode`.
  - CDP mode when `sb.driver.is_cdp_mode_active()` is true (DM L378, assigned in `extend_driver` L284), or when `sb.cdp` is truthy (`base_case.py` L5172).
  - UC mode when `sb.driver.is_uc_mode_active()` is true (L283), or when `sb.undetectable` is true.
  - Otherwise WEBDRIVER.
- **Driver():** has callables `is_cdp_mode_active` and `execute_script`, and no `get_new_driver`. Mode comes from `driver.is_cdp_mode_active()` / `is_uc_mode_active()`.
- **sb_cdp.Chrome():** has `loop` and `page` attributes, callables `get_page_source` and `solve_captcha`, and no `get_new_driver` or `execute_script`. Mode is always PURE_CDP.

Private `_is_using_*` attributes are never read outside `patches.py`.

**Locking.** An identity-keyed `SessionLockRegistry` (in `session.py`) maps `id(session)` to a `weakref.ref` with a cleanup callback plus a lock record. It holds no strong references to host sessions. Each `StealthVerifier` owns one registry; there is no module-level global. Every public adapter method acquires the lock without blocking. The lock is reentrant for the owning thread, so `snapshot()` can call `dom.read`. Any other thread gets `TerminalError(code="SV_SESSION_BUSY")`, and the lock is released in `finally`.

**Capabilities.** `STRATEGY_TABLE` is one data table and the single source of truth for both the live `probe()` and the static `doctor` report. Each row carries:
- `capability` (string), `candidate`, `owner`, `reach`
- `modes: frozenset[SessionMode]`
- `path` (the live attribute path, for example `("cdp", "press_keys")`)
- `defined_as` (optional; for when the live name differs from the defining name, for example `driver.type = DM.update_text`)
- `call` (a call-adapter key)

Every existing `owner.candidate` key, and its `reach` and `defined_in`, stays byte-identical. New `Driver()` rows (`DriverMethods.click`, `press_keys`, `type`→`update_text`, `get_title`, `get_current_url`) and the WebDriver element-screenshot row are added as new snapshot keys only. Each addition gets a `CHANGE_HISTORY.md` entry that cites the upstream lines.

**Adapter.** `SeleniumBaseAdapter` implements `BrowserAdapter`. It never returns or exposes `sb`.
- `snapshot()` re-reads the mode each call. It reads URL and title, and reads the DOM through the `dom.read` chain from ADR 0001. It parses inputs and iframes with stdlib `html.parser`. It sanitizes and truncates text with an adapter-local stdlib helper, because it cannot import `core.redaction`. URL query, fragment and userinfo stripping is also enforced by the `PageSnapshot` validator.
- `crop()`: in CDP modes, `save_screenshot(name, folder, selector=)` into a `tempfile.TemporaryDirectory`, then read the bytes. The WebDriver fallback is `find_element('css selector', sel).screenshot_as_png`.
- `mask_image_regions()` imports PIL lazily inside the function.
- `switch_to_cdp()` runs only when the adapter was built with `allow_mode_switch=True`. Otherwise it raises `SV_POLICY_MODE_SWITCH`. When it does switch, it emits a structured event (no URL) through an injected `on_event` callback. The verifier routes that event to the `stealth_verify.audit` logger.

**Verifier seam.** `StealthVerifier.verify(session, hint=None)`:
- A `BrowserAdapter` passes straight through.
- Anything else is checked by the duck-typed recognizer. Recognized objects are wrapped by a function-local import of `SeleniumBaseAdapter`. Unrecognized objects raise `TypeError` as before.
- `adapters/seleniumbase/{__init__,session,adapter,capabilities}.py` import no seleniumbase or PIL at module level. The installed SB version comes from `importlib.metadata.version("seleniumbase")`.

**Fixtures and E2E.**
- A `ThreadingHTTPServer` on `127.0.0.1:0` serves `tests/fixtures/pages/`. Redirects go from `127.0.0.1` to `localhost` on the same port; both pass the `tests/conftest.py` loopback guard.
- E2E and compat tests use real headless browsers. Each session type gets one consolidated function-scoped test, so browsers launch inside the autouse socket guard and runtime stays bounded.
- CI adds no new third-party actions. `ubuntu-latest` ships Google Chrome. The driver is pre-fetched with `uv run sbase get chromedriver` in a CI step before `verify.py`, because SB's runtime driver download would be blocked by the socket guard.

## Tech Stack

- Python >=3.10 (no 3.11+ features; contracts/_compat.py StrEnum)
- uv (package manager, uv.lock pinned)
- SeleniumBase 4.60.4 (PyPI dependency only; .reference/ read-only)
- Pydantic v2 (frozen models)
- Pillow (lazy import in adapter.py masking and in tests/fixtures/generate.py)
- pytest (markers: compat, e2e; addopts excludes canary and live)
- ruff, mypy, import-linter
- stdlib http.server / html.parser / weakref / threading / tempfile / importlib.metadata
- GitHub Actions (ubuntu-latest, SHA-pinned actions, contents: read)

## Phases

### - [x] Faz 1: Resolve open Phase 1 items

**Goal:** Settle the exceptions and mask-region boundary so adapters can raise SV_ errors and use MaskRegion without importing core. Accept ADR 0001. Correct the drifted upstream table so doctor reports 0 drift. Make Phase 2 the active phase.

**Files to touch:** `src/stealth_verify/contracts/errors.py`, `src/stealth_verify/contracts/masking.py`, `src/stealth_verify/contracts/__init__.py`, `src/stealth_verify/core/exceptions.py`, `src/stealth_verify/core/redaction.py`, `.importlinter`, `src/stealth_verify/contracts/AGENTS.md`, `src/stealth_verify/adapters/seleniumbase/AGENTS.md`, `src/stealth_verify/adapters/seleniumbase/capabilities.py`, `docs/architecture.md`, `docs/decisions/0001-dom-read-capability.md`, `AGENTS.md`, `tests/unit/contracts/test_errors.py`, `tests/unit/core/test_exceptions.py`, `tests/unit/core/test_redaction.py`, `tests/unit/adapters/test_doctor_report.py`, `tests/unit/test_layering.py`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`, `CHANGELOG.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- (a) Move `StealthVerifyError`, `RetryableError`, `TerminalError`, `CapabilityMissingError`, `PolicyViolationError`, `BudgetExceededError`, `ErrorCodeInfo` (a frozen dataclass), `ERROR_CODES` (a MappingProxyType) and `status_for` verbatim into `src/stealth_verify/contracts/errors.py`, together with the code table docstring. Imports are limited to stdlib and `stealth_verify.contracts.models.Status`. Rewrite `core/exceptions.py` as a pure re-export: same `__all__`, same objects, so `core.exceptions.TerminalError is contracts.errors.TerminalError`. Keep the code table in the `core/exceptions.py` docstring as well, because AGENTS.md names that file.
- (a) Move the frozen dataclass `MaskRegion` and the function `clamp_regions` into `src/stealth_verify/contracts/masking.py` (stdlib only). `core/redaction.py` re-exports both and keeps `strip_query`, `hash_answer` and `sanitize_text`. Do not add `ErrorCodeInfo` or `MaskRegion` to any Pydantic snapshot. If they are exported from `contracts/__init__.py`, they must stay dataclasses, so that `tests/unit/contracts/test_schema_snapshot.py` (which only snapshots Pydantic models in `contracts.__all__`) does not change.
- (a) In `.importlinter`, remove only `PIL` from the `adapters-layer` `forbidden_modules`. Leave PIL forbidden in `contracts-layer` and `core-layer`. Change no other contract.
- (a) Add `errors.py` and `masking.py` rows to the file table in `src/stealth_verify/contracts/AGENTS.md`, and add both files to the `contracts/` directory tree in `docs/architecture.md`. Note there that `core/exceptions.py` re-exports the error classes.
- (a) Add tests. `tests/unit/contracts/test_errors.py`: every code in `ERROR_CODES` maps to the right status and class, unknown codes raise `ValueError`, and the contracts module imports no `stealth_verify.core`. Extend `tests/unit/core/test_exceptions.py` and `tests/unit/core/test_redaction.py` to assert that the re-exports are the identical objects. Do not weaken any existing assertion.
- (b) Set ADR 0001's status to `Accepted` (user-approved). Replace the `dom.read` row in `adapters/seleniumbase/AGENTS.md` with the approved chain, in this order: `cdp.get_page_source(include_shadow_dom=True)` in CDP mode, or `get_page_source` on `sb_cdp.Chrome` in PURE_CDP mode; then `BaseCase.get_page_source()` in WEBDRIVER/UC; then `DriverMethods.get_page_source()` for `Driver()`. List the targeted helpers (`get_element_html`, `get_title`/`get_current_url`, `evaluate`/`execute_script`) separately.
- (c) Correct the 'Read upstream first' table in `adapters/seleniumbase/AGENTS.md` at 4.60.4. These are facts only; do not change any rule.
- `activate_cdp_mode` is a `CDPMethods` class method (`sb_cdp.py` L192) reachable on `sb_cdp.Chrome` (L4052). It is NOT copied onto the `sb.cdp` SimpleNamespace (`browser_launcher.py` L783-L1018).
- `sb.cdp.*` is a SimpleNamespace that copies `solve_captcha` (L873), `gui_click_element` (L879), `press_keys` (L844), `save_screenshot` (L997), and so on.
- `base_case.py` L5174 assigns `self.solve_captcha`.
- `uc_gui_click_captcha` (L1770) and `uc_gui_handle_captcha` (L2008) are attached as lambdas at `browser_launcher.py` L6027/L6042 and copied onto `sb` at `base_case.py` L4587/L4593.
- Add a `Driver()` row: `DriverMethods` methods are assigned in `extend_driver` (`browser_launcher.py` L152, L244-L302).
- (c) In `capabilities.py`, delete the `_EXPECTED_REACH_OVERRIDES` drift entry for `CDPMethods.activate_cdp_mode` so that `EXPECTED_TABLE` matches the corrected table. Leave `STRATEGY_TABLE` rows unchanged, so `api_snapshot()` output stays identical. Add a test in `tests/unit/adapters/test_doctor_report.py` asserting `static_report()['drift'] == []` with SB installed.
- (d) In `AGENTS.md`, change the active-phase line to exactly `**Active phase: Phase 2 — SeleniumBase adapter.**`. Change no other rule.
- Log every decision in `.agents/memory/ledger.md` under `Design Choices (Phase 2)`: the errors/masking move to contracts, PIL allowed in adapters only, ADR 0001 accepted, and the drift fix. Add a `CHANGE_HISTORY.md` entry that cites the upstream file paths and line numbers. Add a `CHANGELOG.md` 'Public API' note: `stealth_verify.contracts.errors` and `stealth_verify.contracts.masking` are new homes, with no breaking change.
- Confirm `scripts/sync_agent_config.py --check` (part of verify.py) stays green. If any `.agents/skills` source changed, run the sync script; otherwise touch no skill.

**Acceptance Criteria:**
- `contracts/errors.py` and `contracts/masking.py` import only stdlib and `stealth_verify.contracts.models`. `lint-imports` keeps all 6 contracts.
- `from stealth_verify.core.exceptions import TerminalError` and `from stealth_verify.contracts.errors import TerminalError` yield the same object, and the same holds for every moved name and for `MaskRegion`/`clamp_regions`.
- `.importlinter` differs from before only by removing `PIL` from `adapters-layer` `forbidden_modules`.
- `tests/unit/contracts/snapshots/model_schemas.json` and `enum_values.json` are unchanged.
- `tests/compatibility/sb_api_snapshot.json` is unchanged, and the contract test passes.
- `python -m stealth_verify doctor --json` reports an empty `drift` list, and a unit test asserts this.
- ADR 0001 says `Accepted`. The adapter AGENTS.md `dom.read` row and the 'Read upstream first' table contain the exact upstream paths and line references.
- The `AGENTS.md` active-phase line reads `**Active phase: Phase 2 — SeleniumBase adapter.**`.
- The ledger has a `Design Choices (Phase 2)` section. `CHANGE_HISTORY.md` has an entry that cites upstream files.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 2: Session normalizer

**Goal:** Add `session.py`. It recognizes the four upstream session shapes by duck typing, re-reads `SessionMode` each time it is asked, and provides an identity-keyed, leak-free per-session lock that raises `SV_SESSION_BUSY` on concurrent access. It never opens, closes or restarts the host session.

**Files to touch:** `src/stealth_verify/adapters/seleniumbase/session.py`, `tests/unit/adapters/conftest.py`, `tests/unit/adapters/test_session.py`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create `session.py` with a `SessionKind` enum (`SB_BASECASE`, `DRIVER`, `PURE_CDP`) and a pure function `recognize(obj) -> SessionKind | None`. Use only `hasattr`/`callable`, never `isinstance` against seleniumbase classes. Rules, cited in docstrings:
- SB_BASECASE: callable `get_new_driver` and `activate_cdp_mode` (`base_case.py` L4118, L5148; `sb_manager.py` L1273/L1436).
- DRIVER: callable `is_cdp_mode_active` and `execute_script`, no `get_new_driver` (`driver_manager.py` L962/L1022; `browser_launcher.py` L284).
- PURE_CDP: has `loop` and `page`, callable `get_page_source` and `solve_captcha`, no `get_new_driver`/`execute_script` (`sb_cdp.py` L24-27, L4052-4089).
- Anything else: return None.
- Add `read_mode(obj, kind) -> SessionMode`, using only public attributes:
- PURE_CDP kind: always PURE_CDP.
- SB_BASECASE: CDP if `obj.driver.is_cdp_mode_active()` is true or `obj.cdp` is truthy (`base_case.py` L5172); UC if `obj.driver.is_uc_mode_active()` (`sb_driver.py` L371, assigned at `browser_launcher.py` L283) or `obj.undetectable` is truthy; otherwise WEBDRIVER.
- DRIVER: the same checks called on the driver object itself.
Wrap every probe call in a narrow `except Exception` that falls back to the next check, so a disconnected driver cannot crash `snapshot()`. Never read `_is_using_*` private attributes.
- Add a `SessionLockRegistry` class, instance-owned with no module globals. It is keyed by `id(obj)` and stores `weakref.ref(obj, callback)`; the callback removes the entry, so no strong reference is kept. Identity keying avoids the `unittest.TestCase.__eq__` collisions between BaseCase instances. For objects that are not weakref-able, fall back to a lock owned by the caller (the normalizer instance) and record that in the ledger. It exposes a context manager `hold(obj)` that is reentrant for the owning thread (owner thread id plus depth counter under an internal `threading.Lock`). A non-owner thread gets an immediate `TerminalError(code='SV_SESSION_BUSY')`, imported from `stealth_verify.contracts.errors`. The lock is released in `finally` on error or exit.
- Add a `SessionNormalizer(obj, registry)` class. The constructor raises `TypeError` for unrecognized objects. It exposes `kind`, a `mode` property that calls `read_mode` every time, `hold()`, and a private `_target`. It must not call `quit`, `close`, `driver.stop`, `get_new_driver`, `open` or `connect`.
- Write `tests/unit/adapters/conftest.py` with `fake_sb(kind, *, methods=..., uc=False, cdp=False)` builders. They mirror the four upstream shapes (SB()/BaseCase in UC and in CDP, Driver(), sb_cdp.Chrome()) as plain classes with toggleable `is_cdp_mode_active`/`is_uc_mode_active`.
- Write `tests/unit/adapters/test_session.py`, covering:
- recognition of each shape, and None or TypeError for unrelated objects;
- a mid-session UC→CDP transition, visible on the next `mode` read;
- a probe raising during the mode read, which falls back without crashing;
- reentrant hold on the same thread;
- a second thread getting `SV_SESSION_BUSY`, via `threading.Event` synchronization with no sleeps;
- release after an exception inside `hold()`;
- the weakref entry being removed after `del obj` plus `gc.collect()`;
- two BaseCase-like objects with equal `__eq__` getting distinct locks;
- the normalizer never calling quit/close/open methods, using spy fakes.
- Record the recognition rules, the lock design (per-verifier registry, reentrant per thread, non-weakref fallback) and the upstream citations in the ledger under `Design Choices (Phase 2)`, and add a `CHANGE_HISTORY.md` entry.

**Acceptance Criteria:**
- `session.py` imports only stdlib, `stealth_verify.contracts` and `stealth_verify.contracts.errors`, with no module-level `seleniumbase`/PIL import. `lint-imports` is green, and `test_lazy_imports.py` stays green.
- All four upstream shapes are recognized from fakes, and unknown objects are rejected.
- The mode is recomputed on every access, and the mid-session transition test passes.
- Concurrent access from a second thread raises `TerminalError` with `code == 'SV_SESSION_BUSY'`. The lock is released on both normal exit and exception.
- There is no module-level mutable state, and the registry holds no strong references (the gc test passes).
- No test uses `time.sleep`.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 3: Capabilities and patches

**Goal:** Turn `capabilities.py` into the single data-driven strategy-chain table that drives both the live `probe()` (per `SessionMode`) and the static `doctor` report, with small call adapters. Set up the `patches.py` convention and its expiry test, with no active patches.

**Files to touch:** `src/stealth_verify/adapters/seleniumbase/capabilities.py`, `src/stealth_verify/adapters/seleniumbase/__init__.py`, `src/stealth_verify/adapters/seleniumbase/patches.py`, `src/stealth_verify/adapters/seleniumbase/AGENTS.md`, `tests/unit/adapters/test_capabilities.py`, `tests/unit/adapters/test_doctor_report.py`, `tests/unit/adapters/test_patches.py`, `tests/compatibility/test_patch_expiry.py`, `tests/compatibility/sb_api_snapshot.json`, `CHANGE_HISTORY.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Extend `StrategyRow` with these fields, keeping all existing fields:
- `modes: frozenset[SessionMode]`
- `path: tuple[str, ...]` (the live attribute path from the session target, e.g. `('cdp', 'press_keys')` for SB/Driver in CDP, `('press_keys',)` for PURE_CDP or BaseCase)
- `defined_as: str | None` (used by `static_report` for owner lookup when the live name differs)
- `call: str` (a call-adapter key)
- `expected_params: tuple[str, ...]` (the parameter names `probe()` checks with `inspect.signature`, skipping the check for `*args`/`**kwargs` lambdas)

Keep row order as the priority order, and keep every existing `owner.candidate` key's `reach`/`defined_in` unchanged, so the 26 existing snapshot entries stay byte-identical.
- Add rows only where upstream proves them (cite lines in comments):
- `DriverMethods.click` (`sb_driver.py` L217; `browser_launcher.py` L244) for `click.plain` in DRIVER WEBDRIVER/UC.
- `DriverMethods.press_keys` (L232/L249) and `type`→`update_text` (L235/L250) for `type.human`.
- `DriverMethods.get_title` (L209/L302) and `get_current_url` (L197/L300) as `dom.read` metadata helpers.
- A WebDriver element-screenshot candidate (`find_element` + `screenshot_as_png`) for `screenshot.element` on `Driver()` and as the BaseCase fallback.
- Mode-scoped `captcha.gui_click`/`captcha.gui_keyboard` rows for the driver-attached lambdas (`browser_launcher.py` L6027/L6042) and the `sb` copies (`base_case.py` L4587/L4593).

Order the `dom.read` rows to match the accepted ADR 0001 chain.
- Implement `probe(target, mode) -> dict[Capability, ResolvedStrategy]`. For each capability, walk the rows whose `modes` include `mode`. Resolve `path` with `getattr` on the live object, require `callable`, and check that `expected_params` is a subset of `inspect.signature` params (catching `TypeError`/`ValueError`). Pick the first match. A capability with no match is left out of the result, never raised. Add `require(resolved, cap)`, which raises `CapabilityMissingError(code='SV_CAP_MISSING')` (from `contracts.errors`) when a capability is absent.
- Add small call adapters, keyed by `call`, that map adapter arguments onto each upstream signature:
- `type(selector, text)`: CDP `(selector, text, timeout=None)` / BaseCase `(selector, text, by=...)` / DM `(*args)`.
- `click(selector)`.
- `screenshot_file(selector, folder, name)` for `save_screenshot(name, folder=, selector=)`, and `screenshot_png(selector)` for WebDriver.
- `dom_html()`: `get_page_source(include_shadow_dom=True)` for CDP, no args otherwise.
- `zero_arg()` for `captcha.*`.
- Make `static_report()`/`EXPECTED_TABLE`/`api_snapshot()` read only `STRATEGY_TABLE`, with no second table. Use `defined_as` for owner lookup. Add an `_ASSIGNMENT_CHECKS` entry for each new runtime-assigned row (e.g. `driver.click = DM.click` in `extend_driver`). `doctor --json` must still emit valid JSON with `drift == []`.
- Follow the `add-capability` skill for the snapshot. The only allowed change to `tests/compatibility/sb_api_snapshot.json` is ADDING keys for the new rows. Never modify or remove an existing key. Show `diff_api_snapshots(old, new)` with `added` only and `changed == removed == {}`. Add a `CHANGE_HISTORY.md` entry listing every added key and the upstream file and line it came from.
- Create `patches.py`:
- A frozen dataclass `Patch(name, applies_to, upstream_url, apply)`.
- A stdlib-only `version_in_range(version, spec)` that supports comma-separated `>=`, `>`, `<`, `<=`, `==` on dotted integers, with no new dependency.
- `ACTIVE_PATCHES: tuple[Patch, ...] = ()`.
- `apply_patches(sb_version)`, which is a no-op when nothing applies.

The docstring states the convention: an issue/PR link, an `applies_to` range, and an expiry test. Version checks are allowed only in this module.
- Add `tests/compatibility/test_patch_expiry.py` (marked `compat`). It asserts every `ACTIVE_PATCHES` entry has a non-empty `upstream_url` starting with `https://github.com/seleniumbase/SeleniumBase/`, a parseable `applies_to`, and a matching expiry test function named `test_expiry_<name>` in that module. With zero patches the loop is vacuous but still runs; do not use `pytest.skip`.
- Add `tests/unit/adapters/test_patches.py` with range-parser tests.
- Write `tests/unit/adapters/test_capabilities.py` using the fakes from Phase 2. Cover:
- method present → chosen;
- first candidate absent → falls back to the next;
- wrong parameter names → candidate rejected;
- candidate valid only in CDP is not chosen in UC;
- no candidates → capability absent from `probe()` and `require()` raises `SV_CAP_MISSING`;
- `dom.read` priority order per mode;
- call adapters pass the right args to recording fakes.

Extend `test_doctor_report.py` to assert valid JSON, `drift == []`, and that every `STRATEGY_TABLE` row appears in the report (single source of truth).
- Update the adapter `AGENTS.md` strategy-chain table to list the new candidates, as facts only. Record design choices in the ledger.

**Acceptance Criteria:**
- `STRATEGY_TABLE` is the only capability table. `probe()` and `static_report()` both consume it, and a test proves every row appears in `static_report()`.
- `probe()` uses only `hasattr`/`getattr`, `callable` and `inspect.signature` on the live object, and filters by `SessionMode`.
- A missing capability is dropped from the set, and `require()` raises `CapabilityMissingError` with `code == 'SV_CAP_MISSING'`.
- `sb_api_snapshot.json`: all pre-existing keys and values are unchanged, and only new keys are added. The `CHANGE_HISTORY.md` entry lists each added key with an upstream citation. `tests/compatibility/test_seleniumbase_contract.py` passes.
- `doctor --json` outputs a valid JSON object with `drift == []`.
- `patches.py` has `ACTIVE_PATCHES == ()`, a documented convention, and no `seleniumbase` private-API access. `test_patch_expiry.py` exists, is marked `compat`, and passes without skips.
- No new dependencies; `pyproject.toml` and `uv.lock` are unchanged.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 4: SeleniumBaseAdapter and StealthVerifier seam

**Goal:** Implement `SeleniumBaseAdapter` (the `BrowserAdapter`) on top of the session normalizer and the capability probe, with lazy-PIL pixel masking and a policy-gated, audited UC→CDP switch. Wire `StealthVerifier.verify` to accept a raw SeleniumBase session without adding eager heavy imports.

**Files to touch:** `src/stealth_verify/adapters/seleniumbase/adapter.py`, `src/stealth_verify/adapters/seleniumbase/_sanitize.py`, `src/stealth_verify/adapters/seleniumbase/__init__.py`, `src/stealth_verify/verifier.py`, `tests/unit/adapters/test_adapter.py`, `tests/unit/adapters/test_sanitize.py`, `tests/unit/test_verifier.py`, `tests/unit/test_lazy_imports.py`, `CHANGELOG.md`, `CHANGE_HISTORY.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create `_sanitize.py` (stdlib only), with adapter-local helpers because `core.redaction` cannot be imported:
- `sanitize_text(text, max_len)`, which strips Unicode `Cc`/`Cf` and truncates;
- `hostname_of(url)`;
- an `html.parser.HTMLParser` subclass that collects `<input>` (id/name→`field_id`, a CSS selector, placeholder, aria-label, `<label for>` text, maxlength, pattern) and `<iframe>` (selector, name, title, src hostname only).

It never keeps `value` attributes. Test it in `tests/unit/adapters/test_sanitize.py`. Record in the ledger why this duplicates `core.redaction.sanitize_text` (the layer rule).
- Create `adapter.py` with `SeleniumBaseAdapter(session, *, locks: SessionLockRegistry | None = None, allow_mode_switch: bool = False, on_event: Callable[[Mapping[str, str]], None] | None = None, clock=time.time, dom_max_len=...)`. It builds a `SessionNormalizer`. `sb_version` comes from `importlib.metadata.version('seleniumbase')`, or `'unknown'` on `PackageNotFoundError`. `mode` re-reads through the normalizer. `capabilities()` returns `frozenset(probe(target, mode))`. There is no module-level seleniumbase or PIL import, and no public attribute, property, or `__repr__` that exposes the raw session (store it name-mangled or private and give `__repr__` the kind and mode only).
- Inside `hold()`, `snapshot()` does the following:
- re-reads the mode;
- reads the current URL and title through the `dom.read` metadata rows;
- reads HTML through the accepted `dom.read` chain;
- builds `PageSnapshot(url=<validator strips query/fragment/userinfo>, domain=hostname_of(stripped).lower(), title=sanitize_text(...), mode=..., dom_summary=sanitize_text(visible-text summary, dom_max_len), iframes=..., inputs=..., captured_at=clock())`.

Never log the URL, the HTML or the input values.
- `crop(selector)` uses the resolved `screenshot.element` strategy. File-based candidates (`save_screenshot(name, folder, selector=)`, `sb_cdp.py` L3895 / `base_case.py` L4624) write into a `tempfile.TemporaryDirectory`; the PNG bytes are read and the directory is cleaned up. The WebDriver fallback returns `screenshot_as_png`. `type_text` uses `type.human`. `click` uses `click.plain`. `run(cap)` accepts only `CAPTCHA_AUTO`, `CAPTCHA_GUI_CLICK` and `CAPTCHA_GUI_KEYBOARD` (anything else raises `ValueError`). A missing capability raises `SV_CAP_MISSING`. Every method runs inside `hold()`.
- Add `mask_image_regions(png_bytes: bytes, regions: Sequence[MaskRegion]) -> bytes` as a module function. It imports `PIL.Image`/`ImageDraw` inside the function, clamps regions with `contracts.masking.clamp_regions`, fills them with black (0,0,0), and returns PNG bytes.
- Add `switch_to_cdp()`. If the mode is already CDP or PURE_CDP, it does nothing. Otherwise, if `allow_mode_switch` is False, it raises `PolicyViolationError(code='SV_POLICY_MODE_SWITCH')` and does not call `activate_cdp_mode`. If allowed, it calls `activate_cdp_mode()` with no URL (`base_case.py` L5148; on SB/BaseCase only, since `Driver()` uses `uc_activate_cdp_mode`, which the implementer must verify in upstream and cite, or else report as unsupported) under `hold()`, re-reads the mode, and emits `on_event({'event': 'mode_switch', 'from': 'uc', 'to': 'cdp'})` with no URL or DOM. It is never called implicitly by `snapshot()` or any other method. Document the hook in the ledger.
- In `verifier.py`:
- Rename the first `verify()` parameter to `session`. No caller uses the keyword `adapter=`.
- A `BrowserAdapter` passes through unchanged.
- Otherwise, a function-local import of `stealth_verify.adapters.seleniumbase.session.recognize` checks the object. Unrecognized objects raise `TypeError` as before, with no audit record.
- Recognized objects get a function-local import of `SeleniumBaseAdapter`, built with `locks=self._session_locks`, `allow_mode_switch=self._policy.allow_mode_switch`, and an `on_event` that logs a structured record to the `stealth_verify.audit` logger.

Add `_session_locks` to `__slots__`, created in `__init__` with a function-local import of the stdlib-only `session` module. Update the class docstring.
- Extend `tests/unit/test_lazy_imports.py` with no weakening: also assert `import stealth_verify.adapters.seleniumbase.adapter` and `...session` load no `seleniumbase`, `PIL`, `google` or `httpx`. `test_import_and_construct_verifier_load_no_heavy_deps` must remain and pass.
- Write `tests/unit/adapters/test_adapter.py` with Phase 2 fakes for all four shapes. Cover:
- `snapshot` fields: stripped URL, domain, sanitized and truncated title/DOM, inputs and iframes parsed, mode re-read after a fake transition;
- the `dom.read` chain order;
- `crop` returning bytes through both the file-based and the png-based fake;
- `type_text`/`click` dispatch;
- `run` for each captcha capability, plus `SV_CAP_MISSING`;
- `mask_image_regions`: masked pixels are exactly black and unmasked pixels are untouched (using an in-memory Pillow image);
- the mode switch blocked (`SV_POLICY_MODE_SWITCH`, `activate_cdp_mode` not called) and allowed (called once, event emitted with no URL);
- `SV_SESSION_BUSY` from a second thread;
- the raw session not reachable through any public attribute or `repr`.
- Update `tests/unit/test_verifier.py`. A raw fake `sb` is wrapped and the orchestrator returns a `VerificationResult` with the expected `session_mode`. `FakeBrowserAdapter` still passes through. An arbitrary object, `None` or an int still raises `TypeError`. A bad hint still raises `TypeError`. The default policy still gives deny-all `BLOCKED`/`NOT_DETECTED` behavior.
- Add a `CHANGELOG.md` 'Public API' note: `verify()` accepts raw SeleniumBase sessions, and `SeleniumBaseAdapter` exists. Add ledger and CHANGE_HISTORY entries citing upstream files.

**Acceptance Criteria:**
- `SeleniumBaseAdapter` passes `isinstance(adapter, BrowserAdapter)`. It has no public path to the raw `sb` object.
- `import stealth_verify`, `StealthVerifier()`, and importing `adapters.seleniumbase.adapter`/`session` load none of `seleniumbase`, `PIL`, `google` or `httpx`. All lazy-import tests are green.
- `lint-imports` is green. `adapter.py`/`_sanitize.py` import no `stealth_verify.core`.
- `snapshot().url` never contains a query, fragment or userinfo. Nothing logs URLs, HTML or input values.
- The mode switch happens only with `allow_mode_switch=True`, is never implicit, and emits a URL-free event. The blocked path raises `SV_POLICY_MODE_SWITCH`.
- `mask_image_regions` produces black pixels in the clamped regions, as the test verifies.
- `StealthVerifier.verify` wraps a recognized raw session and still raises `TypeError` for invalid objects. All prior verifier and orchestrator invariant tests pass unchanged.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 5: Fixture pages, E2E, runtime contract tests, and CI

**Goal:** Prove the adapter against real headless SeleniumBase for all four session types (`SB()`, `BaseCase`, `Driver()`, `sb_cdp.Chrome()`), using only synthetic local pages. Compare live `probe()` results to the static `doctor` report. Make CI able to run these tests with no new third-party actions.

**Files to touch:** `tests/fixtures/server.py`, `tests/fixtures/generate.py`, `tests/fixtures/pages/adapter/form_image/index.html`, `tests/fixtures/pages/adapter/form_image/challenge.png`, `tests/fixtures/pages/adapter/form_image/meta.json`, `tests/fixtures/pages/adapter/no_challenge/index.html`, `tests/fixtures/pages/adapter/no_challenge/meta.json`, `tests/fixtures/pages/adapter/iframe/index.html`, `tests/fixtures/pages/adapter/iframe/frame.html`, `tests/fixtures/pages/adapter/iframe/meta.json`, `tests/fixtures/pages/adapter/redirect/meta.json`, `tests/unit/test_fixtures_deterministic.py`, `tests/unit/test_fixture_server.py`, `tests/e2e/conftest.py`, `tests/e2e/test_sb_context.py`, `tests/e2e/test_basecase.py`, `tests/e2e/test_driver.py`, `tests/e2e/test_pure_cdp.py`, `tests/compatibility/test_runtime_probe.py`, `.github/workflows/ci.yml`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create `tests/fixtures/generate.py`, with one function per case that uses `random.Random(seed)`. The `form_image` PNG uses geometric shapes only, such as N filled squares, so no system font is needed. The answer goes in `meta.json` in the `fixture-page` layout, and there is a `--case` CLI. Commit the generated PNG. Add `tests/unit/test_fixtures_deterministic.py`: regenerating in memory yields bytes identical to the committed PNG.
- Write four synthetic pages under `tests/fixtures/pages/adapter/`, with no external resources, no real-site text, logos or selectors, and no JS fetches beyond same-origin:
1. `form_image`: `<img>`, a labelled text input, and a submit button that POSTs to `/submit`, where `#result` shows `ok` on the correct answer; `?fail=1` always rejects.
2. `no_challenge`: plain content.
3. `iframe`: a same-origin `frame.html` iframe with name and title.
4. `redirect`: the `/redirect` endpoint.
- Create `tests/fixtures/server.py` with a pytest fixture `fixture_server`. It runs a `ThreadingHTTPServer` bound to `127.0.0.1:0` in a daemon thread, serves `tests/fixtures/pages/`, handles `POST /submit` by comparing against `meta.json`, and makes `/redirect` return a 302 to `http://localhost:<same port>/adapter/no_challenge/index.html`. The redirect target is a different loopback host, and both hosts pass the `tests/conftest.py` guard. The fixture yields `base_url`/`alt_base_url` and shuts down in teardown. Register it through `tests/e2e/conftest.py` (and the compat conftest if needed) with `pytest_plugins` or an import; do not add `tests/__init__.py`. Add `tests/unit/test_fixture_server.py`, which uses urllib on loopback for serving, submit ok/fail and the redirect Location host.
- Create `tests/e2e/conftest.py`, marking e2e modules with `pytestmark = pytest.mark.e2e`. Headless is forced on every OS:
- `SB(uc=True, headless=True)` / `SB(headless=True)` for SB().
- `Driver(headless=True)`.
- `sb_cdp.Chrome(url, headless=True)`, closed by the test as host.
- For the BaseCase subclass, an autouse fixture that monkeypatches `seleniumbase.config.sb_config.headless=True` before `setUp` (cite `pytest_plugin.py` L1732 and the `base_case.py` setUp read site, verified by reading upstream), restored by monkeypatch.

Browsers launch inside function-scoped tests or fixtures, so the autouse socket guard is active. Use one consolidated test per session type to bound runtime. Wait for conditions such as `#result` text, never fixed sleeps.
- E2E per session type (`test_sb_context.py` covers both UC and the UC→CDP switch through `adapter.switch_to_cdp()` with `allow_mode_switch=True` on a local URL; `test_basecase.py`; `test_driver.py`; `test_pure_cdp.py`). Against the fixture server, check:
- `snapshot()` (stripped URL, `127.0.0.1` domain, title, `dom.read` HTML summary, inputs, iframes on the iframe page);
- `crop('#challenge')` returning a valid PNG, checked with a Pillow decode in the test;
- `type_text` then `click` submit, leading to `#result == 'ok'`;
- the redirect page giving a snapshot domain of `localhost`;
- `mode` matching the expected `SessionMode`.

The adapter must never quit the session; the test owns teardown.
- Create `tests/compatibility/test_runtime_probe.py` (marked `compat`). For each of the four live headless session types, run `probe(target, mode)` and assert:
- every resolved candidate's `(owner, candidate)` is present in `static_report()` with `present == True`;
- each capability resolves to the first candidate that is static-present and valid for that mode;
- `dom.read`, `type.human`, `click.plain` and `screenshot.element` resolve for all four types;
- `captcha.auto` resolves in CDP and PURE_CDP.

Record any per-mode mismatch in the ledger, never by loosening an assert.
- Measure the total `verify.py` runtime on Windows locally, and keep the e2e plus compat additions within a reasonable bound (target under about 3 minutes). Record timings and any flakiness, with its root cause, in `.agents/memory/ledger.md` under `Design Choices (Phase 2)`. Do not add retries or skips, and do not change `addopts`.
- In `.github/workflows/ci.yml`, keep the existing SHA-pinned actions, `permissions: contents: read` and the trigger set. Add NO new third-party actions, because `ubuntu-latest` ships Google Chrome. Add a `run:` step before 'Run verification checks' that pre-fetches the driver outside pytest with `uv run --python ${{ matrix.python-version }} sbase get chromedriver`, and `uc_driver` too if upstream UC mode needs it (verify from upstream and cite). This is needed because SB's in-test download would be blocked by the socket guard. Raise `timeout-minutes` only if measured runtime requires it. If the implementer concludes that a new action or `xvfb` package is needed, STOP and report to the user instead of adding one. Use no `continue-on-error` and no `pull_request_target`.
- Add a `CHANGE_HISTORY.md` entry that cites the upstream files used: `sb_manager.py`, `driver_manager.py`, `sb_cdp.py`, `base_case.py`, `pytest_plugin.py`, `browser_launcher.py`.

**Acceptance Criteria:**
- Every fixture page is synthetic and self-contained, with no external URLs (grep for `http` in `tests/fixtures/pages` finds only none or relative references). `challenge.png` regenerates byte-identically.
- The fixture server binds only to `127.0.0.1`. The redirect goes to `localhost` on the same port. No test disables or bypasses the `tests/conftest.py` socket guard.
- E2E tests are marked `e2e` and pass headless for `SB()` (UC and the CDP switch), `BaseCase`, `Driver()` and `sb_cdp.Chrome()`. They cover snapshot, crop, type_text, click (`#result == 'ok'`), `dom.read`, the iframe, and redirect domain re-read.
- `tests/compatibility/test_runtime_probe.py` is marked `compat` and passes for all four session types, with live probe results consistent with `static_report()`.
- There are no `time.sleep` calls in tests, and no retries or skips were added. Default `addopts` is unchanged, and `scripts/verify.py` is unchanged or only extended.
- `ci.yml` adds no new `uses:` entries; every action remains pinned to a full 40-character SHA. It keeps `permissions: contents: read`, has no `continue-on-error`, and has no `pull_request_target`.
- The ledger records runtime measurements, any flakiness and the headless strategy for each session type.
- `uv run python scripts/verify.py` exits 0 locally, with real headless Chrome.
