"""Command-line entry point for ``python -m stealth_verify``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from typing import Any

from stealth_verify.adapters.seleniumbase import capabilities


def _format_table(rows: list[dict[str, Any]]) -> list[str]:
    header = (
        f"{'CAPABILITY':<20} {'CANDIDATE':<24} {'REACH':<22} "
        f"{'PRESENT':<7} {'DEFINED IN':<48} SIGNATURE"
    )
    lines = [header, "-" * len(header)]
    for row in rows:
        extra = ""
        if "assignment_confirmed" in row:
            extra = f" [assignment_confirmed={row['assignment_confirmed']}]"
        lines.append(
            f"{row['capability']:<20} {row['candidate']:<24} {row['reach']:<22} "
            f"{str(row['present']):<7} {str(row['defined_in'] or '-'):<48} "
            f"{row['signature'] or '-'}{extra}"
        )
    return lines


def _format_report(report: dict[str, Any]) -> str:
    lines = [
        f"SeleniumBase installed: {report['installed']}",
        f"SeleniumBase version:   {report['sb_version'] or '-'}",
        "",
        "Methods:",
        *_format_table(report["methods"]),
        "",
        "DOM read candidates:",
        *_format_table(report["dom_read_candidates"]),
        "",
        f"Drift entries: {len(report['drift'])}",
    ]
    for item in report["drift"]:
        lines.append(
            f"  - {item['capability']} {item['owner']}.{item['candidate']} "
            f"({item['field']}: expected {item['expected']!r}, "
            f"actual {item['actual']!r})"
        )
    return "\n".join(lines) + "\n"


def _run_doctor(as_json: bool) -> int:
    report = capabilities.static_report()
    if as_json:
        sys.stdout.write(json.dumps(report, sort_keys=True, indent=2) + "\n")
    else:
        sys.stdout.write(_format_report(report))
    return 0 if report["installed"] else 2


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stealth_verify")
    subparsers = parser.add_subparsers(dest="command", required=True)
    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Inspect installed SeleniumBase capabilities without launching a browser.",
    )
    doctor_parser.add_argument(
        "--json",
        action="store_true",
        help="Emit deterministic JSON output.",
    )
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return _run_doctor(as_json=args.json)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
