# contracts — Section rules

This folder is the SDK's stable surface: models, protocols, enums. It must not change even when SeleniumBase or Gemini changes. Every change here is a public API change.

## Files

| File | Contents |
| --- | --- |
| `models.py` | `PageSnapshot`, `InputField`, `IframeInfo`, `FieldAnswer`, `VisionRequest`, `VisionResponse`, `Budget`, `VerificationResult`, `DebugArtifact`, `ChallengeHint` |
| `adapter.py` | `BrowserAdapter` protocol, `Capability`, `SessionMode` |
| `plugin.py` | `BasePlugin`, `Detection`, `SolveContext` |
| `providers.py` | `VisionProvider`, `AudioProvider` protocols |
| `errors.py` | `StealthVerifyError`, `RetryableError`, `TerminalError`, `CapabilityMissingError`, `PolicyViolationError`, `BudgetExceededError`, `ErrorCodeInfo`, `ERROR_CODES`, `status_for` (`core/exceptions.py` re-exports these) |
| `masking.py` | `MaskRegion`, `clamp_regions` (stdlib-only geometry; `core/redaction.py` re-exports these) |
| `_compat.py` | Python 3.10 compatibility definitions such as `StrEnum` |

## Import rule

Only stdlib, `pydantic`, and `typing_extensions`. Do not import `seleniumbase`, `google.genai`, `PIL`, `httpx`, or `stealth_verify.core`. `lint-imports` catches this.

## Invariants

- Models are `frozen=True`. If a mutable model is needed, explain why in its docstring.
- `Status` and `ChallengeType` values are strings, and once released their names never change. New values may be added; existing ones are never removed.
- `VerificationResult` fields are never removed. A new field must have a default.
- `PageSnapshot.url` always holds the URL with its query string stripped.
- The key of `VisionResponse.fields` is always `InputField.field_id`.
- Do not use `enum.StrEnum` (3.11+). Use `_compat.StrEnum`.
- Protocols are defined with `typing.Protocol`; add `runtime_checkable` only when a test needs it.

## When making a change

1. Write the test first: `tests/unit/contracts/`.
2. If you add a field, test that the JSON schema stays backward compatible (`model_json_schema()` snapshot test).
3. Make the required adjustments in the consuming layers (core, adapter, providers, plugins) in the same PR.
4. Add a note under the "Public API" heading in `CHANGELOG.md`.

## Do not

- Add business logic. Do not write methods other than validation (`model_validator` is fine).
- Silently change a field's meaning. If needed, add a new field and deprecate the old one.
