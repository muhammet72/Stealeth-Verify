# CHANGE HISTORY

## Kritik Hassas Alanlar (Fragile Areas Map)
- `src/stealth_verify/contracts/` — Public API surface (models, protocols, enums; `frozen=True`, Python `>=3.10`).
- `src/stealth_verify/core/policy.py` — Default-deny authorization boundary (never loosen).
- `src/stealth_verify/adapters/seleniumbase/patches.py` — Version-bounded upstream workarounds with expiry tests.
- `tests/compatibility/sb_api_snapshot.json` — SeleniumBase API signature contract snapshot.
- `.github/workflows/` & `renovate.json` — Auto-merge dependency update pipeline (requires user approval).
- `AGENTS.md`, `.agents/skills/`, `.agents/rules/` — Dual-agent config kept in sync by `scripts/sync_agent_config.py`.

## 🕒 KRONOLOJİK DEĞİŞİKLİK GEÇMİŞİ

### 🕒 [2026-12-22] | Konu: claude-gemini-loop Bootstrap
- **Görev / Amaç**: Stealeth-Verify projesinde `claude-gemini-loop` entegrasyonu için git deposunu ve kalıcı bellek dosyalarını hazırlamak.
- **Yapılan Değişiklikler**:
  - `main` dalında `git init` çalıştırıldı ve mevcut 43 mimari/ajan yapılandırma dosyası temel commit (`ea77c59`) olarak kaydedildi.
  - `.agents/memory/ledger.md` ve `CHANGE_HISTORY.md` başlangıç şemalarıyla oluşturuldu.
- **Değiştirilen Dosyalar**:
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Mevcut mimari dokümanlara, korumalı kural dosyalarına veya global `claude-gemini-loop` betiklerine dokunulmadı.
  - `uv` henüz PATH üzerinde kurulu değil; Faz 0 başlamadan önce kurulmalı.
- **Doğrulama / Test**:
  - `claude_bridge.py check` -> PASS (Claude Code `2.1.352`, `loggedIn: true`, `planTier: pro`).
  - `python scripts/sync_agent_config.py --check` -> commit sonrası doğrulanacak.

### 🕒 [2026-12-22] | Konu: Faz 1 — Packaging and layout
- **Görev / Amaç**: `stealth-verify` src-layout paketini, onaylı bağımlılık listesini, `ruff`/`mypy` yapılandırmasını, `README.md`, `CHANGELOG.md` ve `scripts/verify.py` doğrulama betiğini oluşturmak.
- **Yapılan Değişiklikler**:
  - `pyproject.toml`, `uv.lock` ve `.python-version` (`3.10`) oluşturuldu; `seleniumbase>=4.60,<5` (ilk girdi, `4.60.4`), diğer onaylı çalışma zamanı ve dev bağımlılıkları (`hatchling` backend, boş `[cv]`/`[audio]`/`[audio-local]` extras) eklendi.
  - `.gitignore` dosyasına `doctor.json` eklendi.
  - `README.md` (SeleniumBase tabanlı, yetkili kullanım, default-deny, Phase 0/pre-alpha) ve `CHANGELOG.md` (Keep a Changelog, `Unreleased` + `Public API`) oluşturuldu.
  - `src/stealth_verify/` ve alt paketler için tek satır docstring içeren `__init__.py` dosyaları ve `py.typed` oluşturuldu.
  - `ruff` (`py310`, `E,F,W,I,UP,B,T20,TID`, 3.11+ `banned-api`, `scripts/*.py` için `T20` ignore, `[tool.ruff.format] exclude = ["*.md"]`) ve `mypy` (`python_version = "3.10"`, `contracts`/`core` strict) yapılandırıldı.
  - Mevcut `scripts/sync_agent_config.py` ve `scripts/sync_sb_reference.py` yalnızca `ruff` biçim/satır uzunluğu kurallarına göre (davranış değişikliği olmadan) güncellendi.
  - Çapraz platform `scripts/verify.py` oluşturuldu (`sync_agent_config`, `sync_sb_reference`, `ruff check`, `ruff format --check`, `mypy src`; `shell=False`, ilk hatada durur).
- **Değiştirilen Dosyalar**:
  - `pyproject.toml`
  - `uv.lock`
  - `.python-version`
  - `.gitignore`
  - `README.md`
  - `CHANGELOG.md`
  - `src/stealth_verify/__init__.py`
  - `src/stealth_verify/py.typed`
  - `src/stealth_verify/contracts/__init__.py`
  - `src/stealth_verify/core/__init__.py`
  - `src/stealth_verify/adapters/__init__.py`
  - `src/stealth_verify/adapters/seleniumbase/__init__.py`
  - `src/stealth_verify/providers/__init__.py`
  - `src/stealth_verify/plugins/__init__.py`
  - `scripts/verify.py`
  - `scripts/sync_agent_config.py`
  - `scripts/sync_sb_reference.py`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `.github/` ve `tests/compatibility/sb_api_snapshot.json` değiştirilmedi; `.reference/seleniumbase` yalnızca okundu ve `v4.60.4` etiketinde doğrulandı.
  - `uv.lock` içindeki alt paketler `CPython 3.10.22` ile çözüldü.
- **Doğrulama / Test**:
  - `uv sync` -> PASS
  - `uv run python -c "import stealth_verify, ..."` -> PASS (`imports OK`)
  - `uv run python scripts/sync_sb_reference.py --check` -> PASS (`v4.60.4`)
  - `uv run python scripts/verify.py` -> PASS (5/5 check green)

### 🕒 [2026-12-22 10:23] | Konu: Faz 1 - Packaging and layout
- **Görev / Amaç**: Create an installable src-layout package `stealth-verify`/`stealth_verify` with the approved dependency list, the empty layer packages, ruff/mypy config, a README, a CHANGELOG, a reference checkout synced to the installed SeleniumBase, and `scripts/verify.py` running every check that exists so far.
- **Yapılan Değişiklikler**:
  - Step 1 (Packaging and layout) of roadmap Phase 0 meets its acceptance criteria. pyproject.toml declares name 'stealth-verify' and requires-python '>=3.10'. 'seleniumbase>=4.60,<5' is the first runtime dependency, and the runtime deps are exactly the 7 approved ones. The cv, audio and audio-local extras are empty and 'all' points to them. The dev group is exactly import-linter, mypy, pytest, pytest-cov and ruff, and the build backend is hatchling with packages=['src/stealth_verify']. The ruff config matches the plan: py310, extend-exclude .reference, select E,F,W,I,UP,B,T20,TID, the 4 banned 3.11+ APIs, and T20 ignored only for scripts/*.py. The mypy config also matches: python_version 3.10, files src, exclude .reference, strict overrides for contracts.* and core.*, and no global ignore_missing_imports. All 7 __init__.py files hold only a one-line docstring, py.typed exists, and no out-of-scope modules were created. scripts/verify.py runs the 5 checks in the required order with shell=False, uses sys.executable, resolves ROOT from __file__, keeps the checks in an appendable list, and stops and propagates the exit code at the first failure. .gitignore covers every required entry, including the new doctor.json. The README states it is built on SeleniumBase (linked, a PyPI dependency, not forked), for authorized use only, with a default-deny policy and Phase 0 / pre-alpha status. CHANGELOG.md follows Keep a Changelog with an Unreleased section and a Public API heading. The edits to the existing scripts are pure reformatting and line wrapping with no behavior change. The ledger and CHANGE_HISTORY.md are updated. verify.py exited 0, and the reference is at v4.60.4, matching the installed 4.60.4. No review-rubric item is violated.
- **Değiştirilen Dosyalar**:
  - `.agents/memory/ledger.md`
  - `.gitignore`
  - `CHANGE_HISTORY.md`
  - `scripts/sync_agent_config.py`
  - `scripts/sync_sb_reference.py`
  - `.agents/loop/`
  - `.python-version`
  - `CHANGELOG.md`
  - `README.md`
  - `docs/PLAN.md`
  - `pyproject.toml`
  - `scripts/verify.py`
  - `src/stealth_verify/__init__.py`
  - `src/stealth_verify/adapters/__init__.py`
  - `src/stealth_verify/adapters/seleniumbase/__init__.py`
  - `src/stealth_verify/contracts/__init__.py`
  - `src/stealth_verify/core/__init__.py`
  - `src/stealth_verify/plugins/__init__.py`
  - `src/stealth_verify/providers/__init__.py`
  - `src/stealth_verify/py.typed`
  - `uv.lock`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `uv add` sorts deps alphabetically, so seleniumbase was moved back to first place by hand. Re-check the order after any later uv add.; uv.lock forks by Python version: 3.11+ resolves newer majors (google-genai 3.x, pillow 13, pytest 9, import-linter 2.18). The CI matrix will exercise both.; Without the *.md format exclude, ruff 0.17.8 formats Python fences in Markdown. Keep the exclude.; .reference/ is gitignored, so Glob/Grep may skip it. Use Read on exact paths.; mypy has no seleniumbase override yet. Step 4 (doctor) imports seleniumbase in adapters/seleniumbase; if it lacks types, add a targeted [[tool.mypy.overrides]] for seleniumbase.* only.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

