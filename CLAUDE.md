@AGENTS.md

## Claude Code specifics

- Section rules load through the `CLAUDE.md` file in each section folder, which imports the `AGENTS.md` next to it. The rules arrive automatically when Claude reads or edits a file in that folder.
- Permissions are in `.claude/settings.json`. Put personal exceptions in `.claude/settings.local.json`; that file is not committed.
- Skills appear under `.claude/skills/`, but their source is `.agents/skills/`. Do not edit files under `.claude/skills/` directly. Edit the source, then run `uv run python scripts/sync_agent_config.py`.
- For phase changes, architecture changes, or work touching more than one layer, first produce a plan in plan mode and get the user's approval.
- When the `claude-gemini-loop` calls you as planner or reviewer, you have read-only tools. Plan against `docs/architecture.md` and the "Active phase" table. Review only against the "Review rubric" in `AGENTS.md`, and return FAIL only for rubric items.
- You may use subagents for long exploration tasks (for example, scanning SeleniumBase release notes). Subagents follow these rules too.
