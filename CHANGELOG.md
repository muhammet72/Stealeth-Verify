# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Public API

- Added `stealth_verify.contracts` stable surface:
  - Python 3.10-compatible `StrEnum` in `_compat.py`.
  - Enums: `SessionMode`, `Status`, `ChallengeType`, `Capability` (8 dotted capabilities including `dom.read`).
  - Frozen Pydantic v2 models (`extra="forbid"`, field descriptions): `InputField`, `IframeInfo`, `PageSnapshot`, `FieldAnswer`, `VisionRequest`, `VisionResponse`, `Budget`, `DebugArtifact`, `VerificationResult`, `ChallengeHint`, `ExternalAIPolicy`, `DebugPolicy`, `Policy`, `Detection`.
  - Protocols and plugin base: `@runtime_checkable BrowserAdapter`, `VisionProvider`, `AudioProvider`, frozen dataclass `SolveContext`, and abstract `BasePlugin`.
  - Added schema and enum backward-compatibility snapshot tests under `tests/unit/contracts/snapshots/`.
