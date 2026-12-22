---
name: fixture-page
description: Generates a local, synthetic challenge page and an image with a known answer for tests (with Pillow, deterministic). Use when a plugin's E2E test, a Vision golden test, or a false-positive check needs a new test page. Use this instead of copying content from real sites.
---

# Generating a fixture page

Fixtures are fully synthetic. Never copy a real site's HTML, images, logos, text, or selector names. The goal is to represent a challenge *type*, not to imitate a specific site.

## Folder layout

```text
tests/fixtures/pages/<plugin>/<case>/
├── index.html      # the page
├── challenge.png   # generated image (if any)
└── meta.json       # expected result
```

## meta.json

```json
{
  "case": "visual_qa_color_plus_number",
  "plugin": "visual_qa",
  "expected_status": "solved",
  "fields": {
    "captchaInput": {"value": "Mavi99214", "parts": ["Mavi", "99214"]}
  },
  "generator": {"script": "tests/fixtures/generate.py", "seed": 1042}
}
```

## Image generation

In `tests/fixtures/generate.py`, one function per case:

- Use `random.Random(seed)`, never the global `random`.
- Font: the licensed font file in the repo (`tests/fixtures/fonts/`). Do not rely on system fonts.
- Background noise, rotation, colors: all derived from the seed.
- Regenerating must produce a byte-identical PNG. Test this (`test_fixtures_deterministic.py`).

Example VisualQA case (the challenge text stays in Turkish because it is test data): a noisy background, the question "Hangisi bir renktir? Derya, Mavi" ("Which one is a color? Derya, Mavi"), and a 5-digit number on the right. Input placeholder: "Sorunun cevabını ve sağdaki sayıyı yazınız" ("Type the answer to the question and the number on the right").

## index.html

- No dependencies, no external resources (CDN, fonts, scripts). Everything comes from the same folder.
- The form posts to a small endpoint on the local server, which compares against `meta.json` (`tests/fixtures/server.py`).
- On a correct answer, `#result` shows `ok`; on a wrong one, a new image and an error message.
- The page can be switched to always-reject mode with `?fail=1` (for retry and budget tests).

## Registration

1. Generate with `uv run python tests/fixtures/generate.py --case <case>`.
2. Confirm with `uv run pytest tests/e2e -k <case>` that the page is served and the correct answer is accepted.
3. If it will also be used for golden tests, continue with the `vision-golden` skill.

## Do not

- Add a screenshot of a real site as a fixture.
- Put a request that leaves the local network into a fixture page.
- Use any key other than Cloudflare's test sitekeys for a Turnstile fixture. That test lives only under `tests/canary/`.
