# ADR 0001: `dom.read` Capability and Phase 0 Capability Report

- **Status:** Proposed (Phase 0 discovery complete; priority chain pending user approval)
- **Date:** 2026-12-22
- **SeleniumBase baseline:** `4.60.4` (`.reference/seleniumbase/` at tag `v4.60.4`)

## Context

`adapters/seleniumbase/AGENTS.md` leaves the `dom.read` strategy chain as: *"To be finalized from the Phase 0 `doctor` report"*.
This ADR documents every DOM-reading method verified in SeleniumBase `4.60.4`, proposes a priority chain for user approval (no code is wired to this chain in Phase 0), records the drift findings against `adapters/seleniumbase/AGENTS.md`, and embeds the Phase 0 `doctor` text report.

## DOM-Reading Methods by Session Mode

All paths below are relative to `.reference/seleniumbase/` (tag `v4.60.4`).

| Session Mode | Access Path | Method | Upstream Definition | Namespace / Assignment Site | Signature |
| --- | --- | --- | --- | --- | --- |
| `CDP` (`SB()` + `activate_cdp_mode()`) | `sb.cdp.get_page_source` | `CDPMethods.get_page_source` | `seleniumbase/core/sb_cdp.py:1744` | `browser_launcher.py:912` (`cdp.get_page_source = CDPM.get_page_source`) | `(self, include_shadow_dom=True)` |
| `CDP` (`SB()` + `activate_cdp_mode()`) | `sb.cdp.get_html` | `CDPMethods.get_html` | `seleniumbase/core/sb_cdp.py:1739` | `browser_launcher.py:911` (`cdp.get_html = CDPM.get_html`) | `(self, include_shadow_dom=True)` |
| `CDP` (`SB()` + `activate_cdp_mode()`) | `sb.cdp.get_element_html` | `CDPMethods.get_element_html` | `seleniumbase/core/sb_cdp.py:2004` | `browser_launcher.py:905` (`cdp.get_element_html = CDPM.get_element_html`) | `(self, selector, timeout=None)` |
| `CDP` (`SB()` + `activate_cdp_mode()`) | `sb.cdp.evaluate` | `CDPMethods.evaluate` | `seleniumbase/core/sb_cdp.py:1463` | `browser_launcher.py:851` (`cdp.evaluate = CDPM.evaluate`) | `(self, expression)` |
| `CDP` (`SB()` + `activate_cdp_mode()`) | `sb.cdp.get_title` | `CDPMethods.get_title` | `seleniumbase/core/sb_cdp.py:1714` | `browser_launcher.py:921` (`cdp.get_title = CDPM.get_title`) | `(self)` |
| `CDP` (`SB()` + `activate_cdp_mode()`) | `sb.cdp.get_current_url` | `CDPMethods.get_current_url` | `seleniumbase/core/sb_cdp.py:1729` | `browser_launcher.py:923` (`cdp.get_current_url = CDPM.get_current_url`) | `(self)` |
| `PURE_CDP` (`sb_cdp.Chrome`) | `sb.get_page_source` | `CDPMethods.get_page_source` | `seleniumbase/core/sb_cdp.py:1744` | Inherited by `Chrome(CDPMethods)` (`sb_cdp.py:4052`) | `(self, include_shadow_dom=True)` |
| `PURE_CDP` (`sb_cdp.Chrome`) | `sb.get_html` | `CDPMethods.get_html` | `seleniumbase/core/sb_cdp.py:1739` | Inherited by `Chrome(CDPMethods)` (`sb_cdp.py:4052`) | `(self, include_shadow_dom=True)` |
| `PURE_CDP` (`sb_cdp.Chrome`) | `sb.get_element_html` | `CDPMethods.get_element_html` | `seleniumbase/core/sb_cdp.py:2004` | Inherited by `Chrome(CDPMethods)` (`sb_cdp.py:4052`) | `(self, selector, timeout=None)` |
| `PURE_CDP` (`sb_cdp.Chrome`) | `sb.evaluate` | `CDPMethods.evaluate` | `seleniumbase/core/sb_cdp.py:1463` | Inherited by `Chrome(CDPMethods)` (`sb_cdp.py:4052`) | `(self, expression)` |
| `PURE_CDP` (`sb_cdp.Chrome`) | `sb.get_title` | `CDPMethods.get_title` | `seleniumbase/core/sb_cdp.py:1714` | Inherited by `Chrome(CDPMethods)` (`sb_cdp.py:4052`) | `(self)` |
| `PURE_CDP` (`sb_cdp.Chrome`) | `sb.get_current_url` | `CDPMethods.get_current_url` | `seleniumbase/core/sb_cdp.py:1729` | Inherited by `Chrome(CDPMethods)` (`sb_cdp.py:4052`) | `(self)` |
| `WEBDRIVER` / `UC` (`BaseCase`) | `sb.get_page_source` | `BaseCase.get_page_source` | `seleniumbase/fixtures/base_case.py:1362` | Regular `BaseCase` method (delegates to `self.cdp.get_page_source()` when CDP swap needed) | `(self, *args, **kwargs)` |
| `WEBDRIVER` / `UC` (`BaseCase`) | `sb.get_html` | `BaseCase.get_html` | `seleniumbase/fixtures/base_case.py:1359` | Regular `BaseCase` method (calls `self.get_page_source(*args, **kwargs)`) | `(self, *args, **kwargs)` |
| `WEBDRIVER` / `UC` (`BaseCase`) | `sb.get_title` | `BaseCase.get_title` | `seleniumbase/fixtures/base_case.py:1381` | Regular `BaseCase` method (delegates to `self.get_page_title()`) | `(self)` |
| `WEBDRIVER` / `UC` (`BaseCase`) | `sb.get_current_url` | `BaseCase.get_current_url` | `seleniumbase/fixtures/base_case.py:1339` | Regular `BaseCase` method (delegates to `self.cdp.get_current_url()` when CDP swap needed) | `(self)` |
| `WEBDRIVER` / `UC` (`BaseCase`) | `sb.execute_script` | `BaseCase.execute_script` | `seleniumbase/fixtures/base_case.py:3547` | Regular `BaseCase` method (delegates to `self.cdp.evaluate(script)` when CDP swap needed) | `(self, script, *args, **kwargs)` |
| `Driver()` (`DriverMethods`) | `driver.get_page_source` | `DriverMethods.get_page_source` | `seleniumbase/core/sb_driver.py:204` | `browser_launcher.py:301` (`driver.get_page_source = DM.get_page_source` inside `extend_driver`, `L152`/`L164`) | `(self)` |

Notes on upstream behavior:
- `CDPMethods.get_html` (`sb_cdp.py:1739`) is a thin alias calling `self.get_page_source(include_shadow_dom=include_shadow_dom)`.
- `BaseCase.get_html` (`base_case.py:1359`) is a thin alias calling `self.get_page_source(*args, **kwargs)`.
- `driver.cdp` is a `types.SimpleNamespace` created at `browser_launcher.py:783` from `CDPM = sb_cdp.CDPMethods(loop, page, driver)` (`browser_launcher.py:784`), attached at `browser_launcher.py:1018`, and copied onto `BaseCase` via `self.cdp = self.driver.cdp` (`base_case.py:5172`).
- `DriverMethods` (`sb_driver.py:12`) also defines `get_current_url` (`L197`) and `get_title` (`L209`), assigned onto `driver` at `browser_launcher.py:300` and `L302`.

## Proposed `dom.read` Priority Chain (Proposal — Pending User Approval)

> **Status:** Proposal only. No adapter code is wired to this chain in Phase 0 (wiring belongs to Phase 2).

For full-page DOM reads (`dom.read`):
1. **`CDPMethods.get_page_source(include_shadow_dom=True)`** (via `sb.cdp.get_page_source` in `CDP` mode, or `sb.get_page_source` in `PURE_CDP` mode) — returns shadow-DOM-aware HTML when available without extra aliases.
2. **`BaseCase.get_page_source()`** (`WEBDRIVER` / `UC` sessions) — automatically delegates to `self.cdp.get_page_source()` if CDP swap is needed, otherwise waits for ready state and returns `self.driver.page_source`.
3. **`DriverMethods.get_page_source()`** (`Driver()` sessions) — handles CDP swap automatically or falls back to `self.driver.page_source`.

Targeted helpers (not fallback replacements for full-page HTML):
- Element-scoped HTML: `CDPMethods.get_element_html(selector, timeout=None)` (CDP / Pure CDP only).
- Metadata reads: `get_title()` and `get_current_url()` on the matching session surface.
- JS fallback: `CDPMethods.evaluate(expression)` / `BaseCase.execute_script(script, *args, **kwargs)` for reads that cannot be expressed via `get_page_source`.

## Drift Findings vs `adapters/seleniumbase/AGENTS.md`

1. **`CDPMethods.activate_cdp_mode` reach mismatch (reported by `doctor`):**
   - `adapters/seleniumbase/AGENTS.md:20` lists `activate_cdp_mode` under *"As `sb.cdp.*`"*.
   - In SeleniumBase `4.60.4`, `browser_launcher.uc_open_with_cdp_mode` (`L783-L1018`) does **not** copy `CDPM.activate_cdp_mode` onto the `cdp` `SimpleNamespace`.
   - Actual reach is `class_method` on `CDPMethods` (`sb_cdp.py:192`) / `sb_cdp.Chrome` (`sb_cdp.py:4052`) only. `AGENTS.md` was intentionally left unedited pending user approval.
2. **`SimpleNamespace` refinement for `sb.cdp.*`:**
   - `adapters/seleniumbase/AGENTS.md:20` implies `sb.cdp` exposes `CDPMethods` directly.
   - In fact, `sb.cdp` is a `types.SimpleNamespace` (`browser_launcher.py:783`) populated with explicit attribute copies `cdp.<name> = CDPM.<name>`. Only explicitly copied methods exist on `sb.cdp` in `CDP` mode.

## Phase 0 Capability Report (`python -m stealth_verify doctor`)

```text
SeleniumBase installed: True
SeleniumBase version:   4.60.4

Methods:
CAPABILITY           CANDIDATE                REACH                  PRESENT DEFINED IN                                       SIGNATURE
---------------------------------------------------------------------------------------------------------------------------------------
captcha.auto         solve_captcha            via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.solve_captcha (self) [assignment_confirmed=True]
captcha.gui_click    uc_gui_click_captcha     runtime_assignment     True    seleniumbase.core.browser_launcher:uc_gui_click_captcha (driver, frame='iframe', retry=False, blind=False) [assignment_confirmed=True]
captcha.gui_keyboard uc_gui_handle_captcha    runtime_assignment     True    seleniumbase.core.browser_launcher:uc_gui_handle_captcha (driver, frame='iframe') [assignment_confirmed=True]
type.human           press_keys               via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.press_keys   (self, selector, text, timeout=None)
type.human           type                     via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.type         (self, selector, text, timeout=None)
type.human           press_keys               class_method           True    seleniumbase.fixtures.base_case:BaseCase.press_keys (self, selector, text, by='css selector', timeout=None)
type.human           type                     class_method           True    seleniumbase.fixtures.base_case:BaseCase.type    (self, selector, text, by='css selector', timeout=None, retry=False)
click.physical       gui_click_element        via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.gui_click_element (self, selector, timeframe=0.27)
click.plain          click                    via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.click        (self, selector, timeout=None, scroll=True)
click.plain          click                    class_method           True    seleniumbase.fixtures.base_case:BaseCase.click   (self, selector, by='css selector', timeout=None, delay=0, scroll=True)
screenshot.element   save_screenshot          via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.save_screenshot (self, name, folder=None, selector=None)
screenshot.element   save_screenshot          class_method           True    seleniumbase.fixtures.base_case:BaseCase.save_screenshot (self, name, folder=None, selector=None, by='css selector')
mode.cdp             activate_cdp_mode        class_method           True    seleniumbase.core.sb_cdp:CDPMethods.activate_cdp_mode (self, url=None, **kwargs)
mode.cdp             activate_cdp_mode        class_method           True    seleniumbase.fixtures.base_case:BaseCase.activate_cdp_mode (self, url=None, **kwargs)

DOM read candidates:
CAPABILITY           CANDIDATE                REACH                  PRESENT DEFINED IN                                       SIGNATURE
---------------------------------------------------------------------------------------------------------------------------------------
dom.read             get_page_source          via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.get_page_source (self, include_shadow_dom=True)
dom.read             get_html                 via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.get_html     (self, include_shadow_dom=True)
dom.read             get_element_html         via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.get_element_html (self, selector, timeout=None)
dom.read             evaluate                 via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.evaluate     (self, expression)
dom.read             get_title                via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.get_title    (self)
dom.read             get_current_url          via_sb_cdp_namespace   True    seleniumbase.core.sb_cdp:CDPMethods.get_current_url (self)
dom.read             get_page_source          class_method           True    seleniumbase.fixtures.base_case:BaseCase.get_page_source (self, *args, **kwargs)
dom.read             get_html                 class_method           True    seleniumbase.fixtures.base_case:BaseCase.get_html (self, *args, **kwargs)
dom.read             get_title                class_method           True    seleniumbase.fixtures.base_case:BaseCase.get_title (self)
dom.read             get_current_url          class_method           True    seleniumbase.fixtures.base_case:BaseCase.get_current_url (self)
dom.read             execute_script           class_method           True    seleniumbase.fixtures.base_case:BaseCase.execute_script (self, script, *args, **kwargs)
dom.read             get_page_source          runtime_assignment     True    seleniumbase.core.sb_driver:DriverMethods.get_page_source (self) [assignment_confirmed=True]

Drift entries: 1
  - mode.cdp seleniumbase.core.sb_cdp.CDPMethods.activate_cdp_mode (reach: expected 'via_sb_cdp_namespace', actual 'class_method')
```
