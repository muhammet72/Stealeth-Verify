"""Offline golden test for GridPlugin + GeminiVisionProvider parsing path."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from conftest import FakeBrowserAdapter, make_snapshot
from pydantic import SecretStr

from stealth_verify.contracts import (
    Capability,
    ChallengeHint,
    InputField,
    SolveContext,
    VisionRequest,
)
from stealth_verify.contracts.errors import RetryableError
from stealth_verify.plugins.grid import GridPlugin
from stealth_verify.providers.gemini_vision import (
    GeminiVisionProvider,
    build_response_schema,
    prompt_sha256,
)

pytestmark = pytest.mark.golden

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN_PATH = Path(__file__).parent / "grid" / "grid_circles_2x2.json"


def _make_fake_client_factory(raw_text: str, captured_schemas: list[Any]) -> Any:
    class _FakeModels:
        def generate_content(
            self,
            *,
            model: str,
            contents: Any,
            config: Any,
        ) -> SimpleNamespace:
            schema = getattr(config, "response_json_schema", None)
            if schema is None and isinstance(config, dict):
                schema = config.get("response_json_schema")
            captured_schemas.append(schema)
            return SimpleNamespace(text=raw_text)

    class _FakeClient:
        models = _FakeModels()

    def _factory(api_key: str) -> _FakeClient:
        return _FakeClient()

    return _factory


class _FixtureCropAdapter(FakeBrowserAdapter):
    def __init__(self, crop_bytes: bytes, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._crop_bytes = crop_bytes

    def crop(self, selector: str) -> bytes:
        return self._crop_bytes


def _load_image_and_request(golden: dict[str, Any]) -> tuple[bytes, VisionRequest]:
    image_path = REPO_ROOT / golden["fixture"] / "challenge.png"
    assert image_path.is_file(), f"Missing fixture image: {image_path}"
    png_bytes = image_path.read_bytes()
    actual_sha = hashlib.sha256(png_bytes).hexdigest()
    assert actual_sha == golden["request"]["image_sha256"]

    req_data = golden["request"]
    field = InputField(
        field_id="tiles",
        selector=req_data["image_selector"],
        label_text=req_data["label_text"],
        pattern=req_data["pattern"],
    )
    req = VisionRequest(
        image=png_bytes,
        mime="image/png",
        context_text=tuple(req_data["context_text"]),
        expected_fields=(field,),
        attempt=1,
    )
    return png_bytes, req


def test_grid_golden_replay_and_tile_clicks(update_prompt_hash: bool) -> None:
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    png_bytes, req = _load_image_and_request(golden)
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
    captured_schemas: list[Any] = []
    provider = GeminiVisionProvider(
        api_key=SecretStr("dummy-not-a-key"),
        primary_model=response_data["model"],
        client_factory=_make_fake_client_factory(raw_text, captured_schemas),
    )

    resp = provider.analyze(req)
    assert resp.refused is False
    assert resp.model == response_data["model"]
    assert resp.fields["tiles"].value == "1,4"
    assert resp.fields["tiles"].parts == ("1", "4")
    assert captured_schemas == [build_response_schema(req.expected_fields)]

    # End-to-end replay through GridPlugin tile parsing and click dispatch.
    tile_selectors = tuple(f"#tile{i}" for i in range(1, 5))
    hint = ChallengeHint(
        image_selector="#gridImage",
        tile_selectors=tile_selectors,
        submit_selector="#submitBtn",
    )
    snap = make_snapshot(
        domain="127.0.0.1",
        url="https://127.0.0.1/grid/challenge/index.html",
    )
    adapter = _FixtureCropAdapter(
        crop_bytes=png_bytes,
        snapshots=[snap],
        capabilities=frozenset({Capability.SCREENSHOT_ELEMENT, Capability.CLICK_PLAIN}),
    )
    plugin = GridPlugin()
    det = plugin.detect(snap, hint)
    assert det is not None

    ctx = SolveContext(
        adapter=adapter,
        snapshot=snap,
        attempt=1,
        hint=hint,
        vision=provider,
    )
    plugin.solve(ctx, det)

    assert adapter.clicked == ["#tile1", "#tile4", "#submitBtn"]


def test_grid_golden_rejects_out_of_range_tile_index() -> None:
    golden = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    png_bytes, _ = _load_image_and_request(golden)
    raw_text = json.dumps(
        {
            "fields": {
                "tiles": {
                    "value": "1,9",
                    "parts": ["1", "9"],
                    "confidence": 0.95,
                }
            },
            "refused": False,
        }
    )
    provider = GeminiVisionProvider(
        api_key=SecretStr("dummy-not-a-key"),
        primary_model=golden["response"]["model"],
        client_factory=_make_fake_client_factory(raw_text, []),
    )
    hint = ChallengeHint(
        image_selector="#gridImage",
        tile_selectors=("#tile1", "#tile2", "#tile3", "#tile4"),
        submit_selector="#submitBtn",
    )
    snap = make_snapshot(
        domain="127.0.0.1",
        url="https://127.0.0.1/grid/challenge/index.html",
    )
    adapter = _FixtureCropAdapter(
        crop_bytes=png_bytes,
        snapshots=[snap],
        capabilities=frozenset({Capability.SCREENSHOT_ELEMENT, Capability.CLICK_PLAIN}),
    )
    plugin = GridPlugin()
    det = plugin.detect(snap, hint)
    assert det is not None

    with pytest.raises(RetryableError) as exc_info:
        plugin.solve(
            SolveContext(
                adapter=adapter,
                snapshot=snap,
                attempt=1,
                hint=hint,
                vision=provider,
            ),
            det,
        )
    assert exc_info.value.code == "SV_VISION_LOW_CONFIDENCE"
    assert adapter.clicked == []
