"""CLI tests for ``python -m stealth_verify``."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from stealth_verify import __main__ as cli
from stealth_verify.adapters.seleniumbase import capabilities


def test_doctor_json_cli_output() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "stealth_verify", "doctor", "--json"],
        capture_output=True,
        text=True,
        check=False,
        shell=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert isinstance(data, dict)
    assert {
        "sb_version",
        "methods",
        "dom_read_candidates",
        "drift",
        "active_patches",
        "session_mode",
    }.issubset(data.keys())
    assert isinstance(data["active_patches"], list)
    assert data["session_mode"] is None
    assert proc.stdout == json.dumps(data, sort_keys=True, indent=2) + "\n"


def test_doctor_human_cli_output() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "stealth_verify", "doctor"],
        capture_output=True,
        text=True,
        check=False,
        shell=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "SeleniumBase version:" in proc.stdout
    assert "Session mode:" in proc.stdout
    assert "Active patches:" in proc.stdout
    assert "via_sb_cdp_namespace" in proc.stdout
    assert "runtime_assignment" in proc.stdout
    assert "class_method" in proc.stdout


def test_doctor_exit_code_2_when_missing(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(
        capabilities,
        "static_report",
        lambda: {
            "dom_read_candidates": [],
            "drift": [],
            "installed": False,
            "methods": [],
            "sb_version": None,
        },
    )
    assert cli.main(["doctor", "--json"]) == 2
    out = capsys.readouterr().out
    assert json.loads(out)["installed"] is False
