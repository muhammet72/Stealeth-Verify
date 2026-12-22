#!/usr/bin/env python3
"""Run all local verification checks in order, stopping at the first failure."""

from __future__ import annotations

import json
import os
import shutil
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
    ("lint-imports", ["lint-imports"]),
    ("pytest", [sys.executable, "-m", "pytest"]),
    (
        "doctor --json",
        [sys.executable, "-m", "stealth_verify", "doctor", "--json"],
    ),
]


def _resolve_command(name: str, cmd: list[str]) -> list[str] | None:
    if cmd[0] == sys.executable:
        return cmd
    scripts_dir = str(Path(sys.executable).parent)
    resolved = shutil.which(cmd[0], path=scripts_dir) or shutil.which(cmd[0])
    if resolved is None:
        print(
            f"FAILED: {name} ('{cmd[0]}' not found in {scripts_dir} or PATH)",
            file=sys.stderr,
            flush=True,
        )
        return None
    return [resolved, *cmd[1:]]


def _build_env() -> dict[str, str]:
    env = os.environ.copy()
    src_dir = str(ROOT / "src")
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{existing}" if existing else src_dir
    return env


def main() -> int:
    env = _build_env()
    for name, cmd in CHECKS:
        print(f"==> {name}", flush=True)
        resolved_cmd = _resolve_command(name, cmd)
        if resolved_cmd is None:
            return 1
        if name == "doctor --json":
            result = subprocess.run(
                resolved_cmd,
                cwd=ROOT,
                env=env,
                shell=False,
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                if result.stderr:
                    print(result.stderr, file=sys.stderr, end="", flush=True)
                print(
                    f"FAILED: {name} (exit {result.returncode})",
                    file=sys.stderr,
                    flush=True,
                )
                return result.returncode
            try:
                payload = json.loads(result.stdout)
            except json.JSONDecodeError as exc:
                print(
                    f"FAILED: {name} (invalid JSON: {exc})",
                    file=sys.stderr,
                    flush=True,
                )
                return 1
            if not isinstance(payload, dict):
                print(
                    f"FAILED: {name} (expected JSON object)",
                    file=sys.stderr,
                    flush=True,
                )
                return 1
            continue
        result = subprocess.run(resolved_cmd, cwd=ROOT, env=env, shell=False)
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
