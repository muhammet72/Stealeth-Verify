# stealth-verify — Roadmap Phase 1 (Core)

- **Planner Model:** `claude-opus-5-5`
- **Generated At:** `2026-12-22 11:27`
- **Global Verify Command:** `uv run python scripts/verify.py`

## Original Request

Create the phased plan for roadmap Phase 1 — Core ONLY (see the "Active phase" table in AGENTS.md). Do NOT renumber the roadmap. The loop's phases 1..5 are the five steps inside roadmap Phase 1.

Repository context:
- Branch `loop/phase-1` has been created from `loop/phase-0` (because `main` did not yet contain the Phase 0 checkpoint commits). First commit updated `AGENTS.md` Active phase line to `Phase 1 — Core`.
- Read these exact files with the Read tool:
  - `AGENTS.md`
  - `CLAUDE.md`
  - `docs/architecture.md`
  - `src/stealth_verify/contracts/AGENTS.md`
  - `src/stealth_verify/core/AGENTS.md`
  - `.importlinter`
  - `pyproject.toml`
  - `CHANGELOG.md`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `docs/decisions/0001-dom-read-capability.md`
  - `docs/decisions/0002-package-name.md`
  - `tests/conftest.py`

Strict scope:
- Roadmap Phase 1 scope ONLY: contracts, exceptions, config, policy, audit, budget, registry, orchestrator, and `StealthVerifier` public API.
- NO SeleniumBase adapter, NO Gemini provider, NO plugins (those are Phases 2 and 3).
- Nothing in Phase 1 imports `seleniumbase`, `google.genai`, `PIL`, or `httpx`.
- NO new dependencies. Everything needed is already in `pyproject.toml`.
- Do NOT change `docs/architecture.md`, `.github/`, `.importlinter`, or any `AGENTS.md`.
- Note on exceptions boundary (from Phase 0 ledger): `.importlinter` keeps `contracts` <- `core` <- outer layers literally. Phase 1 implements `core/exceptions.py` as requested below; do NOT touch `.importlinter` or `AGENTS.md`.

Mandatory opening of `architecture_summary`:
1. Start with the exact `## Review rubric` heading and items quoted verbatim from `AGENTS.md`.
2. Immediately after, list the ledger entries from Phase 0 that affect Phase 1 (`dom.read` proposal/ADR 0001, package name `stealth-verify`/`stealth_verify` ADR 0002, resolved dependency versions in `pyproject.toml`, Python 3.10 + ruff banned APIs & T20 + mypy strict on `stealth_verify.contracts.*`/`stealth_verify.core.*` + `.importlinter` 6 contracts + Windows `PYTHONPATH=src` gotcha + no `tests/__init__.py`).

Required structure — EXACTLY 5 phases (IDs 1..5), in this exact order (you may refine details, NOT scope):
1. **Contracts**
   - `src/stealth_verify/contracts/_compat.py`: `StrEnum` for Python 3.10. Define `class StrEnum(str, Enum):` directly — do NOT import `enum.StrEnum` even behind a `sys.version_info` guard because ruff `TID251` bans it.
   - `src/stealth_verify/contracts/models.py`: every model in the "Contracts" section of `docs/architecture.md`: `SessionMode`, `Status`, `ChallengeType`, `InputField`, `IframeInfo`, `PageSnapshot`, `FieldAnswer`, `VisionRequest`, `VisionResponse`, `Budget`, `VerificationResult`, `DebugArtifact`, `ChallengeHint`. All Pydantic models `frozen=True` with type annotations and `Field(description=...)` on every public field. Also note policy config models (`Policy`, `ExternalAIPolicy`, `DebugPolicy`): since `core` may only import `contracts` + stdlib, decide clearly whether they live as frozen Pydantic models in `contracts/models.py` (preferable for clean validation & serialization) or frozen stdlib dataclasses in `core/policy.py`, and record the choice and reason.
   - `src/stealth_verify/contracts/adapter.py`: `BrowserAdapter` protocol, `SessionMode` (canonical or re-exported cleanly), `Capability` enum with the dotted names from the capability table in `docs/architecture.md` (including `dom.read` per `docs/decisions/0001-dom-read-capability.md`).
   - `src/stealth_verify/contracts/plugin.py`: `BasePlugin`, `Detection`, `SolveContext`.
   - `src/stealth_verify/contracts/providers.py`: `VisionProvider`, `AudioProvider` protocols.
   - Tests in `tests/unit/contracts/`: frozen models (immutability), JSON-schema snapshot test (`model_json_schema()`) for backward compatibility, enum-values snapshot test.
   - `CHANGELOG.md` entry under "Public API".
2. **Exceptions and config**
   - `src/stealth_verify/core/exceptions.py`: `RetryableError`, `TerminalError`, `CapabilityMissingError` (subclass of `TerminalError`), `PolicyViolationError`, `BudgetExceededError` (under a common base such as `StealthVerifyError`), each carrying a stable `SV_` code, plus the `SV_` error code table (mapping code -> mapped `Status` / category) and a test proving all codes are unique, start with `SV_`, and map to the right `Status`.
   - `src/stealth_verify/config.py`: `Settings` using `pydantic-settings` with `SV_` env prefix, Gemini API key as `SecretStr | None`, model names (primary/fallback) read only from config (never hard-coded).
   - Tests: `tests/unit/core/test_exceptions.py` and `tests/unit/test_config.py` proving secret key never appears in `repr`, `str`, or JSON dumps (`model_dump_json()` and `model_dump()`).
3. **Policy, budget, redaction**
   - `src/stealth_verify/core/policy.py`: default-deny `PolicyEngine` (empty allowlist allows nothing; exact hosts and `*.` patterns; per-plugin permission; external AI permission; `allow_mode_switch`; detection always allowed, solving requires explicit permission; re-evaluated on every snapshot / redirect; never loosened by any setting, flag, or env var).
   - `src/stealth_verify/core/budget.py`: counters for attempts, total time, and Vision calls, with an injected clock (no `time.sleep`, no hard-coded wall clock in tests).
   - `src/stealth_verify/core/redaction.py`: URL query stripping, answer hashing (never logs raw answer), and mask regions as data (NO PIL pixel masking — that stays in the adapter in Phase 2).
   - Tests in `tests/unit/core/` covering every policy rule in `src/stealth_verify/core/AGENTS.md`, including a test proving no setting or env var loosens the default, plus budget and redaction unit tests.
4. **Audit and registry**
   - `src/stealth_verify/core/audit.py`: JSONL audit record with every field from `docs/architecture.md` (timestamp, `audit_id`, domain, plugin, policy decision and reason, status, attempt count, Vision call count, model name, SeleniumBase version, session mode; answers only as hashes, no images); pluggable sinks for file, stdlib `logging`, and callback.
   - `src/stealth_verify/core/registry.py`: priority-ordered plugin registry, `importlib.metadata.entry_points(group="stealth_verify.plugins")` discovery, default-deny: only third-party plugin names explicitly listed in `enabled_plugins` load.
   - Tests in `tests/unit/core/` with fake plugins, sinks, and monkeypatched entry points.
5. **Orchestrator and public API**
   - `src/stealth_verify/core/orchestrator.py`: the Snapshot → Detect → Capability → Policy → Solve → Verify → Retry loop; exponential backoff via an injected sleep callable; attempt number passed in `SolveContext` (for fallback model in Phase 3); verify always runs on a fresh snapshot; audit record written in `finally`; never raises except `TypeError` for programming errors.
   - `src/stealth_verify/__init__.py`: `StealthVerifier` (immutable after construction, no global mutable state; in Phase 1 `verify()` accepts a `BrowserAdapter`, leaving a clean typed seam for wrapping a raw `sb` object in Phase 2 with NO `seleniumbase` import). Export public API (`StealthVerifier`, `VerificationResult`, `Status`, `ChallengeType`, etc.).
   - `tests/conftest.py`: add `FakeBrowserAdapter`, `FakeVisionProvider`, and fake plugin helpers (keep existing `block_outbound_network` and `--update-snapshot` intact; do NOT create `tests/__init__.py`).
   - Tests: one clearly named test per orchestrator invariant in `src/stealth_verify/core/AGENTS.md` (all 7 tests), plus tests that `verify()` never raises except `TypeError` and that the audit record is written on every exit path.

Verification command:
- Set `global_verify_cmd` to `"uv run python scripts/verify.py"`.
- Set EVERY phase's `verify_cmd` to `"uv run python scripts/verify.py"`.

Design choice logging:
- Instruct writers to log every design choice made where docs are silent (with reason) in `.agents/memory/ledger.md` under a `Design Choices (Phase 1)` note.
- No new dependencies in `tech_stack` (list existing dependencies from `pyproject.toml` only).
- Remind writers: `ruff` enforces `T20` (no `print` outside `scripts/`), banned Python 3.11+ APIs (`enum.StrEnum`, `typing.Self`, `typing.override`, `tomllib`), `mypy` strict on `stealth_verify.contracts.*` and `stealth_verify.core.*`, and Windows editable-install needs `PYTHONPATH=src` if running `pytest` directly (already handled by `scripts/verify.py`).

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

### Phase 0 ledger entries that affect Phase 1
- **`dom.read` (ADR 0001, Proposed):** the priority chain is pending user approval and is NOT wired until Phase 2. Phase 1 only adds `Capability.DOM_READ = "dom.read"` to the contracts enum. `mode.cdp` is in the adapter's doctor table but not in the architecture capability table, so it is NOT added to the enum now. Enum values may be added later but never removed.
- **Package name (ADR 0002, Accepted):** the distribution is `stealth-verify` and the import package is `stealth_verify`. Re-check PyPI before v0.1.0 (Phase 4).
- **Resolved dependency versions (unchanged, NO new deps):** seleniumbase 4.60.4, google-genai 2.33.0, pillow 12.3.0, pydantic 2.14.4, pydantic-settings 2.15.0, httpx 0.29.0, typing-extensions 4.16.0. Dev: pytest 8.4.2, pytest-cov 7.1.0, ruff 0.17.8, mypy 2.5.0, import-linter 2.15. uv.lock forks on 3.11+ (newer majors), so code must run on both.
- **Toolchain constraints:** Python 3.10 target (`.python-version` 3.10, CPython 3.10.22). ruff selects `E,F,W,I,UP,B,T20,TID`. `T20` means no `print` outside `scripts/` (tests use `sys.stdout.write` or logging). `banned-api` covers `enum.StrEnum`, `typing.Self`, `typing.override` and `tomllib` (use `typing_extensions`). Never import `enum.StrEnum`, even behind a `sys.version_info` guard. mypy runs `strict = true` for `stealth_verify.contracts.*` and `stealth_verify.core.*`, with `files=["src"]`. The only `ignore_missing_imports` is for `seleniumbase.*`.
- **`.importlinter`:** 6 contracts: 5 forbidden ones (contracts, core, adapters, providers, plugins) and 1 independence contract (adapters/providers/plugins). `google` is forbidden as a top-level package. Do NOT edit it.
- **Exceptions boundary (still OPEN):** `.importlinter` keeps `contracts` <- `core` <- outer layers literally. Phase 1 puts the hierarchy and the `SV_` table in `core/exceptions.py` as instructed. Plugins, adapters and providers cannot import them yet. Carry this as an open question to the Phase 1 → 2 gate. Do NOT work around it by editing `.importlinter` or any `AGENTS.md`.
- **Windows gotcha:** on cp1254 the editable-install `.pth` fails because the path contains `Masaüstü`. `scripts/verify.py` prepends `src/` to `PYTHONPATH`. Running `pytest` directly needs `PYTHONPATH=src` (or `PYTHONUTF8=1`).
- **Test layout:** there is no `tests/__init__.py`, and none may be created. `from conftest import ...` relies on `tests/` being on `sys.path`. `tests/unit/__init__.py` and `tests/unit/adapters/__init__.py` exist, so new `tests/unit/contracts/` and `tests/unit/core/` get an `__init__.py` for consistency. `addopts = '--strict-markers -m "not canary and not live"'`. The autouse `block_outbound_network` and `--update-snapshot` / `update_snapshot` in `tests/conftest.py` must stay intact.

### Phase 1 design (contracts <- core <- public API; no seleniumbase / google / PIL / httpx anywhere in Phase 1)
- **contracts** (stdlib + pydantic + typing_extensions only):
  - `_compat.StrEnum(str, Enum)` with `__str__` and `__format__` returning the value, so output is identical on 3.10–3.13.
  - `models.py` holds every architecture model. `SessionMode` is canonical here and re-exported by `adapter.py`.
  - The policy config models (`Policy`, `ExternalAIPolicy`, `DebugPolicy`) are frozen Pydantic models in `contracts/models.py`. **Decision and reason:** they are part of the public constructor API (`StealthVerifier(policy=Policy(...))`). They need declarative validation (rejecting allow-all wildcard patterns), and the audit needs JSON serialization. `core` may import `contracts` but not pydantic directly, so the data lives in contracts and the logic lives in `core/policy.py`.
  - `adapter.py` has the `BrowserAdapter` Protocol (`runtime_checkable`, because `verify()` must raise `TypeError` on a non-adapter) and the `Capability` StrEnum with dotted values.
  - `plugin.py` has `BasePlugin` (ABC with ClassVars) and `Detection` (frozen Pydantic). `SolveContext` is a frozen stdlib dataclass because it carries protocol objects (adapter, provider).
  - `providers.py` has the `VisionProvider` and `AudioProvider` Protocols.
- **core** (contracts + stdlib only; NO direct pydantic / pydantic_settings / stealth_verify.config import, enforced by a new AST test):
  - `exceptions.py`: `StealthVerifyError` base carrying `code`, with subclasses `RetryableError`, `TerminalError`, `CapabilityMissingError(TerminalError)`, `PolicyViolationError` and `BudgetExceededError`. `ERROR_CODES` maps each code to `(Status, exception class)`.
  - `policy.py`: `PolicyEngine` (default-deny) and a `PolicyDecision` dataclass.
  - `budget.py`: `BudgetTracker` with an injected clock.
  - `redaction.py`: query/fragment/userinfo stripping, sha256 answer hashing, and a `MaskRegion` dataclass (data only, no PIL).
  - `audit.py`: an `AuditRecord` frozen dataclass written as JSONL, plus File, Logging and Callback sinks.
  - `registry.py`: priority-ordered plugins. Entry-point discovery is filtered by `enabled_plugins` before `.load()` is called.
  - `orchestrator.py`: the Snapshot → Detect → Capability → Policy → Solve → Verify(fresh snapshot) → Retry loop. It injects clock and sleep, wraps the VisionProvider in a budget-counting proxy, and writes the audit record in `finally`.
- **public:**
  - `stealth_verify/config.py`: `Settings(BaseSettings)` with env prefix `SV_`, frozen, and no `env_file` (never reads `.env`). The Gemini key is `SecretStr | None`. Model names are `str | None` with no hard-coded defaults. It also holds `enabled_plugins`, a `Budget` and the backoff settings.
  - `stealth_verify/verifier.py`: `StealthVerifier`, immutable after construction. `verify(adapter: BrowserAdapter, hint=None)` is the typed seam for Phase 2's raw-`sb` wrapping.
  - `stealth_verify/__init__.py`: re-exports the public API with `__all__` and keeps the module docstring.
  - Internal modules never import from the root `stealth_verify` namespace, which avoids import cycles.
- **Writers' standing instructions:**
  - (a) Log every design choice the docs are silent on, with its reason, in `.agents/memory/ledger.md` under a `Design Choices (Phase 1)` note.
  - (b) Add public API changes to `CHANGELOG.md` under `### Public API`.
  - (c) Never touch `docs/architecture.md`, `.github/`, `.importlinter`, any `AGENTS.md`, `scripts/verify.py` (it only grows; Phase 1 adds no checks), `tests/compatibility/sb_api_snapshot.json`, or `.env`.
  - (d) Use no real time: inject clock and sleep in tests.
  - (e) Never log URLs with queries, answers, images or secrets. Use `logging` only.
  - (f) Every behavior gets a test. mypy strict must stay clean on contracts and core.
  - (g) Never add a flag, env var or parameter that loosens the policy.

## Tech Stack

- Python >=3.10 (CPython 3.10.22 via uv 0.14.0; CI matrix 3.10–3.13)
- pydantic>=2,<3 (2.14.4) — contracts models only
- pydantic-settings>=2.15 (2.15.0) — stealth_verify/config.py only
- typing-extensions>=4.16 (4.16.0)
- stdlib: enum, dataclasses, typing, abc, importlib.metadata, hashlib, urllib.parse, json, logging, uuid, threading, time
- pytest 8.4.2 + pytest-cov 7.1.0 (dev group)
- ruff 0.17.8 (E,F,W,I,UP,B,T20,TID + banned-api)
- mypy 2.5.0 (strict on stealth_verify.contracts.* and stealth_verify.core.*)
- import-linter 2.15 (.importlinter, 6 contracts, unchanged)
- uv + hatchling (existing build)
- seleniumbase 4.60.4, google-genai 2.33.0, pillow 12.3.0, httpx 0.29.0 — existing deps, NOT imported anywhere in Phase 1

## Phases

### - [x] Faz 1: Contracts

**Goal:** Define the stable public contract surface in `stealth_verify.contracts`: the Python 3.10 `StrEnum`, every frozen Pydantic model from the architecture "Contracts" section, the policy config models, the `BrowserAdapter` / `VisionProvider` / `AudioProvider` protocols, the `Capability` enum, and `BasePlugin` / `Detection` / `SolveContext`. The JSON-schema and enum-value snapshot tests guard backward compatibility.

**Files to touch:** `src/stealth_verify/contracts/_compat.py`, `src/stealth_verify/contracts/models.py`, `src/stealth_verify/contracts/adapter.py`, `src/stealth_verify/contracts/plugin.py`, `src/stealth_verify/contracts/providers.py`, `src/stealth_verify/contracts/__init__.py`, `tests/unit/contracts/__init__.py`, `tests/unit/contracts/test_compat.py`, `tests/unit/contracts/test_models.py`, `tests/unit/contracts/test_protocols.py`, `tests/unit/contracts/test_schema_snapshot.py`, `tests/unit/contracts/snapshots/model_schemas.json`, `tests/unit/contracts/snapshots/enum_values.json`, `CHANGELOG.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- `_compat.py`: define `class StrEnum(str, Enum)` directly. Do NOT import `enum.StrEnum`, not even behind `sys.version_info`, because ruff TID251 bans it. Override `__str__` to return `self.value` and `__format__` to return `format(str(self.value), spec)`, so `str()`, f-strings and `json.dumps` give the raw value on 3.10–3.13.
- `models.py` enums (StrEnum):
- `SessionMode`: `webdriver`, `uc`, `cdp`, `pure_cdp`. Canonical definition lives here.
- `Status`: `not_detected`, `solved`, `failed`, `blocked`, `unsupported`, `budget_exceeded`.
- `ChallengeType`: `none` (nothing detected), `unknown`, `turnstile`, `visual_qa`. The deferred grid, slider and audio values are added later; values are never removed.
Record the `ChallengeType` value choice in the ledger.
- `models.py` frozen Pydantic v2 models: use `model_config = ConfigDict(frozen=True, extra="forbid")` and put `Field(description=...)` on EVERY field.
- `InputField`
- `IframeInfo`: `selector`, `name`, `src_domain` (host only, never a full URL), `title`.
- `PageSnapshot`: a validator strips query, fragment and userinfo from `url`, lowercases `domain`, and requires `domain` to equal the URL hostname (empty when there is no host). This blocks a policy bypass through inconsistent data.
- `FieldAnswer`: `confidence` is `ge=0, le=1`; `value` and `parts` are `repr=False`.
- `VisionRequest`: `image` is `repr=False`; each `context_text` item is at most 200 characters, enforced by a validator.
- `VisionResponse`
- `Budget`: `max_attempts` `ge=1` (default 3), `max_total_seconds` `gt=0` (default 60.0), `max_vision_calls` `ge=0` (default 4).
- `VerificationResult`: fields exactly as in the architecture. `session_mode` is `SessionMode | None`, where None means the adapter mode could not be read; log this choice. `debug_artifacts` defaults to None and is `repr=False`.
- `DebugArtifact`: `screenshot_png: bytes | None` (`repr=False`), `size_bytes`, `redacted`.
- `ChallengeHint`: `image_selector`, `input_selectors: tuple[str, ...]`, `submit_selector`, `challenge_type: ChallengeType | None`.
Use tuples for sequence fields so instances are truly immutable.
- `models.py` policy config models (frozen Pydantic). Log the decision and its reason in the ledger: public constructor API, declarative validation, JSON for audit; `core` may not import pydantic directly.
- `ExternalAIPolicy`: `enabled=False`, `provider: str | None = None`, `send: Literal['crop_only'] = 'crop_only'`.
- `DebugPolicy`: `enabled=False`, `max_bytes=200_000`, `redact=True`.
- `Policy`: `allowed_domains: tuple[str, ...] = ()`, `plugins: dict[str, bool] = {}`, `external_ai = ExternalAIPolicy()`, `debug_artifacts = DebugPolicy()`, `allow_mode_switch = False`, `answer_format: dict[str, str] = {}`.
A field validator on `allowed_domains`:
- normalizes entries: lowercase, strip whitespace and a trailing dot;
- REJECTS `''`, `'*'`, `'*.*'`, any `*` that is not a single leading `*.` label, and `*.` followed by a single label (for example `*.com`), so no allow-all pattern can be expressed.
- `adapter.py`:
- Re-export `SessionMode` from `models`.
- Define `Capability(StrEnum)`: `CAPTCHA_AUTO='captcha.auto'`, `CAPTCHA_GUI_CLICK='captcha.gui_click'`, `CAPTCHA_GUI_KEYBOARD='captcha.gui_keyboard'`, `TYPE_HUMAN='type.human'`, `CLICK_PHYSICAL='click.physical'`, `CLICK_PLAIN='click.plain'`, `SCREENSHOT_ELEMENT='screenshot.element'`, `DOM_READ='dom.read'` (per ADR 0001; the chain itself is not wired).
- Define `@runtime_checkable class BrowserAdapter(Protocol)` with the `mode` and `sb_version` properties and the `capabilities()`, `snapshot()`, `crop()`, `type_text()`, `click()` and `run(cap)` methods, exactly as in the architecture. The docstring explains that `runtime_checkable` is needed for the `TypeError` check in `verify()`.
- `plugin.py`:
- `Detection`: frozen Pydantic with `plugin`, `challenge_type`, `confidence` (0..1), `image_selector`, `iframe_selector`, `inputs: tuple[InputField, ...]` and `submit_selector`, all with descriptions.
- `SolveContext`: `@dataclass(frozen=True)` with `adapter: BrowserAdapter`, `snapshot: PageSnapshot`, `attempt: int` (1-based, the Phase 3 fallback-model seam), `hint: ChallengeHint | None`, `vision: VisionProvider | None`, `audio: AudioProvider | None`, `answer_format: str | None` and `allow_mode_switch: bool`. The docstring says why it is a dataclass: it holds protocol objects.
- `BasePlugin(ABC)`: ClassVars `name`, `challenge_type`, `priority` and `requires: frozenset[Capability]`, plus `sends_to_external_ai = False`, and the abstract `detect`, `solve` and `verify` signatures from the architecture. No business logic.
- `providers.py`: `VisionProvider(Protocol)` with `analyze(req: VisionRequest) -> VisionResponse`, and `AudioProvider(Protocol)` with `transcribe(audio: bytes, mime: str) -> str` (minimal; the audio plugin is deferred to Phase 5).
- `contracts/__init__.py`: keep a non-empty docstring and re-export the public names with `__all__`.
- Tests in `tests/unit/contracts/` (create `__init__.py`):
- `test_compat.py`: `str`, `format`, f-string and json output of a StrEnum member is its value; a member equals its string value.
- `test_models.py`: every model rejects attribute assignment (`ValidationError` or `TypeError` on frozen models); field constraints hold (confidence range, context_text length, Budget bounds); PageSnapshot strips the URL query, fragment and userinfo and rejects a domain/host mismatch; `repr(FieldAnswer)` and `repr(VisionRequest)` do not contain the answer value or the image bytes; Policy defaults are deny-all and allow-all patterns are rejected; an AST/introspection test checks that every field of every contracts model has a non-empty description.
- `test_protocols.py`: a minimal fake class satisfies `isinstance(x, BrowserAdapter)`; `None` and `object()` do not; `BasePlugin` cannot be instantiated without its abstract methods.
- `test_schema_snapshot.py`: compare `model_json_schema()` of every contracts Pydantic model against `snapshots/model_schemas.json`, and the values of `Status`, `ChallengeType`, `SessionMode` and `Capability` against `snapshots/enum_values.json`. Use sorted keys, indent 2 and a trailing newline. On mismatch, FAIL (never skip) and list removed properties, newly required fields and removed enum values first. Write the files only when the existing `update_snapshot` fixture is true; generate them with `uv run pytest tests/unit/contracts --update-snapshot`, scoped so `sb_api_snapshot.json` is never regenerated. A missing snapshot file fails with instructions.
- Add a `CHANGELOG.md` entry under `### Public API` for the new contracts models, enums and protocols. Add a ledger entry with `Design Choices (Phase 1)` items: ChallengeType values, Policy models in contracts, SolveContext as a dataclass, `session_mode` Optional, PageSnapshot URL/domain validator, runtime_checkable BrowserAdapter, `mode.cdp` excluded from Capability.

**Acceptance Criteria:**
- Nothing under `src/stealth_verify/contracts/` imports anything other than stdlib, `pydantic` and `typing_extensions`. `lint-imports` passes all 6 contracts unchanged.
- No `enum.StrEnum`, `typing.Self`, `typing.override`, `tomllib`, `except*` or PEP 695 syntax. ruff passes, and `mypy src` (strict on contracts) passes.
- Every model listed in `docs/architecture.md` Contracts, plus `IframeInfo`, `DebugArtifact`, `ChallengeHint`, `Policy`, `ExternalAIPolicy`, `DebugPolicy` and `Detection`, exists, is frozen and has a description on every field (enforced by a test).
- `Capability` contains exactly the 8 dotted values from the architecture capability table, including `dom.read`.
- `Policy()` is deny-all by default, and `'*'` or similar allow-all patterns raise a validation error.
- The schema and enum snapshot JSON files are committed. The snapshot test fails (does not skip) when they are missing or differ.
- `tests/compatibility/sb_api_snapshot.json`, `.importlinter`, `docs/architecture.md`, `.github/`, `scripts/verify.py` and every `AGENTS.md` are untouched.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 2: Exceptions and config

**Goal:** Add the `core/exceptions.py` hierarchy with stable `SV_` codes and a code table that maps each code to a `Status`. Add a `Settings` class (pydantic-settings, `SV_` env prefix) whose Gemini API key is a `SecretStr` that never leaks through repr, str or dumps. Add a static layering test that keeps core free of pydantic and config imports.

**Files to touch:** `src/stealth_verify/core/exceptions.py`, `src/stealth_verify/config.py`, `tests/unit/core/__init__.py`, `tests/unit/core/test_exceptions.py`, `tests/unit/test_config.py`, `tests/unit/test_layering.py`, `CHANGELOG.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- `core/exceptions.py`: define `StealthVerifyError(Exception)` with a ClassVar `default_code: str` and `__init__(self, message: str = '', *, code: str | None = None)`. The instance attribute `code` must be in `ERROR_CODES`, and its registered exception class must be this class or a base of it; otherwise raise `ValueError`. The message must never be used for control flow.
- Define the subclasses: `RetryableError` (default `SV_RETRYABLE`), `TerminalError` (default `SV_TERMINAL`), `CapabilityMissingError(TerminalError)` (default `SV_CAP_MISSING`), `PolicyViolationError(StealthVerifyError)` (default `SV_POLICY_DOMAIN`) and `BudgetExceededError(StealthVerifyError)` (default `SV_BUDGET_TIME`).
- Define `ERROR_CODES: Mapping[str, ErrorCodeInfo]`, built from a private dict and exposed as `types.MappingProxyType`, so there is no mutable module state. `ErrorCodeInfo` is a frozen dataclass with `status: Status`, `exception: type[StealthVerifyError]` and `description: str`. Codes:
- → `FAILED` (Retryable): `SV_RETRYABLE`, `SV_TIMEOUT`, `SV_VERIFY_FAILED`, `SV_VISION_LOW_CONFIDENCE`, `SV_VISION_UPSTREAM`.
- → `FAILED` (Terminal): `SV_TERMINAL`, `SV_CONFIG_INVALID`, `SV_EXTRA_MISSING`, `SV_SESSION_BUSY`, `SV_VISION_REQUEST`, `SV_INTERNAL`.
- → `UNSUPPORTED`: `SV_CAP_MISSING`.
- → `BLOCKED`: `SV_POLICY_DOMAIN`, `SV_POLICY_PLUGIN`, `SV_POLICY_EXTERNAL_AI`, `SV_POLICY_MODE_SWITCH`.
- → `BUDGET_EXCEEDED`: `SV_BUDGET_TIME`, `SV_BUDGET_VISION`.
Add a helper `status_for(code: str) -> Status`. Put the code table in the module docstring too.
- `tests/unit/core/test_exceptions.py` (create `tests/unit/core/__init__.py`):
- all codes are unique and match `^SV_[A-Z0-9_]+$`;
- the full code set equals a hard-coded expected set, so adding a code forces a test update;
- each class's `default_code` maps to the expected Status (Retryable→FAILED, Terminal→FAILED, CapabilityMissing→UNSUPPORTED, PolicyViolation→BLOCKED, BudgetExceeded→BUDGET_EXCEEDED);
- `CapabilityMissingError` is a `TerminalError`;
- an unknown code, or a code belonging to another category (for example `PolicyViolationError(code='SV_BUDGET_TIME')`), raises `ValueError`;
- `status_for` covers every code.
- `src/stealth_verify/config.py`: `class Settings(BaseSettings)` with `model_config = SettingsConfigDict(env_prefix='SV_', frozen=True)` and NO `env_file`/`secrets_dir`, so it never reads `.env`. Fields, each with `Field(description=...)`:
- `gemini_api_key: SecretStr | None = None`
- `vision_model_primary: str | None = None` and `vision_model_fallback: str | None = None`, with no hard-coded model names (chosen in Phase 3)
- `enabled_plugins: tuple[str, ...] = ()`
- `budget: Budget = Budget()`
- `backoff_base_seconds: float = 0.5` (`ge=0`) and `backoff_max_seconds: float = 8.0` (`ge=0`)
Settings has NO policy fields. Record in the ledger why `enabled_plugins` only controls loading, never solving permission.
- `tests/unit/test_config.py`:
- use `monkeypatch.delenv(..., raising=False)` for every `SV_*` var first, so a developer's real env never affects or appears in a test;
- set a dummy key such as `'sv-test-dummy-key'` via `monkeypatch.setenv('SV_GEMINI_API_KEY', ...)` and also via a constructor kwarg;
- assert the dummy value does not appear in `repr(settings)`, `str(settings)`, `settings.model_dump_json()`, `json.dumps(settings.model_dump(mode='json'))` or `str(settings.model_dump())`;
- assert `get_secret_value()` returns it;
- model names come only from env or kwargs and default to None;
- Settings is frozen;
- a `.env` file written in `tmp_path` (with `monkeypatch.chdir`) is NOT read;
- `enabled_plugins` parses from JSON env.
- `tests/unit/test_layering.py`: an AST scan of `src/stealth_verify/core/**/*.py` asserts there is no import of `pydantic`, `pydantic_settings`, `stealth_verify.config`, `stealth_verify.verifier`, `seleniumbase`, `google`, `PIL` or `httpx`; and of `src/stealth_verify/contracts/**/*.py` asserts there is no import of `pydantic_settings`, `stealth_verify.config` or `stealth_verify.core`. This complements `.importlinter`, which is not modified.
- Add a `CHANGELOG.md` `### Public API` entry for the exception classes, the `SV_` codes and `Settings`. Add ledger `Design Choices (Phase 1)` entries for the code list, the category validation, the Settings field set and env_file=None, and the still-open exceptions boundary for outer layers.

**Acceptance Criteria:**
- Every exception exposes a stable `code` that starts with `SV_` and is in `ERROR_CODES`. Tests prove the codes are unique, the format is right, the code set is exact and the Status mapping is correct.
- `core/exceptions.py` imports only stdlib and `stealth_verify.contracts`, and passes mypy strict.
- The Gemini key never appears in the repr, str, `model_dump()` or `model_dump_json()` of Settings (tested with a dummy value only). Settings does not read `.env`.
- No model name is hard-coded anywhere in `src/`.
- The layering AST test passes. `.importlinter` and every `AGENTS.md` are unchanged.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 3: Policy, budget, redaction

**Goal:** Implement the default-deny `PolicyEngine`, the injected-clock `BudgetTracker`, and the pure redaction helpers. Each policy invariant in `core/AGENTS.md` gets its own unit test, including a test proving that no setting, flag or environment variable loosens the default.

**Files to touch:** `src/stealth_verify/core/policy.py`, `src/stealth_verify/core/budget.py`, `src/stealth_verify/core/redaction.py`, `tests/unit/core/test_policy.py`, `tests/unit/core/test_budget.py`, `tests/unit/core/test_redaction.py`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- `core/policy.py`:
- `PolicyDecision`: `@dataclass(frozen=True)` with `allowed: bool`, `code: str | None` and `reason: str`. The reason names the domain or plugin only, never a URL.
- `PolicyEngine.__init__(self, policy: Policy)` has no other parameters (no bypass or allow-all argument). It copies the allowlist into a `frozenset` and the plugin permissions into a `MappingProxyType`, so mutating the caller's dict after construction changes nothing.
- `may_detect() -> bool` always returns True.
- `domain_allowed(domain: str) -> bool`: match is exact after normalization (lowercase, strip trailing dot and port). `*.example.com` matches `a.example.com` and `a.b.example.com` but NOT `example.com` (log this choice). An empty domain is denied.
- `evaluate_solve(snapshot: PageSnapshot, plugin: BasePlugin) -> PolicyDecision` checks, in order: domain → `SV_POLICY_DOMAIN`, plugin permission (`policy.plugins.get(name) is True`) → `SV_POLICY_PLUGIN`, and `plugin.sends_to_external_ai and not external_ai.enabled` → `SV_POLICY_EXTERNAL_AI`.
- `require_solve(...)` raises `PolicyViolationError` with the decision's code.
- `mode_switch_decision() -> PolicyDecision` returns `SV_POLICY_MODE_SWITCH` unless `allow_mode_switch`.
- `answer_format_for(domain) -> str | None`.
- No module-level mutable state.
- `core/budget.py`: `BudgetTracker(budget: Budget, clock: Callable[[], float])` is a per-call object; document that it is never shared. It records the start time at construction. It exposes `elapsed()`, `remaining_seconds()`, `attempts`, `vision_calls`, `record_attempt()`, `attempts_left() -> bool` and `check_time()`, which raises `BudgetExceededError(code='SV_BUDGET_TIME')` once elapsed reaches or passes `max_total_seconds`. `record_vision_call()` raises `BudgetExceededError(code='SV_BUDGET_VISION')` BEFORE a call that would exceed `max_vision_calls`. `fits(delay: float) -> bool` is used for backoff. It never calls `time.sleep`.
- `core/redaction.py`, pure functions only:
- `strip_query(url: str) -> str` removes query, fragment and userinfo and keeps scheme, host, port and path.
- `hash_answer(value: str) -> str` returns `'sha256:' + hexdigest`, so the raw value is never returned or logged.
- `MaskRegion` is a frozen dataclass with `x`, `y`, `width` and `height`; it validates non-negative values.
- `clamp_regions(regions, image_width, image_height) -> tuple[MaskRegion, ...]` clips regions to the bounds and drops empty ones. It is data only: no PIL, no pixel work (that is Phase 2 adapter work).
- `sanitize_text(text: str, max_len: int) -> str` strips control and invisible (Cf) characters and truncates.
- `tests/unit/core/test_policy.py`, one clearly named test per rule:
- `test_empty_allowlist_allows_no_domain`
- `test_exact_host_match`
- `test_wildcard_matches_subdomains_not_apex`
- `test_matching_is_case_and_trailing_dot_insensitive`
- `test_detection_always_allowed`
- `test_solving_requires_explicit_plugin_permission` (missing or False → denied)
- `test_external_ai_plugin_denied_when_external_ai_disabled`
- `test_domain_reevaluated_per_snapshot_redirect` (same engine, allowed snapshot, then redirected snapshot → denied)
- `test_mode_switch_denied_by_default`
- `test_caller_mutation_after_construction_does_not_loosen`
- `test_no_setting_or_env_var_loosens_default`: monkeypatch many plausible env vars (`SV_ALLOWED_DOMAINS='*'`, `SV_POLICY`, `SV_ALLOW_ALL=1`, `SV_DEBUG=1`, `SV_ALLOW_MODE_SWITCH=1`, `SV_EXTERNAL_AI__ENABLED=1`); assert `Policy()` is still deny-all; assert a `PolicyEngine(Policy())` with `Settings()` loaded still denies; assert `PolicyEngine.__init__` has exactly the parameters `self` and `policy`; assert `Settings.model_fields` contains no policy-related field names.
- `test_require_solve_raises_policy_violation_with_code`
- `tests/unit/core/test_budget.py`: use a `FakeClock` class local to the test that advances manually (no `time.sleep`, no wall clock). Cover:
- time exceeded raises `SV_BUDGET_TIME`;
- the Vision limit raises `SV_BUDGET_VISION` before the over-limit call;
- with `max_vision_calls=0`, any call raises;
- attempt counting and `attempts_left`;
- `fits(delay)`;
- `remaining_seconds` never goes negative.
- `tests/unit/core/test_redaction.py`:
- `strip_query` removes the query, fragment and `user:pass@`;
- `hash_answer` is deterministic, prefixed, and does not contain the input;
- `clamp_regions` clips and drops regions;
- `MaskRegion` rejects negative values;
- `sanitize_text` removes zero-width and control characters and truncates.
- Add ledger `Design Choices (Phase 1)` entries: wildcard apex semantics, port stripping, the order of policy checks, `hash_answer` being unsalted sha256 (with reason), `MaskRegion` being data only, and BudgetTracker being per-call.

**Acceptance Criteria:**
- `PolicyEngine` denies everything by default and has no parameter, env var or flag that loosens it. Every policy invariant in `src/stealth_verify/core/AGENTS.md` has a named passing test.
- Budget tests use only an injected clock. There is no `time.sleep` or real wall-clock dependency in `tests/unit/core/`.
- The redaction helpers are pure and import no PIL or third-party modules.
- `core/policy.py`, `core/budget.py` and `core/redaction.py` import only stdlib and `stealth_verify.contracts` / `stealth_verify.core`. mypy strict, ruff, lint-imports and the layering test pass.
- `uv run python scripts/verify.py` exits 0.

### - [ ] Faz 4: Audit and registry

**Goal:** Implement the JSONL audit record with every architecture field (answers stored as hashes only, no images) and pluggable file, logging and callback sinks. Implement the priority-ordered plugin registry with default-deny entry-point discovery: a third-party plugin loads only if its name is in `enabled_plugins`, and it is checked before `.load()` runs.

**Files to touch:** `src/stealth_verify/core/audit.py`, `src/stealth_verify/core/registry.py`, `tests/unit/core/test_audit.py`, `tests/unit/core/test_registry.py`, `CHANGELOG.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- `core/audit.py`: `AuditRecord` is a `@dataclass(frozen=True)` with these fields:
- `timestamp` (ISO 8601 UTC string)
- `audit_id`
- `domain` (host only)
- `plugin: str | None`
- `policy_decision: Literal['allowed', 'denied', 'not_evaluated']` and `policy_reason: str | None`
- `status: Status` and `error_code: str | None`
- `attempts: int` and `vision_calls: int`
- `model: str | None`
- `sb_version: str`
- `session_mode: SessionMode | None`
- `answer_hashes: tuple[str, ...]`
- `ambiguous_plugins: tuple[str, ...]`
No image, answer, cookie or full-URL field. `to_json()` returns one line: `json.dumps(asdict-with-enum-values, sort_keys=True, separators=(',', ':'), ensure_ascii=False)`.
- Sinks: an `AuditSink(Protocol)` with `write(record: AuditRecord) -> None`.
- `FileAuditSink(path)` appends `to_json() + '\n'` in UTF-8, guarded by a per-instance `threading.Lock`. It creates parent dirs only if asked: `mkdir_parents=False` by default.
- `LoggingAuditSink(logger_name='stealth_verify.audit', level=logging.INFO)` logs the JSON line.
- `CallbackAuditSink(fn)` calls `fn(record)`.
Add `write_all(sinks, record)`: it calls each sink and catches `Exception` per sink, logging only the sink class name and the exception type (never record contents). One failing sink never stops the others or raises.
- `core/registry.py`: `PluginRegistry(builtin: Iterable[BasePlugin] = (), *, enabled_plugins: Iterable[str] = (), entry_points_fn: Callable[[], Iterable[EntryPointLike]] | None = None)`. The default `entry_points_fn` is `lambda: importlib.metadata.entry_points(group='stealth_verify.plugins')` (the `group=` kwarg exists on 3.10+). `EntryPointLike` is a Protocol with `name` and `load()`.
Rules:
- Validate built-ins: non-empty `name`, `requires` is a frozenset of `Capability`, and there are no duplicate names (else `ValueError`, a construction-time programming error).
- Filter entry points by `ep.name in enabled_plugins` BEFORE calling `ep.load()`, so code that is not enabled is never imported.
- After load, the object must be a `BasePlugin` subclass whose `name == ep.name`. It is instantiated with no args.
- Load errors, type mismatches and name mismatches are skipped with a `logging.warning` that names only the entry point.
- A third-party plugin whose name collides with a built-in is skipped, so the built-in wins.
- `ordered() -> tuple[BasePlugin, ...]` sorts by priority descending, then name ascending, deterministically.
- `names()` returns the registered names.
- The registry is immutable after construction (a tuple is stored) and has no module-level state.
- `tests/unit/core/test_audit.py`:
- the record contains every required field;
- `to_json` is a single line, deterministic and sorted;
- enum values are serialized as strings;
- a record built with a hashed answer has no raw answer value;
- `FileAuditSink` appends JSONL lines (tmp_path) and its lines parse back;
- `LoggingAuditSink` emits through `caplog`;
- `CallbackAuditSink` receives the record;
- `write_all` survives a raising sink and still calls the rest, and the log contains no record contents.
- `tests/unit/core/test_registry.py` uses fake plugin classes defined in the test module and a fake entry-points function (no real metadata changes):
- priority ordering and tie-break;
- a discovered but not-enabled plugin is never loaded (its `load()` is not called);
- an enabled plugin loads;
- a load exception is skipped and logged;
- a non-BasePlugin object is skipped;
- a name mismatch is skipped;
- a built-in name collision keeps the built-in;
- a duplicate built-in raises `ValueError`;
- an empty `enabled_plugins` loads zero third-party plugins;
- two registries are independent (no global state).
- Add a `CHANGELOG.md` `### Public API` entry for the audit sinks and `AuditRecord`. Add ledger `Design Choices (Phase 1)` entries: the default sink choice (deferred to Phase 5 wiring as `LoggingAuditSink`), filtering before load, built-in-wins collisions, skip-and-log on load errors, and the timestamp format.

**Acceptance Criteria:**
- An `AuditRecord` contains every field listed in the architecture 'Audit log' section and has no image, raw answer, cookie or full-URL field.
- The file, logging and callback sinks work, and a failing sink never raises out of `write_all`.
- The registry never calls `load()` on an entry point that is not in `enabled_plugins`, and its ordering is deterministic by priority.
- Both modules import only stdlib and `stealth_verify.contracts` / `stealth_verify.core`, pass mypy strict, and pass lint-imports and the layering test.
- `uv run python scripts/verify.py` exits 0.

### - [ ] Faz 5: Orchestrator and public API

**Goal:** Implement the orchestrator loop that enforces all 7 invariants in `core/AGENTS.md`, and the immutable `StealthVerifier` public API that accepts a `BrowserAdapter`. Add the shared fakes to `tests/conftest.py` and add a lazy-import test proving `import stealth_verify` pulls in no seleniumbase, google, PIL or httpx.

**Files to touch:** `src/stealth_verify/core/orchestrator.py`, `src/stealth_verify/verifier.py`, `src/stealth_verify/__init__.py`, `tests/conftest.py`, `tests/unit/core/test_orchestrator_invariants.py`, `tests/unit/core/test_orchestrator.py`, `tests/unit/test_verifier.py`, `tests/unit/test_lazy_imports.py`, `CHANGELOG.md`, `.agents/memory/ledger.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- `core/orchestrator.py`, construction: `Orchestrator(registry, policy_engine, budget: Budget, sinks, *, vision: VisionProvider | None, audio: AudioProvider | None, clock: Callable[[], float], now: Callable[[], float], sleep: Callable[[float], None], id_factory: Callable[[], str], backoff_base: float, backoff_max: float)`.
- `run(adapter, hint) -> VerificationResult`, setup:
- Read `mode` and `sb_version` inside the try block; on failure use None / `'unknown'`.
- Create a per-call `BudgetTracker`.
- Wrap `vision` in a private `_CountingVisionProvider`. It calls `tracker.record_vision_call()` BEFORE delegating, records the last `VisionResponse.model`, and collects `hash_answer(v.value)` for every returned field. No path skips the counter.
- `run()`, each attempt:
1. `check_time`.
2. Take a fresh `adapter.snapshot()`.
3. Run detect over `registry.ordered()`. The first non-None wins; other claimants go to `ambiguous_plugins`.
4. If there is no detection: return `NOT_DETECTED` (challenge_type `none`) on the first attempt, or `FAILED` / `SV_VERIFY_FAILED` on a retry.
5. Capability check: `plugin.requires - adapter.capabilities()` non-empty → `UNSUPPORTED` / `SV_CAP_MISSING`, with the missing capability values in the message. This runs BEFORE the policy check.
6. Policy: `evaluate_solve(snapshot, plugin)` is re-evaluated on every snapshot; denied → `BLOCKED` with the decision code, and solve is never called.
7. `check_time`, then `record_attempt`, then `plugin.solve(ctx, det)`. `ctx` is a `SolveContext` with `attempt=n`. `vision`/`audio` are provided only when the plugin is allowed to use external AI; otherwise None.
8. `check_time`, then a fresh `adapter.snapshot()`, then `plugin.verify(ctx_with_fresh_snapshot, det)`.
9. True → `SOLVED`.
10. False or `RetryableError` → keep the last code (default `SV_VERIFY_FAILED`). If attempts remain, compute `delay = min(base * 2**(n-1), max)`. If `tracker.fits(delay)`, call `sleep(delay)` and retry; otherwise return `BUDGET_EXCEEDED` / `SV_BUDGET_TIME`. When attempts are exhausted, return `FAILED` with the last code.
- `run()`, error handling and exit:
- `BudgetExceededError` → `BUDGET_EXCEEDED`.
- `PolicyViolationError`, `TerminalError` and `CapabilityMissingError` stop immediately, with the status from `status_for(code)`.
- Any other `Exception` → `FAILED` / `SV_INTERNAL`; log only the exception type name. `BaseException` subclasses such as `KeyboardInterrupt` propagate; document this.
- Build the `AuditRecord` and call `write_all` in a `finally` block on EVERY exit path.
- Return a `VerificationResult` carrying `audit_id`, `elapsed_time` from the injected clock, attempts, vision_calls and error_code / error_message. Messages carry no URL or answer.
- Never branch on message text; always use `code`.
- `src/stealth_verify/verifier.py`: `StealthVerifier(settings: Settings | None = None, policy: Policy | None = None, *, plugins: Iterable[BasePlugin] = (), vision_provider: VisionProvider | None = None, audio_provider: AudioProvider | None = None, audit_sinks: Sequence[AuditSink] | None = None, clock=time.monotonic, now=time.time, sleep=time.sleep, entry_points_fn=None)`.
- `policy` defaults to `Policy()` (deny-all) and `audit_sinks` to `(LoggingAuditSink(),)`.
- Build the PolicyEngine, PluginRegistry (with `settings.enabled_plugins`) and Orchestrator per instance.
- Make it immutable with `__slots__` plus a `__setattr__` that raises `AttributeError` after `__init__`.
- `verify(self, adapter: BrowserAdapter, hint: ChallengeHint | None = None) -> VerificationResult` raises `TypeError` before any work if `not isinstance(adapter, BrowserAdapter)` (including None) or if hint is not a `ChallengeHint`/None. This argument-validation `TypeError` is the only exception that escapes and produces no audit record because nothing ran; log this in the ledger.
- Leave a docstring note that Phase 2 adds raw-`sb` wrapping. There must be NO `seleniumbase` import.
- `src/stealth_verify/__init__.py`: keep the module docstring and re-export `StealthVerifier`, `Settings`, `Policy`, `ExternalAIPolicy`, `DebugPolicy`, `ChallengeHint`, `VerificationResult`, `Status`, `ChallengeType`, `SessionMode`, `Budget`, `Capability`, `BrowserAdapter`, `VisionProvider`, `AudioProvider`, `BasePlugin`, `Detection`, `SolveContext`, `PageSnapshot`, `InputField`, `StealthVerifyError`, `RetryableError`, `TerminalError`, `CapabilityMissingError`, `PolicyViolationError`, `BudgetExceededError`, `AuditRecord`, `FileAuditSink`, `LoggingAuditSink` and `CallbackAuditSink`, with `__all__`. Internal modules must never import from the root `stealth_verify` namespace.
- `tests/conftest.py`: ADD helpers and keep `NetworkBlockedError`, `block_outbound_network`, `pytest_addoption --update-snapshot` and `update_snapshot` unchanged. Do NOT create `tests/__init__.py`.
- `FakeBrowserAdapter`: configurable `mode`, `sb_version`, `capabilities`, and a sequence of `PageSnapshot`s (the last one repeats). It records `snapshot_calls`, `typed`, `clicked` and `ran`, and can be told to raise from `snapshot`.
- `FakeVisionProvider`: a queue of responses or exceptions; it records requests.
- `make_fake_plugin(name, priority, requires, sends_to_external_ai, detect_result, solve_effects, verify_results)`: returns a `BasePlugin` instance that records `solve`/`verify` calls and the `SolveContext` it received.
- `FakeClock` with `advance()`, and `FakeSleep`, which records delays and advances the clock.
- `make_snapshot(domain=..., ...)`.
Expose the matching fixtures, and keep the classes importable via `from conftest import ...`.
- `tests/unit/core/test_orchestrator_invariants.py`, one clearly named test per `core/AGENTS.md` invariant:
- `test_invariant_1_policy_denied_never_calls_solve`
- `test_invariant_2_capability_check_runs_before_policy` (missing capability AND a denied domain → UNSUPPORTED)
- `test_invariant_3_budget_checked_every_step_returns_budget_exceeded` (the time budget exhausted by the fake clock at the snapshot, solve and verify steps, plus the Vision-call limit)
- `test_invariant_4_only_retryable_and_failed_verify_are_retried` (`TerminalError` → 1 solve; `RetryableError` and `verify=False` → retried up to `max_attempts`)
- `test_invariant_5_audit_record_written_in_finally_on_every_exit` (parametrized over NOT_DETECTED, SOLVED, FAILED, BLOCKED, UNSUPPORTED, BUDGET_EXCEEDED, SV_INTERNAL, and a raising sink)
- `test_invariant_6_verify_never_raises_except_type_error`
- `test_invariant_7_verify_step_uses_fresh_snapshot` (`snapshot()` is called again after solve, and `verify`'s ctx.snapshot is the post-solve object)
- `tests/unit/core/test_orchestrator.py`:
- exponential backoff delays are recorded by `FakeSleep` (for example `[0.5, 1.0]`) and are capped by `backoff_max`;
- `ctx.attempt` increments 1, 2, 3;
- the policy is re-evaluated after a redirect (attempt 2 snapshot on another domain → BLOCKED, solve called once);
- an external-AI plugin gets `vision=None` and is BLOCKED when external AI is disabled;
- the Vision counter is enforced through the proxy;
- the audit record holds answer hashes, never raw values, and the model name;
- ambiguity puts the lower-priority claimant in `ambiguous_plugins`;
- the `error_code` values match the table;
- an adapter whose `mode` raises still yields a result plus an audit record;
- the real `time.sleep` is never used (monkeypatch it to fail).
- `tests/unit/test_verifier.py`:
- `verify(None)` and `verify(object())` raise `TypeError`;
- a bad hint type raises `TypeError`;
- the verifier is immutable (`setattr` raises);
- two verifiers have independent registries and policies;
- the default policy blocks solving (BLOCKED) even with a permissive fake plugin;
- an end-to-end SOLVED path with fakes returns a matching `audit_id` in the result and the audit callback;
- the public names are importable from `stealth_verify`;
- the existing `tests/unit/test_package_import.py` still passes.
- `tests/unit/test_lazy_imports.py`: run `subprocess.run([sys.executable, '-c', 'import stealth_verify, sys; ...'])` with an inherited env, so `PYTHONPATH` set by verify.py flows through. Assert that `seleniumbase`, `google`, `google.genai`, `PIL` and `httpx` are not in `sys.modules` after `import stealth_verify`, `import stealth_verify.core.orchestrator` and constructing `StealthVerifier()`.
- Add a `CHANGELOG.md` `### Public API` entry for `StealthVerifier`, `verify()` and the top-level exports. Add ledger `Design Choices (Phase 1)` entries:
- the retry-after-no-detection semantics;
- the TypeError-without-audit rule;
- the BaseException propagation;
- backoff formula and the `fits` rule;
- the counting-proxy design;
- the default `LoggingAuditSink`;
- the `verifier.py` module with its root re-export.
Also record the phase-gate readiness note: all unit tests green and lint-imports green. The exceptions-boundary question stays open for the user before Phase 2.

**Acceptance Criteria:**
- All 7 orchestrator invariants in `src/stealth_verify/core/AGENTS.md` have one clearly named, passing test each.
- `verify()` returns a `VerificationResult` on every path. Only argument-validation `TypeError` escapes. Every exit path writes exactly one audit record, which the tests verify.
- Backoff and timing use only the injected clock and sleep. No real `time.sleep` is used in tests.
- `StealthVerifier` is immutable after construction, has no global mutable state, and is deny-all by default.
- `import stealth_verify` loads no `seleniumbase`, `google`, `PIL` or `httpx` (subprocess test). `lint-imports` passes with all 6 contracts unchanged.
- The existing conftest network guard and `--update-snapshot` option still work. There is no `tests/__init__.py`. `tests/compatibility` still passes.
- `uv run python scripts/verify.py` exits 0. That covers ruff, ruff format, mypy (strict on contracts and core), lint-imports, the full pytest suite and doctor.
