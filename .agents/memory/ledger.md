# Project Memory Ledger

### [2026-12-22] Milestone: Baseline - Project & claude-gemini-loop Bootstrap
- **Architectural Decisions**: Thin Python `>=3.10` SDK over SeleniumBase (`>=4.60,<5`, no fork, no custom stealth/humanizer); 4-layer inward-only architecture (`contracts` ← `core` ← `adapters/seleniumbase`, `providers`, `plugins`) enforced by `import-linter`; default-deny `PolicyEngine`; `uv` package manager (no `pip install`).
- **Changed Contracts**: None yet — active phase is `Phase 0 — Discovery and skeleton` (see `AGENTS.md` and `docs/architecture.md`).
- **Known Gotchas**: `uv` is not installed on PATH yet; `scripts/sync_agent_config.py --check` must stay green; never touch real sites, secrets, or live Gemini API without explicit user approval; avoid Python 3.11+ syntax (`enum.StrEnum`, `typing.Self`, `tomllib`, `except*`, PEP 695).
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

