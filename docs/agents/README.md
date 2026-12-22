# Agent configuration: Claude Code + Antigravity

This repo is developed with two coding agents. Both tools use the same rules, the same section instructions, and the same skill set. Every piece of content is written in one place and reaches each tool through thin link files.

## What each file does

| File | Source? | Claude Code | Antigravity |
| --- | --- | --- | --- |
| `AGENTS.md` (root) | Yes | Every session, via the `@AGENTS.md` import in `CLAUDE.md` | Directly, every session (always on) |
| `CLAUDE.md` (root) | Yes (Claude-specific additions only) | Every session | Does not read |
| `<section>/AGENTS.md` | Yes | Via the `CLAUDE.md` (`@AGENTS.md`) in that folder, when a file in the folder is read | Via the `.agents/rules/<section>.md` glob rule, when a matching file is touched |
| `<section>/CLAUDE.md` | No, link | Loads | Does not read |
| `.agents/rules/*.md` | No, link | Does not read | Loads with `trigger: glob`, inlines the section file with `@[..](..)` |
| `.agents/skills/*/SKILL.md` | Yes | — | Directly |
| `.claude/skills/*/SKILL.md` | No, copy | Directly | — |
| `.claude/settings.json` | Yes | Project permissions | — |
| `config/agents/antigravity-permissions.json` | Yes | — | Applied by hand (see below) |

Why link files? Antigravity does not load `AGENTS.md` files from subfolders below the workspace folder. Claude Code, when a `CLAUDE.md` exists at the root, reads `CLAUDE.md` files in subfolders rather than `AGENTS.md` files. This is the most robust way to feed both tools the same content.

## Day-to-day use

- To change a rule: edit the relevant `AGENTS.md`. Do not touch the link files.
- To change the architecture: edit the Claude Doc "stealth-verify — Revised architecture (v2)" first, then re-export it to `docs/architecture.md`. Agents ask before editing that file.
- To add or change a skill: edit `.agents/skills/<name>/SKILL.md`, then:

  ```bash
  uv run python scripts/sync_agent_config.py
  ```

- Consistency check in CI and in the `pr-ready` skill:

  ```bash
  uv run python scripts/sync_agent_config.py --check
  ```

  This command checks: are the skill copies current, does every section have its `CLAUDE.md` link and Antigravity rule, is the rule frontmatter valid, do include paths resolve, are size limits respected.

## SeleniumBase reference checkout

stealth-verify is built on top of SeleniumBase, and both agents must work from its real source, not from memory. `scripts/sync_sb_reference.py` keeps a blobless clone of the SeleniumBase repo at `.reference/seleniumbase/`, checked out on the tag that matches the installed `seleniumbase` package.

```bash
python scripts/sync_sb_reference.py --latest          # first time, before seleniumbase is installed
uv run python scripts/sync_sb_reference.py            # after any uv.lock change
uv run python scripts/sync_sb_reference.py --check    # missing, modified or wrong tag -> exit 1
```

The folder is gitignored and read-only. Both tools deny edits to it. Code never imports from it; the installed package is the only one that runs. It costs about 3 seconds to create, and it lets `sb-compat-update` diff two releases with `git -C .reference/seleniumbase diff vA vB`.

## Claude–Gemini loop

Day-to-day development runs through the global `claude-gemini-loop` skill in Antigravity. Gemini is the only writer; Claude Code plans and reviews with read-only tools. The rules the loop must follow are in the "Agent loop" and "Review rubric" sections of `AGENTS.md`. When Claude Code runs from the repo root it loads `CLAUDE.md` (and through it `AGENTS.md`), so the reviewer should get those rules automatically. The kickoff prompt checks this by making the plan quote the rubric.

| Loop file | Committed? | Purpose |
| --- | --- | --- |
| `docs/PLAN.md` | Yes | Steps of the current roadmap phase, ticked as they pass |
| `.agents/loop/plan.json`, `.agents/loop/state.json` | Yes | Machine state for resume |
| `.agents/loop/reports/` | No (gitignored) | Per-attempt review reports |
| `.agents/memory/ledger.md` | Yes | Decisions, changed contracts, gotchas |
| `CHANGE_HISTORY.md` | Yes | Files changed, blast radius, verification proof per step |

## Permissions

### Claude Code

`.claude/settings.json` ships with the repo and applies to everyone. Write personal exceptions to `.claude/settings.local.json`; that file is not committed. Rules are evaluated in `deny → ask → allow` order, and the first match wins.

Summary:

- **Allowed:** `uv run pytest/ruff/mypy/lint-imports`, `doctor`, read-only git and gh commands, editing `src/`, `tests/`, `scripts/`, `docs/`, reading documentation sites.
- **Asks:** dependency changes (`uv add/remove/lock`), live and canary tests, snapshot updates, push, merge, opening PRs, `pyproject.toml`, `.github/`, agent rule files, `policy.py`, `patches.py`.
- **Denied:** reading `.env` and key files, `curl`/`wget`, `sudo`, `rm -rf`, force push, `pip install`, publishing packages.
- `bypassPermissions` mode is disabled.

Note: Bash rules match the command text, so a program invoked another way (`/usr/bin/curl`, `sh -c '...'`) may not be caught. For a stricter boundary on network and filesystem access, enable Claude Code's sandbox.

### Antigravity

Antigravity does not document a project-level permissions file that can be committed to the repo. Apply the list in `config/agents/antigravity-permissions.json` in one of these ways:

- **Antigravity CLI:** add the `permissions` block to `~/.gemini/antigravity-cli/settings.json`, or enter the rules one by one with the `/permissions` command.
- **Antigravity app / IDE:** enter the same rules in the Allow, Ask, and Deny lists under Settings → Permissions. Per-project presets are under Settings → Projects.

Antigravity's precedence is also `Deny > Ask > Allow`. On POSIX shells, `command(...)` rules do a word-by-word prefix match. So `command(git push --force)` does not catch `git push origin --force`. Block force pushes separately with a GitHub branch protection rule.

**Windows.** On PowerShell and Command Prompt, a command that cannot be split cleanly into words needs an exact match, so plain prefix rules can miss it. That is why the file also carries `command(regex:...)` copies of the deny and ask rules, plus deny rules for PowerShell download commands (`Invoke-WebRequest`, `Invoke-RestMethod`, `iwr`, `irm`, `Start-BitsTransfer`). In regex rules each word is matched as a whole. After applying the file, test it once: ask the agent to run `curl --version` and confirm it is blocked.

**Auto-execution.** The loop needs commands to run without a prompt for each one. Use the **Auto** preset (sandboxed), never `--dangerously-skip-permissions`. Explicit Ask rules still prompt under Auto, so attended runs stop at dependency, snapshot and push steps, as intended.

For secret files in your home directory (`~/.ssh`, `~/.config/gcloud`), add a `read_file(...)` deny rule with your own absolute path, for example `read_file(/home/<user>/.ssh)`.

## Personal files

`.gitignore` must contain:

```gitignore
CLAUDE.local.md
.claude/settings.local.json
.env
.env.*
```

Note: if you create a `CLAUDE.local.md` at the root, Claude Code reads it together with the root `CLAUDE.md`. That is fine, because `AGENTS.md` is already imported through `CLAUDE.md`.
