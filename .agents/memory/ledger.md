# Project Memory Ledger

### [2026-12-22] Milestone: Baseline - Project & claude-gemini-loop Bootstrap
- **Architectural Decisions**: Thin Python `>=3.10` SDK over SeleniumBase (`>=4.60,<5`, no fork, no custom stealth/humanizer); 4-layer inward-only architecture (`contracts` ← `core` ← `adapters/seleniumbase`, `providers`, `plugins`) enforced by `import-linter`; default-deny `PolicyEngine`; `uv` package manager (no `pip install`).
- **Changed Contracts**: None yet — active phase is `Phase 0 — Discovery and skeleton` (see `AGENTS.md` and `docs/architecture.md`).
- **Known Gotchas**: ~~`uv` is not installed on PATH yet~~ (resolved in Faz 1: `uv 0.14.0` installed); `scripts/sync_agent_config.py --check` must stay green; never touch real sites, secrets, or live Gemini API without explicit user approval; avoid Python 3.11+ syntax (`enum.StrEnum`, `typing.Self`, `tomllib`, `except*`, PEP 695).
- **Next Actions**: Install `uv`, resolve open questions in `docs/architecture.md` (lines 496–503), then trigger Faz 0 planning via `claude-gemini-loop`.

### [2026-12-22] Milestone: Faz 1 - Packaging and layout
- **Architectural Decisions**:
  - `pyproject.toml` created with `name = "stealth-verify"`, `version = "0.1.0.dev0"`, `requires-python = ">=3.10"`, MIT license, `hatchling` build backend (`packages = ["src/stealth_verify"]`), and `.python-version = 3.10` (CPython `3.10.22` managed by `uv`).
  - Approved runtime dependencies (with `seleniumbase>=4.60,<5` first) and resolved versions in `uv.lock`:
    - `seleniumbase>=4.60,<5` → `4.60.4`
    - `google-genai>=2.33` → `2.33.0`
    - `pillow>=12.3` → `12.3.0`
    - `pydantic>=2,<3` → `2.14.4`
    - `pydantic-settings>=2.15` → `2.15.0`
    - `httpx>=0.29` → `0.29.0`
    - `typing-extensions>=4.16` → `4.16.0`
  - Approved dev group (`[dependency-groups].dev`): `pytest` (`8.4.2`), `pytest-cov` (`7.1.0`), `ruff` (`0.17.8`), `mypy` (`2.5.0`), `import-linter` (`2.15`).
  - Extras `[cv]`, `[audio]`, and `[audio-local]` are intentionally empty placeholders (package choice deferred to Phase 5 per `docs/architecture.md`); `[all]` references all three.
  - SeleniumBase reference checkout `.reference/seleniumbase/` verified at tag `v4.60.4` (matches installed `4.60.4`).
  - Added `[tool.ruff.format] exclude = ["*.md"]` because `ruff 0.17.8` formats Python code fences inside Markdown files by default; keeps `docs/architecture.md` and `AGENTS.md` untouched while formatting all Python files.
- **Changed Contracts**: None yet — all 7 `__init__.py` files hold only a one-line docstring plus `py.typed`.
- **Known Gotchas**: `uv add` sorts runtime dependencies alphabetically; `seleniumbase>=4.60,<5` was placed first manually in `pyproject.toml`. `ruff` enforces `E,F,W,I,UP,B,T20,TID` with `banned-api` for `enum.StrEnum`, `typing.Self`, `typing.override`, `tomllib` and `T20` ignored only for `scripts/*.py`.
- **Next Actions**: Run next Phase 0 step (import-linter / CI / doctor / `sb_api_snapshot.json`).

### [2026-12-22 10:23] Milestone: Faz 1 - Packaging and layout (PASS)
- **Architectural Decisions**: pyproject.toml: stealth-verify 0.1.0.dev0, MIT, hatchling, wheel packages=['src/stealth_verify'], .python-version=3.10 (CPython 3.10.22 via uv 0.14.0).; Runtime deps: seleniumbase>=4.60,<5 (4.60.4) is first. The others: google-genai>=2.33, pillow>=12.3, pydantic>=2,<3, pydantic-settings>=2.15, httpx>=0.29, typing-extensions>=4.16.; Extras cv/audio/audio-local are empty placeholders (deferred to Phase 5); all=stealth-verify[cv,audio,audio-local].; Dev group: import-linter, mypy, pytest, pytest-cov, ruff. These are the only approved dev deps; nothing else may be added in Phase 0.; ruff: py310, extend-exclude .reference, select E,F,W,I,UP,B,T20,TID, banned-api enum.StrEnum/typing.Self/typing.override/tomllib, T20 ignored for scripts/*.py only, format excludes *.md.; mypy: python_version 3.10, files=['src'], exclude ^\.reference/, strict for stealth_verify.contracts.* and stealth_verify.core.*. No global ignore_missing_imports.; scripts/verify.py: CHECKS is a list of (name, argv) tuples run with subprocess.run(shell=False, cwd=ROOT) that stops at the first failure. Current order: sync_agent_config --check, sync_sb_reference --check --allow-missing, ruff check, ruff format --check, mypy src.
- **Changed Contracts**: No public API yet. All 7 __init__.py files are one-line docstrings, plus py.typed.
- **Known Gotchas**: `uv add` sorts deps alphabetically, so seleniumbase was moved back to first place by hand. Re-check the order after any later uv add.; uv.lock forks by Python version: 3.11+ resolves newer majors (google-genai 3.x, pillow 13, pytest 9, import-linter 2.18). The CI matrix will exercise both.; Without the *.md format exclude, ruff 0.17.8 formats Python fences in Markdown. Keep the exclude.; .reference/ is gitignored, so Glob/Grep may skip it. Use Read on exact paths.; mypy has no seleniumbase override yet. Step 4 (doctor) imports seleniumbase in adapters/seleniumbase; if it lacks types, add a targeted [[tool.mypy.overrides]] for seleniumbase.* only.
- **Next Actions**: Step 2: append lint-imports, then pytest, to verify.py's CHECKS list. Never remove or reorder the existing entries.; Step 2: the .importlinter contracts must mirror the AGENTS.md layer table literally. Record the plugins/adapter-to-core exceptions tension as an open question in the ledger.; Step 2: the pytest config goes in pyproject.toml (testpaths, norecursedirs incl. .reference, strict markers, addopts excluding canary and live). The socket block lives in tests/conftest.py with no third-party plugin.; Mark the stale 'uv not installed' gotcha in the ledger as resolved.

### [2026-12-22] Milestone: Faz 2 - Boundaries and test harness
- **Architectural Decisions**:
  - `.importlinter` enforces `root_package = stealth_verify`, `include_external_packages = True`, 5 `forbidden` contracts mirroring the `AGENTS.md` layer table (`contracts`, `core`, `adapters`, `providers`, `plugins`), plus 1 `independence` contract for `stealth_verify.adapters`, `stealth_verify.providers`, and `stealth_verify.plugins`.
  - `import-linter 2.15` rejects external subpackages (`Invalid forbidden module google.genai: subpackages of external packages are not valid.`), so the top-level package `google` is forbidden in `contracts`, `core`, `adapters`, and `plugins` (strictly covers `google.genai`).
  - `pyproject.toml` adds `[tool.pytest.ini_options]` with `testpaths = ["tests"]`, `norecursedirs` including `.reference`, `.venv`, and `node_modules`, `addopts = '--strict-markers -m "not canary and not live"'`, and markers `golden`, `compat`, `e2e`, `canary`, and `live`.
  - `tests/conftest.py` defines `NetworkBlockedError(RuntimeError)` and an autouse `block_outbound_network` fixture patching `socket.socket.connect`, `socket.socket.connect_ex`, `socket.create_connection`, and `socket.getaddrinfo` via `monkeypatch`, allowing only `127.0.0.0/8`, `::1`, `'localhost'`, and `AF_UNIX`, and skipping tests marked `canary` or `live` (no third-party plugin).
  - `scripts/verify.py` appends `lint-imports` (resolved from the active env via `shutil.which`, failing loudly with exit 1 if missing) and `pytest` (`[sys.executable, "-m", "pytest"]`) after `mypy src`.
- **Changed Contracts**: None — no `src/` changes.
- **Open Question (before roadmap Phase 1)**:
  - **Plugins/adapter-to-core exceptions boundary tension**: `src/stealth_verify/plugins/AGENTS.md` requires plugins to raise `TerminalError(SV_EXTRA_MISSING)` / `RetryableError`, `src/stealth_verify/adapters/seleniumbase/AGENTS.md` requires raising `SV_SESSION_BUSY`, and `src/stealth_verify/providers/AGENTS.md` maps errors to `RetryableError` / `TerminalError`. Those exceptions currently live in `stealth_verify.core.exceptions`, yet the `AGENTS.md` layer table and `.importlinter` forbidden contracts allow `plugins`, `adapters`, and `providers` to import only `stealth_verify.contracts` (not `stealth_verify.core`). Before starting roadmap Phase 1, the user must decide whether to move the exception hierarchy and `SV_` error codes into `stealth_verify.contracts`, define a separate error contract, or adjust the import rule.
- **Known Gotchas**:
  - `uv` not-installed baseline gotcha is now resolved (`uv 0.14.0`).
  - `import-linter` disallows dotted external subpackages in `forbidden_modules`; keep `google` (not `google.genai`).
  - In `tests/unit/test_socket_block.py`, `from conftest import NetworkBlockedError` relies on pytest adding `tests/` to `sys.path`.
  - On Windows with Python 3.10 and non-UTF-8 locale (`cp1254`, e.g. `PYTHONUTF8` unset/`0`), `site.py` mis-decodes the UTF-8 `_editable_impl_stealth_verify.pth` path containing `Masaüstü`, causing `ModuleNotFoundError: No module named 'stealth_verify'` and `lint-imports` failing with `Could not find package 'stealth_verify'`. `scripts/verify.py` prepends `src/` to `PYTHONPATH` in child subprocesses so verification passes regardless of `PYTHONUTF8`.
- **Next Actions**: Proceed to the next Phase 0 step; resolve the exceptions-boundary open question with the user before starting roadmap Phase 1.

### [2026-12-22 10:28] Milestone: Faz 2 - Boundaries and test harness (PASS)
- **Architectural Decisions**: `.importlinter` (INI, at the repo root) uses root_package=stealth_verify and include_external_packages=True. It has 5 forbidden contracts (contracts-layer, core-layer, adapters-layer, providers-layer, plugins-layer) and 1 independence contract (outer-layers-independence: adapters/providers/plugins).; The top-level `google` package is forbidden instead of `google.genai`, because import-linter 2.15 rejects external subpackages in forbidden_modules. providers is the only layer allowed to import google.; pytest config lives in pyproject `[tool.pytest.ini_options]`: testpaths=['tests'], norecursedirs includes .reference/.venv/node_modules, addopts='--strict-markers -m "not canary and not live"', markers golden/compat/e2e/canary/live.; The outbound network block is the autouse fixture `block_outbound_network` in tests/conftest.py, with no third-party plugin. It allows 127.0.0.0/8, ::1, 'localhost' and AF_UNIX, raises `NetworkBlockedError(RuntimeError)`, and is skipped for canary/live markers.; verify.py CHECKS order: sync_agent_config, sync_sb_reference, ruff check, ruff format --check, mypy src, lint-imports, pytest. The list only grows.
- **Changed Contracts**: No src/ public API changes. New test-harness contract: `tests/conftest.py::NetworkBlockedError` is imported by tests via `from conftest import NetworkBlockedError`.
- **Known Gotchas**: Windows + Python 3.10 + a non-UTF-8 locale (cp1254) mis-decodes the editable-install .pth path containing 'Masaüstü'. verify.py prepends src/ to PYTHONPATH for child processes. Running `uv run pytest` directly without PYTHONUTF8=1 may still fail with ModuleNotFoundError.; `from conftest import ...` depends on tests/ having no __init__.py and on pytest's prepend import mode. Do not add tests/__init__.py.; The socket block rejects getaddrinfo(None, ...). Local fixture servers in Phase 2 should bind to an explicit '127.0.0.1'.; The verify.py lint-imports resolver falls back to the global PATH. Prefer the venv Scripts dir.
- **Next Actions**: Open question for the user before roadmap Phase 1: the exception hierarchy and SV_ codes live in core, but plugins/adapters/providers may import only contracts. Decide whether to move the exceptions into contracts, add an error contract, or relax the rule. Do not edit .importlinter to work around it.; The remaining Phase 0 steps are likely the `doctor` prototype (adapters/seleniumbase importing seleniumbase may need a mypy override for seleniumbase.* only), the sb_api_snapshot.json and capability report (the gate), the CI skeleton, and the PyPI name check.; Any new test that needs the network must be marked canary or live; otherwise NetworkBlockedError fires. E2E against local fixture pages must use 127.0.0.1/localhost only.

### [2026-12-22] Milestone: Faz 3 - CI
- **Architectural Decisions**:
  - Created `.github/workflows/ci.yml` with `push` (`main`, `loop/**`) and `pull_request` triggers (no `pull_request_target`), top-level `permissions: contents: read`, and no job-level permission escalation.
  - Job `verify`: `runs-on: ubuntu-latest`, `timeout-minutes: 20`, `strategy.fail-fast: false`, quoted Python matrix `["3.10", "3.11", "3.12", "3.13"]`.
  - Actions verified on `github.com` via `git ls-remote --tags` and pinned to full 40-char commit SHAs:
    - `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1` (`persist-credentials: false`)
    - `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2`
  - Only verification command executed in CI is `uv run --python ${{ matrix.python-version }} python scripts/verify.py` (relies on `sync_sb_reference.py --check --allow-missing`; no `.reference/` clone in CI).
  - No `continue-on-error`, no secrets, no `canary.yml`/`release.yml`/`live-eval.yml`/`renovate.json`, and no `doctor` artifact upload yet (deferred to Step 4 once `doctor` exists).
- **Changed Contracts**: None — no `src/` changes.
- **Known Gotchas**:
  - `actionlint` is not installed locally; workflow syntax was checked via YAML parsing / static inspection only and will be exercised on the first GitHub Actions run.
  - Keep `python-version` matrix entries quoted (`"3.10"`) so YAML does not parse `3.10` as float `3.1`.
  - User approval is already recorded for Step 4 (`actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2` uploading `doctor.json` as `doctor-${{ matrix.python-version }}`).
- **Next Actions**: Step 4 (`doctor` prototype + capability report + `upload-artifact` step in `ci.yml`); Step 5 (`sb_api_snapshot.json` + PyPI name check decision doc).

### [2026-12-22 10:52] Milestone: Faz 3 - CI (PASS)
- **Architectural Decisions**: `ci.yml` has one job, `verify`, that runs on ubuntu-latest with a 20-minute timeout. Its matrix covers Python 3.10–3.13 with fail-fast off, and its only command is `uv run --python <ver> python scripts/verify.py`.; Pinned actions: `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (v7.0.1, `persist-credentials: false`) and `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951` (v10.4.2).; Top-level `permissions: contents: read`. Triggers are push to `main` and `loop/**`, plus `pull_request`. There is no `pull_request_target`.
- **Changed Contracts**: None. No changes to `src/`, `tests/`, `scripts/verify.py`, `pyproject.toml`, `uv.lock` or the snapshot.
- **Known Gotchas**: CI has no `.reference/` checkout, so it depends on `verify.py` calling `sync_sb_reference.py --check --allow-missing`. Do not remove that flag.; Keep the matrix versions quoted, or YAML reads 3.10 as the number 3.1.; actionlint is not installed locally. The first GitHub Actions run is the real syntax check.; `verify.py` prepends `src/` to PYTHONPATH because of a Windows cp1254 path problem. This should not affect the Linux CI.
- **Next Actions**: Step 4: build the `doctor` prototype and the capability report. Add a step to `ci.yml` that writes `doctor.json` and uploads it with SHA-pinned `actions/upload-artifact` as `doctor-${{ matrix.python-version }}`. Do not change permissions, and get explicit user approval first under `.github/AGENTS.md`.; Step 5: write `sb_api_snapshot.json` only after user approval, add a `CHANGE_HISTORY` entry for it, write the PyPI name check and ADR 0001, and ask the user the still-open question of where the exceptions and SV_ codes should live (core vs contracts).

