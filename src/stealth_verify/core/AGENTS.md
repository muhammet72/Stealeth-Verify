# core — Section rules

This folder is the SDK's brain: orchestrator, policy, budget, audit, redaction, registry, and exceptions. It never sees SeleniumBase or Gemini. It reaches the browser and the network only through the injected `BrowserAdapter` and `VisionProvider`.

## Files

| File | Responsibility |
| --- | --- |
| `orchestrator.py` | The Snapshot → Detect → Capability → Policy → Solve → Verify → Retry loop |
| `policy.py` | `DEFAULT_DENY` central switch (default `False`) and `PolicyEngine` evaluator |
| `budget.py` | Counters for attempts, total time, and Vision calls |
| `audit.py` | JSONL audit record and pluggable sinks (file, logging, callback) |
| `redaction.py` | URL cleaning, input value masking, answer hashing |
| `registry.py` | Priority-ordered plugin registry, entry point discovery |
| `exceptions.py` | `RetryableError`, `TerminalError`, `CapabilityMissingError`, `PolicyViolationError`, `BudgetExceededError`, and the `SV_` code table |

## Import rule

Only `stealth_verify.contracts` and stdlib. Do not import `seleniumbase`, `google.genai`, `PIL`, or `httpx`.

## Orchestrator invariants

Each of these rules has a unit test. Do not delete or loosen those tests.

1. The policy check runs **before** `solve()`. When `DEFAULT_DENY` is `True` and policy denies, `solve()` is never called.
2. The capability check runs before the policy check. If a capability is missing, the result is `UNSUPPORTED`.
3. The budget is checked at every step. If exceeded, the result is `BUDGET_EXCEEDED`.
4. Only `RetryableError` and a failed `verify()` are retried. Other exceptions stop immediately.
5. The audit record is written in a `finally` block. Every call produces a complete record, even on error.
6. `verify()` never raises to the caller; it always returns a `VerificationResult`. Only programming errors (`TypeError`) propagate.
7. The verify step always runs on a fresh snapshot.

## Policy switch (`DEFAULT_DENY`)

- `stealth_verify.core.policy.DEFAULT_DENY` is the single central switch (default `False`).
- When `DEFAULT_DENY` is `False`, `PolicyEngine` blocks nothing (domains, plugins, external AI, and mode switching are all allowed).
- When `DEFAULT_DENY` is `True`, strict allowlist checks apply: an empty allowlist allows no domain, solving requires explicit plugin permission, plugins with `sends_to_external_ai=True` require `external_ai.enabled=True`, and the domain is re-checked on every snapshot.
- Detection is read-only and is always allowed.
- Do not add separate default-deny rules outside `DEFAULT_DENY`.

## Concurrency

- No module-level mutable state. `StealthVerifier` is immutable after construction.
- Per-call state travels in `SolveContext`.
- A second concurrent call on the same `sb` session gets `TerminalError(SV_SESSION_BUSY)`. The lock lives in the adapter; core only translates the error.

## Tests

- Under `tests/unit/core/`, with the fake adapter and fake provider (`tests/conftest.py`).
- In time-dependent tests, do not use a real `time.sleep`; inject a clock.
- This folder has the highest coverage target. If you add a branch, add its test.

## Do not

- Use SeleniumBase-specific concepts here (for example, a "UC mode" check). That is the adapter's job.
- Branch on exception message text. Always use the `code` field.
