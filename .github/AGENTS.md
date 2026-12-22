# .github — Section rules (CI/CD and the update pipeline)

This folder is where the goal "the system adapts by itself when SeleniumBase updates" is implemented. A mistake here either lets a broken release merge automatically or stops updates from arriving at all. That is why every change needs user approval.

## Files

| File | Job |
| --- | --- |
| `workflows/ci.yml` | ruff, mypy, lint-imports, unit, golden, lazy import, contract, fixture E2E. Python 3.10–3.13 matrix |
| `workflows/canary.yml` | Nightly: locked SB, latest SB on PyPI, SB GitHub `master`. On failure, opens an issue with the `doctor` output and the capability diff |
| `workflows/release.yml` | Trusted publishing to PyPI on a `v*` tag |
| `workflows/live-eval.yml` | Weekly live Vision eval (can also be triggered manually) |
| `renovate.json` (repo root) | Daily PRs for `seleniumbase` and `google-genai`. Minor and patch merge automatically when CI is green; major waits for approval |

## Rules

- Actions are pinned to a full commit SHA (`uses: actions/checkout@<sha>`), not a tag.
- Secrets are never written into workflows as plain text. PyPI publishing uses trusted publishing; no token is stored.
- `GEMINI_API_KEY` is used only in `live-eval.yml`, and only inside the protected `environment: live`.
- Every job's `permissions:` block grants the least privilege. Default is `contents: read`.
- The auto-merge rule covers only `seleniumbase` and `google-genai` minor/patch updates. Do not widen its scope.
- When the canary turns red it opens an issue; it does not open a PR and does not merge anything automatically.
- The `doctor` output is stored as an artifact on every CI run.

## When making a change

1. Explain the change to the user first and get approval.
2. Check the workflow syntax locally with `actionlint` (if installed).
3. For changes that affect auto-merge, confirm on the next Renovate PR that the pipeline behaves as expected.

## Do not

- Add canary or live tests to PR CI (cost and network dependency).
- Hide a red job with `continue-on-error: true`.
- Use the `pull_request_target` trigger.
