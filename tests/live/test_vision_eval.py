"""Weekly live multi-sample Vision eval (never run in PR CI).

Run only after explicit user approval:
    SV_LIVE=1 SV_GEMINI_API_KEY=... SV_VISION_MODEL_PRIMARY=... \\
        uv run pytest tests/live/test_vision_eval.py -m live

Writes an accuracy-only JSON report to ``SV_EVAL_REPORT_PATH`` (default
``tmp_path / 'eval-report.json'``) with exactly these keys:
    - ``model`` (str): configured primary model identifier
    - ``samples`` (int): number of generated eval cases
    - ``passed`` (int): cases not refused with matching field value
    - ``failed`` (int): refused, mismatched, or erroring cases
    - ``refused`` (int): cases where ``response.refused`` was True
    - ``error_codes`` (dict[str, int]): count of ``StealthVerifyError.code`` values
    - ``vision_calls`` (int): number of ``provider.analyze`` calls made
    - ``accuracy`` (float): ``passed / samples``
    - ``base_seed`` (int): starting RNG seed for the sample batch
    - ``generated_at`` (str): UTC date (``YYYY-MM-DD``)

No answers, field values, parts, images, prompts, or secrets are written or logged.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from fixtures.generate import (
    EVAL_BASE_SEED,
    EVAL_DEFAULT_SAMPLES,
    generate_visual_qa_eval_cases,
)

from stealth_verify.config import Settings
from stealth_verify.contracts import InputField, VisionRequest
from stealth_verify.core.exceptions import StealthVerifyError
from stealth_verify.providers.gemini_vision import GeminiVisionProvider

pytestmark = pytest.mark.live

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_PATH = REPO_ROOT / "tests" / "golden" / "visual_qa_color_plus_number.json"
FIELD_ID = "captchaInput"


@pytest.fixture
def live_settings() -> Settings:
    """Require explicit SV_LIVE=1 opt-in and load key/model via Settings()."""
    if os.environ.get("SV_LIVE") != "1":
        pytest.fail(
            "Live Gemini eval refused: set SV_LIVE=1 only with explicit user approval."
        )
    settings = Settings()
    if settings.gemini_api_key is None or not settings.vision_model_primary:
        pytest.fail(
            "Live Gemini eval requires SV_GEMINI_API_KEY and "
            "SV_VISION_MODEL_PRIMARY in the environment."
        )
    return settings


def _parse_sample_count() -> int:
    raw = os.environ.get("SV_EVAL_SAMPLES", "").strip()
    if not raw:
        return EVAL_DEFAULT_SAMPLES
    try:
        value = int(raw)
    except ValueError:
        pytest.fail(f"SV_EVAL_SAMPLES must be a positive integer, got {raw!r}.")
    if value < 1:
        pytest.fail(f"SV_EVAL_SAMPLES must be a positive integer, got {value}.")
    return value


def _parse_min_accuracy() -> float | None:
    raw = os.environ.get("SV_EVAL_MIN_ACCURACY", "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        pytest.fail(f"SV_EVAL_MIN_ACCURACY must be a float, got {raw!r}.")


def test_vision_eval(live_settings: Settings, tmp_path: Path) -> None:
    """Evaluate GeminiVisionProvider across N seeded VisualQA cases."""
    sample_count = _parse_sample_count()
    min_accuracy = _parse_min_accuracy()
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    context_text = tuple(golden["request"]["context_text"])
    expected_fields = (InputField(field_id=FIELD_ID, selector=f"#{FIELD_ID}"),)

    cases = generate_visual_qa_eval_cases(n=sample_count, base_seed=EVAL_BASE_SEED)
    provider = GeminiVisionProvider.from_settings(live_settings)

    passed = 0
    failed = 0
    refused = 0
    vision_calls = 0
    error_codes: dict[str, int] = {}

    for case in cases:
        req = VisionRequest(
            image=case.png,
            mime="image/png",
            context_text=context_text,
            expected_fields=expected_fields,
        )
        vision_calls += 1
        try:
            response = provider.analyze(req)
        except StealthVerifyError as exc:
            failed += 1
            error_codes[exc.code] = error_codes.get(exc.code, 0) + 1
            continue

        if response.refused:
            refused += 1
            failed += 1
            continue

        field_answer = response.fields.get(FIELD_ID)
        if field_answer is not None and field_answer.value == case.answer:
            passed += 1
        else:
            failed += 1

    accuracy = passed / len(cases)
    report: dict[str, Any] = {
        "model": live_settings.vision_model_primary,
        "samples": len(cases),
        "passed": passed,
        "failed": failed,
        "refused": refused,
        "error_codes": dict(sorted(error_codes.items())),
        "vision_calls": vision_calls,
        "accuracy": accuracy,
        "base_seed": EVAL_BASE_SEED,
        "generated_at": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d"),
    }

    report_env = os.environ.get("SV_EVAL_REPORT_PATH", "").strip()
    report_path = Path(report_env) if report_env else tmp_path / "eval-report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    logger.info(
        "vision_eval model=%s samples=%d passed=%d failed=%d refused=%d "
        "vision_calls=%d accuracy=%.4f",
        report["model"],
        report["samples"],
        report["passed"],
        report["failed"],
        report["refused"],
        report["vision_calls"],
        report["accuracy"],
    )

    if min_accuracy is not None:
        assert accuracy >= min_accuracy, (
            f"Vision eval accuracy {accuracy:.4f} below minimum {min_accuracy:.4f}"
        )
