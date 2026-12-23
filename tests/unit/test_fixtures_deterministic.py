"""Ensure committed synthetic fixture assets regenerate byte-identically."""

from __future__ import annotations

import json
from pathlib import Path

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


def test_form_image_png_regenerates_byte_identically() -> None:
    png_path = PAGES_ROOT / "adapter" / "form_image" / "challenge.png"
    meta_path = PAGES_ROOT / "adapter" / "form_image" / "meta.json"

    committed_png = png_path.read_bytes()
    committed_meta = json.loads(meta_path.read_text(encoding="utf-8"))

    regenerated_png, regenerated_meta = render_form_image(FORM_IMAGE_SEED)

    assert regenerated_png == committed_png
    assert regenerated_meta == committed_meta


def test_visual_qa_color_plus_number_regenerates_byte_identically() -> None:
    case_dir = PAGES_ROOT / "visual_qa" / "color_plus_number"
    committed_png = (case_dir / "challenge.png").read_bytes()
    committed_meta = json.loads((case_dir / "meta.json").read_text(encoding="utf-8"))

    regenerated_png, regenerated_meta = render_visual_qa_color_plus_number(
        VISUAL_QA_SEED
    )

    assert regenerated_png == committed_png
    assert regenerated_meta == committed_meta


def test_grid_challenge_regenerates_byte_identically() -> None:
    case_dir = PAGES_ROOT / "grid" / "challenge"
    committed_comp = (case_dir / "challenge.png").read_bytes()
    committed_html = (case_dir / "index.html").read_text(encoding="utf-8")
    committed_meta = json.loads((case_dir / "meta.json").read_text(encoding="utf-8"))

    regen_comp, regen_tiles, regen_meta = render_grid_challenge(GRID_SEED)

    assert regen_comp == committed_comp
    assert render_grid_challenge_html() == committed_html
    assert regen_meta == committed_meta
    for name, data in regen_tiles.items():
        assert (case_dir / name).read_bytes() == data


def test_slider_challenge_regenerates_byte_identically() -> None:
    case_dir = PAGES_ROOT / "slider" / "challenge"
    committed_bg = (case_dir / "background.png").read_bytes()
    committed_piece = (case_dir / "piece.png").read_bytes()
    committed_meta = json.loads((case_dir / "meta.json").read_text(encoding="utf-8"))

    regen_bg, regen_piece, regen_meta = render_slider_challenge(SLIDER_SEED)

    assert regen_bg == committed_bg
    assert regen_piece == committed_piece
    assert regen_meta == committed_meta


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
