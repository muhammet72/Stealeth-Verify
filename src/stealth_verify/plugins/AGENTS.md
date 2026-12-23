# plugins — Section rules

Each plugin recognizes one challenge type, solves it, and verifies that it was solved. Plugins never see the browser or the AI service directly. They work only through the `BrowserAdapter` and `VisionProvider` protocols.

## Current status

| Plugin | Phase | Status |
| --- | --- | --- |
| `turnstile.py` | 3 | Implemented. Declares `requires = frozenset()` and walks SeleniumBase capabilities inside `solve()`: `captcha.auto` → `captcha.gui_click` → `captcha.gui_keyboard` (raises `SV_CAP_MISSING` if none available). Exports `SOLVE_CHAIN`. |
| `upstream_captcha.py` | 5 | Implemented & registered (entry point + `default_plugins()`). `priority = 90`, `ClassVar challenge_type = UNKNOWN`, `requires = frozenset()`, `sends_to_external_ai = False`. Pure-data `_PROVIDERS` table detects `RECAPTCHA`, `HCAPTCHA` (incl. Incapsula), `DATADOME`, `FRIENDLY_CAPTCHA`, and `FUNCAPTCHA`. Delegates supported providers to `SOLVE_CHAIN` imported from `turnstile.py`; FunCaptcha (F1) raises `CapabilityMissingError(SV_CAP_MISSING)` before touching the adapter (`Status.UNSUPPORTED`, `verify()` always `False`). `google.com`/`gstatic.com` iframes require title/token/control corroboration. |
| `visual_qa.py` | 3 / 5 | Implemented. Zero-hint auto-discovery via `_auto_select.py` (`confidence = 0.75`) plus `ChallengeHint` override (`confidence = 1.0`). Crop + sanitized `det.inputs` context → `VisionProvider` → `answer_format` validation → `type.human` → single `click.plain` submit. `requires = {screenshot.element, type.human, click.plain}`, `sends_to_external_ai = True`, priority `50`. |
| `grid.py` | 5 | Implemented & registered (entry point + `default_plugins()`). Core, no extra; zero-hint auto-discovery (`find_grid`, valid sizes `4`/`6`/`9`/`12`/`16`) + concrete `verify()`. Crop + sanitized context → `VisionProvider` → 1-based tile indexes → `click.plain` tiles (+ optional submit); `requires = {screenshot.element, click.plain}`, `sends_to_external_ai = True`, priority `40`. |
| `slider.py` | 5 | Implemented & registered (entry point + `default_plugins()`). Optional `[cv]` extra (`opencv-python-headless>=4.10`, `numpy>=1.26`, lazy-imported only inside `_cv_gap_offset()`; raises `SV_EXTRA_MISSING` when absent); injectable `offset_calculator` seam; zero-hint auto-discovery (`find_slider`, plain `<input type="range">` rejected) + concrete `verify()`; `requires = {screenshot.element, drag.offset}`, `sends_to_external_ai = False`, priority `45`. |
| `audio.py` | 5 | Implemented & registered (entry point + `default_plugins()`). Optional `[audio]` (`SpeechRecognition>=3.10`) / `[audio-local]` (`faster-whisper>=1.0`) extras via lazy STT providers in `providers/audio_stt.py` (`SV_EXTRA_MISSING` when absent); zero-hint auto-discovery (`find_audio`) + `ChallengeHint` override; `requires = {media.read, type.human, click.plain}`, `sends_to_external_ai = True`, priority `35`. |
| `_auto_select.py` | 5 | Shared pure-data/heuristic helper module (imports only stdlib and `stealth_verify.contracts`): `find_challenge_image`, `find_answer_inputs`, `find_submit_button`, `find_audio`, `find_grid`, `find_slider`, `has_provider_widget`, `is_provider_token`, and `is_dangerous` filtering. |

## Import rule

Only `stealth_verify.contracts`. Do not import `seleniumbase`, `google.genai`, or `stealth_verify.adapters`. Optional extras (`cv2`, `numpy`, the whisper client) are lazy-imported only inside `solve()`. If one is missing, raise `TerminalError(SV_EXTRA_MISSING)` with the required `pip install "stealth-verify[...]"` command in the message.

## Plugin contract

```python
class MyPlugin(BasePlugin):
    name = "my_plugin"
    challenge_type = ChallengeType.UNKNOWN
    priority = 50                                   # higher runs first
    requires = frozenset({Capability.CLICK_PLAIN})  # UNSUPPORTED if the adapter lacks it
    sends_to_external_ai = False

    def detect(self, snap, hint): ...   # pure function: looks only at snapshot and hint
    def solve(self, ctx, det): ...      # uses the adapter and provider through ctx
    def verify(self, ctx, det): ...     # looks at the fresh snapshot in ctx, returns bool
```

## Invariants

- `detect()` never touches the browser, never goes to the network, and has no side effects. It always returns the same result for the same snapshot.
- If a `ChallengeHint` is given, the hint is used instead of heuristic detection.
- `verify()` returns `True` only when there is concrete evidence the challenge was passed (the widget disappeared, the token field filled, the form advanced). "I saw no error" alone is not enough.
- A plugin that uses external AI declares `sends_to_external_ai = True`. When `DEFAULT_DENY` is `True` and `external_ai.enabled` is `False`, the plugin does not run.
- A plugin never writes its own retry loop. Retrying is the orchestrator's job. On a transient error, raise `RetryableError`.
- A plugin never re-implements something SeleniumBase already does. If needed, add a new capability to the adapter (`add-capability` skill).

## External plugins

They are discovered through the `stealth_verify.plugins` entry point group. When `DEFAULT_DENY` is `False` and `enabled_plugins` is empty, discovered valid entry points are loaded automatically; when `DEFAULT_DENY` is `True` (or `enabled_plugins` is explicitly set), only listed names are loaded.

## Tests

Required for every plugin:

1. `tests/unit/plugins/test_<name>.py`: detect, solve, verify with the fake adapter/provider.
2. `tests/fixtures/pages/<name>/`: a local challenge page (`fixture-page` skill).
3. `tests/e2e/test_<name>_e2e.py`: a local page with real SeleniumBase.

## Do not

- Copy a real site's HTML, images, or selectors as a fixture.
- Add business logic specific to one site (login flows, scraping, downloads). That is the host application's job.
- Eagerly import optional extras (`cv2`, `numpy`, `speech_recognition`, `faster_whisper`) at module level.
