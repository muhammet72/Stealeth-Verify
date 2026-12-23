---
name: pr-ready
description: Before calling a piece of work done, runs all local stealth-verify checks, audits layer boundaries and hard rules, and drafts a PR description. Use at the end of every code change, before a commit or PR.
---

# Pre-PR check

## 1. Automated checks

If `scripts/verify.py` exists, run `uv run python scripts/verify.py`; it is the canonical list and must cover everything below. Otherwise run these in order, stopping to fix at the first red one:

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run lint-imports
uv run pytest -m "not e2e and not live and not canary" -q
uv run pytest tests/compatibility -q
uv run pytest -m e2e -q                       # if the adapter, a plugin, or a fixture changed
uv run python scripts/sync_agent_config.py --check
```

## 2. Manual review

On `git diff origin/main --stat` and `git diff origin/main`, every item in the "Review rubric" in `AGENTS.md` must pass. In addition:

- [ ] The changed files belong to a single topic. If not, split the PR.
- [ ] `seleniumbase` is imported only inside `adapters/seleniumbase/`.
- [ ] `google.genai` is imported only inside `providers/`.
- [ ] If `policy.py` changed, the central `DEFAULT_DENY` switch works as documented (default `False`, blocks nothing when `False`).
- [ ] No new stealth, fingerprint, or humanizer code.
- [ ] Paid live Gemini tests (`tests/live/`) are not run without user approval.
- [ ] No image, answer, cookie, full URL, or key is written to logs.
- [ ] No feature missing from Python 3.10 is used (`StrEnum`, `Self`, `tomllib`, `except*`, PEP 695).
- [ ] Every behavior change has a test.
- [ ] If the public API changed, `CHANGELOG.md` is up to date.
- [ ] If skills changed, `.claude/skills/` is in sync.

## 3. PR description draft

```markdown
## What changed
<1-3 sentences>

## Why
<related phase, issue, or decision>

## How it was tested
- <command>: <result>

## Checklist
- [x] ruff, mypy, lint-imports
- [x] unit + compat (+ e2e)
- [x] agent config in sync
```

Show the draft to the user. Pushing and opening a PR need user approval.
