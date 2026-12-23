# stealth-verify — Agent rules

This file is the shared rule source for Claude Code and Antigravity. Tool-specific additions live in `CLAUDE.md` and `.agents/rules/`. All architecture decisions are in `docs/architecture.md` (exported from the Claude Doc "stealth-verify — Revised architecture (v2)"). Read the relevant section before changing a layer's design. If this file and that document disagree, stop and ask the user.

## The project in one sentence

An independent Python SDK that, given a host application's SeleniumBase session, detects a verification challenge, solves it only if the policy allows, verifies the result, and returns a typed `VerificationResult`. SeleniumBase is not forked; it is used as a PyPI dependency.

## Hard boundaries (never relax)

1. **Central `DEFAULT_DENY` switch (default `False`).** Default-deny enforcement is controlled solely by `stealth_verify.core.policy.DEFAULT_DENY`, which defaults to `False` (blocking nothing). Do not add separate default-deny rules outside that switch.
2. **We do not write our own stealth code.** No fingerprint changes, user-agent spoofing, proxy rotation, or custom mouse/keyboard humanizer. If such behavior is needed, use SeleniumBase's own methods through the adapter.
3. **Do not touch secrets.** Never read, print, log, or put into tests `.env`, API keys, or tokens. The Gemini key comes only from config as a `SecretStr`.
4. **Never fork or copy SeleniumBase.** It is a PyPI dependency. The reference checkout (below) is for reading only: never edit it, import from it, or copy code out of it. Use `adapters/seleniumbase/patches.py` for upstream bugs (see that folder's AGENTS.md).
5. **No live Gemini calls.** Unless the user explicitly asks, do not run `tests/live/` and do not make paid API calls.

## SeleniumBase baseline

stealth-verify is built on top of SeleniumBase (github.com/seleniumbase/SeleniumBase). Two copies of SeleniumBase exist, with different jobs:

| Copy               | Where                                                                        | Used for                                              |
| ------------------ | ---------------------------------------------------------------------------- | ----------------------------------------------------- |
| Installed package  | the project virtualenv, pinned by `uv.lock`                                  | The only copy our code imports and runs               |
| Reference checkout | `.reference/seleniumbase/` (gitignored), on the tag of the installed version | Reading source, `examples/cdp_mode/` and `help_docs/` |

- Before relying on any SeleniumBase behavior, read its implementation in the reference and cite the file path in the plan, ledger or PR. Never work from memory of the SeleniumBase API.
- Keep the reference on the installed version: run `uv run python scripts/sync_sb_reference.py` after `uv.lock` changes (before seleniumbase is installed: `--latest`).
- Several methods are attached to the `sb` object at runtime rather than defined on `BaseCase` (for example `solve_captcha`, `uc_gui_click_captcha`). Look for where upstream assigns them, not only where classes define them.

## Layers and import rules

Dependencies flow inward only. `lint-imports` enforces this in CI.

| Layer     | Folder                                      | May import                             | Section rules                                        |
| --------- | ------------------------------------------- | -------------------------------------- | ---------------------------------------------------- |
| contracts | `src/stealth_verify/contracts/`             | stdlib, pydantic, typing_extensions    | `src/stealth_verify/contracts/AGENTS.md`             |
| core      | `src/stealth_verify/core/`                  | contracts                              | `src/stealth_verify/core/AGENTS.md`                  |
| adapter   | `src/stealth_verify/adapters/seleniumbase/` | contracts, seleniumbase                | `src/stealth_verify/adapters/seleniumbase/AGENTS.md` |
| providers | `src/stealth_verify/providers/`             | contracts, google-genai, pillow, httpx | `src/stealth_verify/providers/AGENTS.md`             |
| plugins   | `src/stealth_verify/plugins/`               | contracts (protocols only)             | `src/stealth_verify/plugins/AGENTS.md`               |
| tests     | `tests/`                                    | anything                               | `tests/AGENTS.md`                                    |
| CI/CD     | `.github/`                                  | —                                      | `.github/AGENTS.md`                                  |

Before working in a folder, read that folder's AGENTS.md. The tools load it automatically; if it did not load, open it yourself.

## Commands

The package manager is `uv`. Do not use `pip install`. To add a dependency use `uv add`, and ask the user first.

```bash
uv sync                                   # install, including the dev group
uv sync --all-extras                      # include [cv] and [audio]
uv run pytest -m "not e2e and not live"   # fast tests (unit, golden, lazy import)
uv run pytest -m e2e                      # real SeleniumBase + local fixture pages
uv run pytest tests/compatibility         # SeleniumBase contract tests
uv run ruff check . && uv run ruff format --check .
uv run mypy src
uv run lint-imports
uv run python -m stealth_verify doctor    # SB version, mode, capability report
uv run python scripts/sync_agent_config.py --check
uv run python scripts/verify.py           # every check above that exists so far; the loop's verify_cmd
uv run python scripts/sync_sb_reference.py          # reference checkout on the installed SB version
uv run python scripts/sync_sb_reference.py --check  # exit 1 if missing, modified or on the wrong tag
```

If one of these commands does not exist yet, the project is in Phase 0. First complete the Phase 0 task that sets it up.

## Code conventions

- **Python `>=3.10`.** Do not use 3.11+ features directly: `enum.StrEnum`, `typing.Self`, `tomllib`, `ExceptionGroup`, `except*`, the PEP 695 `type` statement and generic syntax, `typing.override`. Use `typing_extensions` or `contracts/_compat.py` instead.
- **Pydantic v2.** Models are `frozen=True` by default. Every public field has a type and a description.
- **No global mutable state.** The registry, policy, and provider client belong to the verifier instance.
- **Error codes.** Every exception carries a stable code with the `SV_` prefix. If you add a code, add it to the table in `core/exceptions.py` and to its test.
- **Logging.** No `print`; use `logging`. Never log images, answer text, cookies, or full URLs.
- **Language.** Code, comments, docstrings, test names, commit messages, and documentation are in English. Reply to the user in the language they write in.
- **No change without a test.** Every behavior change adds or updates a test.

## Workflow

1. Before starting, check the "Active phase" section below. Ask the user before starting work outside the active phase.
2. Keep changes small: one PR, one topic.
3. Run the `pr-ready` skill before finishing. Work is not done until every check is green.
4. Branch names: `feat/...`, `fix/...`, `chore/...`, `compat/sb-<version>`. Commit messages follow Conventional Commits.
5. No direct pushes to `main`, no force pushes.

## Agent loop (Claude–Gemini)

Development runs through the `claude-gemini-loop` skill in Antigravity.

- **Roles.** Gemini is the only writer. Claude Code is the read-only planner and reviewer (Read, Glob, Grep). While a loop run is active, nobody else writes to the repo.
- **Terms.** One loop run covers one roadmap phase from the "Active phase" table below. The loop's own "phases" are steps inside that roadmap phase. Never renumber the roadmap.
- **Branch.** A run works on `loop/phase-<N>`, created from `main`. The loop's checkpoint commits (`phase-N: <title>`) are allowed on that branch only. The PR to `main` is squash-merged with a Conventional Commits title. The loop never pushes.
- **Verification.** Every step's `verify_cmd` is `uv run python scripts/verify.py`. The script only grows: removing, skipping or loosening a check is a blocker.
- **Logs.** `CHANGE_HISTORY.md` and `.agents/memory/ledger.md` are the loop's engineering memory. `CHANGELOG.md` is for users (public API changes, releases). Do not mix them.
- **Stop.** If the loop halts at its retry cap, or a step would need an architecture change, stop and report to the user. Do not work around it.

## Review rubric

The loop reviewer and the `pr-ready` skill both use this list. Any item is a **blocker** (FAIL). Style alone is never a blocker.

1. A hard boundary above is broken: separate default-deny rule added outside `DEFAULT_DENY`, own stealth or humanizer code, a secret read or logged, SeleniumBase source copied, a live Gemini call without user approval.
2. An import rule from the layer table is broken.
3. A check in `scripts/verify.py` was removed, skipped or loosened, or a test was deleted, skipped or weakened to go green.
4. `tests/compatibility/sb_api_snapshot.json` changed without a matching entry in `CHANGE_HISTORY.md`.
5. A behavior change has no test.
6. Code that does not run on Python 3.10 (`StrEnum`, `Self`, `tomllib`, `except*`, PEP 695).
7. Work outside the current step, or outside the active roadmap phase.
8. A new dependency that was not in the approved plan.

Warnings only (never blockers): naming, docstring wording, small refactors, a SeleniumBase-dependent change that cites no upstream file.

## Active phase

**Active phase: Phase 5 — Expansion.** Only the `phase-gate` skill proposes a phase change, and the user approves it.

| Phase | Scope                                                                                 | Gate                                                     |
| ----- | ------------------------------------------------------------------------------------- | -------------------------------------------------------- |
| 0     | Repo, uv, CI skeleton, import-linter, `doctor` prototype, PyPI name check             | Capability report and `sb_api_snapshot.json` in the repo |
| 1     | contracts, exceptions, config, policy, audit, budget, registry, orchestrator          | All unit tests and `lint-imports` green                  |
| 2     | SeleniumBase adapter, session normalizer, capabilities, contract tests, fixture pages | Contract and fixture E2E green for all 4 session types   |
| 3     | TurnstilePlugin, VisualQAPlugin, GeminiVisionProvider                                 | Fixture E2E and golden green, live eval meets target     |
| 4     | Renovate, canary, release workflow, README, v0.1.0                                    | The next SB release merged with no manual intervention   |
| 5     | Async API, grid/slider/audio decisions                                                | User decision                                            |

## Skills

The source of the skills is `.agents/skills/`. `.claude/skills/` is a copy generated by `scripts/sync_agent_config.py`. Run that script after editing a skill.

| Skill              | When                                                                    |
| ------------------ | ----------------------------------------------------------------------- |
| `sb-compat-update` | A SeleniumBase release PR or a canary issue arrives                     |
| `add-capability`   | Adding a new capability or strategy candidate to the adapter            |
| `new-plugin`       | Adding a new challenge plugin                                           |
| `fixture-page`     | Generating a local test challenge page and an image with a known answer |
| `vision-golden`    | Adding or updating Vision golden responses                              |
| `phase-gate`       | Checking whether the active phase's gate is met                         |
| `pr-ready`         | Before finishing any piece of work                                      |

## When unsure

If this file, the section AGENTS.md files, and the architecture document are silent on a topic: do not guess, ask the user one clear question. For hard-to-reverse work (adding a dependency, changing a workflow, updating a snapshot, pushing) always ask first.
