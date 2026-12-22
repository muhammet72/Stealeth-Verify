---
name: sb-compat-update
description: Checks whether a new SeleniumBase release is compatible with stealth-verify and, if needed, fixes it inside the adapter layer only. Use when Renovate opens a seleniumbase release PR, when the nightly canary opens an issue, or when a contract test turns red.
---

# SeleniumBase compatibility update

Goal: bring in the new SeleniumBase release while keeping every change inside `src/stealth_verify/adapters/seleniumbase/`. Plugins, core, and the public API do not change in this work.

## 1. Establish the current state

```bash
uv tree --package seleniumbase --depth 0          # installed version
git diff origin/main -- uv.lock | grep -A2 'name = "seleniumbase"'   # old → new
uv run python -m stealth_verify doctor            # capability report
uv run pytest tests/compatibility -q              # contract tests
```

Note the old and new version numbers. If you came from a canary issue, compare the `doctor` output in the issue with your local output.

## 2. Read the upstream change

Move the reference checkout to the new version and diff the files we depend on:

```bash
uv run python scripts/sync_sb_reference.py
git -C .reference/seleniumbase diff v<old> v<new> --stat
git -C .reference/seleniumbase diff v<old> v<new> -- seleniumbase/core/sb_cdp.py seleniumbase/core/browser_launcher.py seleniumbase/fixtures/base_case.py
```

Also read SeleniumBase's GitHub release notes (`github.com/seleniumbase/SeleniumBase/releases`). Keep only what concerns methods we use: `solve_captcha`, `uc_gui_click_captcha`, `uc_gui_handle_captcha`, `activate_cdp_mode`, `cdp.*`. The `capabilities.py` table has the full list.

## 3. Classify the difference

Put every difference in the contract test output into one of these four groups:

| Situation | What to do |
| --- | --- |
| A new, better method was added | Add it to the table as a candidate with the `add-capability` skill |
| A signature changed (parameter name, order, default) | Adapt the call in `capabilities.py` |
| A method was removed | If the chain has another candidate, test that it falls back to it. If not, confirm the capability returns `UNSUPPORTED` and tell the user |
| Behavior bug (same signature, broken result) | Write a time-limited patch in `patches.py` (step 4) |

## 4. If a patch is needed

1. First check whether an upstream issue exists. If not, draft the issue text and show it to the user. Do not open the issue without the user's approval.
2. Write the patch in `patches.py` with an `applies_to` version range. Put the upstream link in its docstring.
3. Add a test to `tests/compatibility/test_patch_expiry.py` that turns red once upstream is fixed.

## 5. Update the snapshot

Only after you understand the cause of the difference and steps 3–4 are done:

```bash
uv run pytest tests/compatibility --update-snapshot
git diff tests/compatibility/sb_api_snapshot.json
```

This command asks for permission. Summarize the snapshot diff for the user.

## 6. Full verification

```bash
uv run pytest -m "not live and not canary"
uv run lint-imports
uv run mypy src
```

If `git diff --stat` shows any file outside `adapters/seleniumbase/` and `tests/`, stop and explain why to the user.

## 7. PR description

```markdown
## SeleniumBase <old> → <new>

**Result:** <compatible, no changes | capabilities.py adapted | patch added>

| Method | Change | What we did |
| --- | --- | --- |
| ... | ... | ... |

**doctor:** <found/missing capability count, before → after>
**Patches:** <none | patches.py: ... (upstream: <link>)>
```

## Do not

- "Solve" the problem by pinning SeleniumBase to an older version (`<4.xx`). Only do that with user approval, temporarily, and with an issue.
- Achieve compatibility by changing plugin or core code.
- Silence a red contract test by updating the snapshot.
