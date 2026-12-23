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
| `solve_captcha`, `gui_click_element`, `press_keys`, `save_screenshot` | `seleniumbase/core/sb_cdp.py` (`CDPMethods`; `sb_cdp.Chrome` subclasses it at L4052) | `sb.cdp` is a `types.SimpleNamespace` (`browser_launcher.py` L783-L1018) that copies `solve_captcha` (L873), `gui_click_element` (L879), `press_keys` (L844), `save_screenshot` (L997), and others; `base_case.py` L5174 also assigns `self.solve_captcha = self.cdp.solve_captcha` once CDP mode is active |
| `activate_cdp_mode` (CDP side) | `seleniumbase/core/sb_cdp.py` L192 (`CDPMethods`) | Class method reachable on `sb_cdp.Chrome` (L4052); NOT copied onto the `sb.cdp` `SimpleNamespace` (`browser_launcher.py` L783-L1018) |
| `uc_gui_click_captcha`, `uc_gui_handle_captcha` | `seleniumbase/core/browser_launcher.py` (L1770, L2008; module functions taking `driver`) | Attached as lambdas on `driver` at `browser_launcher.py` L6027/L6042 and copied onto `sb` at `base_case.py` L4587/L4593 |
| `activate_cdp_mode`, `press_keys`, `save_screenshot` (WebDriver side) | `seleniumbase/fixtures/base_case.py` | Regular `BaseCase` methods |
| `Driver()` methods (e.g. `click`, `get_current_url`, `get_page_source`, `get_title`) | `seleniumbase/core/sb_driver.py` (`DriverMethods`) | Assigned onto `driver` inside `extend_driver` (`browser_launcher.py` L152, L244-L302) |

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
| `captcha.auto` | `cdp.solve_captcha()` (CDP), `solve_captcha()` (PURE_CDP) |
| `captcha.gui_click` | `uc_gui_click_captcha()` (UC driver lambda, CDP `sb` copy) |
| `captcha.gui_keyboard` | `uc_gui_handle_captcha()` (UC driver lambda, CDP `sb` copy) |
| `type.human` | `cdp.press_keys` / `press_keys` (CDP/PURE_CDP), `cdp.type` / `type` (CDP/PURE_CDP), `BaseCase.press_keys`, `DriverMethods.press_keys`, `BaseCase.type`, `DriverMethods.update_text` (`driver.type`) |
| `click.physical` | `cdp.gui_click_element` (CDP), `gui_click_element` (PURE_CDP) |
| `click.plain` | `cdp.click` (CDP), `click` (PURE_CDP), `BaseCase.click`, `DriverMethods.click` |
| `screenshot.element` | `cdp.save_screenshot(..., selector=)` (CDP), `save_screenshot(..., selector=)` (PURE_CDP), `BaseCase.save_screenshot`, `BaseCase.find_element` + `screenshot_as_png`, `DriverMethods.find_element` + `screenshot_as_png` |
| `dom.read` | `cdp.get_page_source(include_shadow_dom=True)` (CDP) / `get_page_source(include_shadow_dom=True)` on `sb_cdp.Chrome` (PURE_CDP); then `BaseCase.get_page_source()` (WEBDRIVER/UC); then `DriverMethods.get_page_source()` (`Driver()`); then `get_html` aliases. Targeted helpers (separate): `get_element_html`, `evaluate`/`execute_script`, `get_title`/`get_current_url` (`CDPMethods`, `BaseCase`, `DriverMethods`). |

When you change this table, update `tests/compatibility/sb_api_snapshot.json` and follow the steps in the `add-capability` skill.

## Session rules

- The adapter never opens, closes, or restarts the host's session itself.
- Switching from UC to CDP (`activate_cdp_mode`) respects `PolicyEngine.mode_switch_decision()` (allowed when `DEFAULT_DENY=False`; gated by `policy.allow_mode_switch=True` when `DEFAULT_DENY=True`) and is written to the audit log.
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
