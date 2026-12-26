"""Ensure committed synthetic fixture assets regenerate deterministically.

PNG assertions compare decoded mode, size, and raw pixel bytes against committed
assets (so platform-dependent zlib/IDAT bitstreams across Windows and Linux do
not cause false failures) while still asserting exact byte-for-byte identity
across repeated renders in the same runtime.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from fixtures.generate import (
    AUDIO_SEED,
    FORM_IMAGE_SEED,
    GRID_SEED,
    PAGES_ROOT,
    SLIDER_SEED,
    UPSTREAM_CAPTCHA_CASES,
    VISUAL_QA_SEED,
    render_audio_challenge,
    render_audio_challenge_html,
    render_form_image,
    render_grid_challenge,
    render_grid_challenge_html,
    render_slider_challenge,
    render_upstream_captcha_case,
    render_visual_qa_color_plus_number,
)
from PIL import Image


def _decode_png(data: bytes) -> tuple[str, tuple[int, int], bytes]:
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    with Image.open(io.BytesIO(data)) as img:
        assert img.format == "PNG"
        return img.mode, img.size, img.tobytes()


def _assert_png_matches(regenerated: bytes, committed: bytes) -> None:
    assert _decode_png(regenerated) == _decode_png(committed)


def test_form_image_png_regenerates_byte_identically() -> None:
    png_path = PAGES_ROOT / "adapter" / "form_image" / "challenge.png"
    meta_path = PAGES_ROOT / "adapter" / "form_image" / "meta.json"

    committed_png = png_path.read_bytes()
    committed_meta = json.loads(meta_path.read_text(encoding="utf-8"))

    regenerated_png, regenerated_meta = render_form_image(FORM_IMAGE_SEED)
    regenerated_png_2, _ = render_form_image(FORM_IMAGE_SEED)

    assert regenerated_png == regenerated_png_2
    _assert_png_matches(regenerated_png, committed_png)
    assert regenerated_meta == committed_meta


def test_visual_qa_color_plus_number_regenerates_byte_identically() -> None:
    case_dir = PAGES_ROOT / "visual_qa" / "color_plus_number"
    committed_png = (case_dir / "challenge.png").read_bytes()
    committed_meta = json.loads((case_dir / "meta.json").read_text(encoding="utf-8"))

    regenerated_png, regenerated_meta = render_visual_qa_color_plus_number(
        VISUAL_QA_SEED
    )
    regenerated_png_2, _ = render_visual_qa_color_plus_number(VISUAL_QA_SEED)

    assert regenerated_png == regenerated_png_2
    _assert_png_matches(regenerated_png, committed_png)
    assert regenerated_meta == committed_meta


def test_grid_challenge_regenerates_byte_identically() -> None:
    case_dir = PAGES_ROOT / "grid" / "challenge"
    committed_comp = (case_dir / "challenge.png").read_bytes()
    committed_html = (case_dir / "index.html").read_text(encoding="utf-8")
    committed_meta = json.loads((case_dir / "meta.json").read_text(encoding="utf-8"))

    regen_comp, regen_tiles, regen_meta = render_grid_challenge(GRID_SEED)
    regen_comp_2, regen_tiles_2, _ = render_grid_challenge(GRID_SEED)

    assert regen_comp == regen_comp_2
    assert regen_tiles == regen_tiles_2
    _assert_png_matches(regen_comp, committed_comp)
    assert render_grid_challenge_html() == committed_html
    assert regen_meta == committed_meta
    for name, data in regen_tiles.items():
        _assert_png_matches(data, (case_dir / name).read_bytes())


def test_slider_challenge_regenerates_byte_identically() -> None:
    case_dir = PAGES_ROOT / "slider" / "challenge"
    committed_bg = (case_dir / "background.png").read_bytes()
    committed_piece = (case_dir / "piece.png").read_bytes()
    committed_meta = json.loads((case_dir / "meta.json").read_text(encoding="utf-8"))

    regen_bg, regen_piece, regen_meta = render_slider_challenge(SLIDER_SEED)
    regen_bg_2, regen_piece_2, _ = render_slider_challenge(SLIDER_SEED)

    assert regen_bg == regen_bg_2
    assert regen_piece == regen_piece_2
    _assert_png_matches(regen_bg, committed_bg)
    _assert_png_matches(regen_piece, committed_piece)
    assert regen_meta == committed_meta


def test_png_comparison_tolerates_zlib_recompression_and_catches_pixel_diff() -> None:
    png_path = PAGES_ROOT / "adapter" / "form_image" / "challenge.png"
    committed_png = png_path.read_bytes()

    with Image.open(io.BytesIO(committed_png)) as img:
        fast_buf = io.BytesIO()
        img.save(fast_buf, format="PNG", optimize=False, compress_level=1)
        small_buf = io.BytesIO()
        img.save(small_buf, format="PNG", optimize=False, compress_level=9)

        mutated = img.copy()
        r, g, b = mutated.getpixel((0, 0))
        mutated.putpixel((0, 0), ((r + 1) % 256, g, b))
        mutated_buf = io.BytesIO()
        mutated.save(mutated_buf, format="PNG", optimize=False)

    png_fast = fast_buf.getvalue()
    png_small = small_buf.getvalue()
    assert png_fast != png_small
    _assert_png_matches(png_fast, png_small)

    with pytest.raises(AssertionError):
        _assert_png_matches(mutated_buf.getvalue(), committed_png)


def test_audio_challenge_regenerates_byte_identically() -> None:
    case_dir = PAGES_ROOT / "audio" / "challenge"
    committed_wav = (case_dir / "challenge.wav").read_bytes()
    committed_html = (case_dir / "index.html").read_text(encoding="utf-8")
    committed_meta = json.loads((case_dir / "meta.json").read_text(encoding="utf-8"))

    regen_wav, regen_meta = render_audio_challenge(AUDIO_SEED)

    assert regen_wav == committed_wav
    assert render_audio_challenge_html() == committed_html
    assert regen_meta == committed_meta


def test_upstream_captcha_fixtures_regenerate_byte_identically() -> None:
    for case in UPSTREAM_CAPTCHA_CASES:
        case_dir = PAGES_ROOT / "upstream_captcha" / case
        committed_html = (case_dir / "index.html").read_text(encoding="utf-8")
        committed_meta = json.loads(
            (case_dir / "meta.json").read_text(encoding="utf-8")
        )

        regen_html, regen_meta = render_upstream_captcha_case(case)

        assert regen_html == committed_html
        assert regen_meta == committed_meta


def test_fixture_pages_contain_no_external_http_references() -> None:
    for path in sorted(Path(PAGES_ROOT).rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".html", ".json"}:
            continue
        content = path.read_text(encoding="utf-8")
        assert "http" not in content.lower(), f"Found 'http' in fixture {path}"
