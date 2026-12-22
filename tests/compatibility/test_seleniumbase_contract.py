"""Contract test comparing installed SeleniumBase API against the snapshot."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from stealth_verify.adapters.seleniumbase import capabilities

pytestmark = pytest.mark.compat

SNAPSHOT_PATH = Path(__file__).resolve().parent / "sb_api_snapshot.json"


def test_seleniumbase_api_snapshot(update_snapshot: bool) -> None:
    current = capabilities.api_snapshot(capabilities.static_report())

    if update_snapshot:
        if SNAPSHOT_PATH.exists():
            old = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
            diff = capabilities.diff_api_snapshots(old, current)
            sys.stdout.write(capabilities.format_snapshot_diff(diff) + "\n")
        else:
            sys.stdout.write(f"Creating snapshot at {SNAPSHOT_PATH}\n")
        SNAPSHOT_PATH.write_text(
            json.dumps(current, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        return

    if not SNAPSHOT_PATH.exists():
        pytest.fail(
            f"Missing SeleniumBase API snapshot at {SNAPSHOT_PATH}. "
            "Run: uv run pytest tests/compatibility --update-snapshot"
        )

    expected = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    diff = capabilities.diff_api_snapshots(expected, current)
    if diff["version_change"] is not None:
        vc = diff["version_change"]
        sys.stdout.write(
            f"SeleniumBase version changed: {vc['old']} -> {vc['new']} "
            "(informational only)\n"
        )
    if diff["added"] or diff["removed"] or diff["changed"]:
        pytest.fail(
            "SeleniumBase API snapshot mismatch:\n"
            + capabilities.format_snapshot_diff(diff)
        )
