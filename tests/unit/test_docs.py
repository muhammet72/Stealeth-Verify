"""Documentation consistency and safety checks for README.md and CHANGELOG.md."""

from __future__ import annotations

import ast
import importlib.metadata as metadata
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README_PATH = ROOT / "README.md"
CHANGELOG_PATH = ROOT / "CHANGELOG.md"

PYTHON_FENCE_RE = re.compile(r"```python\r?\n(.*?)\r?\n```", re.DOTALL)
TOKEN_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"sk-[0-9A-Za-z_-]{16,}"),
    re.compile(r"pypi-[0-9A-Za-z_-]{16,}"),
)
RELEASE_HEADING_RE = re.compile(r"(?m)^## \[0\.1\.0\](?:\s|$)")

REQUIRED_README_SNIPPETS = (
    "uv add stealth-verify",
    "doctor --json",
    "Policy()",
    "authorized",
    "default-deny",
    "SB(",
    "BaseCase",
    "Driver(",
    "sb_cdp.Chrome(",
)


def test_readme_contains_required_sections_and_no_tokens() -> None:
    text = README_PATH.read_text(encoding="utf-8")

    for snippet in REQUIRED_README_SNIPPETS:
        assert snippet in text, f"README.md is missing required snippet: {snippet!r}"

    for pattern in TOKEN_PATTERNS:
        assert pattern.search(text) is None, (
            f"README.md matched forbidden token pattern: {pattern.pattern!r}"
        )


def test_readme_python_code_blocks_parse() -> None:
    text = README_PATH.read_text(encoding="utf-8")
    blocks = PYTHON_FENCE_RE.findall(text)
    assert blocks, "Expected at least one ```python fenced block in README.md"

    for index, block in enumerate(blocks, start=1):
        try:
            ast.parse(block, filename=f"README.md:python-block-{index}")
        except SyntaxError as exc:
            raise AssertionError(
                f"README.md python block #{index} failed ast.parse: {exc}"
            ) from exc


def test_changelog_has_unreleased_and_matching_release_version() -> None:
    text = CHANGELOG_PATH.read_text(encoding="utf-8")

    unreleased_heading = "## [Unreleased]"
    release_heading = "## [0.1.0] - 2026-12-22"

    assert unreleased_heading in text
    assert release_heading in text
    assert text.index(unreleased_heading) < text.index(release_heading)

    matches = RELEASE_HEADING_RE.findall(text)
    assert len(matches) == 1, (
        f"Expected exactly one 0.1.0 heading, found {len(matches)}"
    )

    version_match = re.search(r"## \[([^\]]+)\] - 2026-12-22", text)
    assert version_match is not None
    assert version_match.group(1) == metadata.version("stealth-verify")
