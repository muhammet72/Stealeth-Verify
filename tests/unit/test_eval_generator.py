"""Unit tests for the in-memory VisualQA multi-sample eval generator."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from fixtures.generate import (
    EVAL_BASE_SEED,
    EVAL_COLORS,
    EVAL_DEFAULT_SAMPLES,
    PAGES_ROOT,
    generate_visual_qa_eval_cases,
)
from PIL import Image


def _pages_snapshot(root: Path) -> dict[Path, int]:
    return {
        path: path.stat().st_mtime_ns
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def test_eval_generator_is_deterministic() -> None:
    first = generate_visual_qa_eval_cases(n=10)
    second = generate_visual_qa_eval_cases(n=10)

    assert len(first) == 10
    assert first == second
    assert [c.png for c in first] == [c.png for c in second]
    assert [c.answer for c in first] == [c.answer for c in second]


def test_eval_generator_defaults_and_invariants() -> None:
    cases = generate_visual_qa_eval_cases()

    assert len(cases) == EVAL_DEFAULT_SAMPLES == 50
    seeds = [case.seed for case in cases]
    assert seeds == list(range(EVAL_BASE_SEED, EVAL_BASE_SEED + 50))
    assert len(set(seeds)) == len(seeds)

    for index, case in enumerate(cases):
        assert case.index == index
        assert case.answer == case.parts[0] + case.parts[1]
        assert case.parts[0] in EVAL_COLORS
        number = case.parts[1]
        assert len(number) == 5 and number.isascii() and number.isdigit()
        with Image.open(io.BytesIO(case.png)) as img:
            assert img.size == (460, 120)
            assert img.mode == "RGB"


@pytest.mark.parametrize("bad_n", [0, -1])
def test_eval_generator_rejects_non_positive_n(bad_n: int) -> None:
    with pytest.raises(ValueError, match=">= 1"):
        generate_visual_qa_eval_cases(n=bad_n)


def test_eval_generator_writes_no_files_under_pages_root() -> None:
    before = _pages_snapshot(PAGES_ROOT)
    cases = generate_visual_qa_eval_cases(n=5)
    after = _pages_snapshot(PAGES_ROOT)

    assert len(cases) == 5
    assert after == before
