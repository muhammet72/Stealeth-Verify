"""Packaging metadata and lockfile consistency tests for v0.1.0."""

from __future__ import annotations

import importlib.metadata as metadata
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT_PATH = ROOT / "pyproject.toml"
UV_LOCK_PATH = ROOT / "uv.lock"

EXPECTED_ENTRY_POINTS = {
    "turnstile": "stealth_verify.plugins.turnstile:TurnstilePlugin",
    "upstream_captcha": "stealth_verify.plugins.upstream_captcha:UpstreamCaptchaPlugin",
    "visual_qa": "stealth_verify.plugins.visual_qa:VisualQAPlugin",
    "grid": "stealth_verify.plugins.grid:GridPlugin",
    "slider": "stealth_verify.plugins.slider:SliderPlugin",
    "audio": "stealth_verify.plugins.audio:AudioPlugin",
}

EXPECTED_RUNTIME_DEPS = {
    "seleniumbase",
    "google-genai",
    "pillow",
    "pydantic",
    "pydantic-settings",
    "httpx",
    "typing-extensions",
}

EXPECTED_CLASSIFIERS = {
    "License :: OSI Approved :: MIT License",
    "Programming Language :: Python :: 3.10",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
}

PLACEHOLDER_URL_RE = re.compile(r"(?:https?://[^\s'\"]*<|<[A-Za-z][A-Za-z0-9_-]*>)")


def _normalize_dist_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _base_requires_dist_names(raw_reqs: list[str]) -> set[str]:
    names: set[str] = set()
    for req in raw_reqs:
        req_part, _, marker = req.partition(";")
        if marker and re.search(r"\bextra\s*==", marker):
            continue
        match = re.match(r"^\s*([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)", req_part)
        assert match is not None, f"Could not parse Requires-Dist entry: {req!r}"
        names.add(_normalize_dist_name(match.group(1)))
    return names


def test_installed_metadata_matches_v0_1_0() -> None:
    meta = metadata.metadata("stealth-verify")

    assert meta["Name"] == "stealth-verify"
    assert meta["Version"] == "0.1.0"
    assert meta["Requires-Python"] == ">=3.10"
    assert meta.get("Author-email") is None

    classifiers = set(meta.get_all("Classifier") or ())
    assert EXPECTED_CLASSIFIERS <= classifiers

    raw_reqs = meta.get_all("Requires-Dist") or []
    assert _base_requires_dist_names(raw_reqs) == EXPECTED_RUNTIME_DEPS

    eps = metadata.entry_points(group="stealth_verify.plugins")
    assert {ep.name: ep.value for ep in eps} == EXPECTED_ENTRY_POINTS


def test_pyproject_and_lockfile_version_and_no_placeholders() -> None:
    pyproject_text = PYPROJECT_PATH.read_text(encoding="utf-8")
    assert re.search(r'(?m)^version = "0\.1\.0"$', pyproject_text) is not None
    assert ".dev" not in pyproject_text
    assert "example.com" not in pyproject_text
    assert PLACEHOLDER_URL_RE.search(pyproject_text) is None

    lock_text = UV_LOCK_PATH.read_text(encoding="utf-8")
    lock_block_re = re.compile(r'(?m)^name = "stealth-verify"\r?\nversion = "([^"]+)"$')
    lock_match = lock_block_re.search(lock_text)
    assert lock_match is not None, "stealth-verify block not found in uv.lock"
    assert lock_match.group(1) == "0.1.0"

    meta = metadata.metadata("stealth-verify")
    for key, value in meta.items():
        if key == "Description":
            continue
        assert "example.com" not in value, f"Placeholder domain in {key}: {value!r}"
        assert PLACEHOLDER_URL_RE.search(value) is None, (
            f"Placeholder URL in {key}: {value!r}"
        )
