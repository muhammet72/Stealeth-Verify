"""Skeleton for user-approved live golden recording (never run in CI).

Run only after explicit user approval:
    SV_LIVE=1 SV_GEMINI_API_KEY=... SV_VISION_MODEL_PRIMARY=... \\
        uv run pytest tests/live/test_record_golden.py -k <case>
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest

from stealth_verify.config import Settings
from stealth_verify.contracts import InputField, VisionRequest
from stealth_verify.providers.gemini_vision import GeminiVisionProvider, prompt_sha256

pytestmark = pytest.mark.live

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "pages" / "visual_qa"
GOLDEN_DIR = REPO_ROOT / "tests" / "golden"


@pytest.fixture
def live_settings() -> Settings:
    """Require explicit SV_LIVE=1 opt-in and load key/model via Settings()."""
    if os.environ.get("SV_LIVE") != "1":
        pytest.fail(
            "Live Gemini recording refused: set SV_LIVE=1 only with explicit "
            "user approval."
        )
    settings = Settings()
    if settings.gemini_api_key is None or not settings.vision_model_primary:
        pytest.fail(
            "Live Gemini recording requires SV_GEMINI_API_KEY and "
            "SV_VISION_MODEL_PRIMARY in the environment."
        )
    return settings


def test_record_visual_qa_color_plus_number(live_settings: Settings) -> None:
    """Record a golden file only when Gemini's answer matches meta.json."""
    case_name = "visual_qa_color_plus_number"
    case_dir = FIXTURE_DIR / "color_plus_number"
    meta_path = case_dir / "meta.json"
    image_path = case_dir / "challenge.png"
    golden_path = GOLDEN_DIR / f"{case_name}.json"

    if not meta_path.is_file() or not image_path.is_file():
        pytest.fail(
            f"Missing fixture assets in {case_dir}; generate fixtures before recording."
        )

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    expected_value = meta["expected_answer"]
    expected_field_id = meta.get("field_id", "captchaInput")
    context_text = tuple(meta.get("context_text", ()))

    image_bytes = image_path.read_bytes()
    image_sha256 = hashlib.sha256(image_bytes).hexdigest()
    req = VisionRequest(
        image=image_bytes,
        mime="image/png",
        context_text=context_text,
        expected_fields=(
            InputField(field_id=expected_field_id, selector=f"#{expected_field_id}"),
        ),
    )

    provider = GeminiVisionProvider.from_settings(live_settings)
    response = provider.analyze(req)
    actual_answer = response.fields.get(expected_field_id)
    if (
        response.refused
        or actual_answer is None
        or actual_answer.value != expected_value
    ):
        pytest.fail(
            f"Recording aborted for {case_name}: model output did not match "
            "meta.json expected answer (accuracy finding, golden not updated)."
        )

    payload = {
        "case": case_name,
        "fixture": "tests/fixtures/pages/visual_qa/color_plus_number/",
        "source": "live-recorded",
        "request": {
            "context_text": list(context_text),
            "expected_fields": [expected_field_id],
            "image_sha256": image_sha256,
        },
        "prompt_sha256": prompt_sha256(req),
        "response": {
            "fields": {
                field_id: {
                    "value": ans.value,
                    "parts": list(ans.parts),
                    "confidence": ans.confidence,
                }
                for field_id, ans in response.fields.items()
            },
            "refused": response.refused,
            "model": response.model,
        },
        "recorded_at": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d"),
    }
    golden_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
