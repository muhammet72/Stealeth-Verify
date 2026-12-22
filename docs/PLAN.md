# stealth-verify — Roadmap Phase 4: Update pipeline and v0.1.0

- **Planner Model:** `claude-opus-5-5`
- **Generated At:** `2026-12-22 17:23`
- **Global Verify Command:** `uv run python scripts/verify.py`

## Original Request

Create the phased plan for roadmap Phase 4 — Update pipeline and v0.1.0 ONLY (see the "Active phase" table in AGENTS.md). Do NOT renumber the roadmap. The loop's phases 1..5 are the five steps inside roadmap Phase 4.

Repository context:
- Branch `loop/phase-4` has been created from `loop/phase-3` (because `main` did not yet contain Phase 0–3 commits). First commit updated `AGENTS.md` Active phase line to `Phase 4 — Update pipeline and v0.1.0`.
- `.reference/seleniumbase/` is verified read-only at `v4.60.4` (matches installed `seleniumbase 4.60.4`).
- Read ONLY these focused files (keep planning fast and concise):
  - `AGENTS.md` (Review rubric & Active phase)
  - `.github/AGENTS.md`
  - `.github/workflows/ci.yml`
  - `tests/AGENTS.md`
  - `pyproject.toml`
  - `README.md`
  - `CHANGELOG.md`
  - `docs/decisions/0002-package-name.md`
  - `src/stealth_verify/__init__.py`
  - `tests/fixtures/generate.py`
  - `tests/live/test_record_golden.py`
  - `.reference/seleniumbase/seleniumbase/__version__.py`

Verified full 40-char GitHub Action commit SHAs (all resolved on `github.com` via `git ls-remote --tags`, dereferenced to commit SHAs for annotated tags):
- `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`
- `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2`
- `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2`
- `actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2`
- `pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086 # v1.14.3`
- `actions/github-script@3a2844b7e9c422d3c10d287c895573f7108da1b3 # v9.0.0`

Strict scope & hard boundaries:
- Roadmap Phase 4 scope ONLY: `renovate.json`, `.github/workflows/canary.yml`, `.github/workflows/live-eval.yml`, `.github/workflows/release.yml`, `tests/canary/`, `tests/live/test_vision_eval.py`, deterministic multi-sample eval helper, `pyproject.toml` `v0.1.0` version + PyPI metadata (keeping dependencies 100% unchanged + `uv sync` so `uv.lock` matches `0.1.0`), `docs/decisions/0002-package-name.md` pre-release re-check, `README.md`, `CHANGELOG.md`, and unit tests for workflows/Renovate/eval-generator/packaging.
- ZERO new dependencies.
- ZERO live Gemini API calls (hard boundary #6). NEVER run `tests/live/`.
- ZERO canary network runs. NEVER run `tests/canary/`.
- NEVER read, open, or print `.env`.
- NEVER use `curl` or a browser (use Python `httpx` for the PyPI availability re-check).
- NEVER push, NEVER create git tags, NEVER commit to `main`.
- NEVER edit `.importlinter`, `tests/compatibility/sb_api_snapshot.json`, or `.reference/`.
- Keep `ci.yml` free of canary and live tests. Never use `pull_request_target`, `continue-on-error: true`, or plain-text secrets. Every `uses:` MUST be a 40-hex-char SHA.
- Python `>=3.10` (`ruff` bans `enum.StrEnum`, `typing.Self`, `typing.override`, `tomllib`, and `print` outside `scripts/`). Do NOT create `tests/__init__.py`.

Mandatory opening of `architecture_summary`:
1. Exact `## Review rubric` heading and items quoted verbatim from `AGENTS.md`.
2. Exact SeleniumBase version read from `.reference/seleniumbase/seleniumbase/__version__.py`.
3. Exact list of files read for this plan.

Required structure — EXACTLY 5 phases (IDs 1..5), in this exact order (keep each phase crisp and concrete):
1. **`renovate.json` & workflow/config policy tests**
   - Root `renovate.json`: daily schedule, `uv`/PEP 621 enabled, `packageRules` granting `automerge: true` (`automergeType: "pr"`) ONLY for `seleniumbase` and `google-genai` on `["minor", "patch"]`; `major` explicitly `automerge: false`; all other packages explicitly `automerge: false`.
   - `tests/unit/test_workflows_and_renovate.py`: validates `renovate.json` schema/auto-merge scope AND validates every `.github/workflows/*.yml` (parses via `yaml.safe_load`, every `uses:` is a 40-hex SHA, least-privilege `permissions:`, no `pull_request_target`, no `continue-on-error: true`, no plain-text secrets, `ci.yml` has no canary/live commands).
2. **Nightly canary workflow (`.github/workflows/canary.yml`) & `tests/canary/`**
   - `.github/workflows/canary.yml`: nightly `schedule` cron + `workflow_dispatch`, top-level `permissions: contents: read`, 3-target matrix (`locked`, `latest-pypi`, `sb-master`), `fail-fast: false`, `timeout-minutes: 30`, SHA-pinned actions only.
   - Matrix installs target SB version without mutating committed `uv.lock`; pre-fetches drivers; runs `doctor --json` + capability diff against `tests/compatibility/sb_api_snapshot.json` (uploading artifacts); runs `tests/compatibility`, `tests/e2e`, and `tests/canary`.
   - Failure-reporting job (`if: failure()`, `permissions: contents: read` + `issues: write`) uses SHA-pinned `actions/github-script` to open/comment on a GitHub issue with the `doctor` summary and capability diff — never opens a PR, never auto-merges.
   - `tests/canary/__init__.py` + `tests/canary/test_turnstile_canary.py` (`pytestmark = pytest.mark.canary`, excluded by default `addopts`, NEVER run locally): local HTML fixture embedding Cloudflare's documented test sitekeys (`1x00000000000000000000AA`, `2x00000000000000000000AB`, `3x00000000000000000000FF`) served on `127.0.0.1:0`.
   - Extend `tests/unit/test_workflows_and_renovate.py` to verify `canary.yml` matrix targets, least-privilege permissions, and issue-only failure reporting.
3. **Weekly live Vision eval workflow (`.github/workflows/live-eval.yml`) & multi-sample eval runner**
   - `.github/workflows/live-eval.yml`: weekly `schedule` + `workflow_dispatch`, NEVER on `push`/`pull_request`, top-level `permissions: contents: read`, `environment: live`, maps `secrets.GEMINI_API_KEY` to `SV_GEMINI_API_KEY`, sets `SV_LIVE=1` and `SV_VISION_MODEL_PRIMARY` from repo variable/dispatch input, uploads JSON eval report artifact (accuracy/pass count/call count only — zero answers, images, or keys).
   - Deterministic multi-sample generator helper in `tests/fixtures/generate.py` producing N (default 50) seeded Turkish color+number VisualQA cases in memory (zero committed PNG bloat) + `tests/unit/test_eval_generator.py` verifying determinism and zero external resources.
   - `tests/live/test_vision_eval.py` (`pytestmark = pytest.mark.live`, gated on `SV_LIVE=1`, NEVER run).
   - Extend `tests/unit/test_workflows_and_renovate.py` for `live-eval.yml` (`environment: live`, `secrets.GEMINI_API_KEY`, no `push`/`pull_request`).
4. **Release workflow (`.github/workflows/release.yml`) & `v0.1.0` packaging prep**
   - `.github/workflows/release.yml`: triggered ONLY by `push.tags: ["v*"]`, top-level `permissions: contents: read`.
     - `build-and-verify`: runs `scripts/verify.py`, builds wheel + sdist via `uv build`, verifies tag equals `v<project.version>`, uploads `dist/` artifact.
     - `publish` (`needs: build-and-verify`): `environment: pypi`, `permissions: id-token: write` (NO stored PyPI token, NO `contents: write`), downloads `dist/` via SHA-pinned `actions/download-artifact`, publishes via SHA-pinned `pypa/gh-action-pypi-publish`.
   - Re-check PyPI availability for `stealth-verify` and `stealth_verify` via Python `httpx` (NOT `curl`, NO browser) and append the dated pre-release result to `docs/decisions/0002-package-name.md`.
   - Bump `pyproject.toml` `version = "0.1.0"` and add PyPI metadata (`authors`, `keywords`, `classifiers`, `[project.urls]`) with ZERO dependency changes; run `uv sync` so `uv.lock` matches `0.1.0` (`uv sync --locked` stays green).
   - Add `tests/unit/test_packaging.py` verifying `pyproject.toml` metadata (`stealth-verify`, `0.1.0`, `>=3.10`, entry points, unchanged dep names) and `release.yml` policy rules in `test_workflows_and_renovate.py`.
5. **Production `README.md`, `CHANGELOG.md` (`v0.1.0`), & final Phase 4 verification**
   - Upgrade `README.md` for `v0.1.0`: installation (`uv add stealth-verify`), quickstart (`SB()`, `BaseCase`, `Driver()`, `sb_cdp.Chrome()`, default-deny `Policy`, `ChallengeHint`, `GeminiVisionProvider` env vars), `doctor [--json]`, supported challenges table, automated update pipeline overview (Renovate + Canary + Trusted Publishing), authorized-use & security boundaries, development commands.
   - Cut `## [0.1.0] - 2026-12-22` section in `CHANGELOG.md` (keeping `## [Unreleased]` at top).
   - Record all design choices under `Design Choices (Phase 4)` in `.agents/memory/ledger.md` and update `CHANGE_HISTORY.md`.

Verification command:
- `global_verify_cmd`: `"uv run python scripts/verify.py"`
- Every phase `verify_cmd`: `"uv run python scripts/verify.py"`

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

**SeleniumBase version:** `.reference/seleniumbase/seleniumbase/__version__.py` contains `__version__ = "4.60.4"`.

**Files read for this plan:** AGENTS.md (injected), CLAUDE.md (injected), .github/AGENTS.md, .github/workflows/ci.yml, tests/AGENTS.md, pyproject.toml, README.md, CHANGELOG.md, docs/decisions/0002-package-name.md, src/stealth_verify/__init__.py, tests/fixtures/generate.py, tests/live/test_record_golden.py, .reference/seleniumbase/seleniumbase/__version__.py. I also ran these read-only checks to settle feasibility: scripts/verify.py (full read); tests/compatibility/test_seleniumbase_contract.py (full read); src/stealth_verify/plugins/turnstile.py lines 86-164 (read), plus src/stealth_verify/plugins/AGENTS.md (auto-loaded); and Grep only on uv.lock (pyyaml/tomli), tests/conftest.py (socket guard), src/stealth_verify/config.py (Settings fields), docs/architecture.md (canary, live eval and release wording) and .git/config (remote url). I also ran a Glob for LICENSE*, existing workflows, scripts and tests/live.

**What this plan relies on:**
- (a) PyYAML 6.0.5 is already in uv.lock as an unconditional dependency of seleniumbase, so `yaml.safe_load` in tests adds no dependency. Gotcha: PyYAML turns the workflow key `on:` into the boolean `True`, so tests must read `doc.get("on", doc.get(True))`.
- (b) ruff bans `tomllib`, and `tomli` exists only for Python < 3.11. The packaging tests therefore use `importlib.metadata` on the installed editable dist plus regex checks on the text of pyproject.toml and uv.lock. They do not parse TOML.
- (c) `tests/conftest.py` already skips the socket guard for the `canary` and `live` markers, and `addopts` already excludes both. Neither changes.
- (d) `capabilities.api_snapshot`, `static_report`, `diff_api_snapshots` and `format_snapshot_diff` already exist in `stealth_verify.adapters.seleniumbase.capabilities`. The canary's capability diff is a thin read-only script over them and never writes the snapshot.
- (e) docs/architecture.md (lines 469-484) and tests/AGENTS.md permit Cloudflare's documented test sitekeys on a local page, nightly in CI only.
- (f) `TurnstilePlugin.verify()` returns True only when every Turnstile iframe and token input is gone. A real Cloudflare widget keeps both after it passes. The canary therefore asserts SeleniumBase and adapter behavior (token and callback), not `StealthVerifier` SOLVED. Changing the plugin is outside Phase 4, so this goes into the ledger as an open user question.
- (g) .git/config has no remote and the repo has no LICENSE file. The plan must not invent a repository URL or a copyright holder. `[project.urls]` and LICENSE are recorded as open questions to settle before tagging. `authors` uses a non-personal name.

**Architecture of this phase:**
- No changes to `src/` layers, `.importlinter`, `sb_api_snapshot.json`, `.reference/` or the default-deny policy.
- New artifacts are CI config: renovate.json and three workflows, all SHA-pinned with least privilege.
- `ci.yml` stays free of canary and live tests.
- New test code: tests/canary and tests/live/test_vision_eval.py, both never run by the agent.
- New helpers: an in-memory seeded eval generator in tests/fixtures/generate.py and scripts/capability_diff.py.
- Packaging: version 0.1.0 with dependencies unchanged; `uv sync` refreshes only the stealth-verify entry in uv.lock.
- Docs: README, CHANGELOG and ADR 0002.

**Policy tests:** one test module, tests/unit/test_workflows_and_renovate.py, grows in each step and enforces the .github/AGENTS.md rules. It checks SHA pins, permissions, no `pull_request_target`, no `continue-on-error: true`, no plain-text secrets, no `${{ inputs.* }}` or `${{ github.event.* }}` interpolation inside `run:`, `persist-credentials: false` on checkout, `GEMINI_API_KEY` only in live-eval.yml, and Renovate's auto-merge scope, which it checks by simulating rule order.

**What this phase cannot prove:** the Phase 4 gate is "the next real SB release merged with no manual intervention". That can only be observed after merge, once the user has installed the Renovate app, set branch protection with required CI checks, and created the `pypi` and `live` environments, the PyPI pending trusted publisher, the `GEMINI_API_KEY` secret and the `SV_VISION_MODEL_PRIMARY` variable. Step 5 documents these as user-run setup.

## Tech Stack

- Python >=3.10
- uv (package manager, uv build, uv.lock)
- hatchling (build backend)
- SeleniumBase 4.60.4 (PyPI dependency, read-only reference checkout)
- pytest (markers: golden, compat, e2e, canary, live)
- PyYAML 6.0.5 (already locked transitive dep of seleniumbase; tests only)
- Pillow (deterministic in-memory fixture generation)
- httpx (one-off PyPI name re-check)
- GitHub Actions (SHA-pinned: checkout, setup-uv, upload/download-artifact, github-script, pypa/gh-action-pypi-publish)
- Renovate (pep621/uv + github-actions managers)
- PyPI Trusted Publishing (OIDC)
- ruff, mypy, import-linter

## Phases

### - [x] Faz 1: renovate.json & workflow/config policy tests

**Goal:** Add a root renovate.json whose auto-merge covers only seleniumbase and google-genai minor/patch, and a unit test module that enforces the .github/AGENTS.md workflow rules on every .github/workflows/*.yml (only ci.yml for now).

**Files to touch:** `renovate.json`, `tests/unit/test_workflows_and_renovate.py`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create `renovate.json` with: `"$schema": "https://docs.renovatebot.com/renovate-schema.json"`, `"extends": ["config:recommended"]` (no automerge presets), `"timezone": "Europe/Istanbul"`, `"schedule": ["before 6am"]` (daily), `"enabledManagers": ["pep621", "github-actions"]` (pep621 covers pyproject.toml + uv.lock), top-level `"automerge": false`, `"lockFileMaintenance": {"enabled": false}`, `"labels": ["dependencies"]`.
- packageRules, in this exact order (Renovate applies later rules over earlier ones): (1) `{"matchPackageNames": ["*"], "automerge": false}`; (2) `{"matchManagers": ["pep621"], "rangeStrategy": "update-lockfile"}` so library ranges stay and only uv.lock moves within them; (3) `{"matchManagers": ["github-actions"], "pinDigests": true, "automerge": false}`; (4) `{"matchManagers": ["pep621"], "matchPackageNames": ["seleniumbase", "google-genai"], "matchUpdateTypes": ["minor", "patch"], "automerge": true, "automergeType": "pr"}`; (5) `{"matchUpdateTypes": ["major"], "automerge": false}` placed last so major always waits for approval.
- Create `tests/unit/test_workflows_and_renovate.py` (no network, pure file parsing with `json` and `yaml.safe_load`; PyYAML is an existing locked transitive dep, so nothing is added). Renovate tests: the schema URL is present; `extends` contains no entry with 'automerge' in it (case-insensitive); top-level `automerge` is False; a small in-test resolver applies packageRules in order (matching on matchPackageNames, including '*', matchUpdateTypes and matchManagers) and asserts the effective automerge is True exactly for (pep621, seleniumbase|google-genai, minor|patch) and False for (pep621, seleniumbase|google-genai, major), (pep621, pillow|pydantic|httpx|pytest, minor|patch|major) and (github-actions, actions/checkout, minor|patch|major); every automerge=True rule has `automergeType == "pr"`.
- Workflow tests, parametrized over `sorted(Path('.github/workflows').glob('*.yml'))`, with a helper `_triggers(doc)` that returns `doc.get('on', doc.get(True))` (PyYAML parses `on` as True). Each workflow must: (a) give every `uses:` value in any step the form `<owner>/<repo>[/path]@<40 lowercase hex>`, checked with `re.fullmatch(r'[\w.-]+/[\w./-]+@[0-9a-f]{40}', ...)`; (b) have a top-level `permissions` equal to `{'contents': 'read'}`; (c) give every job-level `permissions` only keys/values from an allowlist dict defined in the test (initially `{}` beyond contents: read; later steps extend it per file and job), with no `write-all`/`read-all` strings and no `pull-requests: write`; (d) have no `pull_request_target` trigger; (e) have no step or job with `continue-on-error` truthy; (f) contain no plain-text secrets (raw text scanned for `AIza[0-9A-Za-z_-]{35}`, `pypi-[A-Za-z0-9_-]{20,}`, `gh[pousr]_[A-Za-z0-9]{20,}`, and `password:`/`api-key:`/`token:` keys whose value is not a `${{ secrets.* }}` expression); (g) not interpolate `${{ inputs.`, `${{ github.event.` or `${{ github.head_ref` directly inside any `run:` string; (h) set `with.persist-credentials: false` on every `actions/checkout` step; (i) reference `secrets.GEMINI_API_KEY` only if the file is `live-eval.yml`.
- ci.yml-specific test: the raw text contains none of `tests/canary`, `tests/live`, `-m canary`, `-m live`, `SV_LIVE`, `GEMINI`; and every `run:` that calls pytest calls it via `scripts/verify.py` (no `-m` override).
- Add a test asserting that `pyproject.toml` `addopts` text still contains `-m "not canary and not live"` (regex on file text, no TOML parsing).

**Acceptance Criteria:**
- `renovate.json` is valid JSON; the in-test resolver proves auto-merge is True only for seleniumbase and google-genai minor/patch under pep621, and False for major and for every other package and manager.
- Every policy test passes on the existing `.github/workflows/ci.yml` without modifying ci.yml.
- No new dependency: pyproject.toml and uv.lock are unchanged in this step.
- No `tomllib` import, no `print`, no `tests/__init__.py` created; ruff and ruff format are clean.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 2: Nightly canary workflow (.github/workflows/canary.yml) & tests/canary/

**Goal:** Add a nightly canary that runs the compat, E2E and Turnstile-test-sitekey suites against locked, latest-PyPI and GitHub-master SeleniumBase without changing the committed uv.lock. On failure it only opens or comments on a GitHub issue that carries the doctor output and capability diff.

**Files to touch:** `.github/workflows/canary.yml`, `scripts/capability_diff.py`, `tests/unit/test_capability_diff.py`, `tests/canary/__init__.py`, `tests/canary/test_turnstile_canary.py`, `tests/unit/test_workflows_and_renovate.py`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create `scripts/capability_diff.py` (prints allowed under scripts/). It takes `--snapshot` (default `tests/compatibility/sb_api_snapshot.json`), `--output-json` and `--output-md`. It loads the snapshot read-only and computes `current = capabilities.api_snapshot(capabilities.static_report())` and `diff = capabilities.diff_api_snapshots(old, current)`. It writes JSON `{"has_changes": bool, "diff": diff}` plus the markdown from `capabilities.format_snapshot_diff(diff)`, and exits 0 whether or not there are changes (the compat test owns failing). Exit 2 only for a missing or unreadable snapshot. It never writes the snapshot path. Add `if __name__ == '__main__': raise SystemExit(main())`.
- Create `tests/unit/test_capability_diff.py`. Load the script via `importlib.util.spec_from_file_location`. With the committed snapshot copied to tmp_path, `has_changes` is False and both outputs exist. With a tmp copy that has one entry removed or altered, `has_changes` is True. A missing snapshot gives exit 2. In every case the committed `sb_api_snapshot.json` bytes are unchanged (compare its sha256 before and after).
- Create `.github/workflows/canary.yml`. Triggers: `schedule: - cron: '17 2 * * *'` and `workflow_dispatch:` only. Top-level `permissions: contents: read`, plus `concurrency: {group: canary, cancel-in-progress: false}`. Job `canary`: `runs-on: ubuntu-latest`, `timeout-minutes: 30`, `strategy: {fail-fast: false, matrix: {target: [locked, latest-pypi, sb-master]}}`. Steps: checkout (SHA `3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1`, `persist-credentials: false`); setup-uv (SHA `36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2`); `uv python install 3.10`; `uv sync --locked --python 3.10`. Then install the target into the venv only: for `latest-pypi`, `uv pip install --upgrade seleniumbase`; for `sb-master`, `uv pip install --upgrade "seleniumbase @ git+https://github.com/seleniumbase/SeleniumBase.git@master"` (step-level `if:` on matrix.target). Then `git diff --exit-code -- uv.lock pyproject.toml` to prove the lock was not mutated. Every later command uses `uv run --no-sync`, so uv does not re-sync back to the lock.
- Further canary job steps: pre-fetch drivers (`uv run --no-sync sbase get chromedriver` and `uv run --no-sync sbase get uc_driver`, as in ci.yml); `uv run --no-sync python -m stealth_verify doctor --json > doctor.json`; `uv run --no-sync python scripts/capability_diff.py --output-json capability-diff.json --output-md capability-diff.md`; tests `uv run --no-sync pytest tests/compatibility tests/e2e tests/canary -m "compat or e2e or canary"`. Upload artifact `canary-${{ matrix.target }}` (upload-artifact SHA `cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2`) with `if: always()`, containing doctor.json, capability-diff.json and capability-diff.md. No `continue-on-error`.
- Job `report-failure`: `needs: canary`, `if: failure()`, `runs-on: ubuntu-latest`, `timeout-minutes: 10`, job `permissions: {contents: read, issues: write}`. Steps: download-artifact (SHA `9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2`, `pattern: canary-*`, `path: canary-artifacts`); then actions/github-script (SHA `3a2844b7e9c422d3c10d287c895573f7108da1b3 # v9.0.0`). The script reads each `canary-artifacts/canary-*/doctor.json` and `capability-diff.md` with `fs` (missing files tolerated), builds a body with the run URL from `context.serverUrl/context.repo/context.runId` and a per-target summary truncated to 60000 chars, and searches open issues with label `canary` and title `Canary failure: SeleniumBase compatibility`. If one exists it calls `issues.createComment`, otherwise `issues.create` with labels `['canary']`. It never calls any pulls, merge or git API.
- Create `tests/canary/__init__.py` (empty, consistent with tests/live/__init__.py) and `tests/canary/test_turnstile_canary.py` with `pytestmark = pytest.mark.canary`. Read and cite in comments the reference files used: `.reference/seleniumbase/seleniumbase/core/sb_cdp.py` for `solve_captcha`/`__click_captcha(use_cdp=True)` and the text-wait method used; `.reference/seleniumbase/seleniumbase/undetected/cdp_driver/` for `sb_cdp.Chrome`. A module-level fixture serves inline HTML from `http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)` in a daemon thread, with no files under tests/fixtures/pages, so the existing no-'http' scan is unaffected. Route `/turnstile/<sitekey>` serves a page containing `<script src="https://challenges.cloudflare.com/turnstile/v0/api.js" async defer></script>`, `<div class="cf-turnstile" data-sitekey="..." data-callback="svOk" data-error-callback="svErr"></div>` and `<p id="result"></p>`, where `svOk` sets #result to 'ok' and `svErr` sets it to 'error'. Only the three documented test sitekeys are allowed: `1x00000000000000000000AA`, `2x00000000000000000000AB`, `3x00000000000000000000FF`.
- Canary cases, each on `sb_cdp.Chrome(headless=True)` closed in finally. No `time.sleep`; waits use SeleniumBase's own bounded text-wait with timeout <= 30s. (1) always-pass `1x...AA`: #result becomes 'ok' and the `[name="cf-turnstile-response"]` value is non-empty. (2) forced-interaction `3x...FF`: wrap the session in `SeleniumBaseAdapter`, assert `Capability('captcha.auto') in adapter.capabilities()`, call `adapter.run(Capability('captcha.auto'))`, then #result becomes 'ok'. (3) always-block `2x...AB`: #result becomes 'error' and it is never 'ok'. Docstring: never run locally; nightly CI only.
- Extend `tests/unit/test_workflows_and_renovate.py` for canary.yml: triggers are exactly {schedule, workflow_dispatch}; matrix.target == ['locked', 'latest-pypi', 'sb-master']; fail-fast is False; timeout-minutes == 30; report job has `if: failure()` and permissions exactly {contents: read, issues: write} (added to the per-file allowlist); the github-script step text contains `issues.create` and has no `pulls.`, `merge` or `createPullRequest`; `uv.lock` diff guard step exists; the pytest command includes tests/canary. Also assert canary.yml has no `secrets.` reference.

**Acceptance Criteria:**
- canary.yml passes every generic workflow policy test from step 1 plus the canary-specific tests.
- No step in canary.yml writes uv.lock or the snapshot; a `git diff --exit-code -- uv.lock pyproject.toml` guard step exists after the target install.
- The failure job can only open or comment on issues (no PR or merge API calls), with least-privilege `contents: read` + `issues: write`.
- tests/canary is collected but deselected by default addopts; `uv run pytest --collect-only -q` shows no canary test selected. The agent never runs tests/canary.
- test_capability_diff proves the committed sb_api_snapshot.json is never modified.
- ci.yml is unchanged and still has no canary/live references.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 3: Weekly live Vision eval workflow (.github/workflows/live-eval.yml) & multi-sample eval runner

**Goal:** Add a deterministic in-memory generator of N seeded VisualQA cases, a live eval test gated on SV_LIVE=1 that writes an accuracy-only JSON report, and a weekly/manual workflow that runs it only inside the protected `live` environment.

**Files to touch:** `tests/fixtures/generate.py`, `tests/unit/test_eval_generator.py`, `tests/live/test_vision_eval.py`, `.github/workflows/live-eval.yml`, `tests/unit/test_workflows_and_renovate.py`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- In `tests/fixtures/generate.py`, add `EVAL_BASE_SEED = 5000`, `EVAL_DEFAULT_SAMPLES = 50`, ASCII-only Turkish color words `EVAL_COLORS = ('Mavi', 'Mor', 'Pembe', 'Gri', 'Siyah', 'Beyaz', 'Turuncu', 'Lacivert', 'Bordo', 'Kahverengi')` and distractor names `EVAL_NAMES = ('Derya', 'Ahmet', 'Elif', 'Mehmet', 'Zeynep', 'Burak', 'Deniz', 'Can')`. Stay ASCII because Pillow's bundled `load_default` font may lack glyphs such as ı, ş, ğ. Add a frozen dataclass `EvalCase(index: int, seed: int, png: bytes, answer: str, parts: tuple[str, str])`.
- Refactor rendering minimally. Add `_render_color_number(rng, question, number) -> bytes` with the same drawing pipeline as `render_visual_qa_color_plus_number`, OR leave that function untouched and add a parallel `render_visual_qa_eval_case(seed)`. Either way the committed `visual_qa/color_plus_number/challenge.png` must stay byte-identical; the existing `test_fixtures_deterministic` proves this. `render_visual_qa_eval_case(seed)` uses `random.Random(seed)` to pick a color, a distractor name, the order in the question `Hangisi bir renktir? <a>, <b>`, and a 5-digit number via `rng.randint(10000, 99999)`. It returns `(png_bytes, answer=color+number, parts=(color, number))`.
- Add `generate_visual_qa_eval_cases(n: int = EVAL_DEFAULT_SAMPLES, base_seed: int = EVAL_BASE_SEED) -> list[EvalCase]`, with seed = base_seed + index. It raises ValueError for n < 1 and does not write files. Do NOT add it to `GENERATORS` (in-memory only, nothing committed).
- Create `tests/unit/test_eval_generator.py`. Tests: two calls return identical PNG bytes and answers; the default length is 50; seeds are unique and consecutive; each `answer == parts[0] + parts[1]`; `parts[0] in EVAL_COLORS`; `parts[1]` is a 5-digit str; each PNG opens with PIL as a 460x120 RGB image; n=0 raises ValueError; the file set and mtimes under `PAGES_ROOT` are unchanged before and after generation, so nothing is written. The existing socket guard enforces no network.
- Create `tests/live/test_vision_eval.py` with `pytestmark = pytest.mark.live` and a `live_settings` fixture copied in behavior from test_record_golden.py. It calls `pytest.fail` unless `SV_LIVE == '1'` and key and model are set via `Settings()`; it never reads `.env` and never logs the key. N comes from `SV_EVAL_SAMPLES` (default 50, positive int). Context: load `request.context_text` from `tests/golden/visual_qa_color_plus_number.json`; the field is `captchaInput`. For each case build `VisionRequest(image=png, mime='image/png', context_text=..., expected_fields=(InputField(field_id='captchaInput', selector='#captchaInput'),))` and call `GeminiVisionProvider.from_settings(settings).analyze(req)`. A `StealthVerifyError` counts as a failure; record only its `.code`. Pass means not refused and `fields['captchaInput'].value == case.answer`.
- The live eval writes the report JSON to `SV_EVAL_REPORT_PATH` (default `tmp_path / 'eval-report.json'`) with exactly these keys: `model`, `samples`, `passed`, `failed`, `refused`, `error_codes` (code -> count), `vision_calls`, `accuracy`, `base_seed`, `generated_at` (UTC date). It contains no answers, values, parts, images, prompts or keys. If `SV_EVAL_MIN_ACCURACY` is set, assert accuracy >= that float; otherwise report only, because the target is still to be set per docs/architecture.md and is recorded as an open question. Use `logging` with no answer text.
- Create `.github/workflows/live-eval.yml`. Triggers: `schedule: - cron: '23 3 * * 1'` and `workflow_dispatch` with inputs `model` (string, required: false) and `samples` (string, default '50'). No push or pull_request. Top-level `permissions: contents: read`. Job `live-eval`: `runs-on: ubuntu-latest`, `environment: live`, `timeout-minutes: 30`, with steps checkout (pinned SHA, persist-credentials false), setup-uv (pinned), `uv python install 3.12`, `uv sync --locked`. Then run `uv run pytest tests/live/test_vision_eval.py -m live` with step env `SV_LIVE: '1'`, `SV_GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}`, `SV_VISION_MODEL_PRIMARY: ${{ inputs.model || vars.SV_VISION_MODEL_PRIMARY }}`, `SV_EVAL_SAMPLES: ${{ inputs.samples || '50' }}`, `SV_EVAL_REPORT_PATH: eval-report.json`, `SV_EVAL_MIN_ACCURACY: ${{ vars.SV_EVAL_MIN_ACCURACY }}`. Inputs go only through env, never into the run string. Finally upload `eval-report.json` with `if: always()` as artifact `vision-eval-report` (pinned SHA). The workflow must not run `tests/live/test_record_golden.py`.
- Extend `tests/unit/test_workflows_and_renovate.py` for live-eval.yml: triggers are exactly {schedule, workflow_dispatch} (no push, pull_request or pull_request_target); every job has `environment` == 'live' (string or `{name: live}`); `secrets.GEMINI_API_KEY` appears only in step `env` and maps to `SV_GEMINI_API_KEY`; `SV_LIVE` is '1'; the pytest target is exactly `tests/live/test_vision_eval.py`; the artifact path is `eval-report.json`. Also assert that across all workflows `GEMINI_API_KEY` appears only in live-eval.yml and only inside a job with environment live.

**Acceptance Criteria:**
- The generator is deterministic and in memory: no new files under tests/fixtures/pages, and the committed color_plus_number challenge.png and meta.json still regenerate byte for byte.
- tests/live/test_vision_eval.py is deselected by default addopts and fails fast without SV_LIVE=1. The agent never runs it and makes zero Gemini calls.
- The report schema has no answer, image or secret fields; the schema keys are documented in the test module docstring.
- live-eval.yml passes all generic policy tests plus the live-eval-specific ones; the secret is used only in `environment: live`.
- No new dependency; pyproject.toml and uv.lock are unchanged in this step.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 4: Release workflow (.github/workflows/release.yml) & v0.1.0 packaging prep

**Goal:** Add tag-triggered trusted-publishing release automation, re-check the PyPI name, and bump the package to 0.1.0 with PyPI metadata, without changing any dependency.

**Files to touch:** `.github/workflows/release.yml`, `pyproject.toml`, `uv.lock`, `docs/decisions/0002-package-name.md`, `tests/unit/test_packaging.py`, `tests/unit/test_workflows_and_renovate.py`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Create `.github/workflows/release.yml`. Trigger: `on: push: tags: ['v*']` only. Top-level `permissions: contents: read`; `concurrency: {group: release, cancel-in-progress: false}`.
- Job `build-and-verify` (`runs-on: ubuntu-latest`, `timeout-minutes: 30`). Steps: checkout (pinned, persist-credentials false); setup-uv (pinned); `uv python install 3.10`; `uv sync --locked --python 3.10`; pre-fetch drivers as in ci.yml; `uv run python scripts/verify.py`. Verify the tag with step env `TAG: ${{ github.ref_name }}` and run `uv run python -c "import importlib.metadata as m, os, sys; v = m.version('stealth-verify'); sys.exit(0 if os.environ['TAG'] == 'v' + v else f'tag {os.environ[\"TAG\"]} != v{v}')"` (or an equivalent heredoc script). Then `uv build` into `dist/`. Upload artifact `dist` (pinned upload-artifact SHA, `path: dist/`, `if-no-files-found: error`).
- Job `publish`: `needs: build-and-verify`, `runs-on: ubuntu-latest`, `timeout-minutes: 15`, `environment: {name: pypi, url: https://pypi.org/project/stealth-verify/}`, job `permissions: {id-token: write}` (no contents: write, no stored token). Steps: download-artifact (SHA `9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2`, `name: dist`, `path: dist/`), then `pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086 # v1.14.3` with no `password`/`user` inputs.
- Re-check the PyPI name with a Python one-off via uv, never curl or a browser: `uv run python -c` that calls `httpx.get(url, timeout=15, follow_redirects=False)` for `https://pypi.org/pypi/stealth-verify/json` and `https://pypi.org/pypi/stealth_verify/json` and prints only the status codes. Append a section `## Pre-release re-check (2026-12-22)` to `docs/decisions/0002-package-name.md` with the same table format (URL, status, interpretation) and a one-line conclusion. If either status is not 404, STOP the step and report to the user instead of continuing; do not change the package name.
- Edit `pyproject.toml`. Set `version = "0.1.0"`. Add `authors = [{ name = "stealth-verify contributors" }]` (no personal name or email), `keywords = ["seleniumbase", "verification", "turnstile", "captcha", "testing", "authorized-testing"]` and `classifiers` = Development Status :: 3 - Alpha; Intended Audience :: Developers; License :: OSI Approved :: MIT License; Operating System :: OS Independent; Programming Language :: Python :: 3; Programming Language :: Python :: 3 :: Only; Programming Language :: Python :: 3.10; 3.11; 3.12; 3.13; Topic :: Software Development :: Testing; Typing :: Typed (only if `src/stealth_verify/py.typed` already exists, otherwise omit). Add `[project.urls]` with entries ONLY if a real repository URL exists. .git/config has no remote, so do NOT invent one: omit `[project.urls]` and leave it as an open question (step 5 ledger). Do not touch `dependencies`, `optional-dependencies`, `dependency-groups`, entry points or tool sections.
- Run `uv sync` once (no `uv add`, no upgrade flags) so the `stealth-verify` package entry in uv.lock reads `version = "0.1.0"`. Confirm that `uv sync --locked` succeeds and that the uv.lock diff touches only the stealth-verify entry.
- Create `tests/unit/test_packaging.py` (no TOML parser, no tomllib). Using `importlib.metadata.metadata('stealth-verify')`, assert: Name == 'stealth-verify'; Version == '0.1.0'; Requires-Python == '>=3.10'; the `stealth_verify.plugins` entry points are exactly {turnstile: stealth_verify.plugins.turnstile:TurnstilePlugin, visual_qa: stealth_verify.plugins.visual_qa:VisualQAPlugin}; the set of non-extra `Requires-Dist` names (normalized, marker-free) == {seleniumbase, google-genai, pillow, pydantic, pydantic-settings, httpx, typing-extensions}; classifiers include all four Python 3.10–3.13 entries and the MIT classifier; no Author-email header. Text checks: `pyproject.toml` matches `^version = "0.1.0"$` and has no `.dev`; uv.lock has a `name = "stealth-verify"` block followed by `version = "0.1.0"`; neither pyproject.toml nor any metadata value contains 'example.com' or '<' placeholder URLs.
- Extend `tests/unit/test_workflows_and_renovate.py` for release.yml: triggers are exactly `{push: {tags: ['v*']}}` (no branches, pull_request or workflow_dispatch); `publish.needs` includes 'build-and-verify'; publish `environment` name is 'pypi'; publish permissions == {'id-token': 'write'} (added to the allowlist only for this file and job); no job grants `contents: write`; the publish step `with` has no password, user or token key; the raw text has no `secrets.`; build-and-verify runs `scripts/verify.py` and `uv build` and references `github.ref_name` only through `env`.

**Acceptance Criteria:**
- release.yml passes all generic policy tests plus the release-specific ones; publishing uses OIDC trusted publishing only.
- ADR 0002 has a dated 2026-12-22 pre-release re-check section recorded with httpx; the step halts and reports to the user if the name is no longer available.
- pyproject.toml version is 0.1.0 with authors, keywords and classifiers added and the dependency lists byte-identical to before; no invented URLs.
- uv.lock changes only in the stealth-verify entry, and `uv sync --locked` succeeds.
- test_packaging passes, and the generic workflow tests still pass for ci.yml, canary.yml and live-eval.yml.
- No push, no git tag created, nothing committed to main.
- `uv run python scripts/verify.py` exits 0.

### - [x] Faz 5: Production README.md, CHANGELOG.md (v0.1.0), & final Phase 4 verification

**Goal:** Publish user-facing v0.1.0 docs that match the real API, cut the 0.1.0 changelog section, record the Phase 4 design choices and open questions in the engineering logs, and leave the full verification green.

**Files to touch:** `README.md`, `CHANGELOG.md`, `tests/unit/test_docs.py`, `.agents/memory/ledger.md`, `CHANGE_HISTORY.md`

**Verify Command:** `uv run python scripts/verify.py`

**Tasks:**
- Before writing the quickstart, read the real signatures in `src/stealth_verify/verifier.py`, `src/stealth_verify/contracts/` (Policy, ExternalAIPolicy, ChallengeHint, VerificationResult, Status) and `src/stealth_verify/config.py`, so every name, field and keyword in README is real. Do not document anything that does not exist.
- Rewrite `README.md` for v0.1.0 with these sections: Status (v0.1.0, alpha); Installation (`uv add stealth-verify`, noting that the cv/audio extras are placeholders for Phase 5); Quickstart, with separate python code blocks for `SB()` context manager, `BaseCase`, `Driver()` and `sb_cdp.Chrome()`, each passing the session to `StealthVerifier().verify(session, hint=...)`. Show default-deny `Policy()` returning BLOCKED and an explicit allowlist for the user's own domain with `plugins={'turnstile': True}`. Show a VisualQA example that needs `external_ai` enabled plus `ChallengeHint(image_selector=..., submit_selector=...)`. Show GeminiVisionProvider configuration via env vars `SV_GEMINI_API_KEY` and `SV_VISION_MODEL_PRIMARY` (optional `SV_VISION_MODEL_FALLBACK`), with no real keys and no hard-coded model names.
- More README sections: `python -m stealth_verify doctor [--json]`; the supported challenges table (Turnstile, VisualQA, Grid/Slider/Audio deferred to Phase 5); Automated update pipeline (Renovate daily, auto-merge only seleniumbase/google-genai minor/patch when CI is green; nightly canary with locked/latest/master that opens issues only; weekly live Vision eval in the protected `live` environment; tag-triggered PyPI Trusted Publishing); Maintainer setup (user-run, one-time): install the Renovate app, protect `main` with required CI checks, create environments `pypi` and `live` with reviewers, register a PyPI pending trusted publisher for release.yml/environment pypi, add secret `GEMINI_API_KEY` and variable `SV_VISION_MODEL_PRIMARY` (optional `SV_EVAL_MIN_ACCURACY`); Authorized use & security boundaries (default-deny, no own stealth code, SeleniumBase not forked, minimal external AI data); Development commands from AGENTS.md; Built on SeleniumBase.
- Edit `CHANGELOG.md`. Keep the header and an empty `## [Unreleased]` at the top. Add `## [0.1.0] - 2026-12-22` below it, move all current Unreleased entries into it under `### Added`, and add packaging and pipeline bullets: first PyPI release metadata, Renovate config, canary/live-eval/release workflows. Add no compare-link references, because the repository URL is unknown.
- Create `tests/unit/test_docs.py`. Assert: README contains `uv add stealth-verify`, `doctor --json`, `Policy()`, `authorized`, `default-deny` and each of `SB(`, `BaseCase`, `Driver(`, `sb_cdp.Chrome(`; every ```python fenced block in README parses with `ast.parse`; README has no `AIza`, `sk-` or `pypi-` token patterns; in CHANGELOG `## [Unreleased]` appears before `## [0.1.0] - 2026-12-22`, there is exactly one 0.1.0 heading, and the version in it equals `importlib.metadata.version('stealth-verify')`.
- Append to `.agents/memory/ledger.md` a milestone with a `Design Choices (Phase 4)` subsection covering: Renovate rule ordering and update-lockfile; canary venv-only installs with `uv run --no-sync` and the uv.lock diff guard; capability_diff.py read-only; issue-only failure reporting; the in-memory eval generator with ASCII-only colors and base seed 5000; the report schema without answers; release OIDC with tag/version check; tests use PyYAML (existing transitive dep) and importlib.metadata instead of TOML parsing. Add Known Gotchas: PyYAML `on` -> True; TurnstilePlugin.verify() requires the widget to vanish, but real Cloudflare widgets persist after pass, so the canary asserts SB/adapter token behavior instead. Add Open user questions: the [project.urls] repository URL; a LICENSE file and copyright holder before tagging; the live-eval accuracy target (SV_EVAL_MIN_ACCURACY); whether TurnstilePlugin.verify should accept a filled token; first-run confirmation of the 2x sitekey error-callback in canary. Add Next Actions: the user does the maintainer setup, then tags v0.1.0 by hand; the Phase 4 gate is observed on the next SB release.
- Update `CHANGE_HISTORY.md` with the Phase 4 entry (goal, changes, files, blast radius, verification). State explicitly that `sb_api_snapshot.json`, `.importlinter`, `ci.yml` and the dependency lists were not changed, and that no live, canary or Gemini runs, pushes or tags happened.
- Run the full `uv run python scripts/verify.py` and confirm it is green. Do not run tests/canary or tests/live, do not push, and do not create a tag.

**Acceptance Criteria:**
- README documents only APIs that exist in src/ (the quickstart code blocks parse, and the names match the source), and covers installation, the four session types, default-deny policy, ChallengeHint, Gemini env vars, doctor, the challenge table, the update pipeline, maintainer setup and authorized use.
- CHANGELOG has `## [Unreleased]` at the top followed by `## [0.1.0] - 2026-12-22` holding the moved entries; test_docs passes.
- The ledger has a `Design Choices (Phase 4)` section and the open questions listed above; CHANGE_HISTORY.md has the Phase 4 entry.
- No changes to src/, .importlinter, sb_api_snapshot.json, .reference/, ci.yml, or the dependency declarations in this step.
- `uv run python scripts/verify.py` exits 0 with every check green.
