---
name: phase-gate
description: Runs and reports the active phase's gate criteria and recommends whether to move to the next phase. Use when the user asks "is the phase done", "should we move to the next phase", or "Phase N status", or when a phase's last task is finished.
---

# Phase gate check

The "Active phase" table in the root `AGENTS.md` is the single source of truth. This skill measures the gate in that table, reports it, and makes a recommendation. The user approves any phase change.

## 1. Read the active phase

`AGENTS.md` → the "Active phase" line and the matching gate in the table.

## 2. Measure the gate

| Phase | Commands and checks |
| --- | --- |
| 0 | `uv run python scripts/verify.py` passes. `uv run python -m stealth_verify doctor` works. `tests/compatibility/sb_api_snapshot.json` is in the repo. `uv run lint-imports` is configured. The PyPI name check result is under `docs/decisions/` |
| 1 | `uv run pytest tests/unit -q` green. `uv run lint-imports` green. `uv run mypy src` green. Each of the 7 orchestrator invariants in `core/AGENTS.md` has a test |
| 2 | `uv run pytest tests/compatibility tests/e2e -q` green. Contract tests exist for all four session types (`SB()`, `BaseCase`, `Driver()`, `sb_cdp.Chrome()`) |
| 3 | `uv run pytest -m "e2e or golden" -q` green. The live eval result (a report shared by the user) meets the target |
| 4 | A seleniumbase PR opened by Renovate merged with no human intervention: `gh pr list --search "seleniumbase in:title is:merged" --limit 5` |
| 5 | User decision. No automatic check |

In every phase, also: `uv run ruff check .` and `uv run python scripts/sync_agent_config.py --check` green.

## 3. Report

```markdown
## Phase <N> gate report

| Criterion | Status | Evidence |
| --- | --- | --- |
| ... | passed / failed | summary of the command output |

**Recommendation:** <move to Phase N+1 | do not move until these gaps are closed: ...>
```

## 4. Transition

If every criterion passed and the user approves:

1. Update the "Active phase" line in `AGENTS.md` (the file asks for permission).
2. The roadmap diagram in the architecture document does not change. If needed, remind the user to update the document.

## Do not

- Pass the gate by loosening a criterion.
- Change the "Active phase" line without user approval.
- Run the Phase 3 live eval on your own (it is paid). Ask the user for the result.
