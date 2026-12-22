# adapters/seleniumbase — Section rules

This folder is the **only** place in the project that touches the `seleniumbase` package. The impact of SeleniumBase updates must stay here and never reach the upper layers. Every change in this folder directly affects the goal of "the system adapts by itself when SeleniumBase updates".

## Files

| File | Responsibility |
| --- | --- |
| `adapter.py` | `SeleniumBaseAdapter`: implements the `BrowserAdapter` protocol |
| `session.py` | `SessionNormalizer`: tells `SB()`/`BaseCase`, `Driver()`, and `sb_cdp.Chrome()` apart and tracks the mode (WEBDRIVER / UC / CDP / PURE_CDP) |
| `capabilities.py` | Capability → strategy chain table and `probe()` |
| `patches.py` | Time-limited upstream patches |

## Read upstream first

Before adding or changing any call into SeleniumBase, read the implementation in `.reference/seleniumbase/` (kept on the installed version by `scripts/sync_sb_reference.py`) and cite the file path. Where methods lived at v4.60.4:

| Method | Defined in | Reaches `sb` how |
| --- | --- | --- |
| `solve_captcha`, `gui_click_element`, `press_keys`, `save_screenshot`, `activate_cdp_mode` | `seleniumbase/core/sb_cdp.py` (`CDPMethods`; `sb_cdp.Chrome` subclasses it) | As `sb.cdp.*`; `base_case.py` also assigns `self.solve_captcha = self.cdp.solve_captcha` once CDP mode is active |
| `uc_gui_click_captcha`, `uc_gui_handle_captcha` | `seleniumbase/core/browser_launcher.py` (module functions taking `driver`) | Attached to the driver, then copied onto `sb` in `base_case.py` |
| `activate_cdp_mode`, `press_keys`, `save_screenshot` (WebDriver side) | `seleniumbase/fixtures/base_case.py` | Regular `BaseCase` methods |

So `probe()` checks the live object with `hasattr`, and the static `doctor` report reads the defining modules. Re-check this table against the reference whenever SeleniumBase moves to a new minor version.

## Core rule: check capabilities, not versions

- Do not branch on `seleniumbase.__version__`. Instead, use `probe()` to check that a method exists and has the expected signature.
- The only exception is `patches.py`: if a patch applies to a specific version range, the version check happens there.
- Using a new SeleniumBase method = adding one row to the `capabilities.py` table. Do not touch the plugins.
- If a method disappears, its capability drops out of the set and the plugin returns `UNSUPPORTED`. Do not replace this behavior with a crash.

## Strategy chain table

Each capability is a list of methods tried in priority order. The table is kept as data, not as an if/else chain.

| Capability | Candidates |
| --- | --- |
| `captcha.auto` | `solve_captcha()` |
| `captcha.gui_click` | `uc_gui_click_captcha()` |
| `captcha.gui_keyboard` | `uc_gui_handle_captcha()` |
| `type.human` | `cdp.press_keys`, `cdp.type`, WebDriver `type` |
| `click.physical` | `cdp.gui_click_element` |
| `click.plain` | `cdp.click`, WebDriver `click` |
| `screenshot.element` | `cdp.save_screenshot(..., selector=)`, WebDriver element screenshot |
| `dom.read` | To be finalized from the Phase 0 `doctor` report |

When you change this table, update `tests/compatibility/sb_api_snapshot.json` and follow the steps in the `add-capability` skill.

## Session rules

- The adapter never opens, closes, or restarts the host's session itself.
- Switching from UC to CDP (`activate_cdp_mode`) happens only if `policy.allow_mode_switch=True` and a plugin needs CDP. The switch is written to the audit log.
- The mode is re-read on every `snapshot()` call.
- One lock is held per session. A second concurrent call gets `SV_SESSION_BUSY`.

## patches.py rules

Every patch carries:

1. A link to the upstream issue or PR (in its docstring).
2. The version range it applies to (for example `applies_to=">=4.60,<4.62"`).
3. An "expiry test": a test that turns red once upstream fixes the bug the patch works around (`tests/compatibility/test_patch_expiry.py`).

SeleniumBase private APIs (names starting with `_`) are touched only from `patches.py`.

## Tests

- `tests/compatibility/`: contract and signature snapshot tests.
- `tests/unit/adapters/`: probe and strategy selection tests with fake `sb` objects (with and without a method).
- `tests/e2e/`: real SeleniumBase, headless, local fixture pages only.

## Do not

- Copy, vendor, or fork SeleniumBase source code.
- Add stealth, fingerprint, or humanizer logic. Use what SeleniumBase does.
- Leak the `sb` object outside the adapter (return it, hand it to a plugin).
- Blindly update the snapshot file to "fix" a red contract test. Understand the difference first (`sb-compat-update` skill).
