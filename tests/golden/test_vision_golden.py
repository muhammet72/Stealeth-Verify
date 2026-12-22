"""Offline golden tests verifying Vision prompt hash and response replay."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import SecretStr

from stealth_verify.contracts import InputField, VisionRequest
from stealth_verify.contracts.errors import RetryableError
from stealth_verify.providers.gemini_vision import GeminiVisionProvider, prompt_sha256

pytestmark = pytest.mark.golden

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_PATH = Path(__file__).parent / "visual_qa_color_plus_number.json"


def _load_fixture_image_bytes(golden: dict[str, Any]) -> bytes:
    fixture_rel = golden["fixture"]
    image_path = REPO_ROOT / fixture_rel / "challenge.png"
    assert image_path.is_file(), f"Missing fixture image: {image_path}"
    png_bytes = image_path.read_bytes()
    expected_sha = golden["request"]["image_sha256"]
    actual_sha = hashlib.sha256(png_bytes).hexdigest()
    assert actual_sha == expected_sha
    return png_bytes


def _make_fake_client_factory(raw_text: str) -> Any:
    class _FakeModels:
        def generate_content(
            self,
            *,
            model: str,
            contents: Any,
            config: Any,
        ) -> SimpleNamespace:
            return SimpleNamespace(text=raw_text)

    class _FakeClient:
        models = _FakeModels()

    def _factory(api_key: str) -> _FakeClient:
        return _FakeClient()

    return _factory


def _build_request(golden: dict[str, Any]) -> VisionRequest:
    request_data = golden["request"]
    fields = tuple(
        InputField(field_id=field_id, selector=f"#{field_id}")
        for field_id in request_data["expected_fields"]
    )
    return VisionRequest(
        image=_load_fixture_image_bytes(golden),
        mime="image/png",
        context_text=tuple(request_data["context_text"]),
        expected_fields=fields,
    )


def test_visual_qa_color_plus_number_prompt_hash_and_replay(
    update_prompt_hash: bool,
) -> None:
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    req = _build_request(golden)
    actual_hash = prompt_sha256(req)

    if update_prompt_hash:
        golden["prompt_sha256"] = actual_hash
        GOLDEN_PATH.write_text(
            json.dumps(golden, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    assert golden["prompt_sha256"] == actual_hash

    response_data = golden["response"]
    raw_text = json.dumps(
        {
            "fields": response_data["fields"],
            "refused": response_data["refused"],
        }
    )
    provider = GeminiVisionProvider(
        api_key=SecretStr("dummy-not-a-key"),
        primary_model=response_data["model"],
        client_factory=_make_fake_client_factory(raw_text),
    )

    resp = provider.analyze(req)

    assert resp.refused is False
    assert resp.model == response_data["model"]
    assert set(resp.fields.keys()) == {"captchaInput"}
    expected_entry = response_data["fields"]["captchaInput"]
    answer = resp.fields["captchaInput"]
    assert answer.value == "Mavi99214"
    assert answer.parts == tuple(expected_entry["parts"])
    assert answer.confidence == pytest.approx(expected_entry["confidence"])
    assert answer.confidence >= 0.7


def test_visual_qa_color_plus_number_rejects_extra_field() -> None:
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    req = _build_request(golden)

    mutated_fields = copy.deepcopy(golden["response"]["fields"])
    mutated_fields["unexpectedField"] = {
        "value": "EXTRA",
        "parts": ["EXTRA"],
        "confidence": 0.99,
    }
    raw_text = json.dumps(
        {
            "fields": mutated_fields,
            "refused": False,
        }
    )
    provider = GeminiVisionProvider(
        api_key=SecretStr("dummy-not-a-key"),
        primary_model=golden["response"]["model"],
        client_factory=_make_fake_client_factory(raw_text),
    )

    with pytest.raises(RetryableError) as exc_info:
        provider.analyze(req)

    assert exc_info.value.code == "SV_VISION_LOW_CONFIDENCE"
