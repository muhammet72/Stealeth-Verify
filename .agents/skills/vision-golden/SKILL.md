---
name: vision-golden
description: Adds or updates golden test files (recorded request/response pairs) for GeminiVisionProvider. Use when the prompt, schema generation, or response parsing changes, or when a new fixture image is being added to Vision tests. Recording requires a live API call and user approval.
---

# Vision golden tests

Golden tests check prompt building and response parsing without calling Gemini. Each golden file is recorded once with the real API, then replayed in CI with no network.

## File format

`tests/golden/<case>.json`:

```json
{
  "case": "visual_qa_color_plus_number",
  "fixture": "tests/fixtures/pages/visual_qa/color_plus_number/",
  "request": {
    "context_text": ["Sorunun cevabını ve sağdaki sayıyı yazınız"],
    "expected_fields": ["captchaInput"],
    "image_sha256": "<hash of challenge.png>"
  },
  "prompt_sha256": "<hash of the generated prompt>",
  "response": {
    "fields": {"captchaInput": {"value": "Mavi99214", "parts": ["Mavi", "99214"], "confidence": 0.93}},
    "refused": false,
    "model": "<model name from config>"
  },
  "recorded_at": "YYYY-MM-DD"
}
```

The image itself is not embedded in the golden file; it is linked from the fixture folder by hash.

## If the prompt changed (no recording needed)

1. `uv run pytest tests/golden -q`. The `prompt_sha256` difference should be the only expected difference.
2. After confirming the prompt change is intentional, update the hashes: `uv run pytest tests/golden --update-prompt-hash`.
3. Response parsing tests must still be green.

## New recording (live call)

This step makes a paid API call. Ask the user: which cases, how many calls, which model. Do not run it before approval.

```bash
SV_LIVE=1 uv run pytest tests/live/test_record_golden.py -k <case>
```

`GEMINI_API_KEY` comes from the environment. The agent never reads, prints, or writes the key to a file.

After recording:

1. Does the `value` in the response match the expected value in `meta.json`? If not, do not save the golden file; report the result to the user (this is an accuracy finding, not test data).
2. Is `uv run pytest tests/golden -q` green?

## Do not

- Hand-"fix" a golden response. A wrong model response is either re-recorded or reported as an accuracy problem.
- Embed an API key, user data beyond the prompt itself, or an image in a golden file.
- Add live recording to CI. The weekly live eval is a separate workflow.
