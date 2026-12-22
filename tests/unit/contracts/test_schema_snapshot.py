"""Snapshot tests guarding backward compatibility of contracts schemas and enums."""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

import stealth_verify.contracts as contracts
from stealth_verify.contracts import Capability, ChallengeType, SessionMode, Status

SNAPSHOT_DIR = Path(__file__).resolve().parent / "snapshots"
MODEL_SCHEMAS_PATH = SNAPSHOT_DIR / "model_schemas.json"
ENUM_VALUES_PATH = SNAPSHOT_DIR / "enum_values.json"


def _current_model_schemas() -> dict[str, dict[str, Any]]:
    schemas: dict[str, dict[str, Any]] = {}
    for name in sorted(contracts.__all__):
        obj = getattr(contracts, name)
        if inspect.isclass(obj) and issubclass(obj, BaseModel) and obj is not BaseModel:
            schemas[name] = obj.model_json_schema()
    return schemas


def _current_enum_values() -> dict[str, list[str]]:
    enums = {
        "Capability": Capability,
        "ChallengeType": ChallengeType,
        "SessionMode": SessionMode,
        "Status": Status,
    }
    return {
        name: [member.value for member in enum_cls] for name, enum_cls in enums.items()
    }


def _format_json(payload: object) -> str:
    return json.dumps(payload, sort_keys=True, indent=2) + "\n"


def _diff_model_schemas(
    expected: dict[str, dict[str, Any]], current: dict[str, dict[str, Any]]
) -> list[str]:
    removed_props: list[str] = []
    newly_required: list[str] = []
    other: list[str] = []

    for model_name in sorted(set(expected) | set(current)):
        if model_name not in current:
            other.append(f"removed model: {model_name}")
            continue
        if model_name not in expected:
            other.append(f"added model: {model_name}")
            continue
        exp_schema = expected[model_name]
        cur_schema = current[model_name]
        if exp_schema == cur_schema:
            continue
        exp_props = set(exp_schema.get("properties", {}))
        cur_props = set(cur_schema.get("properties", {}))
        for prop in sorted(exp_props - cur_props):
            removed_props.append(f"removed property: {model_name}.{prop}")
        exp_req = set(exp_schema.get("required", []))
        cur_req = set(cur_schema.get("required", []))
        for prop in sorted(cur_req - exp_req):
            newly_required.append(f"newly required field: {model_name}.{prop}")
        if not (exp_props - cur_props) and not (cur_req - exp_req):
            other.append(f"changed schema: {model_name}")
        else:
            for prop in sorted(cur_props - exp_props):
                other.append(f"added property: {model_name}.{prop}")
    return removed_props + newly_required + other


def _diff_enum_values(
    expected: dict[str, list[str]], current: dict[str, list[str]]
) -> list[str]:
    removed: list[str] = []
    other: list[str] = []

    for enum_name in sorted(set(expected) | set(current)):
        if enum_name not in current:
            other.append(f"removed enum: {enum_name}")
            continue
        if enum_name not in expected:
            other.append(f"added enum: {enum_name}")
            continue
        exp_vals = expected[enum_name]
        cur_vals = current[enum_name]
        if exp_vals == cur_vals:
            continue
        for val in sorted(set(exp_vals) - set(cur_vals)):
            removed.append(f"removed enum value: {enum_name}.{val}")
        for val in sorted(set(cur_vals) - set(exp_vals)):
            other.append(f"added enum value: {enum_name}.{val}")
        if set(exp_vals) == set(cur_vals):
            other.append(f"reordered enum values: {enum_name}")
    return removed + other


def test_model_schemas_snapshot(update_snapshot: bool) -> None:
    current = _current_model_schemas()
    if update_snapshot:
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        MODEL_SCHEMAS_PATH.write_text(_format_json(current), encoding="utf-8")
        return
    if not MODEL_SCHEMAS_PATH.exists():
        pytest.fail(
            f"Missing contracts model schema snapshot at {MODEL_SCHEMAS_PATH}. "
            "Run: uv run pytest tests/unit/contracts --update-snapshot"
        )
    expected = json.loads(MODEL_SCHEMAS_PATH.read_text(encoding="utf-8"))
    if expected != current:
        details = _diff_model_schemas(expected, current)
        pytest.fail(
            "Contracts model schema snapshot mismatch:\n"
            + "\n".join(f"- {line}" for line in details)
        )


def test_enum_values_snapshot(update_snapshot: bool) -> None:
    current = _current_enum_values()
    if update_snapshot:
        SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        ENUM_VALUES_PATH.write_text(_format_json(current), encoding="utf-8")
        return
    if not ENUM_VALUES_PATH.exists():
        pytest.fail(
            f"Missing contracts enum values snapshot at {ENUM_VALUES_PATH}. "
            "Run: uv run pytest tests/unit/contracts --update-snapshot"
        )
    expected = json.loads(ENUM_VALUES_PATH.read_text(encoding="utf-8"))
    if expected != current:
        details = _diff_enum_values(expected, current)
        pytest.fail(
            "Contracts enum values snapshot mismatch:\n"
            + "\n".join(f"- {line}" for line in details)
        )
