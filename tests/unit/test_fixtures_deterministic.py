"""Ensure committed synthetic fixture assets regenerate byte-identically."""

from __future__ import annotations

import json
from pathlib import Path

from fixtures.generate import FORM_IMAGE_SEED, PAGES_ROOT, render_form_image


def test_form_image_png_regenerates_byte_identically() -> None:
    png_path = PAGES_ROOT / "adapter" / "form_image" / "challenge.png"
    meta_path = PAGES_ROOT / "adapter" / "form_image" / "meta.json"

    committed_png = png_path.read_bytes()
    committed_meta = json.loads(meta_path.read_text(encoding="utf-8"))

    regenerated_png, regenerated_meta = render_form_image(FORM_IMAGE_SEED)

    assert regenerated_png == committed_png
    assert regenerated_meta == committed_meta


def test_fixture_pages_contain_no_external_http_references() -> None:
    for path in sorted(Path(PAGES_ROOT).rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".html", ".json"}:
            continue
        content = path.read_text(encoding="utf-8")
        assert "http" not in content.lower(), f"Found 'http' in fixture {path}"
