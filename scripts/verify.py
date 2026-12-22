#!/usr/bin/env python3
"""Run all local verification checks in order, stopping at the first failure."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CHECKS: list[tuple[str, list[str]]] = [
    ("sync_agent_config", [sys.executable, "scripts/sync_agent_config.py", "--check"]),
    (
        "sync_sb_reference",
        [sys.executable, "scripts/sync_sb_reference.py", "--check", "--allow-missing"],
    ),
    ("ruff check", [sys.executable, "-m", "ruff", "check", "."]),
    ("ruff format --check", [sys.executable, "-m", "ruff", "format", "--check", "."]),
    ("mypy src", [sys.executable, "-m", "mypy", "src"]),
]


def main() -> int:
    for name, cmd in CHECKS:
        print(f"==> {name}", flush=True)
        result = subprocess.run(cmd, cwd=ROOT, shell=False)
        if result.returncode != 0:
            print(
                f"FAILED: {name} (exit {result.returncode})",
                file=sys.stderr,
                flush=True,
            )
            return result.returncode
    print("All verification checks passed.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
