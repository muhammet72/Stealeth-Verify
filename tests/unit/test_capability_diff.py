"""Unit tests for scripts/capability_diff.py."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = ROOT / "scripts" / "capability_diff.py"
COMMITTED_SNAPSHOT = ROOT / "tests" / "compatibility" / "sb_api_snapshot.json"


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("capability_diff", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_capability_diff_matching_snapshot(tmp_path: Path) -> None:
    before = _sha256(COMMITTED_SNAPSHOT)
    snap_copy = tmp_path / "snapshot.json"
    snap_copy.write_bytes(COMMITTED_SNAPSHOT.read_bytes())
    out_json = tmp_path / "diff.json"
    out_md = tmp_path / "diff.md"

    module = _load_script()
    code = module.main(
        [
            "--snapshot",
            str(snap_copy),
            "--output-json",
            str(out_json),
            "--output-md",
            str(out_md),
        ]
    )

    assert code == 0
    assert out_json.exists()
    assert out_md.exists()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["has_changes"] is False
    assert "diff" in payload
    assert "No API snapshot differences." in out_md.read_text(encoding="utf-8")
    assert _sha256(COMMITTED_SNAPSHOT) == before


def test_capability_diff_detects_removed_entry(tmp_path: Path) -> None:
    before = _sha256(COMMITTED_SNAPSHOT)
    data = json.loads(COMMITTED_SNAPSHOT.read_text(encoding="utf-8"))
    first_key = sorted(data["methods"])[0]
    del data["methods"][first_key]
    snap_copy = tmp_path / "snapshot.json"
    snap_copy.write_text(json.dumps(data, sort_keys=True, indent=2), encoding="utf-8")
    out_json = tmp_path / "diff.json"
    out_md = tmp_path / "diff.md"

    module = _load_script()
    code = module.main(
        [
            "--snapshot",
            str(snap_copy),
            "--output-json",
            str(out_json),
            "--output-md",
            str(out_md),
        ]
    )

    assert code == 0
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["has_changes"] is True
    assert first_key in payload["diff"]["added"]
    assert first_key in out_md.read_text(encoding="utf-8")
    assert _sha256(COMMITTED_SNAPSHOT) == before


def test_capability_diff_detects_altered_entry(tmp_path: Path) -> None:
    before = _sha256(COMMITTED_SNAPSHOT)
    data = json.loads(COMMITTED_SNAPSHOT.read_text(encoding="utf-8"))
    first_key = sorted(data["methods"])[0]
    data["methods"][first_key]["present"] = False
    snap_copy = tmp_path / "snapshot.json"
    snap_copy.write_text(json.dumps(data, sort_keys=True, indent=2), encoding="utf-8")
    out_json = tmp_path / "diff.json"
    out_md = tmp_path / "diff.md"

    module = _load_script()
    code = module.main(
        [
            "--snapshot",
            str(snap_copy),
            "--output-json",
            str(out_json),
            "--output-md",
            str(out_md),
        ]
    )

    assert code == 0
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["has_changes"] is True
    assert first_key in payload["diff"]["changed"]
    assert first_key in out_md.read_text(encoding="utf-8")
    assert _sha256(COMMITTED_SNAPSHOT) == before


def test_capability_diff_missing_snapshot_exits_2(tmp_path: Path) -> None:
    before = _sha256(COMMITTED_SNAPSHOT)
    missing = tmp_path / "does_not_exist.json"
    out_json = tmp_path / "diff.json"
    out_md = tmp_path / "diff.md"

    module = _load_script()
    code = module.main(
        [
            "--snapshot",
            str(missing),
            "--output-json",
            str(out_json),
            "--output-md",
            str(out_md),
        ]
    )

    assert code == 2
    assert not out_json.exists()
    assert not out_md.exists()
    assert _sha256(COMMITTED_SNAPSHOT) == before
