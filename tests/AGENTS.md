# tests — Section rules

Automatic updates are only safe if the tests are trustworthy. A SeleniumBase release is not merged unless the layers below are green.

## Folders and markers

| Folder | Marker | Network | When it runs |
| --- | --- | --- | --- |
| `tests/unit/` | (none) | None | Every push |
| `tests/golden/` | `golden` | None | Every push |
| `tests/unit/test_lazy_imports.py` | (none) | None | Every push |
| `tests/compatibility/` | `compat` | None | Every PR, every night |
| `tests/e2e/` | `e2e` | localhost only | Every PR, every night |
| `tests/canary/` | `canary` | Cloudflare test sitekeys | Every night (CI) |
| `tests/live/` | `live` | Gemini API | Only when the user asks |

The default `addopts` in `pyproject.toml` excludes canary and live tests. Do not change that.

## Rules

- **Unit and golden tests never go to the network.** The socket block in `tests/conftest.py` enforces this. Do not disable it.
- **E2E tests open only local pages.** Pages come from `tests/fixtures/pages/`, served by a local HTTP server started by a pytest fixture.
- **Live tests** do not run without `SV_LIVE=1` and a user request. The agent never runs them on its own initiative.
- **Time.** Use an injected clock instead of `time.sleep`. In E2E, wait for a condition instead of a fixed delay.
- **Fakes** live in `tests/conftest.py`: `FakeBrowserAdapter`, `FakeVisionProvider`, `fake_sb(methods=...)`.

## Contract snapshot

`tests/compatibility/sb_api_snapshot.json` holds the signatures of the SeleniumBase methods we use.

- Update the snapshot only inside the `sb-compat-update` or `add-capability` skill, and only after understanding the difference.
- Update command: `uv run pytest tests/compatibility --update-snapshot`.
- A PR that updates the snapshot explains in its description which signature changed and why.

## Fixtures

- Images are generated with Pillow and their answers are kept in `meta.json` (`fixture-page` skill).
- Never copy HTML, images, logos, or text from a real site.
- Fixture images are deterministic: fixed seed, fixed font. The font file lives in the repo with its license.

## Golden responses

Each file under `tests/golden/` is a Vision request and its recorded response. Add and update them with the `vision-golden` skill. Recording needs a live call, which needs user approval.

## Do not

- Loosen an assert, `skip`, or delete a test to make a red test pass. Find the cause first; ask the user if needed.
- Use a real API key, cookie, or personal data in tests.
- Hide a flaky test with `retry`. Find and fix the cause.
