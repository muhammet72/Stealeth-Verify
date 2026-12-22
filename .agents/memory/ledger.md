# Project Memory Ledger

### [2026-12-22] Milestone: Baseline - Project & claude-gemini-loop Bootstrap
- **Architectural Decisions**: Thin Python `>=3.10` SDK over SeleniumBase (`>=4.60,<5`, no fork, no custom stealth/humanizer); 4-layer inward-only architecture (`contracts` ← `core` ← `adapters/seleniumbase`, `providers`, `plugins`) enforced by `import-linter`; default-deny `PolicyEngine`; `uv` package manager (no `pip install`).
- **Changed Contracts**: None yet — active phase is `Phase 0 — Discovery and skeleton` (see `AGENTS.md` and `docs/architecture.md`).
- **Known Gotchas**: `uv` is not installed on PATH yet; `scripts/sync_agent_config.py --check` must stay green; never touch real sites, secrets, or live Gemini API without explicit user approval; avoid Python 3.11+ syntax (`enum.StrEnum`, `typing.Self`, `tomllib`, `except*`, PEP 695).
- **Next Actions**: Install `uv`, resolve open questions in `docs/architecture.md` (lines 496–503), then trigger Faz 0 planning via `claude-gemini-loop`.
