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
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

PAGES_ROOT = Path(__file__).resolve().parent / "pages"
FORM_IMAGE_SEED = 2026
FORM_IMAGE_COUNT = 4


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


GENERATORS: dict[str, Callable[[], Path]] = {
    "form_image": generate_form_image,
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
