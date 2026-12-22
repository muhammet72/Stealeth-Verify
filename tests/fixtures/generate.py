"""Deterministic synthetic fixture generator for local tests.

Uses ``random.Random(seed)`` and geometric shapes only (no system fonts and
no external resources). Regenerating a case produces byte-identical PNGs.
"""

from __future__ import annotations

import argparse
import io
import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

PAGES_ROOT = Path(__file__).resolve().parent / "pages"
FORM_IMAGE_SEED = 2026
FORM_IMAGE_COUNT = 4
VISUAL_QA_SEED = 1042
VISUAL_QA_QUESTION = "Hangisi bir renktir? Derya, Mavi"
VISUAL_QA_COLOR = "Mavi"
VISUAL_QA_NUMBER = "99214"

EVAL_BASE_SEED = 5000
EVAL_DEFAULT_SAMPLES = 50
EVAL_COLORS: tuple[str, ...] = (
    "Mavi",
    "Mor",
    "Pembe",
    "Gri",
    "Siyah",
    "Beyaz",
    "Turuncu",
    "Lacivert",
    "Bordo",
    "Kahverengi",
)
EVAL_NAMES: tuple[str, ...] = (
    "Derya",
    "Ahmet",
    "Elif",
    "Mehmet",
    "Zeynep",
    "Burak",
    "Deniz",
    "Can",
)


@dataclass(frozen=True)
class EvalCase:
    """In-memory synthetic VisualQA evaluation sample."""

    index: int
    seed: int
    png: bytes
    answer: str
    parts: tuple[str, str]


def render_form_image(seed: int = FORM_IMAGE_SEED) -> tuple[bytes, dict[str, Any]]:
    """Render N deterministic filled squares on a seeded canvas (no fonts)."""
    rng = random.Random(seed)
    width, height = 240, 80
    bg = (238 + rng.randint(-6, 6), 241 + rng.randint(-6, 6), 245 + rng.randint(-6, 6))
    img = Image.new("RGB", (width, height), color=bg)
    draw = ImageDraw.Draw(img)

    # Subtle deterministic background speckles derived purely from seed.
    for _ in range(40):
        x = rng.randrange(0, width)
        y = rng.randrange(0, height)
        tone = rng.randint(190, 225)
        draw.point((x, y), fill=(tone, tone, tone + 5))

    count = FORM_IMAGE_COUNT
    size = 24
    gap = (width - count * size) // (count + 1)
    for idx in range(count):
        x0 = gap + idx * (size + gap)
        y0 = (height - size) // 2 + rng.randint(-8, 8)
        color = (
            rng.randint(30, 120),
            rng.randint(70, 160),
            rng.randint(120, 210),
        )
        draw.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), fill=color)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=False)
    meta: dict[str, Any] = {
        "case": "form_image",
        "plugin": "adapter",
        "expected_status": "solved",
        "fields": {
            "answer": {"value": str(count), "shape": "square", "count": count},
        },
        "generator": {"script": "tests/fixtures/generate.py", "seed": seed},
    }
    return buf.getvalue(), meta


def generate_form_image() -> Path:
    """Write ``adapter/form_image/challenge.png`` and ``meta.json``."""
    out_dir = PAGES_ROOT / "adapter" / "form_image"
    out_dir.mkdir(parents=True, exist_ok=True)
    png_bytes, meta = render_form_image(FORM_IMAGE_SEED)
    png_path = out_dir / "challenge.png"
    png_path.write_bytes(png_bytes)
    meta_path = out_dir / "meta.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return png_path


def _render_color_number(rng: random.Random, question: str, number: str) -> bytes:
    """Render a Turkish question + 5-digit number onto a 460x120 RGB PNG."""
    width, height = 460, 120
    bg = (242 + rng.randint(-6, 6), 245 + rng.randint(-6, 6), 248 + rng.randint(-6, 6))
    img = Image.new("RGB", (width, height), color=bg)
    draw = ImageDraw.Draw(img)

    # Seeded subtle background lines and speckles (no global random state).
    for _ in range(10):
        x0 = rng.randrange(0, width)
        y0 = rng.randrange(0, height)
        x1 = rng.randrange(0, width)
        y1 = rng.randrange(0, height)
        tone = rng.randint(195, 225)
        draw.line((x0, y0, x1, y1), fill=(tone, tone, tone + 4), width=1)
    for _ in range(160):
        x = rng.randrange(0, width)
        y = rng.randrange(0, height)
        tone = rng.randint(175, 215)
        draw.point((x, y), fill=(tone, tone + 2, tone + 5))

    divider_x = 322 + rng.randint(-4, 4)
    draw.line((divider_x, 14, divider_x, height - 14), fill=(170, 178, 190), width=2)

    q_font = ImageFont.load_default(size=18)
    n_font = ImageFont.load_default(size=34)

    q_color = (rng.randint(15, 50), rng.randint(25, 65), rng.randint(45, 95))
    n_color = (rng.randint(120, 175), rng.randint(25, 60), rng.randint(25, 60))

    q_x = 18 + rng.randint(-3, 4)
    q_y = 48 + rng.randint(-5, 5)
    draw.text((q_x, q_y), question, fill=q_color, font=q_font)

    n_x = divider_x + 16 + rng.randint(-3, 4)
    n_y = 38 + rng.randint(-5, 5)
    draw.text((n_x, n_y), number, fill=n_color, font=n_font)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=False)
    return buf.getvalue()


def render_visual_qa_color_plus_number(
    seed: int = VISUAL_QA_SEED,
) -> tuple[bytes, dict[str, Any]]:
    """Render deterministic Turkish question + 5-digit number using Pillow font."""
    rng = random.Random(seed)
    png_bytes = _render_color_number(rng, VISUAL_QA_QUESTION, VISUAL_QA_NUMBER)
    meta: dict[str, Any] = {
        "case": "visual_qa_color_plus_number",
        "plugin": "visual_qa",
        "expected_status": "solved",
        "fields": {
            "captchaInput": {
                "value": f"{VISUAL_QA_COLOR}{VISUAL_QA_NUMBER}",
                "parts": [VISUAL_QA_COLOR, VISUAL_QA_NUMBER],
            },
        },
        "generator": {"script": "tests/fixtures/generate.py", "seed": seed},
        "refresh": "?fail=1 always rejects; wrong answer reloads with error",
    }
    return png_bytes, meta


def render_visual_qa_eval_case(seed: int) -> tuple[bytes, str, tuple[str, str]]:
    """Render one seeded VisualQA eval case in memory."""
    rng = random.Random(seed)
    color = rng.choice(EVAL_COLORS)
    name = rng.choice(EVAL_NAMES)
    if rng.randrange(2) == 0:
        first, second = color, name
    else:
        first, second = name, color
    question = f"Hangisi bir renktir? {first}, {second}"
    number = str(rng.randint(10000, 99999))
    png_bytes = _render_color_number(rng, question, number)
    return png_bytes, f"{color}{number}", (color, number)


def generate_visual_qa_eval_cases(
    n: int = EVAL_DEFAULT_SAMPLES,
    base_seed: int = EVAL_BASE_SEED,
) -> list[EvalCase]:
    """Generate ``n`` deterministic in-memory VisualQA evaluation cases."""
    if n < 1:
        raise ValueError(f"n must be >= 1, got {n}")
    cases: list[EvalCase] = []
    for index in range(n):
        seed = base_seed + index
        png_bytes, answer, parts = render_visual_qa_eval_case(seed)
        cases.append(
            EvalCase(
                index=index,
                seed=seed,
                png=png_bytes,
                answer=answer,
                parts=parts,
            )
        )
    return cases


def generate_visual_qa_color_plus_number() -> Path:
    """Write ``visual_qa/color_plus_number/challenge.png`` and ``meta.json``."""
    out_dir = PAGES_ROOT / "visual_qa" / "color_plus_number"
    out_dir.mkdir(parents=True, exist_ok=True)
    png_bytes, meta = render_visual_qa_color_plus_number(VISUAL_QA_SEED)
    png_path = out_dir / "challenge.png"
    png_path.write_bytes(png_bytes)
    meta_path = out_dir / "meta.json"
    meta_path.write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return png_path


GENERATORS: dict[str, Callable[[], Path]] = {
    "form_image": generate_form_image,
    "visual_qa_color_plus_number": generate_visual_qa_color_plus_number,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate deterministic test fixtures."
    )
    parser.add_argument(
        "--case",
        choices=sorted(GENERATORS),
        help="Generate only the named fixture case (default: all cases).",
    )
    args = parser.parse_args(argv)
    cases = [args.case] if args.case else sorted(GENERATORS)
    for case in cases:
        GENERATORS[case]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
