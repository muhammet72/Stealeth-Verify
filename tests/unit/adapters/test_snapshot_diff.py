"""Unit tests for API snapshot generation, diffing, and formatting."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from stealth_verify.adapters.seleniumbase import capabilities


def _baseline_snapshot() -> dict[str, Any]:
    return {
        "methods": {
            "pkg.A.removed_method": {
                "defined_in": "pkg:A.removed_method",
                "parameters": [
                    {"default": None, "kind": "POSITIONAL_OR_KEYWORD", "name": "self"}
                ],
                "present": True,
                "reach": "class_method",
            },
            "pkg.A.rename_param": {
                "defined_in": "pkg:A.rename_param",
                "parameters": [
                    {"default": None, "kind": "POSITIONAL_OR_KEYWORD", "name": "self"},
                    {
                        "default": None,
                        "kind": "POSITIONAL_OR_KEYWORD",
                        "name": "selector",
                    },
                ],
                "present": True,
                "reach": "via_sb_cdp_namespace",
            },
            "pkg.A.default_change": {
                "defined_in": "pkg:A.default_change",
                "parameters": [
                    {"default": None, "kind": "POSITIONAL_OR_KEYWORD", "name": "self"},
                    {
                        "default": "0.27",
                        "kind": "POSITIONAL_OR_KEYWORD",
                        "name": "timeframe",
                    },
                ],
                "present": True,
                "reach": "via_sb_cdp_namespace",
            },
        },
        "sb_version": "4.60.4",
    }


def _write_json(path: Path, data: dict[str, Any]) -> dict[str, Any]:
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def test_api_snapshot_keeps_only_expected_fields() -> None:
    report = capabilities.static_report()
    snapshot = capabilities.api_snapshot(report)

    assert set(snapshot.keys()) == {"methods", "sb_version"}
    assert snapshot["sb_version"] == report["sb_version"]
    expected_count = len(report["methods"]) + len(report["dom_read_candidates"])
    assert len(snapshot["methods"]) == expected_count

    for key, entry in snapshot["methods"].items():
        assert "." in key
        assert set(entry.keys()) == {"defined_in", "parameters", "present", "reach"}


def test_diff_identical_snapshot_is_empty(tmp_path: Path) -> None:
    baseline = _write_json(tmp_path / "baseline.json", _baseline_snapshot())
    same = _write_json(tmp_path / "same.json", _baseline_snapshot())

    diff = capabilities.diff_api_snapshots(baseline, same)
    assert diff == {
        "added": {},
        "changed": {},
        "removed": {},
        "version_change": None,
    }
    assert capabilities.format_snapshot_diff(diff) == "No API snapshot differences."


def test_diff_detects_added_removed_renamed_and_default_changed(
    tmp_path: Path,
) -> None:
    baseline_data = _baseline_snapshot()
    altered_data = copy.deepcopy(baseline_data)

    # 1. Remove one method.
    del altered_data["methods"]["pkg.A.removed_method"]
    # 2. Add one method.
    altered_data["methods"]["pkg.A.added_method"] = {
        "defined_in": "pkg:A.added_method",
        "parameters": [
            {"default": None, "kind": "POSITIONAL_OR_KEYWORD", "name": "self"}
        ],
        "present": True,
        "reach": "class_method",
    }
    # 3. Rename one parameter.
    altered_data["methods"]["pkg.A.rename_param"]["parameters"][1]["name"] = "target"
    # 4. Change one default.
    altered_data["methods"]["pkg.A.default_change"]["parameters"][1]["default"] = "0.5"

    old = _write_json(tmp_path / "old.json", baseline_data)
    new = _write_json(tmp_path / "new.json", altered_data)

    diff = capabilities.diff_api_snapshots(old, new)

    assert list(diff["removed"].keys()) == ["pkg.A.removed_method"]
    assert list(diff["added"].keys()) == ["pkg.A.added_method"]
    assert list(diff["changed"].keys()) == [
        "pkg.A.default_change",
        "pkg.A.rename_param",
    ]
    assert diff["version_change"] is None

    rename_params = diff["changed"]["pkg.A.rename_param"]["parameters"]
    assert rename_params == {
        "added": [],
        "default_changed": [],
        "kind_changed": [],
        "removed": [],
        "renamed": [{"new": "target", "old": "selector", "position": 1}],
    }

    default_params = diff["changed"]["pkg.A.default_change"]["parameters"]
    assert default_params == {
        "added": [],
        "default_changed": [{"name": "timeframe", "new": "0.5", "old": "0.27"}],
        "kind_changed": [],
        "removed": [],
        "renamed": [],
    }

    text = capabilities.format_snapshot_diff(diff)
    assert "pkg.A.added_method" in text
    assert "pkg.A.removed_method" in text
    assert "pkg.A.rename_param" in text
    assert "selector" in text and "target" in text
    assert "pkg.A.default_change" in text
    assert "timeframe" in text and "'0.27'" in text and "'0.5'" in text


def test_diff_detects_parameter_kind_add_remove_and_field_change() -> None:
    old = {
        "methods": {
            "pkg.B.fn": {
                "defined_in": "pkg:B.fn",
                "parameters": [
                    {"default": None, "kind": "POSITIONAL_OR_KEYWORD", "name": "self"},
                    {
                        "default": None,
                        "kind": "POSITIONAL_OR_KEYWORD",
                        "name": "timeout",
                    },
                    {"default": None, "kind": "KEYWORD_ONLY", "name": "old_opt"},
                ],
                "present": True,
                "reach": "class_method",
            }
        },
        "sb_version": "4.60.4",
    }
    new = {
        "methods": {
            "pkg.B.fn": {
                "defined_in": "pkg:B.fn",
                "parameters": [
                    {"default": None, "kind": "POSITIONAL_OR_KEYWORD", "name": "self"},
                    {"default": None, "kind": "KEYWORD_ONLY", "name": "timeout"},
                    {"default": "True", "kind": "KEYWORD_ONLY", "name": "extra"},
                    {"default": None, "kind": "KEYWORD_ONLY", "name": "more"},
                ],
                "present": True,
                "reach": "via_sb_cdp_namespace",
            }
        },
        "sb_version": "4.60.4",
    }

    diff = capabilities.diff_api_snapshots(old, new)
    change = diff["changed"]["pkg.B.fn"]
    assert change["fields"] == {
        "reach": {"new": "via_sb_cdp_namespace", "old": "class_method"}
    }
    params = change["parameters"]
    assert params["kind_changed"] == [
        {
            "name": "timeout",
            "new": "KEYWORD_ONLY",
            "old": "POSITIONAL_OR_KEYWORD",
        }
    ]
    assert params["renamed"] == [{"new": "extra", "old": "old_opt", "position": 2}]
    assert params["added"] == [
        {"default": None, "kind": "KEYWORD_ONLY", "name": "more"}
    ]
    assert params["removed"] == []

    # Pure removal case (no matching add at same position).
    removed_only = copy.deepcopy(old)
    removed_only["methods"]["pkg.B.fn"]["parameters"].pop()
    diff_removed = capabilities.diff_api_snapshots(old, removed_only)
    assert diff_removed["changed"]["pkg.B.fn"]["parameters"]["removed"] == [
        {"default": None, "kind": "KEYWORD_ONLY", "name": "old_opt"}
    ]


def test_diff_reports_version_change_without_failing_contract() -> None:
    old = _baseline_snapshot()
    new = copy.deepcopy(old)
    new["sb_version"] = "4.61.0"

    diff = capabilities.diff_api_snapshots(old, new)
    assert diff["added"] == {}
    assert diff["removed"] == {}
    assert diff["changed"] == {}
    assert diff["version_change"] == {"new": "4.61.0", "old": "4.60.4"}

    text = capabilities.format_snapshot_diff(diff)
    assert "4.60.4" in text and "4.61.0" in text
