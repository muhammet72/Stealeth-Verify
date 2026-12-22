#!/usr/bin/env python3
"""Compare installed SeleniumBase API snapshot against the committed baseline.

Read-only with respect to the snapshot file. Always exits 0 on API diffs
(``tests/compatibility/`` owns failing); exits 2 only when the snapshot file
cannot be read or parsed as a JSON object.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from stealth_verify.adapters.seleniumbase import capabilities

DEFAULT_SNAPSHOT = Path("tests/compatibility/sb_api_snapshot.json")


def _load_snapshot(path: Path) -> dict[str, object] | None:
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, ValueError) as exc:
        print(f"error: could not read snapshot {path}: {exc}", file=sys.stderr)
        return None
    if not isinstance(data, dict):
        print(f"error: snapshot {path} must be a JSON object", file=sys.stderr)
        return None
    return data


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute SeleniumBase API capability diff against a snapshot.",
    )
    parser.add_argument(
        "--snapshot",
        type=Path,
        default=DEFAULT_SNAPSHOT,
        help="Path to the baseline sb_api_snapshot.json (read-only).",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        required=True,
        help="Destination path for JSON diff output.",
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        required=True,
        help="Destination path for Markdown diff output.",
    )
    args = parser.parse_args(argv)

    old = _load_snapshot(args.snapshot)
    if old is None:
        return 2

    current = capabilities.api_snapshot(capabilities.static_report())
    diff = capabilities.diff_api_snapshots(old, current)
    has_changes = bool(diff["added"] or diff["removed"] or diff["changed"])

    payload = {"has_changes": has_changes, "diff": diff}
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(payload, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )

    markdown = capabilities.format_snapshot_diff(diff) + "\n"
    args.output_md.parent.mkdir(parents=True, exist_ok=True)
    args.output_md.write_text(markdown, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
