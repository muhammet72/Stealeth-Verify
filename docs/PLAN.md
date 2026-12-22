# stealth-verify: Roadmap Phase 0 (Discovery and skeleton)

- **Planner Model:** `claude-opus-5-5`
- **Generated At:** `2026-12-22 09:53`
- **Global Verify Command:** `uv run python scripts/verify.py`

## Original Request

Create the phased plan for roadmap Phase 0 only ("Discovery and skeleton" in the Active phase table of AGENTS.md). Do NOT renumber the roadmap. The loop's phases 1..5 are the five steps inside roadmap Phase 0.

Repository context:
- Branch `loop/phase-0` has already been created from `main` (never commit to `main`, never push).
- A read-only checkout of SeleniumBase exists at `.reference/seleniumbase/` (gitignored; synced via `scripts/sync_sb_reference.py --latest`).
- Because `.reference/` is gitignored, Glob/Grep may skip it. Use the Read tool directly on these exact paths:
  - `AGENTS.md`
  - `CLAUDE.md`
  - `docs/architecture.md`
  - `src/stealth_verify/adapters/seleniumbase/AGENTS.md`
  - `src/stealth_verify/contracts/AGENTS.md`
  - `src/stealth_verify/core/AGENTS.md`
  - `src/stealth_verify/providers/AGENTS.md`
  - `src/stealth_verify/plugins/AGENTS.md`
  - `tests/AGENTS.md`
  - `.github/AGENTS.md`
  - `.reference/seleniumbase/seleniumbase/__version__.py`
  - `.reference/seleniumbase/seleniumbase/core/sb_cdp.py`
  - `.reference/seleniumbase/seleniumbase/core/browser_launcher.py`
  - `.reference/seleniumbase/seleniumbase/fixtures/base_case.py`
  - `.reference/seleniumbase/examples/cdp_mode/ReadMe.md`
  - `.reference/seleniumbase/help_docs/cdp_mode_methods.md`
  - `.reference/seleniumbase/help_docs/method_summary.md`
  - `.reference/seleniumbase/help_docs/uc_mode.md`
- Never propose editing, importing from, or copying code out of `.reference/`.

Mandatory opening lines (put these exact THREE lines at the very start of `architecture_summary`, before any other text):
1. The exact `## Review rubric` heading and its first item quoted verbatim from `AGENTS.md`.
2. The exact SeleniumBase version read from `.reference/seleniumbase/seleniumbase/__version__.py`.
3. The exact list of upstream `.reference/seleniumbase/...` files you actually read for this plan.
(If you cannot read either `AGENTS.md` or `.reference/seleniumbase/seleniumbase/__version__.py`, stop immediately and explain which file could not be read.)

Required structure:
- Produce EXACTLY 5 phases (IDs 1..5), in this exact order (you may refine details, NOT scope):
  1. **Packaging and layout**
     - `pyproject.toml`: src layout, distribution name `stealth-verify`, import name `stealth_verify`, `requires-python = ">=3.10"`.
     - `seleniumbase>=4.60,<5` is the first runtime dependency; the others per `docs/architecture.md`: `google-genai`, `pillow`, `pydantic>=2`, `pydantic-settings`, `httpx`, `typing_extensions`.
     - Extras `[cv]`, `[audio]`, `[audio-local]`, `[all]` declared only (check docs/architecture.md for exact contents/placeholders, do not add unapproved packages).
     - Dev group: `pytest`, `pytest-cov`, `ruff`, `mypy`, `import-linter`.
     - Package folders from "Layers and directory structure" in `docs/architecture.md` with `__init__.py` and a one-line docstring only.
     - `ruff` and `mypy` config (strict for `contracts` and `core`; exclude `.reference/`).
     - `README.md` stating that it is built on SeleniumBase and for authorized use only; `CHANGELOG.md`.
     - After `uv sync`, run `uv run python scripts/sync_sb_reference.py` so the reference matches the installed version exactly.
     - `scripts/verify.py`: a cross-platform Python runner (`subprocess`, no shell) for every check that exists so far (including `scripts/sync_agent_config.py --check`, ruff check/format, mypy, and `scripts/sync_sb_reference.py --check --allow-missing` since CI has no reference checkout), stopping at the first failure.
  2. **Boundaries and test harness**
     - `.importlinter` contracts for every import rule in `AGENTS.md` (and `docs/architecture.md`).
     - pytest markers `golden`, `compat`, `e2e`, `canary`, `live`, with `canary` and `live` excluded by default (`addopts`), and `.reference/` excluded from collection.
     - `tests/conftest.py` blocking outbound sockets (localhost allowed) for unmarked tests (also allow `unit`/`golden` to stay offline per `tests/AGENTS.md`).
     - A package import smoke test and a test proving the socket block works.
     - Add `lint-imports` and `pytest` to `scripts/verify.py`.
  3. **CI**
     - `.github/workflows/ci.yml`: Python 3.10–3.13 matrix running `uv run python scripts/verify.py`; actions pinned to full commit SHAs (never tags); least-privilege permissions (`contents: read`).
     - No canary, release, live-eval, or Renovate yet.
     - Note: Writer MUST ask the user before creating anything under `.github/` (per `.github/AGENTS.md` and user request).
     - Note: `doctor` output artifact upload can be wired now or noted for Step 4 once `doctor` exists — keep Step 3 focused on CI without jumping ahead to Step 4.
  4. **doctor prototype**
     - `python -m stealth_verify doctor` and `--json`, using static introspection of the installed `seleniumbase` (no browser).
     - Follow the "Read upstream first" table in `src/stealth_verify/adapters/seleniumbase/AGENTS.md`: for each capability method, report where it is defined and whether it reaches `sb` as a class method, through `sb.cdp`, or by runtime assignment.
     - Confirm every row against `.reference/seleniumbase/` and flag any row that no longer matches.
     - Ground `dom.read` candidate discovery in `.reference/seleniumbase/` (read `sb_cdp.py`, `base_case.py`, `browser_launcher.py`, `cdp_mode_methods.md`, `method_summary.md`).
     - Introspection code lives in `src/stealth_verify/adapters/seleniumbase/`; `src/stealth_verify/__main__.py` only calls it.
     - Add `doctor --json` to `scripts/verify.py`.
  5. **API snapshot and decisions**
     - `tests/compatibility/sb_api_snapshot.json` generated from `doctor --json` (note: Writer MUST ask the user before writing `sb_api_snapshot.json`).
     - `tests/compatibility/test_seleniumbase_contract.py` reporting added, removed, and changed signatures clearly.
     - A `--update-snapshot` pytest option (in `tests/conftest.py` or `tests/compatibility/conftest.py`).
     - A unit test that feeds the diff logic a deliberately altered snapshot in `tmp_path`.
     - `docs/decisions/0001-dom-read-capability.md` (which SeleniumBase methods read the DOM in each session mode, with upstream file paths).
     - `docs/decisions/0002-package-name.md` (PyPI JSON API check for `stealth-verify` and `stealth_verify` via web fetch, NOT curl).

SeleniumBase grounding requirement:
- For every step that touches SeleniumBase (Steps 1, 4, 5, and any relevant detail in 2/3), explicitly name the exact upstream files in `.reference/seleniumbase/` and the exact classes/functions/methods it depends on, verified by reading the source.

Dependency discipline:
- List EVERY new dependency in `tech_stack` AND in Step 1's tasks/acceptance criteria (grouped clearly: runtime, extras `[cv]`/`[audio]`/`[audio-local]`/`[all]`, dev). Nothing outside that list may be added later.

Verification command:
- Set `global_verify_cmd` to `"uv run python scripts/verify.py"`.
- Set EVERY phase's `verify_cmd` to `"uv run python scripts/verify.py"`.

Writer rules to embed in phase tasks/acceptance criteria where applicable:
- Work only on the current step, following the `AGENTS.md` of every folder touched.
- Read the upstream implementation in `.reference/seleniumbase/` before writing code that depends on SeleniumBase, and cite the file path in `CHANGE_HISTORY.md`.
- Respect user approval gates before: running `uv add` (user approves the plan's list once), writing `tests/compatibility/sb_api_snapshot.json`, and creating anything under `.github/`.
- No browser. Allowed websites: only PyPI, SeleniumBase docs, and GitHub (for reference checkout and action commit SHAs).
- Record decisions (dependency versions, SeleniumBase version, `dom.read`, package name) in `.agents/memory/ledger.md`, and any snapshot change in `CHANGE_HISTORY.md`.
- Python `>=3.10` compatibility (no `enum.StrEnum`, `typing.Self`, `tomllib`, `ExceptionGroup`, `except*`, PEP 695, `typing.override`).

Review rubric:
- PASS or FAIL only against the `AGENTS.md` Review rubric. Style is never a blocker.

## Architecture Summary

## Review rubric. Item 1: "A hard boundary above is broken: policy loosened, own stealth or humanizer code, real-site access, a secret read or logged, SeleniumBase source copied, a live Gemini call."
SeleniumBase version (.reference/seleniumbase/seleniumbase/__version__.py): __version__ = "4.60.4"
Upstream files read for this plan (with Read or with targeted Grep on the exact path): .reference/seleniumbase/seleniumbase/__version__.py, .reference/seleniumbase/seleniumbase/core/sb_cdp.py, .reference/seleniumbase/seleniumbase/core/browser_launcher.py, .reference/seleniumbase/seleniumbase/fixtures/base_case.py, .reference/seleniumbase/examples/cdp_mode/ReadMe.md, .reference/seleniumbase/help_docs/cdp_mode_methods.md, .reference/seleniumbase/help_docs/method_summary.md, .reference/seleniumbase/help_docs/uc_mode.md

SCOPE. This plan covers roadmap Phase 0 ("Discovery and skeleton") only. Loop steps 1–5 are steps inside roadmap Phase 0; the roadmap is not renumbered. Work happens on branch loop/phase-0 with checkpoint commits "phase-0: <title>". Nothing is pushed and nothing is committed to main. The Phase 0 gate is: a capability report and tests/compatibility/sb_api_snapshot.json in the repo. Step 5 delivers both: the doctor report embedded in docs/decisions/0001-dom-read-capability.md, and the snapshot file.

RESULTING SKELETON. A src-layout package stealth_verify (distribution name stealth-verify) with empty layer packages: contracts, core, adapters/seleniumbase, providers, plugins. The import rules from the AGENTS.md layer table are encoded in .importlinter. Before Phase 0 ends, the only real code is:
(a) scripts/verify.py, a cross-platform check runner.
(b) the doctor prototype: static introspection of the installed seleniumbase, living in adapters/seleniumbase/capabilities.py and called from src/stealth_verify/__main__.py.
(c) the API-snapshot diff logic and its contract test.
No contracts, core, policy, provider or plugin logic is written in Phase 0 (that is Phase 1+).

SELENIUMBASE GROUNDING (verified at 4.60.4):
(1) sb_cdp.py: class CDPMethods (line 23) defines:
  - activate_cdp_mode (192), click (939), press_keys(selector, text, timeout=None) (1350), type (1361), evaluate(expression) (1463)
  - get_title (1714), get_current_url (1729), get_html(include_shadow_dom=True) (1739), get_page_source(include_shadow_dom=True) (1744), get_element_html(selector, timeout=None) (2004)
  - gui_click_element(selector, timeframe=0.27) (2432), solve_captcha() (2742), save_screenshot(name, folder=None, selector=None) (3895)
  class Chrome(CDPMethods) is at line 4052. This is PURE_CDP.
(2) browser_launcher.py: uc_open_with_cdp_mode(driver, url=None, **kwargs) (661) builds `cdp = types.SimpleNamespace()` (783) from `CDPM = sb_cdp.CDPMethods(loop, page, driver)` (784). It then copies bound methods onto it, for example:
  - cdp.click (830), cdp.press_keys (844), cdp.type (845), cdp.evaluate (851), cdp.solve_captcha (873), cdp.gui_click_element (879)
  - cdp.get_element_html (905), cdp.get_html (911), cdp.get_page_source (912), cdp.get_title (921), cdp.get_current_url (923), cdp.save_screenshot (997)
  It also sets driver.cdp = cdp (1018) and driver.solve_captcha = CDPM.solve_captcha (1019).
  uc_gui_click_captcha(driver, frame="iframe", retry=False, blind=False) (1770) and uc_gui_handle_captcha(driver, frame="iframe") (2008) are module functions. Lambdas attach them to the driver at about 6027 and 6042; driver.activate_cdp_mode = driver.uc_activate_cdp_mode is at 6001.
  Driver() gets driver.get_page_source = DM.get_page_source (301), with DM = sb_driver.DriverMethods(driver) (164).
(3) base_case.py: class BaseCase (110) defines:
  - click (420), type (1113), press_keys(selector, text, by=..., timeout=None) (1151)
  - get_current_url (1339), get_html (1359), get_page_source (1362), get_title (1381), get_text (1926), execute_script (3547)
  - save_screenshot (4624), activate_cdp_mode(url=None, **kwargs) (5148)
  Inside get_new_driver (4118), it copies uc_gui_click_captcha and uc_gui_handle_captcha from the new driver with hasattr guards (about 4586–4593). activate_cdp_mode sets self.cdp = self.driver.cdp and self.solve_captcha = self.cdp.solve_captcha (5172–5174).
  The docs confirm these surfaces: cdp_mode_methods.md lines 79–154, method_summary.md lines 44–45, 686, 702–703 and 762–786, uc_mode.md lines 183–187, and cdp_mode/ReadMe.md lines 42–187.

DRIFT TO FLAG in doctor and the ledger. The "Read upstream first" table in adapters/seleniumbase/AGENTS.md still matches 4.60.4, with one refinement. In SB()/BaseCase CDP mode, `sb.cdp` is not a CDPMethods instance. It is a types.SimpleNamespace populated in browser_launcher.uc_open_with_cdp_mode. So signatures must be read from sb_cdp.CDPMethods. The "reach" for those rows is "via sb.cdp namespace (SimpleNamespace)", and on sb_cdp.Chrome it is "class method (PURE_CDP)".

dom.read CANDIDATES to settle in Step 5 (ADR 0001):
- CDP / PURE_CDP: get_page_source, get_html, get_element_html, evaluate, get_title, get_current_url.
- WEBDRIVER/UC through BaseCase: get_page_source, get_html, get_title, get_current_url, execute_script.
- Driver(): DriverMethods.get_page_source. The Writer must read .reference/seleniumbase/seleniumbase/core/sb_driver.py before relying on it.

OPEN QUESTION, recorded only (do not resolve in Phase 0). The layer table lets plugins and the adapter import only contracts, but core/exceptions.py holds TerminalError, SV_EXTRA_MISSING and SV_SESSION_BUSY, which plugins and the adapter must raise. Step 2 encodes the table literally. The Writer records this tension in the ledger as a question for the user before Phase 1. The .importlinter rules are not loosened.

DEPENDENCIES. These need user approval once, as a single list, before `uv add`. Nothing else may be added.
- runtime: seleniumbase>=4.60,<5, google-genai, pillow, pydantic>=2,<3, pydantic-settings, httpx, typing_extensions
- extras: [cv], [audio] and [audio-local] are empty placeholders (their package choices are Phase 5 decisions); [all] = stealth-verify[cv,audio,audio-local]
- dev group: pytest, pytest-cov, ruff, mypy, import-linter
- build backend (build-system.requires only): hatchling

PRECONDITION. The ledger says uv is not on PATH. If `uv --version` fails, the Writer stops and asks the user to install uv. Writer rules for every step:
- Follow the AGENTS.md of every folder touched.
- Never use a browser. Network access is limited to PyPI, SeleniumBase docs and GitHub.
- Never edit, import from or copy .reference/.
- Use no Python 3.11+ features.
- Log decisions in .agents/memory/ledger.md and changes in CHANGE_HISTORY.md, citing upstream file paths.

## Tech Stack

- Python >=3.10 (dev pinned to 3.10 via .python-version; CI matrix 3.10-3.13)
- uv (package manager, uv.lock)
- hatchling (build backend, build-system.requires only)
- runtime: seleniumbase>=4.60,<5 (installed 4.60.4)
- runtime: google-genai
- runtime: pillow
- runtime: pydantic>=2,<3
- runtime: pydantic-settings
- runtime: httpx
- runtime: typing_extensions
- extras: [cv] = [] placeholder (Phase 5 decision)
- extras: [audio] = [] placeholder (lightweight STT client, Phase 5 decision)
- extras: [audio-local] = [] placeholder (Whisper, Phase 5 decision)
- extras: [all] = stealth-verify[cv,audio,audio-local]
- dev: pytest
- dev: pytest-cov
- dev: ruff
- dev: mypy
- dev: import-linter
- GitHub Actions (actions/checkout, astral-sh/setup-uv, actions/upload-artifact; all pinned to full commit SHAs)

## Phases

### - [x] Faz 1: Packaging and layout

**Goal:** Create an installable src-layout package `stealth-verify`/`stealth_verify` with the approved dependency list, the empty layer packages, ruff/mypy config, a README, a CHANGELOG, a reference checkout synced to the installed SeleniumBase, and `scripts/verify.py` running every check that exists so far.

**Files to touch:** `pyproject.toml`, `uv.lock`, `.python-version`, `.gitignore`, `README.md`, `CHANGELOG.md`, `src/stealth_verify/__init__.py`, `src/stealth_verify/contracts/__init__.py`, `src/stealth_verify/core/__init__.py`, `src/stealth_verify/adapters/__init__.py`, `src/stealth_verify/adapters/seleniumbase/__init__.py`, `src/stealth_verify/providers/__init__.py`, `src/stealth_verify/plugins/__init__.py`, `src/stealth_verify/py.typed`, `scripts/verify.py`, `scripts/sync_agent_config.py`, `scripts/sync_sb_reference.py`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Precondition: run `uv --version`. If it fails, STOP and ask the user to install uv. Do not use pip.
- Approval gate: show the user the full dependency list below in one message and get a single approval before any `uv add`. Runtime: seleniumbase>=4.60,<5 (first entry), google-genai, pillow, pydantic>=2,<3, pydantic-settings, httpx, typing_extensions. Extras: [cv]=[], [audio]=[], [audio-local]=[] (empty placeholders; package choice deferred to Phase 5 per docs/architecture.md 'Optional extras' and 'Decisions'), [all]=['stealth-verify[cv,audio,audio-local]']. Dev group: pytest, pytest-cov, ruff, mypy, import-linter. Build backend: hatchling.
- Write pyproject.toml with these settings: [project] name='stealth-verify', requires-python='>=3.10', MIT-compatible license field, readme='README.md'. [build-system] uses hatchling with packages=['src/stealth_verify']. Declare dependencies via `uv add` (runtime) and `uv add --dev` (dev group under [dependency-groups].dev). For non-seleniumbase runtime deps, set lower bounds to the major.minor resolved today.
- Add `.python-version` containing `3.10` so local development runs on the oldest supported Python.
- Create every package folder from the 'Layers and directory structure' section of docs/architecture.md: src/stealth_verify, contracts, core, adapters, adapters/seleniumbase, providers, plugins. Each gets an `__init__.py` holding only a one-line docstring. Add `py.typed`. Do NOT create models.py, policy.py or other module files; they belong to later roadmap phases.
- ruff config in pyproject.toml: target-version='py310', extend-exclude=['.reference'], lint select E,F,W,I,UP,B,T20,TID.
- In the same ruff config, ban 3.11+ APIs via [tool.ruff.lint.flake8-tidy-imports.banned-api]: enum.StrEnum, typing.Self, typing.override, tomllib. Add per-file-ignores T20 for scripts/*.py only.
- If ruff flags the existing scripts/sync_agent_config.py or scripts/sync_sb_reference.py, apply formatting/lint fixes only, with no behavior change.
- mypy config: python_version='3.10', files=['src'], exclude=['^\.reference/'], and overrides with strict=true for stealth_verify.contracts.* and stealth_verify.core.*. Do not set ignore_missing_imports globally; if seleniumbase lacks types, add a targeted override for that module only.
- Ensure .gitignore covers .venv/, .reference/, __pycache__/, .pytest_cache/, .mypy_cache/, .ruff_cache/, dist/ and doctor.json. Keep the existing entries.
- README.md must state: built on SeleniumBase (link github.com/seleniumbase/SeleniumBase, used as a PyPI dependency, not forked); for authorized use only, on systems you own or are contracted to test; default-deny policy; status Phase 0 / pre-alpha. CHANGELOG.md uses Keep a Changelog format with an empty 'Unreleased' section and a 'Public API' heading.
- Run `uv sync`, then `uv run python scripts/sync_sb_reference.py` so .reference/seleniumbase/ sits on the tag of the installed seleniumbase version (expected v4.60.4). If the installed version differs from 4.60.4, record it and re-read the upstream files in later steps.
- Write scripts/verify.py: pure Python, cross-platform. It runs each check with subprocess.run(list_args, shell=False), starting from the repo root resolved via Path(__file__), using sys.executable for module invocations.
- verify.py check order: (1) [python, scripts/sync_agent_config.py, --check] (2) [python, scripts/sync_sb_reference.py, --check, --allow-missing] (3) python -m ruff check . (4) python -m ruff format --check . (5) python -m mypy src.
- verify.py behavior: print each check's name, stop at the first non-zero exit, and exit with that code. Define the checks as a list so later steps only append. Use no shell features or OS-specific paths.
- Record in .agents/memory/ledger.md: the approved dependency list with resolved versions, the installed SeleniumBase version and reference tag, and the decision that extras are empty placeholders. Add a CHANGE_HISTORY.md entry listing the files created.

**Acceptance Criteria:**
- `uv sync` succeeds and `uv.lock` is committed. `uv run python -c "import stealth_verify, stealth_verify.contracts, stealth_verify.core, stealth_verify.adapters.seleniumbase, stealth_verify.providers, stealth_verify.plugins"` exits 0.
- pyproject.toml declares name 'stealth-verify' and requires-python '>=3.10'. The first runtime dependency is 'seleniumbase>=4.60,<5'.
- Runtime deps are exactly: seleniumbase, google-genai, pillow, pydantic, pydantic-settings, httpx, typing_extensions. Extras cv/audio/audio-local are empty and all points to them. The dev group is exactly pytest, pytest-cov, ruff, mypy, import-linter. The build backend is hatchling. Nothing else appears.
- Every new __init__.py contains only a one-line docstring.
- `uv run python scripts/sync_sb_reference.py --check` exits 0 locally (the reference is on the installed version's tag).
- `uv run python scripts/verify.py` exits 0 and runs, in order: sync_agent_config --check, sync_sb_reference --check --allow-missing, ruff check, ruff format --check, mypy src. Changing any one check to fail makes verify.py exit non-zero without running the later checks.
- scripts/verify.py uses no shell=True and no OS-specific commands.
- The README states that the package is built on SeleniumBase and is for authorized use only. CHANGELOG.md exists.
- The ledger and CHANGE_HISTORY.md are updated. No file under .reference/ is modified, and nothing imports from it.

### - [x] Faz 2: Boundaries and test harness

**Goal:** Enforce the layer import rules with import-linter. Add the pytest configuration (markers, default exclusions, socket block) plus smoke and socket-block tests, and add lint-imports and pytest to verify.py.

**Files to touch:** `.importlinter`, `pyproject.toml`, `tests/conftest.py`, `tests/unit/__init__.py`, `tests/unit/test_package_import.py`, `tests/unit/test_socket_block.py`, `scripts/verify.py`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create .importlinter with root_package=stealth_verify and include_external_packages=True. Write one forbidden contract per row of the AGENTS.md layer table, with forbidden modules listed below.
- contracts may not import: stealth_verify.core, stealth_verify.adapters, stealth_verify.providers, stealth_verify.plugins, seleniumbase, google.genai, PIL, httpx.
- core may not import: stealth_verify.adapters, stealth_verify.providers, stealth_verify.plugins, seleniumbase, google.genai, PIL, httpx.
- adapters may not import: stealth_verify.core, stealth_verify.providers, stealth_verify.plugins, google.genai, PIL, httpx.
- providers may not import: stealth_verify.core, stealth_verify.adapters, stealth_verify.plugins, seleniumbase.
- plugins may not import: stealth_verify.core, stealth_verify.adapters, stealth_verify.providers, seleniumbase, google.genai.
- Add an independence contract between stealth_verify.adapters, stealth_verify.providers and stealth_verify.plugins. Do not weaken any rule.
- Record in the ledger, as an open question for the user before roadmap Phase 1: plugins and the adapter must raise core exceptions (TerminalError/SV_EXTRA_MISSING/SV_SESSION_BUSY), but the layer table allows them only contracts.
- pytest config in pyproject.toml: testpaths=['tests'], norecursedirs including '.reference', '.venv' and 'node_modules'. Register the markers golden, compat, e2e, canary and live, each with a description. Use addopts='--strict-markers -m "not canary and not live"'.
- tests/conftest.py: add an autouse fixture that blocks outbound network for every test (unmarked unit, golden, compat and e2e) except tests marked canary or live. Patch socket.socket.connect, socket.socket.connect_ex, socket.create_connection and socket.getaddrinfo with monkeypatch.
- In the socket block, allow only 127.0.0.0/8, ::1, 'localhost' and AF_UNIX. Raise a dedicated `NetworkBlockedError(RuntimeError)` defined in conftest, naming the blocked host. Use no third-party plugin (no pytest-socket).
- tests/unit/test_package_import.py: import stealth_verify and each layer subpackage, and assert each module has a non-empty __doc__.
- tests/unit/test_socket_block.py: (a) connecting to 192.0.2.1:80 (TEST-NET-1, never routed) raises NetworkBlockedError; (b) getaddrinfo('example.invalid', 80) raises NetworkBlockedError. These two prove the block fires before any traffic.
- tests/unit/test_socket_block.py, continued: (c) a server socket bound to 127.0.0.1:0 accepts a client connect from the same test, so localhost stays allowed.
- Append to verify.py's check list, after mypy: lint-imports (resolve the console script from the active environment via shutil.which and fail loudly if missing, or call the import-linter CLI module), then `python -m pytest`, which uses addopts so canary and live stay excluded.

**Acceptance Criteria:**
- `uv run lint-imports` passes and reports every contract listed in the tasks.
- Temporarily adding `import seleniumbase` to stealth_verify/core/__init__.py makes lint-imports fail; the Writer reverts it after confirming.
- `uv run pytest --markers` lists golden, compat, e2e, canary and live. An unknown marker errors because of --strict-markers.
- The default `uv run pytest` run deselects canary and live tests. Pytest does not collect anything from .reference/.
- test_socket_block.py proves that non-localhost connect and DNS resolution raise NetworkBlockedError and that a localhost connection succeeds.
- test_package_import.py passes.
- verify.py now runs lint-imports and pytest after the step 1 checks, still stops at the first failure, and `uv run python scripts/verify.py` exits 0.
- No existing check in verify.py was removed or loosened, and no test is skipped. The ledger records the plugins/adapter-to-core exception open question.

### - [x] Faz 3: CI

**Goal:** Add a least-privilege GitHub Actions CI workflow that runs `uv run python scripts/verify.py` on Python 3.10–3.13, with actions pinned to full commit SHAs. Do not add canary, release, live-eval or Renovate.

**Files to touch:** `.github/workflows/ci.yml`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Approval gate (per .github/AGENTS.md): before creating anything under .github/, show the user the planned ci.yml content and the action SHAs, and get explicit approval.
- Look up the full 40-character commit SHAs for actions/checkout and astral-sh/setup-uv on github.com only. Pin `uses:` to the SHA with a trailing `# vX.Y.Z` comment, never to a tag.
- Triggers: push to main and loop/** branches, plus pull_request. Never use pull_request_target. Set top-level `permissions: contents: read` and no job-level escalation.
- Job `verify`: runs-on ubuntu-latest, strategy.fail-fast=false, matrix python-version ['3.10','3.11','3.12','3.13'].
- Job `verify` steps: checkout (persist-credentials: false); setup-uv pinned by SHA; `uv python install ${{ matrix.python-version }}`; `uv sync --locked --python ${{ matrix.python-version }}`; `uv run --python ${{ matrix.python-version }} python scripts/verify.py`.
- Rely on `sync_sb_reference.py --check --allow-missing` inside verify.py, since CI has no .reference/ checkout. Do not clone SeleniumBase in CI.
- No secrets, no continue-on-error, no canary.yml, release.yml, live-eval.yml or renovate.json. The doctor artifact upload is wired in Step 4, once doctor exists.
- If actionlint is installed, run it on ci.yml and record the result. Otherwise note that it was not available.
- Record the action SHAs and their versions in the ledger, and add a CHANGE_HISTORY.md entry.

**Acceptance Criteria:**
- The user explicitly approved creating .github/workflows/ci.yml before it was written.
- ci.yml has top-level permissions `contents: read`, no pull_request_target, and no continue-on-error.
- Every `uses:` line references a 40-hex-character commit SHA. No tag or branch refs.
- The matrix is exactly 3.10, 3.11, 3.12 and 3.13, and the only test command is `uv run ... python scripts/verify.py`.
- No canary, release, live-eval or Renovate files exist, and no secrets are referenced.
- `uv run python scripts/verify.py` still exits 0 locally. No check was removed from it.

### - [x] Faz 4: doctor prototype

**Goal:** Implement `python -m stealth_verify doctor` and `doctor --json`. The command statically introspects the installed seleniumbase without launching a browser and reports the version, each capability candidate method with its defining module, signature and how it reaches `sb`, the dom.read candidates, and any drift from the AGENTS.md 'Read upstream first' table.

**Files to touch:** `src/stealth_verify/adapters/seleniumbase/capabilities.py`, `src/stealth_verify/adapters/seleniumbase/__init__.py`, `src/stealth_verify/__main__.py`, `tests/unit/adapters/__init__.py`, `tests/unit/adapters/test_doctor_report.py`, `tests/unit/test_main_cli.py`, `scripts/verify.py`, `.github/workflows/ci.yml`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Before writing code, re-read and cite in CHANGE_HISTORY.md the upstream files below.
- Citation: .reference/seleniumbase/seleniumbase/core/sb_cdp.py. CDPMethods (line 23) and Chrome(CDPMethods) (4052). Methods: activate_cdp_mode 192, click 939, press_keys 1350, type 1361, evaluate 1463, get_title 1714, get_current_url 1729, get_html 1739, get_page_source 1744, get_element_html 2004, gui_click_element 2432, solve_captcha 2742, save_screenshot 3895.
- Citation: .reference/seleniumbase/seleniumbase/core/browser_launcher.py. uc_open_with_cdp_mode 661 builds a types.SimpleNamespace `cdp` (783) from CDPMethods (784) with attribute copies 830–997; driver.cdp at 1018; driver.solve_captcha at 1019. uc_gui_click_captcha 1770 and uc_gui_handle_captcha 2008 are attached to the driver via lambdas at about 6027/6042. driver.get_page_source = DM.get_page_source is at 301 (DM = sb_driver.DriverMethods, 164).
- Citation: .reference/seleniumbase/seleniumbase/fixtures/base_case.py. BaseCase 110; click 420, type 1113, press_keys 1151, get_current_url 1339, get_html 1359, get_page_source 1362, get_title 1381, execute_script 3547, save_screenshot 4624, activate_cdp_mode 5148. Runtime copies of uc_gui_* in get_new_driver (about 4586–4593); self.cdp/self.solve_captcha assignment at 5172–5174.
- Also read .reference/seleniumbase/seleniumbase/core/sb_driver.py (DriverMethods.get_page_source), help_docs/cdp_mode_methods.md, help_docs/method_summary.md, help_docs/uc_mode.md and examples/cdp_mode/ReadMe.md.
- In capabilities.py, add the strategy table AS DATA, not if/else: a tuple of frozen dataclass rows with fields capability, candidate, owner and reach. Rows: captcha.auto, captcha.gui_click, captcha.gui_keyboard, type.human, click.physical, click.plain, screenshot.element, plus dom.read candidates.
- Owner values: 'seleniumbase.core.sb_cdp.CDPMethods', 'seleniumbase.fixtures.base_case.BaseCase', 'seleniumbase.core.browser_launcher' (module function) or 'seleniumbase.core.sb_driver.DriverMethods'.
- Reach values: 'class_method', 'via_sb_cdp_namespace' or 'runtime_assignment'. Use typing.Literal or a plain str Enum, not StrEnum.
- In capabilities.py, implement `static_report() -> dict`. It imports seleniumbase lazily inside the function and only imports modules (no driver or browser creation). It reads seleniumbase.__version__ and resolves each row's owner via importlib + getattr.
- Each static_report() row gets: present (bool), defined_in (module:qualname), signature (str(inspect.signature)), parameters (name, kind, default repr), reach, and cdp_namespace_note for via_sb_cdp_namespace rows: "sb.cdp is a types.SimpleNamespace built in browser_launcher.uc_open_with_cdp_mode".
- For runtime_assignment rows, confirm the assignment site statically in the INSTALLED package by running inspect.getsource on BaseCase.get_new_driver and BaseCase.activate_cdp_mode and checking for 'self.uc_gui_click_captcha =', 'self.uc_gui_handle_captcha =' and 'self.solve_captcha = self.cdp.solve_captcha'. Record assignment_confirmed per row.
- Add a `drift` list: any row whose present/defined_in/reach no longer matches the expected table, which is a data constant mirroring adapters/seleniumbase/AGENTS.md. Missing methods are reported, never raised. A missing seleniumbase import yields a report with installed=false.
- Do not branch on seleniumbase.__version__ anywhere. Do not touch private `_` names. Use no print in the library: logging only, and the CLI writes output via sys.stdout.write.
- src/stealth_verify/__main__.py: an argparse CLI with subcommand `doctor` and flag `--json`. It only calls capabilities.static_report() and formats it: a human-readable table by default, or json.dumps(sort_keys=True, indent=2) with --json.
- Exit codes: 0 when seleniumbase is importable (drift is reported but does not fail), 2 when it is not.
- tests/unit/adapters/test_doctor_report.py, live-package case: on the installed package, every expected row is present and the version string is non-empty.
- tests/unit/adapters/test_doctor_report.py, fake-owner case: monkeypatch importlib/getattr resolution with a fake owner class that lacks gui_click_element. That row has present=false and appears in drift, with no exception.
- tests/unit/test_main_cli.py: run `python -m stealth_verify doctor --json` via subprocess with sys.executable. Assert exit 0, valid JSON, and the keys sb_version, methods, dom_read_candidates and drift.
- Append to verify.py: [python, -m, stealth_verify, doctor, --json], with output captured and parsed as JSON; the check fails if the output is not valid JSON.
- CI artifact (approval gate): ask the user before editing .github/workflows/ci.yml. If approved, add a step that writes doctor.json and uploads it with actions/upload-artifact pinned to a full commit SHA (name doctor-${{ matrix.python-version }}), with no permission changes. If not approved, record the deferral in the ledger.
- Record the confirmed method table (with the SimpleNamespace refinement) and any drift in .agents/memory/ledger.md.

**Acceptance Criteria:**
- `uv run python -m stealth_verify doctor` prints the SeleniumBase version (4.60.4 unless the lock changed) and one row per capability candidate. Each row shows its defining module/qualname, its signature and its reach (class_method / via_sb_cdp_namespace / runtime_assignment).
- `uv run python -m stealth_verify doctor --json` emits valid, deterministic (sort_keys) JSON with sb_version, methods, dom_read_candidates and drift.
- No browser or driver is launched, and the doctor tests run under the socket block without network access.
- The report covers solve_captcha, gui_click_element, press_keys, type, click, save_screenshot and activate_cdp_mode (CDPMethods); uc_gui_click_captcha and uc_gui_handle_captcha (browser_launcher, runtime_assignment); and BaseCase activate_cdp_mode, press_keys and save_screenshot.
- The dom.read candidates covered are CDPMethods.get_page_source, get_html, get_element_html, evaluate, get_title and get_current_url; BaseCase.get_page_source, get_html, get_title, get_current_url and execute_script; and DriverMethods.get_page_source.
- Each runtime_assignment row reports assignment_confirmed=true against the installed 4.60.4.
- A fake owner missing a method yields present=false and a drift entry, not an exception.
- All seleniumbase imports live under src/stealth_verify/adapters/seleniumbase/, `__main__.py` only calls the adapter, and lint-imports stays green.
- verify.py now also runs `doctor --json` and still exits 0. CHANGE_HISTORY.md cites the upstream file paths read.
- Any ci.yml change was explicitly approved by the user and uses a SHA-pinned upload-artifact.

### - [x] Faz 5: API snapshot and decisions

**Goal:** Meet the Phase 0 gate: commit tests/compatibility/sb_api_snapshot.json generated from the doctor introspection, a contract test that reports added/removed/changed signatures, an --update-snapshot option, a diff unit test, and ADRs for dom.read (with the doctor capability report embedded) and the PyPI package name.

**Files to touch:** `src/stealth_verify/adapters/seleniumbase/capabilities.py`, `tests/conftest.py`, `tests/compatibility/__init__.py`, `tests/compatibility/sb_api_snapshot.json`, `tests/compatibility/test_seleniumbase_contract.py`, `tests/unit/adapters/test_snapshot_diff.py`, `docs/decisions/0001-dom-read-capability.md`, `docs/decisions/0002-package-name.md`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- In capabilities.py, add the pure functions `api_snapshot(report) -> dict`, `diff_api_snapshots(old, new) -> dict` and `format_snapshot_diff(diff) -> str`.
- api_snapshot(report) keeps only sb_version and, per method key 'owner.name', the fields defined_in, reach, present and parameters.
- diff_api_snapshots(old, new) returns added, removed and changed. A changed entry records parameter-level details: parameter added, removed, renamed, kind changed or default changed.
- format_snapshot_diff(diff) renders that diff as human-readable text. The diff logic ignores sb_version for pass/fail; it reports version changes but does not fail on them, per the 'check capabilities, not versions' rule.
- In tests/conftest.py (the root conftest, because pytest_addoption must live there), add `--update-snapshot` (store_true, default False) and a fixture `update_snapshot` exposing it.
- tests/compatibility/test_seleniumbase_contract.py: set pytestmark = pytest.mark.compat. Build the current snapshot via api_snapshot(static_report()) and load sb_api_snapshot.json.
- Contract test failure: on a non-empty diff, pytest.fail with format_snapshot_diff output listing added, removed and changed signatures by name and parameter. A missing snapshot file fails with instructions; it never skips.
- Contract test with --update-snapshot: write the file with json.dumps(sort_keys=True, indent=2) plus a trailing newline and print the diff. Never auto-update without the flag.
- tests/unit/adapters/test_snapshot_diff.py: write a baseline snapshot to tmp_path, then a deliberately altered copy (one method removed, one added, one parameter renamed, one default changed). Assert that diff_api_snapshots finds exactly those four changes and that format_snapshot_diff names each. An identical snapshot yields an empty diff.
- Approval gate: ask the user before writing tests/compatibility/sb_api_snapshot.json. After approval, generate it with `uv run pytest tests/compatibility --update-snapshot`, which uses the same static_report() as `doctor --json`. Then re-run without the flag to confirm it is green.
- Add a CHANGE_HISTORY.md entry for the new snapshot (rubric item 4): SeleniumBase version and the methods covered.
- docs/decisions/0001-dom-read-capability.md, method table: for each session mode (WEBDRIVER/UC via BaseCase, CDP via SB()+activate_cdp_mode through the sb.cdp SimpleNamespace, PURE_CDP via sb_cdp.Chrome, and Driver()), list the DOM-reading methods with exact upstream paths and line numbers.
- ADR 0001 sources: sb_cdp.py CDPMethods.get_page_source 1744 / get_html 1739 / get_element_html 2004 / evaluate 1463 / get_title 1714 / get_current_url 1729; browser_launcher.py namespace copies 851/905/911/912/921/923 and driver.get_page_source 301; base_case.py get_page_source 1362 / get_html 1359 / get_title 1381 / get_current_url 1339 / execute_script 3547; sb_driver.py DriverMethods.get_page_source.
- ADR 0001 must also: propose a priority chain for dom.read (for example cdp.get_page_source, then BaseCase/Driver get_page_source), marked as a proposal for user approval with no code wired to the chain in Phase 0; embed the `doctor` text report for the installed version as the Phase 0 capability report; and list drift findings, including the SimpleNamespace refinement to the AGENTS.md table.
- docs/decisions/0002-package-name.md: query https://pypi.org/pypi/stealth-verify/json and https://pypi.org/pypi/stealth_verify/json with the web-fetch tool, NOT curl, and no browser. Record the date (2026-12-22), the HTTP status of each, and a note that PyPI normalizes names per PEP 503.
- ADR 0002 decision: 404 on both means 'available, keep stealth-verify'. If the name is taken, state the conflict and ask the user; do not rename anything.
- Record in the ledger: the snapshot SB version, the proposed dom.read chain (pending approval), the package name result, and the still-open plugins/adapter-to-core exception question.
- Run the phase-gate checklist mentally: the capability report (in ADR 0001) and sb_api_snapshot.json are both in the repo.

**Acceptance Criteria:**
- tests/compatibility/sb_api_snapshot.json exists, was written only after explicit user approval, is deterministic (sorted keys), and matches api_snapshot(static_report()) for the installed SeleniumBase.
- CHANGE_HISTORY.md has a matching snapshot entry.
- `uv run pytest tests/compatibility` passes without flags. Altering one parameter in the installed-vs-snapshot comparison (simulated in the unit test) produces a failure message naming the method and parameter.
- `--update-snapshot` is registered in tests/conftest.py, appears in `uv run pytest --help`, and is the only path that writes the snapshot.
- test_snapshot_diff.py detects added, removed, renamed-parameter and changed-default cases from tmp_path files and passes. The compat-marked contract test is collected by the default run.
- ADR 0001 lists the dom.read methods per session mode with exact .reference/seleniumbase/ file paths and line numbers, and contains the doctor capability report for the installed version.
- ADR 0002 records the PyPI JSON API results for both name spellings, obtained by web fetch (not curl), with the date and a decision or an escalation to the user.
- The ledger records the dom.read proposal, the package name result and the snapshot version. No code wires dom.read into an adapter yet (that is Phase 2).
- `uv run python scripts/verify.py` exits 0 with every check from Steps 1–4 still present. The Phase 0 gate is met: the capability report and sb_api_snapshot.json are in the repo.
