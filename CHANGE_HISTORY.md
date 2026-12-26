# CHANGE HISTORY

## Kritik Hassas Alanlar (Fragile Areas Map)
- `src/stealth_verify/contracts/` — Public API surface (models, protocols, enums; `frozen=True`, Python `>=3.10`).
- `src/stealth_verify/core/policy.py` — Central `DEFAULT_DENY` switch (default `False`) and `PolicyEngine`.
- `src/stealth_verify/adapters/seleniumbase/patches.py` — Version-bounded upstream workarounds with expiry tests.
- `tests/compatibility/sb_api_snapshot.json` — SeleniumBase API signature contract snapshot.
- `.github/workflows/` & `renovate.json` — Auto-merge dependency update pipeline (requires user approval).
- `AGENTS.md`, `.agents/skills/`, `.agents/rules/` — Dual-agent config kept in sync by `scripts/sync_agent_config.py`.

## 🕒 KRONOLOJİK DEĞİŞİKLİK GEÇMİŞİ

### 🕒 [2026-12-26] | Konu: Remove "Authorized use only" / "Security and Authorized Use" sections from docs
- **Görev / Amaç**: Kullanıcının talebi üzerine `README.md` ve `REFERENCE.md` içindeki "Authorized use only" / "Security and Authorized Use" bölümlerini kaldırmak ve ilgili dokümantasyon testini eşitlemek.
- **Yapılan Değişiklikler**:
  - `README.md`: Giriş paragrafının altındaki kullanım uyarısı blockquote satırı kaldırıldı.
  - `REFERENCE.md`: İçindekiler listesindeki `Security and Authorized Use` bağlantısı ve `## Security and Authorized Use` bölümü tamamen kaldırıldı; `BaseCase` örneğindeki `test_authorized_portal` metodu `test_portal_verification` olarak yeniden adlandırıldı.
  - `tests/unit/test_docs.py`: `REQUIRED_README_SNIPPETS` listesinden `"authorized"` çıkarıldı.
- **Değiştirilen Dosyalar**:
  - `README.md`
  - `REFERENCE.md`
  - `tests/unit/test_docs.py`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Sadece dokümantasyon ve `tests/unit/test_docs.py` etkilendi; çalışma zamanı kodu değiştirilmedi.

### 🕒 [2026-12-26] | Konu: Fix Linux CI failures in `test_docs.py` and `test_fixtures_deterministic.py`
- **Görev / Amaç**: GitHub Actions CI matrisinde (Python 3.10–3.13, `ubuntu-latest`) başarısız olan 5 testi (`README.md` eksik zorunlu snippet'leri ve Windows/Linux zlib `IDAT` akışı farkından etkilenen 4 PNG determinizm testi) committed fixture PNG'lere ve live-recorded golden hash'lere dokunmadan düzeltmek.
- **Yapılan Değişiklikler**:
  - `README.md`: `234bdeb` commit'inde düşen 3 zorunlu snippet (`authorized`, `Policy()`, `doctor --json`) geri eklendi.
  - `tests/unit/test_fixtures_deterministic.py`: PNG karşılaştırmaları platformlar arası zlib/IDAT farklarına dayanıklı `_decode_png` / `_assert_png_matches` (PNG imzası, `format == "PNG"`, `mode`, `size`, ham `tobytes()` piksel eşitliği) ile güncellendi ve aynı çalışma zamanında iki kez üretimde byte-for-byte determinizm doğrulandı (tüm `tile_*.png` ve `piece.png` dahil). `test_png_comparison_tolerates_zlib_recompression_and_catches_pixel_diff` regresyon testi eklendi.
- **Değiştirilen Dosyalar**:
  - `README.md`
  - `tests/unit/test_fixtures_deterministic.py`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Committed PNG dosyaları ve `tests/golden/*.json` `image_sha256` değerleri değiştirilmedi; `tests/unit/test_docs.py`, `src/` ve `scripts/verify.py` dokunulmadı.

### 🕒 [2026-12-23] | Konu: Remove default-deny; central `DEFAULT_DENY = False` switch
- **Görev / Amaç**: Kullanıcının onayıyla projedeki tüm default-deny / ağ engelleme kurallarını kaldırmak, internet ve web arama erişimini açmak ve tek merkezi `DEFAULT_DENY = False` anahtarı bırakmak.
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/core/policy.py`: Tek merkezi `DEFAULT_DENY: bool = False` anahtarı eklendi; `False` iken `domain_allowed`, `evaluate_solve` ve `mode_switch_decision` hiçbir şeyi engellemiyor.
  - `src/stealth_verify/core/registry.py`, `src/stealth_verify/verifier.py`, `src/stealth_verify/__init__.py`: Entry-point keşfi, adaptör mod geçişi ve kök dışa aktarım merkezi `DEFAULT_DENY` anahtarına bağlandı.
  - `src/stealth_verify/contracts/models.py`, `src/stealth_verify/contracts/errors.py`, `src/stealth_verify/config.py`, `tests/unit/contracts/snapshots/model_schemas.json`: Docstring/açıklama güncellemeleri (gizli bilgi ve `.env` koruması korundu).
  - `AGENTS.md`, `.claude/settings.json`, `config/agents/antigravity-permissions.json`, bölüm `AGENTS.md` dosyaları, `.agents/rules/tests.md`, `.agents/skills/pr-ready/SKILL.md`, `.agents/skills/new-plugin/SKILL.md` ve `.claude/skills/` kopyaları: İnternet/web arama/`curl`/`wget` açıldı; secret, yıkıcı komut ve ücretli live-eval korumaları korundu.
  - `tests/conftest.py` ve ilgili unit/socket/E2E testleri: Soket engeli ve blok testleri merkezi `DEFAULT_DENY` anahtarına bağlandı.
  - `README.md`, `docs/agents/README.md`, `docs/architecture.md`, `CHANGELOG.md`: Yeni davranış belgelendi.

### 🕒 [2026-12-22] | Konu: v0.1.0 Pre-Release Fixes (Turnstile `filled`, `DebugPolicy`, CI `if: always()`, Redirect E2E, README)
- **Görev / Amaç**: Kullanıcının onayladığı 5 `v0.1.0` öncesi düzeltme/özelliği (`InputField.filled` + gömülü Turnstile `verify()`, `DebugPolicy(enabled=True)`, `ci.yml` doctor `if: always()`, verifier-level cross-domain redirect E2E ve `README.md` eşitlemesi) katman sınırlarını koruyarak uygulamak.
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/contracts/models.py` & `tests/unit/contracts/snapshots/model_schemas.json`: `InputField.filled: bool = False` (ham değer asla açığa çıkmaz) ve `DebugArtifact` üzerine geriye dönük uyumlu `url`, `masked_regions`, `truncated` alanları eklendi (`url` query/fragment/userinfo temizler).
  - `src/stealth_verify/adapters/seleniumbase/adapter.py`: `_eval_js`, `_read_inputs_filled` (tek satır JS IIFE, yalnızca boolean), `_collect_input_mask_regions`, `_capture_viewport_png`, `fit_png_to_max_bytes` (lazy PIL) ve `capture_debug_artifact()` eklendi. `redact=True` iken JS bölge toplama başarısız olursa fail-closed (`screenshot_png=None`).
  - `src/stealth_verify/plugins/turnstile.py`: `verify()` interstitial başlık kontrolünden sonra `cf-turnstile-response` alanının `filled=True` olmasını çözülmüş olarak kabul ediyor.
  - `src/stealth_verify/core/policy.py`, `src/stealth_verify/core/orchestrator.py`, `src/stealth_verify/verifier.py`: `PolicyEngine.debug_policy`, `Orchestrator.run(..., debug_capture=...)` (kilit tutulurken `finally` içinde yakalama, `max_bytes` savunma kontrolü) ve `StealthVerifier.verify()` bağlantısı eklendi.
  - `.github/workflows/ci.yml`: `Generate doctor report` ve `Upload doctor report` adımlarına `if: always()` eklendi.
  - `README.md`: `default_plugins()` vs entry-point ayrımı, `*.domain`, `answer_format`, `allow_mode_switch`, `ChallengeHint.challenge_type`, `DebugPolicy` ve oturum başına tek `StealthVerifier` notu eklendi.
  - Testler & fixture: `tests/fixtures/pages/turnstile/embedded/index.html`, `/redirect-turnstile` (`tests/fixtures/server.py`), `tests/e2e/test_redirect_policy_e2e.py`, genişletilmiş `tests/e2e/test_turnstile_e2e.py`, ve `test_models.py`/`test_turnstile.py`/`test_adapter.py`/`test_orchestrator.py`/`test_verifier.py`/`test_workflows_and_renovate.py` güncellendi.
- **Doğrulama / Test**:
  - `uv run pytest tests/unit/contracts --update-snapshot` -> **PASS** (46 passed).
  - `uv run python scripts/verify.py` -> **PASS** (`455 passed, 5 deselected in 155.62s`, `ruff`, `mypy` 33 files, `lint-imports` 6/6, `doctor --json`, `sync_agent_config`, `sync_sb_reference v4.60.4`).
  - `uv run python -m stealth_verify doctor` -> **PASS** (`Session mode: n/a (static check)`, `Active patches: none`, `Drift entries: 0`).

### 🕒 [2026-12-22] | Konu: Claude Code Opus 5.5 Phase 0–4 Audit & Bug Fixes
- **Görev / Amaç**: `docs/architecture.md` (Revised Architecture v2) kapsamında Phase 0–4 denetimini Claude Code (`claude-opus-5-5`, 56 tur) ile yürütmek ve tespit edilen 4 hatayı düzeltip yeniden doğrulamak.
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/plugins/visual_qa.py`: `_format_answer` içine `parts_joined` yer tutucusu eklendi (`parts` boşsa `value`), `AttributeError` yakalanıp `SV_CONFIG_INVALID` olarak eşlendi.
  - `src/stealth_verify/adapters/seleniumbase/adapter.py`, `src/stealth_verify/core/orchestrator.py`, `src/stealth_verify/verifier.py`: `SeleniumBaseAdapter.session_guard()` ve `Orchestrator.run(..., session_guard=...)` ile oturum kilidi tek adapter çağrısı yerine tüm `verify()` boyunca tutuluyor (eşzamanlı çağrılarda `FAILED` / `SV_SESSION_BUSY`, tek audit kaydı). `core/` içinde `seleniumbase`/`adapters` importu yok.
  - `src/stealth_verify/providers/gemini_vision.py`: `_classify_call_error` içinde `APIError.code=None` (ve `bool`) güvenli kontrolü yapıldı, `httpx.TransportError` -> `RetryableError(SV_VISION_UPSTREAM)` olarak eşlendi.
  - `src/stealth_verify/__main__.py`: `doctor` JSON ve insan çıktısına `session_mode` (`None` / `n/a (static check)`) ve `active_patches` alanları eklendi.
  - `tests/unit/plugins/test_visual_qa.py`, `tests/unit/test_verifier.py`, `tests/unit/providers/test_gemini_vision.py`, `tests/unit/test_main_cli.py`: 4 düzeltme için regresyon testleri eklendi.
  - `CHANGELOG.md`: `[Unreleased]` altına 4 düzeltme/değişiklik eklendi.
- **Değiştirilen Dosyalar**:
  - `src/stealth_verify/plugins/visual_qa.py`
  - `src/stealth_verify/adapters/seleniumbase/adapter.py`
  - `src/stealth_verify/core/orchestrator.py`
  - `src/stealth_verify/verifier.py`
  - `src/stealth_verify/providers/gemini_vision.py`
  - `src/stealth_verify/__main__.py`
  - `tests/unit/plugins/test_visual_qa.py`
  - `tests/unit/test_verifier.py`
  - `tests/unit/providers/test_gemini_vision.py`
  - `tests/unit/test_main_cli.py`
  - `CHANGELOG.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Korumalı dosyalar (`.github/**`, `pyproject.toml`, `uv.lock`, `policy.py`, `patches.py`, `sb_api_snapshot.json`) değiştirilmedi.
  - Açık maddeler: gerçek Turnstile widget `verify()` kontrat genişlemesi, `ci.yml` doctor artifact `if: always()`, `DebugPolicy` uygulaması, `SV_EXTRA_MISSING` (Phase 5), verifier-düzeyi cross-domain redirect E2E ve README güncellemeleri.
- **Doğrulama / Test**:
  - `uv run python scripts/verify.py` -> **PASS** (`442 passed, 5 deselected in 162.90s`, `ruff`, `mypy` 33 files, `lint-imports` 6/6, `doctor --json`, `sync_agent_config`, `sync_sb_reference v4.60.4`).
  - `uv run python -m stealth_verify doctor` -> **PASS** (`Session mode: n/a (static check)`, `Active patches: none`, `Drift entries: 0`).

### 🕒 [2026-12-22] | Konu: Live Gemini Vision Golden Recording & Multi-Part Prompt Fix
- **Görev / Amaç**: Kullanıcı onaylı canlı Gemini Vision golden kaydını (`visual_qa_color_plus_number`) çalıştırmak ve tespit edilen format uyumsuzluğunu kök nedeninden düzeltmek.
- **Yapılan Değişiklikler**:
  - `tests/live/test_record_golden.py`: `meta.json`'ın `fields.captchaInput.value` şemasına hizalandı, `context_text` `index.html`'den `parse_html_snapshot` ile çıkarıldı ve uyuşmazlık mesajına sentetik `model`/`refused`/`value`/`parts`/`confidence` alanları eklendi.
  - `src/stealth_verify/providers/gemini_vision.py`: Tüm prompt-injection savunmaları korunarak `SYSTEM_INSTRUCTION` içinde her cevabın bileşenlerinin `parts` listesine sırayla konulması ve aksi alan deseninde belirtilmedikçe `value` alanının boşluksuz birleştirilmesi açıkça belirtildi (`gemini-3.5-flash-lite` ilk denemede `value='Mavi 99214'`, `parts=('Mavi', '99214')`, `confidence=0.95` döndürmüştü).
  - `tests/golden/test_vision_golden.py`: Canlı kaydedilen `parts` ve `confidence` (`>= 0.7`) değerlerini sabit `0.93` yerine golden dosyasından doğrulayacak şekilde güncellendi (`value == "Mavi99214"` korundu).
  - `tests/golden/visual_qa_color_plus_number.json`: Gerçek `gemini-3.5-flash-lite` yanıtıyla kaydedildi (`source="live-recorded"`, `value="Mavi99214"`, `parts=["Mavi", "99214"]`, `confidence=0.99`, `recorded_at="2026-12-22"`).
- **Değiştirilen Dosyalar**:
  - `src/stealth_verify/providers/gemini_vision.py`
  - `tests/live/test_record_golden.py`
  - `tests/golden/test_vision_golden.py`
  - `tests/golden/visual_qa_color_plus_number.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `prompt_sha256` güncellendi (yeni `SYSTEM_INSTRUCTION` ve `label_text` bağlamı). Hiçbir gizli bilgi/`.env` dosyası okunmadı veya kaydedilmedi.
- **Doğrulama / Test**:
  - Canlı kayıt (`SV_LIVE=1`, `--env-file .env`): `tests/live/test_record_golden.py` -> **1 passed in 3.27s**.
  - Çevrimdışı `uv run python scripts/verify.py` -> **PASS** (`390 passed, 1 deselected in 152.29s`, `ruff`, `mypy`, `lint-imports` 6/6, `doctor --json`).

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

### 🕒 [2026-12-22] | Konu: Faz 2 — Boundaries and test harness
- **Görev / Amaç**: Katman import kurallarını `import-linter` ile zorlamak, `pytest` yapılandırmasını (markers, varsayılan dışlamalar, üçüncü parti eklentisiz socket engeli), duman/socket-block testlerini eklemek ve `scripts/verify.py` betiğine `lint-imports` ile `pytest` adımlarını dahil etmek.
- **Yapılan Değişiklikler**:
  - `.importlinter` oluşturuldu: `root_package = stealth_verify`, `include_external_packages = True`, `AGENTS.md` katman tablosunu yansıtan 5 `forbidden` sözleşmesi (`contracts`, `core`, `adapters`, `providers`, `plugins`) ve `adapters`/`providers`/`plugins` için 1 `independence` sözleşmesi. `import-linter 2.15` harici alt paketleri (`google.genai`) reddettiği için üst paket `google` yasaklandı (daha katı/kapsayıcı).
  - `pyproject.toml` içine `[tool.pytest.ini_options]` eklendi (`testpaths = ["tests"]`, `norecursedirs` içinde `.reference`, `.venv`, `node_modules`, `addopts = '--strict-markers -m "not canary and not live"'`, `golden`/`compat`/`e2e`/`canary`/`live` işaretleyicileri).
  - `tests/conftest.py` oluşturuldu: `NetworkBlockedError(RuntimeError)` ve `canary`/`live` dışındaki tüm testlerde `socket.socket.connect`, `socket.socket.connect_ex`, `socket.create_connection`, `socket.getaddrinfo` çağrılarını `monkeypatch` ile engelleyen autouse `block_outbound_network` fixture'ı (`127.0.0.0/8`, `::1`, `'localhost'`, `AF_UNIX` izinli).
  - `tests/unit/__init__.py`, `tests/unit/test_package_import.py` (7 paket import ve boş olmayan `__doc__` kontrolü) ve `tests/unit/test_socket_block.py` (`192.0.2.1:80` `connect`/`connect_ex`/`create_connection` engeli, `example.invalid` `getaddrinfo` engeli, `127.0.0.1:0` localhost bağlantısı izni) oluşturuldu.
  - `scripts/verify.py` içinde mevcut 5 kontrol korunarak `mypy src` sonrasında `lint-imports` (`shutil.which` ile aktif ortamdan çözümlenir, yoksa açık hatayla çıkar) ve `pytest` eklendi; ayrıca Windows/Python 3.10 UTF-8 olmayan locale'lerde (`cp1254`, `PYTHONUTF8=0`/tanımsız) `Masaüstü` içeren `_editable_impl_stealth_verify.pth` yolunun yanlış çözümlenmesini önlemek için alt süreçlere `PYTHONPATH` başına `src/` eklendi.
  - `.agents/memory/ledger.md` güncellendi: eski `uv` kurulu değil notu çözüldü olarak işaretlendi ve roadmap Phase 1 öncesi kullanıcı kararı gerektiren `plugins`/`adapters` → `core` exception sınır gerilimi açık soru olarak kaydedildi.
- **Değiştirilen Dosyalar**:
  - `.importlinter`
  - `pyproject.toml`
  - `tests/conftest.py`
  - `tests/unit/__init__.py`
  - `tests/unit/test_package_import.py`
  - `tests/unit/test_socket_block.py`
  - `scripts/verify.py`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `src/`, `.github/`, `.agents/loop/` ve `tests/compatibility/sb_api_snapshot.json` değiştirilmedi.
  - Açık soru: `plugins`/`adapters`/`providers` katmanlarının `core.exceptions` hatası fırlatma gereksinimi ile import kuralları arasındaki gerilim Phase 1 öncesi kullanıcı tarafından karara bağlanmalıdır.
  - `import-linter` alt harici paketleri reddettiğinden `google` yasaklandı; ileride başka bir `google.*` paketi gerekirse bu kural gözden geçirilmelidir.
- **Doğrulama / Test**:
  - `uv run lint-imports` -> PASS (6 kept, 0 broken)
  - Geçici `import seleniumbase` ihlali testi (`src/stealth_verify/core/__init__.py`) -> FAIL (exit 1, `core-layer` BROKEN), dosya geri yüklendi
  - `uv run pytest --markers` -> PASS (`golden`, `compat`, `e2e`, `canary`, `live` listelendi)
  - Geçici bilinmeyen marker testi -> FAIL (exit 2, `--strict-markers`)
  - Geçici `canary`/`live` seçim testi -> PASS (1 passed, 2 deselected)
  - `uv run python scripts/verify.py` -> PASS (7/7 check green, 12 passed)

### 🕒 [2026-12-22 10:28] | Konu: Faz 2 - Boundaries and test harness
- **Görev / Amaç**: Enforce the layer import rules with import-linter. Add the pytest configuration (markers, default exclusions, socket block) plus smoke and socket-block tests, and add lint-imports and pytest to verify.py.
- **Yapılan Değişiklikler**:
  - This step passes and has no blockers. The work stays within the step and within roadmap Phase 0. The changes are `.importlinter`, the pytest config in pyproject.toml, `tests/conftest.py`, the unit tests, `verify.py`, the ledger and `CHANGE_HISTORY.md`. No files under `src/`, `.github/` or the sb snapshot changed, and no new dependencies were added (import-linter and pytest were already in the dev group).

- **Layer contracts:** `.importlinter` has 5 forbidden contracts and 1 independence contract. They match the layer table and the task's forbidden lists. `google.genai` was replaced by the top-level `google` package, because import-linter rejects external subpackages. That rule is stricter than asked, so no rule was weakened.
- **pytest config:** `testpaths`, `norecursedirs` (including `.reference`, `.venv` and `node_modules`), `--strict-markers`, an addopts filter that excludes canary and live, and all 5 markers with descriptions are present.
- **Network block:** the conftest block patches `connect`, `connect_ex`, `create_connection` and `getaddrinfo` with `monkeypatch`. It allows only 127.0.0.0/8, ::1, localhost and AF_UNIX. It raises `NetworkBlockedError(RuntimeError)` naming the blocked host, skips tests marked canary or live, and uses no third-party plugin.
- **Tests:** the tests cover a TEST-NET-1 connect (via `connect`, `connect_ex` and `create_connection`), DNS lookup of `example.invalid`, and a localhost round-trip. The package-import tests check every layer's `__doc__`.
- **verify.py:** all 5 existing checks are kept in order. lint-imports and pytest are appended after mypy, and the script still stops at the first failure.
- **Ledger:** it records the open question about plugins and the adapter needing exceptions that live in core.

The verify run exited 0: 6 contracts kept, 12 tests passed. `CHANGE_HISTORY.md` reports that the temporary violation tests were run and reverted: the seleniumbase import in core, the unknown marker, and the canary/live deselection.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `pyproject.toml`
  - `scripts/verify.py`
  - `.importlinter`
  - `tests/conftest.py`
  - `tests/unit/`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Windows + Python 3.10 + a non-UTF-8 locale (cp1254) mis-decodes the editable-install .pth path containing 'Masaüstü'. verify.py prepends src/ to PYTHONPATH for child processes. Running `uv run pytest` directly without PYTHONUTF8=1 may still fail with ModuleNotFoundError.; `from conftest import ...` depends on tests/ having no __init__.py and on pytest's prepend import mode. Do not add tests/__init__.py.; The socket block rejects getaddrinfo(None, ...). Local fixture servers in Phase 2 should bind to an explicit '127.0.0.1'.; The verify.py lint-imports resolver falls back to the global PATH. Prefer the venv Scripts dir.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 2)

### 🕒 [2026-12-22] | Konu: Faz 3 — CI
- **Görev / Amaç**: En az yetkili (least-privilege) GitHub Actions CI iş akışını (`.github/workflows/ci.yml`) Python 3.10–3.13 matrisi ve tam commit SHA'lı action pinleri ile oluşturmak.
- **Yapılan Değişiklikler**:
  - Kullanıcı onayı kapsamında `.github/workflows/ci.yml` oluşturuldu: `push` (`main`, `loop/**`) ve `pull_request` tetikleyicileri, üst düzey `permissions: contents: read`, `verify` işi (`ubuntu-latest`, `timeout-minutes: 20`, `fail-fast: false`, `python-version: ["3.10", "3.11", "3.12", "3.13"]`).
  - `git ls-remote --tags` ile `github.com` üzerinde doğrulanan tam 40 karakterli commit SHA'ları kullanıldı:
    - `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1` (`persist-credentials: false`)
    - `astral-sh/setup-uv@36300bab3f61b84e19f32b6bd26b7897f3c7e951 # v10.4.2`
  - Adımlar: checkout, setup-uv, `uv python install`, `uv sync --locked --python ...`, `uv run --python ... python scripts/verify.py` (`sync_sb_reference.py --check --allow-missing` ile `.reference/` klonlanmadan çalışır).
  - `pull_request_target`, `continue-on-error`, secret, `canary.yml`, `release.yml`, `live-eval.yml`, `renovate.json` ve henüz `doctor` olmadığı için artifact yükleme adımı eklenmedi (Step 4'e bırakıldı).
  - `.agents/memory/ledger.md` içine action SHA/sürüm kayıtları ve `actionlint` eksikliği notu eklendi.
- **Değiştirilen Dosyalar**:
  - `.github/workflows/ci.yml`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `src/`, `tests/`, `scripts/verify.py`, `AGENTS.md`, `pyproject.toml`, `uv.lock` ve `tests/compatibility/sb_api_snapshot.json` değiştirilmedi.
  - `actionlint` yerelde kurulu olmadığı için çalıştırılamadı; ilk GitHub Actions çalıştırmasında doğrulanmalıdır.
- **Doğrulama / Test**:
  - `git ls-remote --tags` (`actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.2) -> PASS (her iki SHA birebir eşleşti)
  - `actionlint` -> NOT AVAILABLE (yerelde kurulu değil)
  - YAML ve statik kontrol (`yaml.safe_load`, SHA-40 regex, yasak anahtar/dosya kontrolü) -> PASS
  - `uv run python scripts/verify.py` -> PASS (7/7 check green, 6 contracts kept, 12 passed)

### 🕒 [2026-12-22 10:52] | Konu: Faz 3 - CI
- **Görev / Amaç**: Add a least-privilege GitHub Actions CI workflow that runs `uv run python scripts/verify.py` on Python 3.10–3.13, with actions pinned to full commit SHAs. Do not add canary, release, live-eval or Renovate.
- **Yapılan Değişiklikler**:
  - Step 3 (CI) meets every acceptance criterion and no review rubric item is broken. `.github/workflows/ci.yml` runs on push to `main` and `loop/**` and on `pull_request`, never `pull_request_target`. It sets top-level `permissions: contents: read` with no job-level escalation, and has no `continue-on-error` and no secrets. Both `uses:` lines are pinned to full 40-character commit SHAs with version comments (checkout v7.0.1 with `persist-credentials: false`, setup-uv v10.4.2). The matrix is exactly the quoted values "3.10", "3.11", "3.12" and "3.13" with fail-fast off. The only test command is `uv run --python ... python scripts/verify.py`. `verify.py` is unchanged and already calls `sync_sb_reference.py --check --allow-missing`, so CI needs no `.reference/` clone. `.github/` contains only `AGENTS.md`, `CLAUDE.md` and `workflows/ci.yml`, and no `renovate.json` exists. No `src/`, `tests/`, dependency or snapshot files changed. The ledger records the SHAs and that actionlint was not available, and `CHANGE_HISTORY.md` has a matching entry. The local `verify.py` run exited 0 with all 7 checks green, 6 import contracts kept and 12 tests passed.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `.github/workflows/`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - CI has no `.reference/` checkout, so it depends on `verify.py` calling `sync_sb_reference.py --check --allow-missing`. Do not remove that flag.; Keep the matrix versions quoted, or YAML reads 3.10 as the number 3.1.; actionlint is not installed locally. The first GitHub Actions run is the real syntax check.; `verify.py` prepends `src/` to PYTHONPATH because of a Windows cp1254 path problem. This should not affect the Linux CI.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22] | Konu: Faz 4 — doctor prototype
- **Görev / Amaç**: Tarayıcı başlatmadan kurulu SeleniumBase paketini statik olarak inceleyen `python -m stealth_verify doctor` / `doctor --json` komutunu, yetenek strateji tablosunu, sapma (drift) raporunu, testlerini, `verify.py` kontrolünü ve onaylı CI artifact yükleme adımını eklemek.
- **Okunan Upstream Referans Dosyaları (`.reference/seleniumbase/`, `v4.60.4`)**:
  - `.reference/seleniumbase/seleniumbase/__init__.py` (`L1-L55`)
  - `.reference/seleniumbase/seleniumbase/core/sb_cdp.py` (`CDPMethods` L23, `activate_cdp_mode` L192, `click` L939, `press_keys` L1350, `type` L1361, `evaluate` L1463, `get_title` L1714, `get_current_url` L1729, `get_html` L1739, `get_page_source` L1744, `get_element_html` L2004, `gui_click_element` L2432, `solve_captcha` L2742, `save_screenshot` L3895, `Chrome(CDPMethods)` L4052)
  - `.reference/seleniumbase/seleniumbase/core/browser_launcher.py` (`extend_driver` L152, `DM = sb_driver.DriverMethods(driver)` L164, `driver.get_page_source = DM.get_page_source` L301, `uc_open_with_cdp_mode` L661, `cdp = types.SimpleNamespace()` L783, `CDPM = sb_cdp.CDPMethods(...)` L784, kopyalamalar L830–L997 (`click` L830, `press_keys` L844, `type` L845, `evaluate` L851, `solve_captcha` L873, `gui_click_element` L879, `get_element_html` L905, `get_html` L911, `get_page_source` L912, `get_title` L921, `get_current_url` L923, `save_screenshot` L997), `driver.cdp` L1018, `driver.solve_captcha` L1019, `uc_gui_click_captcha` L1770, `uc_gui_handle_captcha` L2008, lambda atamaları L6027/L6042)
  - `.reference/seleniumbase/seleniumbase/fixtures/base_case.py` (`BaseCase` L110, `click` L420, `type` L1113, `press_keys` L1151, `get_current_url` L1339, `get_html` L1359, `get_page_source` L1362, `get_title` L1381, `execute_script` L3547, `get_new_driver` L4118, `self.uc_gui_click_captcha` L4587, `self.uc_gui_handle_captcha` L4593, `save_screenshot` L4624, `activate_cdp_mode` L5148, `self.cdp = self.driver.cdp` L5172, `self.solve_captcha = self.cdp.solve_captcha` L5174)
  - `.reference/seleniumbase/seleniumbase/core/sb_driver.py` (`DriverMethods` L12, `get_page_source` L204)
  - `.reference/seleniumbase/help_docs/cdp_mode_methods.md` (`L1-L120`), `help_docs/method_summary.md` (`L1-L120`), `help_docs/uc_mode.md` (`L1-L120`), `examples/cdp_mode/ReadMe.md` (`L1-L120`)
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py` oluşturuldu: veri tabanlı `STRATEGY_TABLE` (14 metot + 12 `dom.read` adayı), `EXPECTED_TABLE` (`adapters/seleniumbase/AGENTS.md` tablosunu yansıtır), `CDP_NAMESPACE_NOTE`, `_ASSIGNMENT_CHECKS` (`inspect.getsource` ile `BaseCase.get_new_driver`, `BaseCase.activate_cdp_mode` ve `browser_launcher.extend_driver` doğrulaması) ve tembel `seleniumbase` importu kullanan `static_report()`.
  - `src/stealth_verify/adapters/seleniumbase/__init__.py` içinden `EXPECTED_TABLE`, `STRATEGY_TABLE`, `static_report` dışa aktarıldı.
  - `src/stealth_verify/__main__.py` oluşturuldu: `argparse` tabanlı `doctor [--json]`, `sys.stdout.write` (`print` yok), deterministik `json.dumps(sort_keys=True, indent=2)`, kuruluysa exit `0`, eksikse exit `2`.
  - `pyproject.toml` içine yalnızca `seleniumbase.*` için hedefli `[[tool.mypy.overrides]]` (`ignore_missing_imports = true`) eklendi.
  - `tests/unit/adapters/__init__.py`, `tests/unit/adapters/test_doctor_report.py` (kurulu paket, `gui_click_element` eksik sahte sahip/drift ve eksik `seleniumbase` testleri) ve `tests/unit/test_main_cli.py` (`doctor --json`, `doctor`, exit code `2`) eklendi.
  - `scripts/verify.py` sonuna `doctor --json` JSON doğrulama kontrolü eklendi (mevcut 7 kontrol korundu).
  - `.github/workflows/ci.yml` içine kullanıcı onaylı `Generate doctor report` ve `Upload doctor report` (`actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2`, `git ls-remote --tags` ile doğrulandı, izin değişikliği yok) adımları eklendi.
  - Tespit edilen drift (`AGENTS.md` talimat gereği düzenlenmedi): `CDPMethods.activate_cdp_mode` `browser_launcher.uc_open_with_cdp_mode` içinde `driver.cdp` (`SimpleNamespace`) nesnesine kopyalanmıyor; yalnızca `CDPMethods` / `sb_cdp.Chrome` üzerinde `class_method` olarak bulunuyor (`AGENTS.md:20` ise `sb.cdp.*` altında listeliyor).
- **Değiştirilen Dosyalar**:
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `src/stealth_verify/adapters/seleniumbase/__init__.py`
  - `src/stealth_verify/__main__.py`
  - `pyproject.toml`
  - `tests/unit/adapters/__init__.py`
  - `tests/unit/adapters/test_doctor_report.py`
  - `tests/unit/test_main_cli.py`
  - `scripts/verify.py`
  - `.github/workflows/ci.yml`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `AGENTS.md`, `docs/architecture.md` ve `tests/compatibility/sb_api_snapshot.json` değiştirilmedi; `.reference/seleniumbase/` yalnızca okundu.
  - Tüm `seleniumbase` importları `src/stealth_verify/adapters/seleniumbase/` içinde kaldı (`lint-imports` 6/6 kept).
  - `actionlint` yerelde kurulu olmadığı için CI YAML doğrulaması `yaml.safe_load` + SHA-40 kontrolü ile yapıldı.
- **Doğrulama / Test**:
  - `git ls-remote --tags https://github.com/actions/upload-artifact.git v7.0.2` -> PASS (`cf430e030ddbb5b0abf93d22962f4752f3646cd9`)
  - `uv run python scripts/verify.py` -> PASS (8/8 check green, `mypy src` clean, 6/6 import contracts kept, 18 passed, `doctor --json` valid JSON)
  - Determinizm ve sınır kontrolü (`doctor --json` iki çalıştırma byte-for-byte eşit, 20292 bayt; `src/` altında adaptör dışı `seleniumbase` importu yok) -> PASS
  - `doctor` çıktısı -> `4.60.4`, 14 metot + 12 `dom.read` adayı present, tüm `assignment_confirmed=True`, 1 drift (`CDPMethods.activate_cdp_mode`: expected `via_sb_cdp_namespace`, actual `class_method`)

### 🕒 [2026-12-22 10:58] | Konu: Faz 4 - doctor prototype
- **Görev / Amaç**: Implement `python -m stealth_verify doctor` and `doctor --json`. The command statically introspects the installed seleniumbase without launching a browser and reports the version, each capability candidate method with its defining module, signature and how it reaches `sb`, the dom.read candidates, and any drift from the AGENTS.md 'Read upstream first' table.
- **Yapılan Değişiklikler**:
  - Phase 4 (doctor prototype) meets the acceptance criteria, and the verify command exited 0. `capabilities.py` keeps the strategy table as data, in frozen dataclass rows with a `Literal` reach type. It imports seleniumbase lazily and never starts a browser or driver. It never branches on `__version__`, never touches private `_` names and never calls `print`. All seleniumbase imports stay inside the adapter, and lint-imports kept all 6 contracts. `__main__.py` only calls `static_report()`. It writes output with `sys.stdout.write`, uses sorted-key JSON and returns exit 0 when seleniumbase is installed or 2 when it is missing. Every row in the report has `present`, `defined_in`, `signature`, `parameters` and `reach`. Rows that reach `sb` through `sb.cdp` carry the namespace note. Rows that depend on a runtime assignment have `assignment_confirmed=true`, checked with `inspect.getsource`. The fake-owner test shows a missing `gui_click_element` gives `present=false` plus a drift entry, with no exception. The `verify.py` check was appended and no existing check was removed. The `ci.yml` step pins upload-artifact to a full SHA and does not change permissions. The one drift the report shows is real. I checked it upstream: `browser_launcher.uc_open_with_cdp_mode` (lines 830–997) never copies `activate_cdp_mode` onto the `cdp` SimpleNamespace, so `AGENTS.md:20` is wrong about how it reaches `sb`. The report surfaces this and `AGENTS.md` was left unedited, which is the correct handling. `CHANGE_HISTORY.md` cites the upstream files and line numbers.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `.github/workflows/ci.yml`
  - `CHANGE_HISTORY.md`
  - `pyproject.toml`
  - `scripts/verify.py`
  - `src/stealth_verify/adapters/seleniumbase/__init__.py`
  - `src/stealth_verify/__main__.py`
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `tests/unit/adapters/`
  - `tests/unit/test_main_cli.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Real drift exists: CDPMethods.activate_cdp_mode is NOT copied onto the sb.cdp SimpleNamespace (browser_launcher.py:830-997). Its actual reach is class_method, but AGENTS.md:20 lists it under sb.cdp.*. The doctor report shows 1 drift entry by design. Fixing AGENTS.md needs user approval.; In UC mode, the driver's activate_cdp_mode is a lambda wrapping uc_activate_cdp_mode (browser_launcher.py about 5996-6001).; A cold import of seleniumbase on Windows/OneDrive can take 20-27s.; actionlint is not installed locally, so the first GitHub Actions run is the real syntax check for ci.yml.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22] | Konu: Faz 5 — API snapshot and decisions
- **Görev / Amaç**: SeleniumBase API imza snapshot'ını (`tests/compatibility/sb_api_snapshot.json`), sözleşme/diff testlerini, `--update-snapshot` seçeneğini ve Phase 0 karar dokümanlarını (ADR 0001 `dom.read` + capability report, ADR 0002 PyPI paket adı kontrolü) ekleyerek Phase 0 kapısını tamamlamak.
- **Snapshot Değişikliği (Rubric #4 — `tests/compatibility/sb_api_snapshot.json`)**:
  - İlk baseline snapshot oluşturuldu (**SeleniumBase `4.60.4`**, kullanıcı onayı ile `uv run pytest tests/compatibility --update-snapshot`).
  - Kapsanan 26 metot (`owner.candidate`):
    - `seleniumbase.core.browser_launcher`: `uc_gui_click_captcha`, `uc_gui_handle_captcha`
    - `seleniumbase.core.sb_cdp.CDPMethods`: `activate_cdp_mode`, `click`, `evaluate`, `get_current_url`, `get_element_html`, `get_html`, `get_page_source`, `get_title`, `gui_click_element`, `press_keys`, `save_screenshot`, `solve_captcha`, `type`
    - `seleniumbase.core.sb_driver.DriverMethods`: `get_page_source`
    - `seleniumbase.fixtures.base_case.BaseCase`: `activate_cdp_mode`, `click`, `execute_script`, `get_current_url`, `get_html`, `get_page_source`, `get_title`, `press_keys`, `save_screenshot`, `type`
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py` içine saf `api_snapshot(report)`, `diff_api_snapshots(old, new)` ve `format_snapshot_diff(diff)` fonksiyonları eklendi (`sb_version` değişikliği bilgilendirme amaçlı raporlanır, pass/fail'i etkilemez; parametre bazında added/removed/renamed/kind_changed/default_changed ayrıştırılır).
  - `tests/conftest.py` içine `--update-snapshot` seçeneği (`pytest_addoption`) ve `update_snapshot` fixture'ı eklendi.
  - `tests/compatibility/__init__.py`, `tests/compatibility/test_seleniumbase_contract.py` (`pytestmark = pytest.mark.compat`, eksik/uyumsuz snapshot durumunda `pytest.fail`, `sys.stdout.write`) ve `tests/compatibility/sb_api_snapshot.json` eklendi.
  - `tests/unit/adapters/test_snapshot_diff.py` eklendi (`tmp_path` üzerinde özdeş snapshot, metot ekleme/silme, parametre yeniden adlandırma, varsayılan değer değişikliği, `kind_changed`, parametre ekleme/silme, alan değişikliği ve `sb_version` yoksayma testleri).
  - `docs/decisions/0001-dom-read-capability.md` oluşturuldu: tüm oturum modları için `.reference/seleniumbase/` (`v4.60.4`) dosya yolu ve satır numaralı `dom.read` tablosu, kullanıcı onayı bekleyen öncelik zinciri önerisi (kod bağlanmadı), drift bulguları (`CDPMethods.activate_cdp_mode` + `SimpleNamespace` notu) ve `python -m stealth_verify doctor` metin raporu gömüldü.
  - `docs/decisions/0002-package-name.md` oluşturuldu: `2026-12-22` tarihinde Python `httpx` ile `https://pypi.org/pypi/stealth-verify/json` (`404`) ve `https://pypi.org/pypi/stealth_verify/json` (`404`) sorgulandı, PEP 503 normalizasyon notu ile `stealth-verify` adının uygun olduğu kaydedildi.
  - `.agents/memory/ledger.md` güncellendi (snapshot sürümü, `dom.read` önerisi, paket adı sonucu ve açık exception-boundary sorusu).
- **Değiştirilen Dosyalar**:
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `tests/conftest.py`
  - `tests/compatibility/__init__.py`
  - `tests/compatibility/sb_api_snapshot.json`
  - `tests/compatibility/test_seleniumbase_contract.py`
  - `tests/unit/adapters/test_snapshot_diff.py`
  - `docs/decisions/0001-dom-read-capability.md`
  - `docs/decisions/0002-package-name.md`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `AGENTS.md`, `docs/architecture.md`, `scripts/verify.py`, `.github/` ve politika kuralları değiştirilmedi; `dom.read` zinciri henüz adaptöre bağlanmadı (Phase 2).
  - PyPI `404`/`404` sonucu anlık durumdur (`2026-12-22`); ilk yükleme öncesi ad rezerve değildir.
  - `plugins`/`adapters`-to-`core` exception sınırı sorusu ve `adapters/seleniumbase/AGENTS.md:20` düzeltmesi kullanıcı onayı beklemektedir.
- **Doğrulama / Test**:
  - `uv run pytest tests/compatibility --update-snapshot` -> PASS (snapshot oluşturuldu)
  - `uv run pytest tests/compatibility` -> PASS (bayraksız)
  - `uv run python scripts/verify.py` -> çalıştırılacak

### 🕒 [2026-12-22 11:02] | Konu: Faz 5 - API snapshot and decisions
- **Görev / Amaç**: Meet the Phase 0 gate: commit tests/compatibility/sb_api_snapshot.json generated from the doctor introspection, a contract test that reports added/removed/changed signatures, an --update-snapshot option, a diff unit test, and ADRs for dom.read (with the doctor capability report embedded) and the PyPI package name.
- **Yapılan Değişiklikler**:
  - Step 5 meets the Phase 0 gate, and I found no blockers. The capabilities.py helpers are pure and live only in the adapter layer, which may import only contracts and seleniumbase; lint-imports kept all 6 contracts. The diff reports methods added or removed, field changes, and parameter changes: added, removed, renamed (matched by position), kind changed and default changed. A change in sb_version is only reported and does not fail the check. `--update-snapshot` is registered in the root tests/conftest.py, and it is the only path that writes the snapshot. The compat-marked contract test runs in the default pytest run, because addopts deselects only canary and live and `compat` is declared under --strict-markers. When the snapshot file is missing, the test fails with instructions instead of skipping. sb_api_snapshot.json is deterministic (sorted keys, indent 2, trailing newline) and covers 26 methods for SeleniumBase 4.60.4. CHANGE_HISTORY.md has the rubric #4 entry listing the methods. test_snapshot_diff.py covers the four required cases from tmp_path files, plus an identical snapshot (empty diff), kind changes and version changes. I checked every ADR 0001 line number against .reference/seleniumbase v4.60.4 and all match:
- sb_cdp.py 1463/1714/1729/1739/1744/2004/192/4052
- browser_launcher.py 301/783/784/851/905/911/912/921/923/1018
- base_case.py 1339/1359/1362/1381/3547/5172
- sb_driver.py 12/197/204/209

ADR 0001 embeds the doctor report and marks the dom.read chain as a proposal, with no code wired to it. ADR 0002 records 404 for both PyPI names, the date and the PEP 503 note. scripts/verify.py is unchanged and exits 0 with 24 tests passing.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `tests/conftest.py`
  - `docs/decisions/`
  - `tests/compatibility/`
  - `tests/unit/adapters/test_snapshot_diff.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - ruff T20 bans print outside scripts/, so tests write output with sys.stdout.write.; pyproject addopts is '--strict-markers -m "not canary and not live"', so compat tests run in the default run and in verify.py.; AGENTS.md drift is still open: CDPMethods.activate_cdp_mode is not copied onto the sb.cdp SimpleNamespace (its actual reach is class_method), and doctor reports this as 1 drift entry by design.; ADR 0002's check used httpx rather than the web-fetch tool.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 11:31] | Konu: Faz 1 - Contracts
- **Görev / Amaç**: Define the stable public contract surface in `stealth_verify.contracts`: the Python 3.10 `StrEnum`, every frozen Pydantic model from the architecture "Contracts" section, the policy config models, the `BrowserAdapter` / `VisionProvider` / `AudioProvider` protocols, the `Capability` enum, and `BasePlugin` / `Detection` / `SolveContext`. The JSON-schema and enum-value snapshot tests guard backward compatibility.
- **Yapılan Değişiklikler**:
  - Phase 1 step 1 (Contracts) meets every task and acceptance criterion. The contracts code imports only stdlib, pydantic and the internal `_compat` module, and lint-imports kept all 6 contracts. `_compat.StrEnum` subclasses `(str, Enum)` and overrides `__str__` and `__format__`; it does not import `enum.StrEnum`. All 14 models are frozen, use `extra='forbid'`, give every field a description, and use tuples for sequence fields. A test checks the descriptions by introspection, using the models in `contracts.__all__`. `PageSnapshot` strips the query, fragment and userinfo from the URL, keeps IPv6 hosts and ports, and rejects a domain that does not match the URL host. `FieldAnswer.value` and `parts`, `VisionRequest.image`, `DebugArtifact.screenshot_png` and `VerificationResult.debug_artifacts` are all `repr=False`, and tests prove none of them shows up in `repr`. `Policy()` denies everything by default. Its `allowed_domains` validator rejects `''`, `'*'`, `'*.*'`, wildcards in the middle or at the end, and `*.<one label>`. `Capability` has exactly the 8 dotted values and leaves out `mode.cdp`. `BrowserAdapter`, `VisionProvider` and `BasePlugin` match `docs/architecture.md` exactly. `SolveContext` is a frozen dataclass. The two snapshot JSON files are committed, and the snapshot test calls `pytest.fail` when a file is missing or differs; it never skips. It writes the files only when the `update_snapshot` fixture is true. `CHANGELOG.md` has a Public API entry and the ledger has all 7 Design Choices (Phase 1) items. The protected files (`sb_api_snapshot.json`, `.importlinter`, `docs/architecture.md`, `.github/`, `scripts/verify.py`, every `AGENTS.md`) are unchanged. `uv run python scripts/verify.py` exited 0 with 64 tests passing.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/plan.json`
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGELOG.md`
  - `docs/PLAN.md`
  - `src/stealth_verify/contracts/__init__.py`
  - `src/stealth_verify/contracts/_compat.py`
  - `src/stealth_verify/contracts/adapter.py`
  - `src/stealth_verify/contracts/models.py`
  - `src/stealth_verify/contracts/plugin.py`
  - `src/stealth_verify/contracts/providers.py`
  - `tests/unit/contracts/`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Adding any BaseModel to `contracts.__all__` changes `model_schemas.json` and the expected-model set in `test_all_expected_models_are_exported_and_frozen`. Update both deliberately.; `Policy.plugins` and `Policy.answer_format` are dicts whose contents can be changed in place inside a frozen model. Copy them defensively in `PolicyEngine`.; `Policy.allowed_domains` strips the trailing dot, but `PageSnapshot.domain` does not. Normalize both sides the same way when matching.; Running pytest directly on Windows needs `PYTHONPATH=src` because of the `Masaüstü` path in cp1254; `verify.py` already handles this.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 11:33] | Konu: Faz 2 - Exceptions and config
- **Görev / Amaç**: Add the `core/exceptions.py` hierarchy with stable `SV_` codes and a code table that maps each code to a `Status`. Add a `Settings` class (pydantic-settings, `SV_` env prefix) whose Gemini API key is a `SecretStr` that never leaks through repr, str or dumps. Add a static layering test that keeps core free of pydantic and config imports.
- **Yapılan Değişiklikler**:
  - Phase 2 (Exceptions and config) meets every task and acceptance criterion; no blockers. `core/exceptions.py` imports only stdlib and `stealth_verify.contracts`. It defines the base class, the 5 subclasses with the required default codes, a frozen `ErrorCodeInfo`, all 18 `SV_` codes in a `MappingProxyType` with the required Status groups, `status_for`, a code table in the module docstring, and category validation through `isinstance(self, info.exception)`. `config.Settings` uses pydantic-settings with `env_prefix='SV_'` and `frozen=True`. It sets no `env_file` or `secrets_dir`, keeps the key as a `SecretStr`, has no model names and no policy fields. `pydantic-settings` was already in `pyproject.toml`, so there is no new dependency. Tests cover the exact code set, code format, uniqueness, the Status mapping, ValueError for unknown and wrong-category codes, secret hiding across repr, str and all three dump forms (with dummy values only), the frozen model, `.env` not being read, and JSON parsing of `enabled_plugins`. The AST layering test scans core and contracts with the required forbidden lists. `.importlinter` and the AGENTS.md files are unchanged. The CHANGELOG Public API and ledger Design Choices (Phase 1) entries are present. `verify.py` exited 0 with 93 tests passing on Python 3.10.22.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGELOG.md`
  - `src/stealth_verify/config.py`
  - `src/stealth_verify/core/exceptions.py`
  - `tests/unit/core/`
  - `tests/unit/test_config.py`
  - `tests/unit/test_layering.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `tests/unit/test_layering.py` scans every `.py` file under core and contracts with an AST walk, so imports inside `TYPE_CHECKING` blocks count too. Core must never import pydantic, even only for types.; Outer layers (adapters, providers, plugins) cannot import `stealth_verify.core` under `.importlinter`, so they cannot yet raise `SV_` errors such as `TerminalError(SV_SESSION_BUSY)` from the adapter or `RetryableError(SV_VISION_LOW_CONFIDENCE)` from a provider. This is an open user decision, recorded in the ledger, and must be settled before roadmap Phases 2–3.; The config tests remove every `SV_*` env var through an autouse fixture. New config tests must use the same pattern and only dummy secrets.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 11:36] | Konu: Faz 3 - Policy, budget, redaction
- **Görev / Amaç**: Implement the default-deny `PolicyEngine`, the injected-clock `BudgetTracker`, and the pure redaction helpers. Each policy invariant in `core/AGENTS.md` gets its own unit test, including a test proving that no setting, flag or environment variable loosens the default.
- **Yapılan Değişiklikler**:
  - Phase 3 (Policy, budget, redaction) meets every task and acceptance criterion. `PolicyEngine` denies by default. Its `__init__` takes only `(self, policy)`. It makes defensive `frozenset`/`MappingProxyType` copies, runs checks in the order domain → plugin → external_ai, and puts only the domain or plugin name in reasons, never a URL. Each policy invariant in core/AGENTS.md has a named passing test, including the env-var/settings non-loosening test, which also checks the `__init__` signature and that `Settings` has no policy-related fields. `BudgetTracker` gets time only from the injected clock: no `time` import, no `time.sleep`. It raises `SV_BUDGET_VISION` before the counter goes up, and `remaining_seconds` and `elapsed` are clamped so they never go negative. The redaction helpers are pure and use only stdlib (hashlib, unicodedata, urllib.parse). Every SV_ code used is registered in `core/exceptions.py`. The ledger Design Choices (Phase 1) section has all six required entries. `verify.py` exits 0: ruff, mypy strict, lint-imports (6 contracts kept) and 117 tests all pass. No new dependencies, no real-site access and no secrets handling were found.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `src/stealth_verify/core/budget.py`
  - `src/stealth_verify/core/policy.py`
  - `src/stealth_verify/core/redaction.py`
  - `tests/unit/core/test_budget.py`
  - `tests/unit/core/test_policy.py`
  - `tests/unit/core/test_redaction.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `PolicyViolationError` and `BudgetExceededError` take `(message, *, code=...)` and reject codes not registered to their class.; `Settings` must never gain a field containing 'policy', 'allow', 'domain', 'debug', 'bypass', 'mode_switch', 'external_ai' or 'answer_format'. `test_no_setting_or_env_var_loosens_default` checks for these keywords.; `strip_query` can raise `ValueError` on an invalid port in a URL.; Outer layers still cannot import `stealth_verify.core` (the exceptions boundary is still an open user decision).
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 11:39] | Konu: Faz 4 - Audit and registry
- **Görev / Amaç**: Implement the JSONL audit record with every architecture field (answers stored as hashes only, no images) and pluggable file, logging and callback sinks. Implement the priority-ordered plugin registry with default-deny entry-point discovery: a third-party plugin loads only if its name is in `enabled_plugins`, and it is checked before `.load()` runs.
- **Yapılan Değişiklikler**:
  - Step 4 (Audit and registry) meets every task and acceptance criterion. `AuditRecord` (core/audit.py) is a frozen dataclass. It has all the fields from the architecture "Audit log" section (docs/architecture.md:444) plus `error_code`, `answer_hashes` and `ambiguous_plugins`. It has no image, raw answer, cookie or full-URL field. `to_json()` produces one sorted line with compact separators, `ensure_ascii=False`, and enums turned into their string values. `FileAuditSink` appends under a per-instance lock and only creates parent folders if asked (`mkdir_parents=False` by default). `LoggingAuditSink` and `CallbackAuditSink` match the spec. `write_all` handles each sink separately and logs only the sink class name and the exception type. `PluginRegistry` (core/registry.py) checks built-ins and raises `ValueError` on bad input. It skips an entry point unless its name is in `enabled_plugins`, and also skips it if the name collides with a built-in, both before `.load()` runs, so a built-in always wins. It then checks that the loaded object is a `BasePlugin` subclass with a matching name (checked before instantiation where possible) and valid `requires`. Failures are skipped with a warning that names only the entry point. Plugins are stored in a sorted tuple (priority descending, then name ascending), and there is no module-level state. The modules import only stdlib and `stealth_verify.contracts`. The tests cover every required case using fake entry points, with no real metadata changes. The CHANGELOG `### Public API` entry and the 5 ledger design choices are present. No hard boundary or import rule is broken, no new dependency was added, nothing uses 3.11+ features, and `scripts/verify.py` exits 0 with 138 tests passing.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGELOG.md`
  - `src/stealth_verify/core/audit.py`
  - `src/stealth_verify/core/registry.py`
  - `tests/unit/core/test_audit.py`
  - `tests/unit/core/test_registry.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - AuditRecord.policy_decision is Literal['allowed','denied','not_evaluated'], so the orchestrator must map PolicyDecision to these labels.; `answer_hashes` must contain only `core.redaction.hash_answer` outputs, never raw text.; write_all never raises. A FileAuditSink without mkdir_parents fails with FileNotFoundError on a missing parent folder, but write_all swallows it with a warning.; Registry warnings name only the entry point and never include exception messages.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 11:44] | Konu: Faz 5 - Orchestrator and public API
- **Görev / Amaç**: Implement the orchestrator loop that enforces all 7 invariants in `core/AGENTS.md`, and the immutable `StealthVerifier` public API that accepts a `BrowserAdapter`. Add the shared fakes to `tests/conftest.py` and add a lazy-import test proving `import stealth_verify` pulls in no seleniumbase, google, PIL or httpx.
- **Yapılan Değişiklikler**:
  - Phase 5 (Orchestrator and public API) meets the step's tasks and acceptance criteria, and no rubric blocker was found. `Orchestrator.run()` follows the required order: check_time, snapshot, detect in priority order with ambiguity tracking, capability check before policy, `evaluate_solve` on every attempt's snapshot, then check_time, record_attempt and solve, then check_time, a fresh snapshot and verify. Retries happen only on `RetryableError` or verify=False, with backoff `min(base*2**(n-1), max)` gated by `tracker.fits`. Terminal, policy, capability and budget exceptions are mapped through `status_for(code)`. Any other `Exception` becomes `SV_INTERNAL` and only the type name is logged. `BaseException` propagates after the audit record is written in `finally`. All `write_all` sinks are fault-isolated. The `_CountingVisionProvider` reserves the budget before delegating, records the model and stores only answer hashes. `StealthVerifier` is immutable (`__slots__` plus `__setattr__`/`__delattr__`), deny-all by default, uses `LoggingAuditSink` by default, builds its components per instance, raises `TypeError` before any work for bad arguments, and has no seleniumbase import. The root namespace re-exports all 30 names with `__all__`. The conftest network guard and `--update-snapshot` are unchanged and there is no `tests/__init__.py`. Each of the 7 invariants has a named test (invariant 3 is split into a time test and a Vision-limit test). The lazy-import subprocess test passes. The automated `verify.py` run reported exit 0 with 176 tests passed, 6 import-linter contracts kept, and mypy, ruff and doctor green. `verify.py`, `pyproject.toml` and the import-linter contracts are untouched, and no new dependencies were added.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGELOG.md`
  - `src/stealth_verify/__init__.py`
  - `tests/conftest.py`
  - `src/stealth_verify/core/orchestrator.py`
  - `src/stealth_verify/verifier.py`
  - `tests/unit/core/test_orchestrator.py`
  - `tests/unit/core/test_orchestrator_invariants.py`
  - `tests/unit/test_lazy_imports.py`
  - `tests/unit/test_verifier.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `tests/conftest.py` imports `stealth_verify.contracts` at module level. Tests import the fakes via `from conftest import ...` (FakeBrowserAdapter, FakeVisionProvider, FakePlugin/make_fake_plugin, FakeClock, FakeSleep, make_snapshot).; `FakePlugin.verify` repeats its last configured result once the queue has one item left, and returns True when the queue is empty.; Exception codes are validated when the exception is constructed (an unknown code raises ValueError), so `status_for(exc.code)` in the orchestrator is safe.; `VerificationResult` construction sits outside the try/finally. A malformed `session_mode` from a real adapter could make `verify()` raise.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### [2026-12-22] | Konu: Phase 2 Faz 1 - Resolve open Phase 1 items
- **Görev / Amaç**: Move exceptions and masking geometry to `contracts/`, allow `PIL` in adapters only, accept ADR 0001, fix upstream table drift so `doctor` reports 0 drift, and advance active phase to Phase 2.
- **Yapılan Değişiklikler**:
  - Moved exception hierarchy and `SV_` registry into `src/stealth_verify/contracts/errors.py` (imports only stdlib + `stealth_verify.contracts.models.Status`); rewrote `src/stealth_verify/core/exceptions.py` as pure re-export keeping `__all__` and code table docstring.
  - Moved `MaskRegion` and `clamp_regions` into `src/stealth_verify/contracts/masking.py` (stdlib only); `src/stealth_verify/core/redaction.py` re-exports both.
  - Removed only `PIL` from `adapters-layer` `forbidden_modules` in `.importlinter`.
  - Updated `src/stealth_verify/contracts/AGENTS.md` file table and `docs/architecture.md` tree.
  - Accepted ADR 0001 (`docs/decisions/0001-dom-read-capability.md`) and updated `dom.read` row and "Read upstream first" table in `src/stealth_verify/adapters/seleniumbase/AGENTS.md` citing SeleniumBase `4.60.4` paths in `.reference/seleniumbase/`:
    - `seleniumbase/core/sb_cdp.py` L192 (`CDPMethods.activate_cdp_mode`), L4052 (`class Chrome(CDPMethods)`)
    - `seleniumbase/core/browser_launcher.py` L152 (`extend_driver`), L244-L302 (`DriverMethods` assignments), L783-L1018 (`sb.cdp` `SimpleNamespace` without `activate_cdp_mode`), L844 (`press_keys`), L873 (`solve_captcha`), L879 (`gui_click_element`), L997 (`save_screenshot`), L1770 (`uc_gui_click_captcha`), L2008 (`uc_gui_handle_captcha`), L6027/L6042 (lambda attachments)
    - `seleniumbase/fixtures/base_case.py` L4587/L4593 (copying lambda wrappers), L5172/L5174 (`self.cdp` and `self.solve_captcha`)
  - Removed `_EXPECTED_REACH_OVERRIDES` from `src/stealth_verify/adapters/seleniumbase/capabilities.py` (leaving `STRATEGY_TABLE` and `tests/compatibility/sb_api_snapshot.json` untouched).
  - Updated `AGENTS.md` active phase line to `**Active phase: Phase 2 — SeleniumBase adapter.**`.
  - Added tests: `tests/unit/contracts/test_errors.py`, re-export identity checks in `tests/unit/core/test_exceptions.py` and `tests/unit/core/test_redaction.py`, and `test_static_report_has_no_drift_on_installed_package` in `tests/unit/adapters/test_doctor_report.py`.
  - Updated `.agents/memory/ledger.md` (`Design Choices (Phase 2)`) and `CHANGELOG.md`.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS (182 passed, 6 import-linter contracts kept, mypy/ruff/sync_agent_config/sync_sb_reference/doctor all green, `drift == []`).

### 🕒 [2026-12-22 12:18] | Konu: Faz 1 - Resolve open Phase 1 items
- **Görev / Amaç**: Settle the exceptions and mask-region boundary so adapters can raise SV_ errors and use MaskRegion without importing core. Accept ADR 0001. Correct the drifted upstream table so doctor reports 0 drift. Make Phase 2 the active phase.
- **Yapılan Değişiklikler**:
  - PASS. Every task and acceptance criterion for Phase 2, step 1 checks out. contracts/errors.py imports only stdlib plus contracts.models.Status, and contracts/masking.py imports only stdlib. core/exceptions.py is now a pure re-export: it keeps the same __all__ and the code-table docstring, and a test checks each object is identical. core/redaction.py re-exports MaskRegion and clamp_regions and keeps strip_query, hash_answer and sanitize_text, with an identity test. .importlinter drops PIL from adapters-layer only; contracts-layer and core-layer still forbid it, and all 6 contracts are kept. ADR 0001 is Accepted. The adapter AGENTS.md dom.read row and the 'Read upstream first' table cite the exact 4.60.4 file paths and line numbers, and there is a new Driver() row. In capabilities.py the _EXPECTED_REACH_OVERRIDES entry is removed and STRATEGY_TABLE rows are unchanged. sb_api_snapshot.json and the contracts snapshot JSON files are unmodified, and the compat test passes. A new test asserts drift == []. The AGENTS.md active-phase line matches exactly. The ledger has a Design Choices (Phase 2) section, CHANGE_HISTORY cites upstream lines, and contracts/AGENTS.md and docs/architecture.md are updated. verify.py exited 0 with 182 tests passing.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/plan.json`
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `.importlinter`
  - `AGENTS.md`
  - `CHANGELOG.md`
  - `CHANGE_HISTORY.md`
  - `docs/PLAN.md`
  - `docs/architecture.md`
  - `docs/decisions/0001-dom-read-capability.md`
  - `src/stealth_verify/adapters/seleniumbase/AGENTS.md`
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `src/stealth_verify/contracts/AGENTS.md`
  - `src/stealth_verify/core/exceptions.py`
  - `src/stealth_verify/core/redaction.py`
  - `tests/unit/adapters/test_doctor_report.py`
  - `tests/unit/core/test_exceptions.py`
  - `tests/unit/core/test_redaction.py`
  - `src/stealth_verify/contracts/errors.py`
  - `src/stealth_verify/contracts/masking.py`
  - `tests/unit/contracts/test_errors.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Adapters must import SV_ errors from stealth_verify.contracts.errors, never from core.exceptions; import-linter forbids the core import.; activate_cdp_mode is NOT on the sb.cdp SimpleNamespace (browser_launcher.py L783-L1018). Use sb.activate_cdp_mode (BaseCase) or the CDPMethods method on sb_cdp.Chrome.; contracts/__init__.py does not export ErrorCodeInfo or MaskRegion. If they are ever added there, they must stay dataclasses so the Pydantic schema snapshot is unaffected.; On Windows, running pytest directly needs PYTHONPATH=src. verify.py handles this.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### [2026-12-22] | Konu: Faz 2 - Session normalizer
- **Görev / Amaç**: Add `src/stealth_verify/adapters/seleniumbase/session.py` for duck-typed session recognition, live `SessionMode` reading, and identity-keyed leak-free per-session locking, with unit tests and fake session builders.
- **Yapılan Değişiklikler**:
  - Created `src/stealth_verify/adapters/seleniumbase/session.py` (stdlib + `stealth_verify.contracts` + `stealth_verify.contracts.errors` only; no `seleniumbase`/`PIL` imports, no module globals):
    - `SessionKind` (`SB_BASECASE`, `DRIVER`, `PURE_CDP`) using `contracts._compat.StrEnum`.
    - `recognize(obj) -> SessionKind | None` using `hasattr`/`callable` only, citing verified SeleniumBase `4.60.4` paths in `.reference/seleniumbase/`:
      - `seleniumbase/fixtures/base_case.py` L4118 (`get_new_driver`), L5148 (`activate_cdp_mode`), L5172 (`self.cdp = self.driver.cdp`)
      - `seleniumbase/plugins/sb_manager.py` L1273 (`sb = BaseCase()`), L1436 (`yield sb`)
      - `seleniumbase/plugins/driver_manager.py` L962/L1022 (`get_driver` / `return driver`)
      - `seleniumbase/core/browser_launcher.py` L283 (`driver.is_uc_mode_active`), L284 (`driver.is_cdp_mode_active`)
      - `seleniumbase/core/sb_driver.py` L371 (`is_uc_mode_active`)
      - `seleniumbase/core/sb_cdp.py` L24-L27 (`CDPMethods.__init__` setting `loop`/`page`/`driver`), L4052-L4089 (`class Chrome(CDPMethods)`)
    - `read_mode(obj, kind) -> SessionMode` using public attributes only (never `_is_using_*`), checking CDP before UC, wrapping every probe in `except Exception` fallback.
    - `SessionLockRegistry` (instance-owned, `id(obj)` keyed, `weakref.ref` with identity-checked cleanup callback, reentrant per thread, raises `TerminalError(code='SV_SESSION_BUSY')` on contention, caller-owned fallback state for non-weakref-able objects).
    - `SessionNormalizer(obj, registry)` (raises `TypeError` on unknown objects, exposes `kind`, live `mode` property, `hold()`, private `_target`; never calls `quit`/`close`/`driver.stop`/`get_new_driver`/`open`/`connect`).
  - Created `tests/unit/adapters/conftest.py` with `FakeDriver`, `FakeBaseCase`, `FakePureCDP`, and `fake_sb(kind, *, methods=..., uc=False, cdp=False)`.
  - Created `tests/unit/adapters/test_session.py` covering shape recognition, rejections, live UC→CDP→WEBDRIVER transitions, probe failure fallback and no `_is_using_*` access, reentrancy, `SV_SESSION_BUSY` via `threading.Event` (no `time.sleep`), release on exception, weakref GC cleanup, equal-`__eq__` distinct locks, non-weakref fallback, and spy lifecycle checks.
  - Updated `.agents/memory/ledger.md` under `Design Choices (Phase 2)`.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS (193 passed in 6.18s; 6 import-linter contracts kept; ruff/format/mypy/sync_agent_config/sync_sb_reference/doctor all green).

### 🕒 [2026-12-22 12:22] | Konu: Faz 2 - Session normalizer
- **Görev / Amaç**: Add `session.py`. It recognizes the four upstream session shapes by duck typing, re-reads `SessionMode` each time it is asked, and provides an identity-keyed, leak-free per-session lock that raises `SV_SESSION_BUSY` on concurrent access. It never opens, closes or restarts the host session.
- **Yapılan Değişiklikler**:
  - Phase 2 step "Session normalizer" passes against the AGENTS.md review rubric. Nothing is broken: no hard boundary is crossed, there are no SeleniumBase or PIL imports, `lint-imports` keeps all 6 contracts, there is no module-level mutable state, no test uses `time.sleep`, no checks were removed, nothing new was added to dependencies or the snapshot, and the code is Python 3.10 safe. `verify.py` exited 0 with 193 tests passing. Every task item is implemented: `SessionKind`, a `recognize` that uses only hasattr/callable, a `read_mode` that re-reads the mode on each access and ignores private attributes, a `SessionLockRegistry` keyed by object identity with weakref cleanup and a caller-owned fallback, a `SessionNormalizer`, the fakes, 11 tests, the ledger section and the `CHANGE_HISTORY.md` entry. One important problem is not a rubric item, so it is listed under warnings: the PURE_CDP recognition rule as written in the plan rejects the real upstream `sb_cdp.Chrome`, because `CDPMethods` defines `execute_script` at sb_cdp.py L1474. Fix it before the Phase 2 gate.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `src/stealth_verify/adapters/seleniumbase/session.py`
  - `tests/unit/adapters/conftest.py`
  - `tests/unit/adapters/test_session.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Real `sb_cdp.CDPMethods` has `execute_script` (L1474) and `activate_cdp_mode` (L192). The current PURE_CDP rule rejects the real Chrome object and must be corrected; `FakePureCDP` should copy those methods.; `_on_dead` takes the non-reentrant `_guard`. GC inside a guarded section can deadlock, so switch to RLock or deferred cleanup.; `tests/unit/adapters/conftest.py` is imported as `.conftest` by test_session.py, and fake builders live there (`fake_sb`, `FakeBaseCase`, `FakeDriver`, `FakePureCDP`).
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### [2026-12-22] | Konu: Faz 3 - Capabilities and patches
- **Görev / Amaç**: Make `STRATEGY_TABLE` in `capabilities.py` the single data-driven source for both live `probe()` and static `doctor` reporting, add call adapters and `require()`, add the `patches.py` convention with its expiry test (no active patches), and append the 7 newly proven upstream rows to `tests/compatibility/sb_api_snapshot.json` without changing any of the 26 existing keys.
- **Snapshot Değişikliği (Rubric #4 — `tests/compatibility/sb_api_snapshot.json`, SeleniumBase `4.60.4`)**:
  - `diff_api_snapshots(old, new)` showed `changed == {}`, `removed == {}`, `version_change == None`, and ONLY these 7 added keys (all 26 pre-existing keys byte-identical):
    - `seleniumbase.core.sb_driver.DriverMethods.click` (`seleniumbase/core/sb_driver.py` L217; `seleniumbase/core/browser_launcher.py` L244 `driver.click = DM.click`)
    - `seleniumbase.core.sb_driver.DriverMethods.find_element` (`seleniumbase/core/sb_driver.py` L24; `seleniumbase/core/browser_launcher.py` L165 `driver.find_element = DM.find_element`)
    - `seleniumbase.core.sb_driver.DriverMethods.get_current_url` (`seleniumbase/core/sb_driver.py` L197; `seleniumbase/core/browser_launcher.py` L300 `driver.get_current_url = DM.get_current_url`)
    - `seleniumbase.core.sb_driver.DriverMethods.get_title` (`seleniumbase/core/sb_driver.py` L209; `seleniumbase/core/browser_launcher.py` L302 `driver.get_title = DM.get_title`)
    - `seleniumbase.core.sb_driver.DriverMethods.press_keys` (`seleniumbase/core/sb_driver.py` L232; `seleniumbase/core/browser_launcher.py` L249 `driver.press_keys = DM.press_keys`)
    - `seleniumbase.core.sb_driver.DriverMethods.type` (`defined_as="update_text"`; `seleniumbase/core/sb_driver.py` L235; `seleniumbase/core/browser_launcher.py` L250 `driver.type = DM.update_text`)
    - `seleniumbase.fixtures.base_case.BaseCase.find_element` (`seleniumbase/fixtures/base_case.py` L10648)
  - Additional upstream citations verified for mode scoping and existing rows:
    - `seleniumbase/core/browser_launcher.py` L6027/L6042 (`driver.uc_gui_click_captcha`/`driver.uc_gui_handle_captcha` lambdas), L830/L844/L845/L873/L879/L997 (`cdp.*` assignments)
    - `seleniumbase/fixtures/base_case.py` L4555/L4587/L4593 (`if undetectable:` copy onto `self`)
- **Yapılan Değişiklikler**:
  - Extended `StrategyRow` in `src/stealth_verify/adapters/seleniumbase/capabilities.py` with `modes`, `path`, `defined_as`, `call`, and `expected_params`; kept 33 unique `(owner, candidate)` rows matching `sb_api_snapshot.json` 1-to-1 and ordered `dom.read` per accepted ADR 0001.
  - Implemented `CALL_ADAPTERS` (`type`, `click`, `screenshot_file`, `screenshot_png`, `dom_html`, `element_html`, `script`, `zero_arg`), `ResolvedStrategy` (with effective `path` and `invoke()`), `probe(target, mode)`, and `require(resolved, cap)` raising `CapabilityMissingError(code='SV_CAP_MISSING')` from `stealth_verify.contracts.errors`.
  - Updated `static_report()` / `EXPECTED_TABLE` / `_ASSIGNMENT_CHECKS` (6 new `extend_driver` checks) to read exclusively from `STRATEGY_TABLE` using `defined_as` for owner/assignment lookup (`doctor --json` emits `drift == []`, 19 methods + 14 `dom_read_candidates`).
  - Re-exported `CALL_ADAPTERS`, `ResolvedStrategy`, `StrategyRow`, `probe`, and `require` from `src/stealth_verify/adapters/seleniumbase/__init__.py`.
  - Created `src/stealth_verify/adapters/seleniumbase/patches.py` (`Patch`, stdlib `version_in_range()`, `ACTIVE_PATCHES = ()`, `apply_patches()`, documented upstream URL / range / expiry convention).
  - Updated strategy chain table in `src/stealth_verify/adapters/seleniumbase/AGENTS.md` as facts only.
  - Added `tests/unit/adapters/test_capabilities.py`, `tests/unit/adapters/test_patches.py`, `tests/compatibility/test_patch_expiry.py` (marked `compat`, no skips), and `test_static_report_includes_every_strategy_table_row` in `tests/unit/adapters/test_doctor_report.py`.
  - Updated `.agents/memory/ledger.md` under `Design Choices (Phase 2)`.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS (224 passed in 6.36s; 6 import-linter contracts kept; ruff/format/mypy/sync_agent_config/sync_sb_reference/doctor all green, `drift == []`).

### 🕒 [2026-12-22 12:29] | Konu: Faz 3 - Capabilities and patches
- **Görev / Amaç**: Turn `capabilities.py` into the single data-driven strategy-chain table that drives both the live `probe()` (per `SessionMode`) and the static `doctor` report, with small call adapters. Set up the `patches.py` convention and its expiry test, with no active patches.
- **Yapılan Değişiklikler**:
  - Phase 3 (Capabilities and patches) passes. `STRATEGY_TABLE` is now the only capability table, and both `probe()` and `static_report()`/`EXPECTED_TABLE` read from it. `test_static_report_includes_every_strategy_table_row` proves every row appears in the report, in order. `probe()` filters rows by `SessionMode`. It uses only `hasattr`/`getattr`, `callable` and `inspect.signature`, drops a capability when no row matches, and accepts `*args`/`**kwargs` callables. `require()` raises `CapabilityMissingError` from `contracts.errors` with code `SV_CAP_MISSING`. I checked every new citation against the v4.60.4 reference and each one matches: `browser_launcher.py` L165/L244/L249/L250/L300/L302/L6027/L6042, `sb_driver.py` L24 (`find_element(by=None, value=None)`) and `base_case.py` L4555/L4587/L4593. The snapshot has 33 keys: the 26 old ones plus 7 new ones, each listed with its upstream file and line in `CHANGE_HISTORY.md`. The visible diff hunks are additions only. The diff text was truncated, so I could not see the last part of it. `patches.py` uses only the standard library, keeps `ACTIVE_PATCHES == ()`, documents the convention and does not touch SeleniumBase private APIs. `test_patch_expiry.py` is marked `compat` and runs without skips. `pyproject.toml` and `uv.lock` are unchanged. `verify.py` exits 0 with 224 tests passing and `drift == []`.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `src/stealth_verify/adapters/seleniumbase/AGENTS.md`
  - `src/stealth_verify/adapters/seleniumbase/__init__.py`
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `tests/compatibility/sb_api_snapshot.json`
  - `tests/unit/adapters/test_doctor_report.py`
  - `src/stealth_verify/adapters/seleniumbase/patches.py`
  - `tests/compatibility/test_patch_expiry.py`
  - `tests/unit/adapters/test_capabilities.py`
  - `tests/unit/adapters/test_patches.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `test_snapshot_diff.py` requires the snapshot method count to equal the report's methods plus `dom_read_candidates`. Adding a row with a duplicate `(owner, candidate)` breaks it.; On a Driver, `probe()` resolves BaseCase-owned rows first wherever the paths overlap, so `row.owner` can be wrong.; WebDriver's own `save_screenshot(filename)` is rejected on purpose by the `('name', 'folder', 'selector')` parameter check. Driver screenshots fall back to `DM.find_element(by, value)` plus `screenshot_as_png`.; Runtime-assigned rows need an `_ASSIGNMENT_CHECKS` entry keyed by `(owner, defined_as or candidate)`.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### [2026-12-22] | Konu: Faz 4 - SeleniumBaseAdapter and StealthVerifier seam
- **Görev / Amaç**: Implement `SeleniumBaseAdapter` (the `BrowserAdapter`) on top of `SessionNormalizer` and `probe()`/`require()`, adapter-local HTML/text sanitization, lazy-PIL pixel masking, a policy-gated/audited UC→CDP switch, and lazy raw-session wrapping in `StealthVerifier.verify()`.
- **Okunan Upstream Referans Dosyaları (`.reference/seleniumbase/`, `v4.60.4`)**:
  - `seleniumbase/fixtures/base_case.py` (`activate_cdp_mode` L5148, `save_screenshot` L4624)
  - `seleniumbase/core/browser_launcher.py` (`uc_activate_cdp_mode` L1033, attached onto UC `driver` at L5996, aliased to `driver.activate_cdp_mode` at L6001)
  - `seleniumbase/core/sb_cdp.py` (`save_screenshot` L3895)
- **Yapılan Değişiklikler**:
  - Created `src/stealth_verify/adapters/seleniumbase/_sanitize.py` (stdlib + `contracts` only): `sanitize_text(text, max_len)` (duplicates `core.redaction.sanitize_text` per layer rule), `hostname_of(url)`, and `parse_html_snapshot(html, dom_max_len=...)` using an `html.parser.HTMLParser` subclass that extracts visible text, `<input>`, `<label for>`, and `<iframe>` (hostname only) while ignoring every `value` attribute.
  - Created `src/stealth_verify/adapters/seleniumbase/adapter.py`: `SeleniumBaseAdapter` (name-mangled `__session`/`__normalizer`, `repr` showing kind/mode only, `sb_version` via `importlib.metadata.version`, re-read `mode`, `hold()` on every method, `snapshot()` using `dom.read` metadata rows + `probe`/`require`, `crop()` with `tempfile.TemporaryDirectory` cleanup or `screenshot_as_png` fallback, `type_text`/`click`/`run` with `SV_CAP_MISSING`, policy-gated `switch_to_cdp()` raising `SV_POLICY_MODE_SWITCH` when disallowed and emitting URL-free `mode_switch` event when allowed) plus lazy-PIL `mask_image_regions(png_bytes, regions)` (clamped inclusive black rectangles).
  - Re-exported `DEFAULT_DOM_MAX_LEN`, `SeleniumBaseAdapter`, and `mask_image_regions` from `src/stealth_verify/adapters/seleniumbase/__init__.py`.
  - Updated `src/stealth_verify/verifier.py`: renamed first `verify()` parameter to `session`, added `_session_locks` slot created via function-local import of `session.SessionLockRegistry`, passed `BrowserAdapter` through unchanged, raised `TypeError` without audit for unrecognized objects, and lazily wrapped recognized raw sessions in `SeleniumBaseAdapter` with a structured `stealth_verify.audit` event logger.
  - Extended `tests/unit/test_lazy_imports.py` (keeping original test intact) and `tests/unit/test_verifier.py`; added `tests/unit/adapters/test_sanitize.py` and `tests/unit/adapters/test_adapter.py`.
  - Updated `CHANGELOG.md` (`Public API`) and `.agents/memory/ledger.md` (`Design Choices (Phase 2)`).
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS (239 passed in 8.03s; 6 import-linter contracts kept; ruff check/format, mypy, sync_agent_config, sync_sb_reference, doctor --json all green).

### 🕒 [2026-12-22 12:34] | Konu: Faz 4 - SeleniumBaseAdapter and StealthVerifier seam
- **Görev / Amaç**: Implement `SeleniumBaseAdapter` (the `BrowserAdapter`) on top of the session normalizer and the capability probe, with lazy-PIL pixel masking and a policy-gated, audited UC→CDP switch. Wire `StealthVerifier.verify` to accept a raw SeleniumBase session without adding eager heavy imports.
- **Yapılan Değişiklikler**:
  - Phase 4 (SeleniumBaseAdapter and StealthVerifier seam) meets every acceptance criterion. `SeleniumBaseAdapter` implements every `BrowserAdapter` member. The raw session is stored only in the name-mangled `__session`, and `__repr__` shows kind and mode only. adapter.py and _sanitize.py import only stdlib, contracts and sibling adapter modules, with PIL imported inside `mask_image_regions` only, and lint-imports kept all 6 contracts. `PageSnapshot.url` goes through the contracts validator that strips query, fragment and userinfo, and nothing logs URLs, HTML or input values. The `value` attribute is dropped in the parser. `switch_to_cdp()` is explicit and policy-gated, and raises `SV_POLICY_MODE_SWITCH`, which is already in `ERROR_CODES`. When allowed, it calls `activate_cdp_mode()` on SB/BaseCase or `uc_activate_cdp_mode()` on Driver. I checked the Driver call against upstream `browser_launcher.py` L1033 and L5996-6001: it is a lambda taking `*args, **kwargs`, and is called with no URL. The emitted event carries no URL. `screenshot_file` calls go through `_call_screenshot_file(fn, selector, folder, name)`, which matches how `crop()` invokes it, inside a `TemporaryDirectory`. `Policy.allow_mode_switch` exists (`models.py` L403). The verifier keeps `BrowserAdapter` passthrough and the `TypeError` without audit, and wraps raw sessions through function-local imports. The new lazy-import test is additive and the original test is kept. `verify.py` exited 0 with 239 tests passed. I found no hard-boundary violation, no new dependency and no weakened check.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGELOG.md`
  - `CHANGE_HISTORY.md`
  - `src/stealth_verify/adapters/seleniumbase/__init__.py`
  - `src/stealth_verify/verifier.py`
  - `tests/unit/test_lazy_imports.py`
  - `tests/unit/test_verifier.py`
  - `src/stealth_verify/adapters/seleniumbase/_sanitize.py`
  - `src/stealth_verify/adapters/seleniumbase/adapter.py`
  - `tests/unit/adapters/test_adapter.py`
  - `tests/unit/adapters/test_sanitize.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `mask_image_regions` draws inclusive rectangles `(x, y, x+w-1, y+h-1)` and converts non-RGB/RGBA images to RGB.; `crop()` on `screenshot_file` strategies invokes `(selector, tmpdir, 'crop.png')`, which `_call_screenshot_file` maps to `save_screenshot(name, folder=, selector=)`.; A malformed URL from the session can make the `PageSnapshot` validation raise. Not handled yet.; The verifier tests import fakes from tests/unit/adapters/conftest.py through a relative import.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### 🕒 [2026-12-22] | Konu: Faz 5 — Fixture pages, E2E, runtime contract tests, and CI
- **Görev / Amaç**: Adaptörü dört gerçek headless SeleniumBase oturum tipi (`SB()`, `BaseCase`, `Driver()`, `sb_cdp.Chrome()`) için tamamen sentetik yerel fixture sayfalarıyla doğrulamak, canlı `probe()` sonuçlarını `static_report()` ile karşılaştırmak ve CI'da yeni üçüncü parti action eklemeden sürücü ön indirmesini etkinleştirmek.
- **Okunan Upstream Referans Dosyaları (`.reference/seleniumbase/`, `v4.60.4`)**:
  - `seleniumbase/plugins/sb_manager.py` (`SB` L33, `sb_config` atamaları L1185-L1220, `sb.undetectable` L1318)
  - `seleniumbase/plugins/driver_manager.py` (`Driver` L67-L130)
  - `seleniumbase/core/sb_cdp.py` (`activate_cdp_mode` L192, `click` L939, `press_keys` L1350, `type` L1361, `execute_script` L1474, `get_title` L1714, `get_current_url` L1729, `get_page_source` L1744, `quit` L2480, `solve_captcha` L2742, `save_screenshot` L3895, `Chrome` L4052-L4089)
  - `seleniumbase/fixtures/base_case.py` (`open()` UC→CDP otomatik geçişi L235-L247, `self.cdp = new_driver.cdp` L4557, `self.cdp = self.driver.cdp` L5172, `setUp()` `self.headless = sb_config.headless` L15857, `self.undetectable = sb_config.undetectable` L15929, `self.binary_location = sb_config.binary_location` L15956)
  - `seleniumbase/plugins/pytest_plugin.py` (`sb_config.headless = config.getoption("headless")` L1732)
  - `seleniumbase/core/browser_launcher.py` (`is_uc_mode_active`/`is_cdp_mode_active` L283-L284, `uc_activate_cdp_mode` L622/L1033/L5996-L6001, `driver.cdp` L1018/L5965, `driver._is_using_cdp` L1023/L5967, headless `--headless=new` L5234-L5256, `make_uc_driver_from_chromedriver` L5298-L5355/L5516-L5528)
  - `seleniumbase/core/sb_driver.py` (`DriverMethods.find_element` L24-L32, `is_uc_mode_active` L371, `is_cdp_mode_active` L378)
  - `seleniumbase/console_scripts/sb_install.py` (`chromedriver`/`uc_driver` L9, L423-L424, L1170-L1257)
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/adapters/seleniumbase/session.py`: `PURE_CDP` tanıma kuralı `not hasattr(obj, "execute_script")` yerine `not hasattr(obj, "is_cdp_mode_active")` olarak düzeltildi (gerçek `sb_cdp.CDPMethods` L1474'te `execute_script`, L192'de `activate_cdp_mode` içerir). `tests/unit/adapters/conftest.py` (`FakePureCDP`) ve `tests/unit/adapters/test_session.py` güncellendi.
  - `tests/fixtures/generate.py` (deterministik `random.Random(2026)`, yalnızca geometrik kareler, fontsuz, `--case` CLI), `tests/fixtures/pages/adapter/` (`form_image`, `no_challenge`, `iframe`, `redirect`; sıfır harici `http` referansı) ve `tests/fixtures/server.py` (`127.0.0.1:0` `ThreadingHTTPServer`, `POST /submit`, `?fail=1`, `/redirect` → `http://localhost:<port>/adapter/no_challenge/index.html`) oluşturuldu.
  - `tests/unit/test_fixtures_deterministic.py` ve `tests/unit/test_fixture_server.py` eklendi.
  - `tests/e2e/` (`__init__.py`, `conftest.py`, `test_sb_context.py`, `test_basecase.py`, `test_driver.py`, `test_pure_cdp.py`) oluşturuldu; tümü headless çalışır, `time.sleep` içermez, `tests/conftest.py` socket guard'ını korur, `sb_config` sızıntısını önler ve adaptörün oturumu kapatmadığını doğrular.
  - `tests/compatibility/conftest.py` ve `tests/compatibility/test_runtime_probe.py` (`compat` marker) eklendi; dört canlı headless oturum tipinde `probe()` çıktıları `static_report()` ile birebir doğrulandı.
  - `.github/workflows/ci.yml`: mevcut 3 SHA-40 sabitli action ve `permissions: contents: read` korunarak `Run verification checks` öncesinde `sbase get chromedriver` ve `sbase get uc_driver` ön indirme adımı eklendi (`continue-on-error` ve `pull_request_target` yok).
  - `.agents/memory/ledger.md`: `Design Choices (Phase 2)` altına runtime ölçümleri, `sb.open()` UC→CDP davranışı, `sb_config` sızıntısı ve oturum başına headless stratejileri eklendi.
- **Değiştirilen Dosyalar**:
  - `src/stealth_verify/adapters/seleniumbase/session.py`
  - `tests/unit/adapters/conftest.py`
  - `tests/unit/adapters/test_session.py`
  - `tests/fixtures/generate.py`
  - `tests/fixtures/server.py`
  - `tests/fixtures/pages/adapter/form_image/index.html`
  - `tests/fixtures/pages/adapter/form_image/challenge.png`
  - `tests/fixtures/pages/adapter/form_image/meta.json`
  - `tests/fixtures/pages/adapter/no_challenge/index.html`
  - `tests/fixtures/pages/adapter/no_challenge/meta.json`
  - `tests/fixtures/pages/adapter/iframe/index.html`
  - `tests/fixtures/pages/adapter/iframe/frame.html`
  - `tests/fixtures/pages/adapter/iframe/meta.json`
  - `tests/fixtures/pages/adapter/redirect/meta.json`
  - `tests/unit/test_fixtures_deterministic.py`
  - `tests/unit/test_fixture_server.py`
  - `tests/e2e/__init__.py`
  - `tests/e2e/conftest.py`
  - `tests/e2e/test_sb_context.py`
  - `tests/e2e/test_basecase.py`
  - `tests/e2e/test_driver.py`
  - `tests/e2e/test_pure_cdp.py`
  - `tests/compatibility/conftest.py`
  - `tests/compatibility/test_runtime_probe.py`
  - `.github/workflows/ci.yml`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `tests/compatibility/sb_api_snapshot.json`, `scripts/verify.py`, `pyproject.toml`, `uv.lock`, `.importlinter` ve `AGENTS.md` değiştirilmedi; `tests/__init__.py` oluşturulmadı.
  - `actionlint` yerelde kurulu olmadığından `.github/workflows/ci.yml` SHA-40 ve politika kontrolleri Python ile doğrulandı; ilk GitHub Actions koşusu gerçek Linux/CI sözdizimi ve sürücü indirme doğrulaması olacaktır.
  - Windows'ta `ThreadingHTTPServer` kapanırken Chrome keep-alive bağlantısı kesilirse stderr'de zararsız `ConnectionResetError` görülebilir; test sonucunu etkilemez.
- **Doğrulama / Test**:
  - `ci.yml` SHA-40 / politika kontrolü -> PASS (`actions/checkout`, `astral-sh/setup-uv`, `actions/upload-artifact` değişmedi)
  - `tests/fixtures/pages` `http` taraması ve `tests/` `time.sleep` taraması -> PASS (eşleşme yok)
  - `uv run python scripts/verify.py` -> PASS (8/8 kontrol yeşil, 6/6 import sözleşmesi korundu, **249 passed in 106.17s**, toplam **116.67s**, `doctor --json` geçerli)

### 🕒 [2026-12-22 12:55] | Konu: Faz 5 - Fixture pages, E2E, runtime contract tests, and CI
- **Görev / Amaç**: Prove the adapter against real headless SeleniumBase for all four session types (`SB()`, `BaseCase`, `Driver()`, `sb_cdp.Chrome()`), using only synthetic local pages. Compare live `probe()` results to the static `doctor` report. Make CI able to run these tests with no new third-party actions.
- **Yapılan Değişiklikler**:
  - Phase 5 (Fixture pages, E2E, runtime contract tests, CI) meets the rubric and acceptance criteria. There are four synthetic, self-contained fixture pages and a test checks they contain no 'http' references. challenge.png is generated without fonts from random.Random(2026) and a test checks it regenerates byte-identically. The server binds only to 127.0.0.1:0, and /redirect sends a 302 to localhost on the same port. The tests/conftest.py socket guard is unchanged and still active, and it allows both loopback hosts. The E2E modules are marked `e2e`; tests/compatibility/test_runtime_probe.py is marked `compat`. Both markers are registered under --strict-markers, and addopts is unchanged. There is no time.sleep (wait_until uses Event.wait), no retries and no skips. verify.py is unchanged. ci.yml adds only a `run:` step (`sbase get chromedriver` and `sbase get uc_driver`, both supported by sb_install.py L9/L380/L1180). It keeps all three SHA-pinned actions and `permissions: contents: read`, with no continue-on-error and no pull_request_target. The PURE_CDP recognition fix in session.py checks for a missing `is_cdp_mode_active`. That matches upstream: sb_cdp.py defines execute_script (L1474) and activate_cdp_mode (L192), but not is_cdp_mode_active or get_new_driver. The unit tests and FakePureCDP were updated to match. The cited upstream lines are correct: pytest_plugin.py L1732 and base_case.py L15857. verify.py exits 0 locally with 249 tests passing and about 117s total.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `.github/workflows/ci.yml`
  - `CHANGE_HISTORY.md`
  - `src/stealth_verify/adapters/seleniumbase/session.py`
  - `tests/unit/adapters/conftest.py`
  - `tests/unit/adapters/test_session.py`
  - `tests/compatibility/conftest.py`
  - `tests/compatibility/test_runtime_probe.py`
  - `tests/e2e/`
  - `tests/fixtures/`
  - `tests/unit/test_fixture_server.py`
  - `tests/unit/test_fixtures_deterministic.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - In SB 4.60.4, BaseCase.open(url) in UC mode switches to CDP automatically (base_case.py L235-L247). Use sb.driver.get(url) to stay in UC.; SB(uc=True) and sb_cdp.Chrome() change the module-global seleniumbase.config and do not restore it (sb_manager.py L1185-L1220). Tests must snapshot and restore sb_config.__dict__, or later BaseCase tests see UC mode and binary_location='_chrome_'.; tests/e2e/__init__.py is required so tests/e2e/conftest.py does not shadow the root tests/conftest.py. Never add tests/__init__.py.; The full verify.py run takes about 117s locally on Windows; CI timeout-minutes is still 20.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)



### 🕒 [2026-12-22] | Konu: Phase 3 Faz 1 — GeminiVisionProvider (`providers/gemini_vision.py`)
- **Görev / Amaç**: `VisionRequest.attempt` alanını geriye dönük uyumlu şekilde eklemek ve `google.genai`, `PIL`, `httpx` bağımlılıklarını yalnızca fonksiyon içinde (lazy) import eden, sıkı JSON şema/alan doğrulamalı `GeminiVisionProvider` sınıfını birim testleriyle uygulamak.
- **Okunan Kurulu `google-genai` Kaynakları (`2.33.0`, `.venv/lib/site-packages/google/genai/`)**:
  - `types.py`: `Part.from_bytes` (`L2512`), `HttpOptions` (`L2712`, `timeout: Optional[int]` ms `L2730`), `GenerateContentConfig` (`L6545`: `system_instruction` `L6559`, `temperature` `L6566`, `response_mime_type` `L6639`, `response_schema` `L6649`, `response_json_schema` `L6662`), `GenerateContentResponse.text` (`L8754`, `L8867`).
  - `errors.py`: `APIError` (`L56`, `code: int` `L58`), `ClientError(APIError)` (`L308`), `ServerError(APIError)` (`L313`).
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/contracts/models.py`: `VisionRequest` üzerine opsiyonel `attempt: int = Field(default=1, ge=1, ...)` eklendi (`frozen=True`, `extra="forbid"` korundu).
  - `tests/unit/contracts/snapshots/model_schemas.json`: yalnızca yeni opsiyonel `attempt` özelliği eklendi (`required: ["image", "mime"]` değişmedi).
  - `tests/unit/contracts/test_models.py`: `attempt` varsayılan `1`, `0` reddi ve JSON round-trip testleri eklendi.
  - `src/stealth_verify/providers/gemini_vision.py` ve `src/stealth_verify/providers/__init__.py`: modül düzeyinde ağır import olmadan `GeminiVisionProvider`, `SYSTEM_INSTRUCTION`, `sanitize_context`, `build_response_schema`, `build_prompt`, `prompt_sha256` eklendi. `response_json_schema` kullanıldı (`additionalProperties: false` desteği).
  - `tests/unit/providers/__init__.py` ve `tests/unit/providers/test_gemini_vision.py`: mock istemciyle sıfır-ağ birim testleri (yapılandırma hataları, anahtar gizleme, sabit system instruction, şema/prompt/hash determinizmi, LANCZOS downscale + mod dönüşümleri, model seçimi ve LRU önbellek, sıkı parsing ve alan doğrulama, 429/5xx/timeout vs 4xx hata eşlemesi, `threading.local` iş parçacığı başına ayrı istemci, `caplog` sızıntı kontrolü).
  - `tests/unit/test_lazy_imports.py`: `GeminiVisionProvider` import + kurulumunda `google`, `google.genai`, `PIL`, `httpx`, `seleniumbase` yüklenmediğini doğrulayan subprocess testi eklendi.
  - `CHANGELOG.md` (`### Public API`) ve `.agents/memory/ledger.md` (`Design Choices (Phase 3)`) güncellendi.
- **Değiştirilen Dosyalar**:
  - `src/stealth_verify/contracts/models.py`
  - `src/stealth_verify/providers/gemini_vision.py`
  - `src/stealth_verify/providers/__init__.py`
  - `tests/unit/contracts/snapshots/model_schemas.json`
  - `tests/unit/contracts/test_models.py`
  - `tests/unit/providers/__init__.py`
  - `tests/unit/providers/test_gemini_vision.py`
  - `tests/unit/test_lazy_imports.py`
  - `CHANGELOG.md`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Yeni bağımlılık eklenmedi, `tests/live/` çalıştırılmadı, `sb_api_snapshot.json`, `.importlinter` ve `.github/workflows/ci.yml` değiştirilmedi.
  - `providers/gemini_vision.py` içindeki `_sanitize_text` `core/redaction.py` ile kasıtlı olarak ayrı tutulmuştur (katman kuralı: `providers` -> `core` yasak).
- **Doğrulama / Test**:
  - `uv run python scripts/verify.py` -> PASS (8/8 checks green, `mypy src` clean on 30 files, 6/6 `import-linter` contracts kept, 317 passed in 110.03s, `doctor --json` OK)

### 🕒 [2026-12-22 13:45] | Konu: Faz 1 - GeminiVisionProvider (providers/gemini_vision.py)
- **Görev / Amaç**: Implement the only external-AI module: a hardened, lazily-importing Gemini Vision provider that implements the VisionProvider protocol, plus an additive VisionRequest.attempt field so the provider can switch to the fallback model on attempt >= 2. All of it is unit-tested against a mocked client with zero network.
- **Yapılan Değişiklikler**:
  - Phase 3, step 1 (GeminiVisionProvider plus the additive VisionRequest.attempt field) meets all acceptance criteria.
- **Lazy imports:** google.genai, PIL and httpx are imported only inside functions (_client, _call, _downscale, _classify_call_error). providers/__init__.py stays light, and the new subprocess lazy-import test asserts that google, google.genai, PIL and httpx stay unloaded after import and construction.
- **No hard-coded model names:** a grep of src/ finds no model-name literals. Model names come from the constructor or from from_settings.
- **No key leaks:** the key does not appear in repr/str, exception messages (all mapped errors use `raise ... from None`, and tests assert `__cause__` is None) or caplog output.
- **Strict parsing:** extra or missing fields, wrong types, low confidence, max_length or pattern violations and refused=True all raise RetryableError(SV_VISION_LOW_CONFIDENCE). No partial answers are returned, and failed responses are not cached.
- **Error mapping:** timeouts, 429 and 5xx map to SV_VISION_UPSTREAM. 400, 401, 403 and 404 map to SV_VISION_REQUEST. An empty key or primary model maps to SV_CONFIG_INVALID, and the message names the setting.
- **Fallback and cache:** fallback is used when attempt >= 2. The cache key includes the resolved model, and a test confirms that a fallback attempt misses the primary model's cache entry.
- **Schema snapshot:** the change only adds the optional `attempt` property (default 1, minimum 1).
- **Other checks:** threading.local gives each thread its own client (tested with a Barrier). CHANGE_HISTORY cites the google-genai 2.33.0 source paths that were read. verify.py exits 0: 317 tests passed and all 6 import-linter contracts are kept.
- **Hard boundaries and scope:** no live calls, no new dependencies, no rubric violations.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/plan.json`
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGELOG.md`
  - `CHANGE_HISTORY.md`
  - `docs/PLAN.md`
  - `src/stealth_verify/contracts/models.py`
  - `src/stealth_verify/providers/__init__.py`
  - `tests/unit/contracts/snapshots/model_schemas.json`
  - `tests/unit/contracts/test_models.py`
  - `tests/unit/test_lazy_imports.py`
  - `src/stealth_verify/providers/gemini_vision.py`
  - `tests/unit/providers/`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Constructing GeminiVisionProvider calls api_key.get_secret_value() to validate it is non-empty, but never stores or logs the plain value.; from_settings duck-types `settings` (gemini_api_key, vision_model_primary, vision_model_fallback); it does not import stealth_verify.config.; Duplicate field_id values in expected_fields raise TerminalError(SV_VISION_REQUEST). An uncompilable pattern also raises SV_VISION_REQUEST, before any client call.; Tests in tests/unit/providers import httpx, google.genai.errors and PIL at module level. That is allowed in tests, but these imports must never move into src modules at import time.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22] | Konu: Phase 3 Faz 2 — TurnstilePlugin (`plugins/turnstile.py`)
- **Görev / Amaç**: Sanitize edilmiş `PageSnapshot` üzerinden deterministik Turnstile tespiti yapan, çözümü yalnızca SeleniumBase yetenek zincirine (`captcha.auto` → `captcha.gui_click` → `captcha.gui_keyboard`) delege eden ve temizliği yeni snapshot'tan doğrulayan `TurnstilePlugin` sınıfını birim testleriyle eklemek.
- **Okunan Upstream Referans Dosyaları (`.reference/seleniumbase/`, `v4.60.4`, yalnızca okuma)**:
  - `seleniumbase/core/sb_cdp.py` (`_on_a_cf_turnstile_page` L2496-L2512)
  - `seleniumbase/core/browser_launcher.py` (`_on_a_cf_turnstile_page` L1353-L1367)
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/plugins/turnstile.py`: yalnızca `stealth_verify.contracts` (ve `stealth_verify.contracts.errors.CapabilityMissingError`) import eden `TurnstilePlugin(BasePlugin)` eklendi (`name="turnstile"`, `challenge_type=ChallengeType.TURNSTILE`, `priority=100`, `requires=frozenset()`, `sends_to_external_ai=False`, `SOLVE_CHAIN`). `detect()` saf ve deterministiktir (hint öncelikli); `solve()` ilk mevcut yeteneği tek sefer `adapter.run(cap)` ile çağırır veya `SV_CAP_MISSING` fırlatır; `verify()` hint'i yok sayıp hem sezgisel işaretçilerin hem de `det.iframe_selector`/`det.inputs` seçicilerinin gittiğini ve başlığın interstitial olmadığını doğrular.
  - `tests/unit/plugins/__init__.py` ve `tests/unit/plugins/test_turnstile.py`: pozitif/negatif tespit (lookalike dahil), hint önceliği, determinizm, yetenek sırası, `SV_CAP_MISSING`, temizlik/kalıcılık doğrulaması ve varsayılan `Policy()` ile orchestrator düzeyinde `BLOCKED` testleri eklendi.
  - `.agents/memory/ledger.md`: `Design Choices (Phase 3)` altına `requires=frozenset()` + `solve()` içi yetenek seçimi ve `_sanitize.py` nedeniyle yalnızca snapshot'ta görünür işaretçilerin kontrol edildiği kaydedildi.
- **Değiştirilen Dosyalar**:
  - `src/stealth_verify/plugins/turnstile.py`
  - `tests/unit/plugins/__init__.py`
  - `tests/unit/plugins/test_turnstile.py`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Yeni bağımlılık eklenmedi; `sb_api_snapshot.json`, `.importlinter`, `.github/workflows/ci.yml` ve `scripts/verify.py` değiştirilmedi; canlı Gemini veya gerçek site çağrısı yapılmadı.
  - `_sanitize.py` `class` ve `value` özniteliklerini yakalamadığı için token alanı değeri değil yalnızca seçicinin/işaretçilerin kaybolması doğrulanmaktadır.
- **Doğrulama / Test**:
  - `uv run python scripts/verify.py` -> PASS (8/8 checks green, `mypy src` clean on 31 files, 6/6 `import-linter` contracts kept, 347 passed in 109.75s, `doctor --json` OK)

### 🕒 [2026-12-22 13:52] | Konu: Faz 2 - TurnstilePlugin (plugins/turnstile.py)
- **Görev / Amaç**: Add a deterministic Turnstile plugin that detects Turnstile markers from the sanitized snapshot, delegates solving to SeleniumBase capabilities only (CDP captcha.auto, or UC gui_click/gui_keyboard), and verifies clearance from the fresh snapshot.
- **Yapılan Değişiklikler**:
  - TurnstilePlugin meets every acceptance criterion for this step. `plugins/turnstile.py` imports only `stealth_verify.contracts` and `stealth_verify.contracts.errors`, and lint-imports kept all 6 contracts. `detect()` is pure and deterministic. A hint with a challenge type takes precedence: TURNSTILE gives confidence 1.0 and any other type returns None. Otherwise it checks, in order: iframe on the exact domain or a dot-separated subdomain (0.95), token input (0.9), interstitial title (0.6). Lookalike domains are rejected and tested. `solve()` reads `capabilities()` once, walks SOLVE_CHAIN in the required order and calls `adapter.run()` exactly once. With no captcha capability it raises `CapabilityMissingError(code="SV_CAP_MISSING")`, which `contracts/errors.py` maps to UNSUPPORTED. `verify()` ignores the hint and returns True only when every heuristic marker and every tracked iframe or input selector is gone and the title is not an interstitial. Both outcomes are tested. Orchestrator tests with the default `Policy()` show BLOCKED with SV_POLICY_DOMAIN, and with an allowed domain but no plugin flag BLOCKED with SV_POLICY_PLUGIN. In both cases `solve` is never called and `adapter.ran` is empty. The plugin has no loop, sleep, retry, JS injection or stealth code. No new dependencies; the snapshot, `verify.py` and the importlinter config are unchanged. `verify.py` exited 0 with 347 tests passing.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `src/stealth_verify/plugins/turnstile.py`
  - `tests/unit/plugins/`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - CapabilityMissingError has default_code SV_CAP_MISSING, which maps to Status.UNSUPPORTED.; Tests import fakes via `from conftest import FakeBrowserAdapter, FakeClock, FakeSleep, make_snapshot`; FakeBrowserAdapter.ran records run() calls.; The orchestrator takes a fresh adapter.snapshot() before verify (orchestrator.py:293), and plugins read it from ctx.snapshot.; Plugins must not write retry loops. Raise RetryableError, and the orchestrator handles retries.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### 🕒 [2026-12-22] | Konu: Faz 3 — VisualQAPlugin (plugins/visual_qa.py)
- **Görev / Amaç**: Add a deterministic `VisualQAPlugin` that crops only the challenge element, sends sanitized form context to the injected `VisionProvider`, formats/types answers through SeleniumBase capabilities, submits once, and verifies clearance from the fresh snapshot.
- **Yapılan Değişiklikler**:
  - `src/stealth_verify/plugins/_text.py`: stdlib-only `sanitize_context(text: str | None) -> str | None` eklendi (Unicode `Cc`/`Cf` temizleme, boşluk sıkıştırma, 200 karakter sınırı, `None`/boş dönüş).
  - `src/stealth_verify/plugins/visual_qa.py`: yalnızca `stealth_verify.contracts`, `stealth_verify.contracts.errors` ve `_text` import eden `VisualQAPlugin(BasePlugin)` eklendi (`name="visual_qa"`, `challenge_type=VISUAL_QA`, `priority=50`, `requires={SCREENSHOT_ELEMENT, TYPE_HUMAN, CLICK_PLAIN}`, `sends_to_external_ai=True`). `detect()` hint ve İngilizce/Türkçe sezgisel yollarını destekler; `solve()` `ctx.vision` ve seçici kontrolleri, `crop`, yalnızca `det.inputs` etiketlerinden bağlam, `attempt=ctx.attempt`, `refused`/eksik alan -> `SV_VISION_LOW_CONFIDENCE`, `answer_format` biçimlendirme (`SV_CONFIG_INVALID`), tek `click(submit_selector)` uygular; `verify()` izlenen tüm girişlerin kaybolduğunu doğrular.
  - `tests/unit/plugins/test_visual_qa.py`: hint eşleşme/eşleşmeme/yanlış tip, TR/EN sezgisel tespit, negatif düz form, determinizm, `sanitize_context`, mutlu yol + log/istek sızıntı kontrolü, `ctx.hint` seçici fallback, eksik vision/seçici (`SV_CONFIG_INVALID`), `refused`/eksik alan (`SV_VISION_LOW_CONFIDENCE`), `answer_format` (geçerli/hatalı), `verify()` True/False/boş ve orchestrator `SV_POLICY_EXTERNAL_AI` + `vision_calls` sayım testleri eklendi.
  - `.agents/memory/ledger.md`: `Design Choices (Phase 3)` altına seçici hint gereksinimi, `answer_format` davranışı, `attempt` iletimi, `verify()` kuralı ve hint'siz `PageSnapshot.images`/`buttons` açık sorusu kaydedildi.
- **Değiştirilen Dosyalar**:
  - `src/stealth_verify/plugins/_text.py`
  - `src/stealth_verify/plugins/visual_qa.py`
  - `tests/unit/plugins/test_visual_qa.py`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Yeni bağımlılık eklenmedi; `sb_api_snapshot.json`, `.importlinter`, `.github/workflows/ci.yml`, `scripts/verify.py` ve `plugins/__init__.py` değiştirilmedi; canlı Gemini veya gerçek site çağrısı yapılmadı.
  - `PageSnapshot` içinde `img`/`canvas`/`button` metaverisi bulunmadığından hint'siz `VisualQAPlugin` çözümü henüz seçici eşleştiremez (`SV_CONFIG_INVALID` ile `ChallengeHint` ister).
- **Doğrulama / Test**:
  - `uv run python scripts/verify.py` -> PASS (8/8 checks green, `mypy src` clean on 33 files, 6/6 `import-linter` contracts kept, 375 passed in 110.17s, `doctor --json` OK). Türkçe `İ` casefold birleşik nokta (`i\u0307` -> `i`) düzeltmesi ilk test koşusunun yakaladığı `GÜVENLİK` eşleşme hatasını giderdi.

### 🕒 [2026-12-22 14:02] | Konu: Faz 3 - VisualQAPlugin (plugins/visual_qa.py)
- **Görev / Amaç**: Add a deterministic Visual Q&A plugin that crops only the challenge element, sends sanitized form context to the injected VisionProvider, types the formatted answer through SB capabilities, submits, and verifies the form advanced.
- **Yapılan Değişiklikler**:
  - VisualQAPlugin and plugins/_text.py meet every task and acceptance criterion for this step. Both modules import only stealth_verify.contracts (and errors), _text and stdlib, and lint-imports kept all 6 contracts. Detection works through the hint path (matching by selector or '#field_id'; no match or another challenge_type returns None) and through the EN/TR keyword heuristic at confidence 0.6, with a docstring and ledger note on the PageSnapshot img/button gap. solve() raises SV_CONFIG_INVALID for a missing vision provider or a missing image/submit selector (det or ctx.hint) and crops only image_selector. context_text is built only from the sanitized placeholder, aria_label and label_text of det.inputs. attempt is propagated. A refused response or a missing field raises SV_VISION_LOW_CONFIDENCE. answer_format errors raise SV_CONFIG_INVALID, and every answer is formatted before anything is typed. type_text runs per field and click runs once on submit. There is no sleep, no retry and no logging. verify() needs concrete evidence (the tracked inputs are gone, and an empty det.inputs gives False). The checked contract types match: SolveContext.answer_format is str|None, VisionRequest.attempt has ge=1 and context_text is capped at 200, and the orchestrator passes vision only when sends_to_external_ai is set. The tests cover the hint, heuristic, negative, determinism, happy path (URL, dom_summary, values and image bytes asserted absent from the request and logs), sanitization, error codes, answer_format, verify True/False, and the orchestrator in both states (BLOCKED with SV_POLICY_EXTERNAL_AI and no solve or crop, and SOLVED with vision_calls=1). verify.py exited 0 with 375 tests passed. No new dependencies, no changes to the snapshot or to verify.py, and no hard-boundary violations.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `src/stealth_verify/plugins/_text.py`
  - `src/stealth_verify/plugins/visual_qa.py`
  - `tests/unit/plugins/test_visual_qa.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Uppercase Turkish 'İ' casefolds to 'i\u0307'. Keyword matching normalizes this with replace('i\u0307','i').; VisualQAPlugin.verify returns False when det.inputs is empty (no concrete evidence).; The orchestrator gives the plugin vision=None when sends_to_external_ai is True but the policy blocks it. The policy check happens before solve, so the SV_POLICY_EXTERNAL_AI result is BLOCKED and no crop happens.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### 🕒 [2026-12-22] | Konu: Faz 4 — Registration, StealthVerifier lazy wiring, offline Vision golden test, live skeleton, docs
- **Görev / Amaç**: Register `TurnstilePlugin` and `VisualQAPlugin` via entry points and `default_plugins()`, wire lazy `GeminiVisionProvider.from_settings()` creation into `StealthVerifier` while keeping default-deny `Policy()`, add `--update-prompt-hash`, add the offline synthetic golden test, add the never-run `live` recording skeleton, and update user-facing docs.
- **Yapılan Değişiklikler**:
  - `pyproject.toml`: yalnızca `[project.entry-points."stealth_verify.plugins"]` eklendi (`turnstile`, `visual_qa`); `dependencies`, `[dependency-groups]` ve `uv.lock` değişmedi.
  - `src/stealth_verify/plugins/__init__.py`: `TurnstilePlugin`, `VisualQAPlugin` ve her çağrıda yeni örnekler döndüren `default_plugins() -> tuple[BasePlugin, ...]` export edildi.
  - `src/stealth_verify/verifier.py`: `plugins: Iterable[BasePlugin] | None = None` (`None` -> `default_plugins()`, açık `()` -> boş kayıt) ve `vision_provider is None` iken `gemini_api_key` + `vision_model_primary` ayarlıysa `__init__` içinde lazy `GeminiVisionProvider.from_settings(resolved_settings)` bağlandı.
  - `tests/unit/test_verifier_phase3_wiring.py`, `tests/unit/plugins/test_entry_points.py`, `tests/unit/test_lazy_imports.py`: varsayılan kayıt, boş `plugins=()`, default-deny `BLOCKED`, lazy `GeminiVisionProvider` oluşturma, açık provider korunumu, duplicate `enabled_plugins` skip, entry-point çözümleme ve subprocess ağır-import kontrol testleri eklendi.
  - `tests/conftest.py`: mevcut socket guard ve `--update-snapshot` korunarak `--update-prompt-hash` CLI seçeneği ve fixture'ı eklendi.
  - `tests/golden/` (`__init__.py`, `visual_qa_color_plus_number.json`, `test_vision_golden.py`): `source: "synthetic-unrecorded"`, `recorded_at: null`, `prompt_sha256` hash doğrulama (`63feb45e7857438cf972689aa7e0d8df711008d9050a27655b88a6cb2bafa06a`), sahte `client_factory` ile replay ve fazla alan ret testi eklendi.
  - `tests/live/` (`__init__.py`, `test_record_golden.py`): `pytest.mark.live` işaretli, `SV_LIVE=1` olmadan fail-fast yapan ve `meta.json` eşleşmeden altın dosya yazmayan kayıt iskeleti eklendi (çalıştırılmadı).
  - `README.md`, `src/stealth_verify/plugins/AGENTS.md`, `CHANGELOG.md`, `.agents/memory/ledger.md`: desteklenen challenge'lar, uygulanan plugin durumları, `### Public API` girdileri ve `Design Choices (Phase 3)` kararları güncellendi.
- **Değiştirilen Dosyalar**:
  - `pyproject.toml`
  - `src/stealth_verify/plugins/__init__.py`
  - `src/stealth_verify/verifier.py`
  - `tests/conftest.py`
  - `tests/unit/test_lazy_imports.py`
  - `tests/unit/test_verifier_phase3_wiring.py`
  - `tests/unit/plugins/test_entry_points.py`
  - `tests/golden/__init__.py`
  - `tests/golden/visual_qa_color_plus_number.json`
  - `tests/golden/test_vision_golden.py`
  - `tests/live/__init__.py`
  - `tests/live/test_record_golden.py`
  - `README.md`
  - `src/stealth_verify/plugins/AGENTS.md`
  - `CHANGELOG.md`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `StealthVerifier()` artık varsayılan olarak `('turnstile', 'visual_qa')` pluginlerini kaydeder; ancak varsayılan `Policy()` tüm alanları ve pluginleri reddetmeye devam eder (`BLOCKED` / `SV_POLICY_DOMAIN`).
  - Yeni bağımlılık eklenmedi; `uv.lock`, `sb_api_snapshot.json`, `.importlinter`, `.github/workflows/ci.yml` ve `scripts/verify.py` değiştirilmedi; canlı Gemini veya gerçek site çağrısı yapılmadı; `tests/__init__.py` oluşturulmadı.
  - Golden dosya sentetiktir (`synthetic-unrecorded`, `recorded_at: null`); `fixture` yolu ve `image_sha256` Faz 5'te fixture görseli eklendiğinde tamamlanacaktır.
- **Doğrulama / Test**:
  - `uv run pytest tests/golden --update-prompt-hash -q` -> PASS (2 passed in 1.45s)
  - `uv run python scripts/verify.py` -> PASS (8/8 checks green, `ruff format --check` 95 files OK, `mypy src` 33 files OK, 6/6 `import-linter` contracts kept, `386 passed, 1 deselected in 116.82s`, `doctor --json` OK).

### 🕒 [2026-12-22 14:09] | Konu: Faz 4 - Registration, StealthVerifier lazy wiring, offline Vision golden test, live skeleton, docs
- **Görev / Amaç**: Register both plugins (entry points + built-in defaults) under default-deny, wire lazy GeminiVisionProvider creation from Settings, add the offline golden test with --update-prompt-hash, add the never-run live recording skeleton, and update user-facing docs.
- **Yapılan Değişiklikler**:
  - Phase 4 (Step 4 of roadmap Phase 3) meets every acceptance criterion. The pyproject.toml diff adds only the `stealth_verify.plugins` entry-points table; dependencies, dependency-groups and uv.lock are unchanged. `plugins/__init__.py` exports `default_plugins()`, which returns fresh instances and keeps no module state. `StealthVerifier(plugins=None)` now loads the defaults, while an explicit `()` stays empty. `Policy()` is unchanged and still default-deny; a test checks that a Turnstile snapshot comes back BLOCKED/SV_POLICY_DOMAIN. `GeminiVisionProvider` is imported inside `__init__` and built only when both the key and the primary model are set, and an explicit provider always wins. Tests cover the new verifier wiring, entry-point resolution and a subprocess lazy-import check (seleniumbase, google, google.genai, PIL and httpx all stay unloaded). `--update-prompt-hash` and its fixture are registered without touching the socket guard or `--update-snapshot`. The golden test is marked `golden`, uses a fake client_factory (no network), checks the prompt hash, replays the response and has a negative extra-field case. The live skeleton is marked `live`, calls `pytest.fail` unless SV_LIVE=1, reads the key only through Settings(), and is excluded by addopts (`not live`; the 1 deselected test). README, plugins/AGENTS.md, CHANGELOG Public API, ledger and CHANGE_HISTORY are updated. verify.py exits 0 (386 passed, 6/6 import contracts kept). No rubric blocker found.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGELOG.md`
  - `CHANGE_HISTORY.md`
  - `README.md`
  - `pyproject.toml`
  - `src/stealth_verify/plugins/AGENTS.md`
  - `src/stealth_verify/plugins/__init__.py`
  - `src/stealth_verify/verifier.py`
  - `tests/conftest.py`
  - `tests/unit/test_lazy_imports.py`
  - `tests/golden/`
  - `tests/live/`
  - `tests/unit/plugins/test_entry_points.py`
  - `tests/unit/test_verifier_phase3_wiring.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - The golden test hashes a synthetic in-test PNG. Once the Step 5 fixture image exists, the test must use it and the hash must be regenerated with `uv run pytest tests/golden --update-prompt-hash`.; tests/live is excluded by addopts `-m "not canary and not live"`. Never run it without explicit user approval and SV_LIVE=1.; The live skeleton expects tests/fixtures/pages/visual_qa/color_plus_number/{meta.json, challenge.png}, and meta.json must contain the keys expected_answer, field_id and context_text.; Tests reach private attributes (`verifier._registry`, `verifier._orchestrator._vision`), so renaming those attributes breaks the wiring tests.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### 🕒 [2026-12-22] | Konu: Faz 5 — Synthetic local fixture pages and E2E tests
- **Görev / Amaç**: VisualQA ve Turnstile için tamamen sentetik ve deterministik yerel fixture sayfalarını/görsellerini eklemek, `server.py` içine allowlist'li `POST /submit/<plugin>/<case>` rotasını eklemek, golden JSON'u gerçek `challenge.png` SHA-256 hash'ine bağlamak ve her iki plugini gerçek headless SeleniumBase (`127.0.0.1`) üzerinde sıfır dış ağ ve sıfır canlı AI ile E2E doğrulamak.
- **Upstream Referansları (`.reference/seleniumbase/seleniumbase/core/sb_cdp.py`, salt-okunur)**:
  - `L2496-L2512` (`_on_a_cf_turnstile_page`): kaynak uzunluğu `< 400` ise `0.2s` bekler ve `"cf-turnstile-"` marker'ını kontrol eder.
  - `L2742-L2743` (`solve_captcha`): `self.__click_captcha(use_cdp=True)` çağırarak PyAutoGUI kullanmadan CDP tıklaması yapar.
  - `L2753-L2938` (`__click_captcha`): `[class="cf-turnstile"]` seçicisini arar (`L2776-L2777`), `(25, 32)` (Linux/macOS) veya `(27, 29)` (Windows) offset'i kullanır (`L2916-L2920`) ve `click_with_offset` çağırır (`L2933`).
  - `L2457-L2474` (`click_with_offset`): `scroll_into_view()` + `element.click_with_offset(x=x, y=y, center=center)`.
- **Yapılan Değişiklikler**:
  - `tests/fixtures/generate.py`: `render_visual_qa_color_plus_number(seed=1042)` eklendi (`random.Random(seed)`, `ImageFont.load_default(size=...)`, `"Hangisi bir renktir? Derya, Mavi"` + `"99214"`), `GENERATORS` içine kaydedildi; mevcut `form_image` korundu. `visual_qa/color_plus_number/challenge.png` (SHA-256: `c2ec0d11240795764dad8eb67bc1b87648158cdd3ac262579f0a319762ee44fc`) ve `meta.json` üretildi.
  - `tests/fixtures/pages/visual_qa/`: `color_plus_number/{index.html,done.html}` ve `no_challenge/index.html` oluşturuldu (UTF-8, dış kaynak ve `http` yok; `?fail=1` yayılımı ve `?error=1` cache-bust yenileme).
  - `tests/fixtures/pages/turnstile/`: `challenge/index.html` (`300x65px` `<div class="cf-turnstile">`, `id`'siz `<input type="hidden" name="cf-turnstile-response">`, `event.isTrusted` + bounding rect doğrulamalı temizleyici), `pending/index.html` (temizleyicisiz) ve `no_challenge/index.html` oluşturuldu.
  - `tests/fixtures/server.py`: legacy `/submit` ve `/redirect` korundu; `meta.json` allowlist'li, `^/submit/([a-z0-9_]+)/([a-z0-9_]+)$` doğrulamalı, `4096` byte limitli ve `303` yönlendirmeli `POST /submit/<plugin>/<case>` eklendi.
  - `tests/unit/test_fixtures_deterministic.py` & `tests/unit/test_fixture_server.py`: byte-identical PNG/meta testi ve yeni rota için success/wrong/fail=1/unknown/no-fields/traversal testleri eklendi.
  - `tests/golden/visual_qa_color_plus_number.json` & `tests/golden/test_vision_golden.py`: `fixture` yolu ve `image_sha256` eklendi; golden test gerçek PNG dosyasını doğrulayıp `VisionRequest` oluşturacak şekilde güncellendi (`prompt_sha256` değişmedi).
  - `tests/e2e/test_visual_qa_e2e.py`: headless `SB(headless=True)` (`WEBDRIVER`) üzerinde stub `SOLVED`, gerçek `GeminiVisionProvider` (`max_image_edge=200` Pillow downscale doğrulamalı fake `client_factory`) `SOLVED`, `?fail=1` `FAILED` (`attempts == max_attempts == vision_calls`), `no_challenge` `NOT_DETECTED` ve varsayılan `Policy()` `BLOCKED` (`SV_POLICY_DOMAIN`, 0 vision call).
  - `tests/e2e/test_turnstile_e2e.py`: headless `sb_cdp.Chrome` (`PURE_CDP`) üzerinde gerçek `solve_captcha()` ile `challenge/` `SOLVED` (`plugin == 'turnstile'`), `pending/` `FAILED` (`SV_VERIFY_FAILED`, `attempts == 2`), `no_challenge/` `NOT_DETECTED` ve varsayılan `Policy()` `BLOCKED` (`SV_POLICY_DOMAIN`).
  - `.agents/memory/ledger.md`: `Design Choices (Phase 3)` altına font kararı, Turnstile fixture gerekçesi, server rota tasarımı, E2E oturum seçimleri, Linux CI byte-identity notu, `test_record_golden.py` şema uyumsuzluğu ve `_sanitize.py` `id`/`name` notu eklendi.
- **Değiştirilen Dosyalar**:
  - `tests/fixtures/generate.py`
  - `tests/fixtures/server.py`
  - `tests/fixtures/pages/visual_qa/color_plus_number/{index.html,done.html,challenge.png,meta.json}`
  - `tests/fixtures/pages/visual_qa/no_challenge/index.html`
  - `tests/fixtures/pages/turnstile/{challenge,pending,no_challenge}/index.html`
  - `tests/unit/test_fixtures_deterministic.py`
  - `tests/unit/test_fixture_server.py`
  - `tests/golden/{visual_qa_color_plus_number.json,test_vision_golden.py}`
  - `tests/e2e/{test_visual_qa_e2e.py,test_turnstile_e2e.py}`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - `src/`, `sb_api_snapshot.json`, `.importlinter`, `.github/workflows/ci.yml`, `pyproject.toml`, `uv.lock` değiştirilmedi; yeni bağımlılık yok; canlı Gemini veya gerçek site çağrısı yok.
  - İlk Linux CI çalıştırmasında `challenge.png` SHA-256 byte-identity doğrulanmalıdır (Pillow bundled font sürümüne bağlı).
  - `tests/live/test_record_golden.py` (çalıştırılmadı) hâlâ eski `meta.json` anahtarlarını (`expected_answer`, `field_id`, `context_text`) bekliyor; ileride kullanıcı onaylı kayıt öncesi güncellenmelidir.
- **Doğrulama / Test**:
  - `uv run python scripts/verify.py` -> PASS (8/8 checks green, `ruff format --check` 97 files OK, `mypy src` 33 files OK, 6/6 `import-linter` contracts kept, `390 passed, 1 deselected in 142.84s`, `doctor --json` OK).

### 🕒 [2026-12-22 14:20] | Konu: Faz 5 - Synthetic local fixture pages and E2E tests
- **Görev / Amaç**: Provide deterministic, fully synthetic local fixtures for VisualQA and Turnstile, and prove both plugins end-to-end with real headless SeleniumBase on 127.0.0.1, with zero outbound network and zero live AI. Link the golden test to the committed challenge.png hash.
- **Yapılan Değişiklikler**:
  - Phase 5 meets every acceptance criterion and I found no rubric blockers. What I checked:
- **Fixture pages:** VisualQA and Turnstile pages are synthetic and self-contained. They have no 'http' strings, no Cloudflare scripts, sitekeys or iframes. The only markers used are `class="cf-turnstile"` and `name="cf-turnstile-response"`.
- **Deterministic image:** The new generator uses `random.Random(1042)` and Pillow's bundled font. A unit test checks that challenge.png and meta.json regenerate byte for byte.
- **Server:** It still binds only to 127.0.0.1:0. The legacy `/submit` (JSON `{ok}`) and `/redirect` routes behave as before. The new `POST /submit/<plugin>/<case>` route checks the path against `[a-z0-9_]+`, resolves meta.json strictly inside `PAGES_ROOT`, needs a non-empty fields allowlist, keeps the 4096-byte body cap, and returns 303 redirects. Unit tests cover success, wrong answer, `fail=1`, unknown case, a case with no fields, and traversal or other malformed paths.
- **Golden test:** It reads the real PNG, asserts that its SHA-256 matches the golden `image_sha256`, and leaves `prompt_sha256` unchanged.
- **VisualQA E2E (`SB(headless=True)`, webdriver mode):** The required capabilities are present. All five cases (a–e) assert status, `vision_calls` and attempts as specified. In case (b), the fake `client_factory` captures the request image and confirms it was downscaled to 200px.
- **Turnstile E2E (`sb_cdp.Chrome`, pure CDP):** I checked the reference copy: `solve_captcha` calls `__click_captcha(use_cdp=True)` (`sb_cdp.py` L2742-2743), and L2776 looks for the `[class="cf-turnstile"]` selector. The challenge page only clears on a trusted click inside the box, and the test asserts `#result` reads 'ok', so the clear came from SeleniumBase's own click, not from the test. The pending, no_challenge and default `Policy()` cases give FAILED with `SV_VERIFY_FAILED` (2 attempts), NOT_DETECTED and BLOCKED.
- **Test hygiene:** The tests use no `time.sleep`, skips or reruns. The autouse socket guard in `tests/conftest.py` stays active for e2e. `sb_config` is restored.
- **Untouched files:** No changes to `src/`, `sb_api_snapshot.json`, `.importlinter`, `ci.yml`, `pyproject.toml` or `uv.lock`, and no new dependencies.
- **Verification:** `verify.py` exits 0 with 390 passed.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
  - `tests/fixtures/generate.py`
  - `tests/fixtures/server.py`
  - `tests/golden/test_vision_golden.py`
  - `tests/golden/visual_qa_color_plus_number.json`
  - `tests/unit/test_fixture_server.py`
  - `tests/unit/test_fixtures_deterministic.py`
  - `tests/e2e/test_turnstile_e2e.py`
  - `tests/e2e/test_visual_qa_e2e.py`
  - `tests/fixtures/pages/turnstile/`
  - `tests/fixtures/pages/visual_qa/`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Byte-identity of challenge.png on Linux CI is not yet confirmed, because the bundled font's rendering depends on the Pillow and FreeType build.; `tests/live/test_record_golden.py` still reads the old meta keys (`expected_answer`, `field_id`, `context_text`). Align it with the `fields.captchaInput` schema before any live recording.; `_sanitize.py` prefers `id` over `name` for `field_id` and `selector`. A Turnstile hidden input that has an id hides the name marker from TurnstilePlugin.; Any new fixture page must contain no 'http' substring, including in data URIs and placeholders. `test_fixtures_deterministic` scans every .html and .json file under pages/.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 17:33] | Konu: Faz 1 - renovate.json & workflow/config policy tests
- **Görev / Amaç**: Add a root renovate.json whose auto-merge covers only seleniumbase and google-genai minor/patch, and a unit test module that enforces the .github/AGENTS.md workflow rules on every .github/workflows/*.yml (only ci.yml for now).
- **Yapılan Değişiklikler**:
  - Step 1 of roadmap Phase 4 meets every acceptance criterion. renovate.json matches the planned config exactly: schema URL, extends only config:recommended, timezone Europe/Istanbul, schedule before 6am, enabledManagers pep621 and github-actions, top-level automerge false, lockFileMaintenance disabled, labels set, and the five packageRules in the required order. The in-test resolver applies the rules in order and shows auto-merge is True only for pep621 seleniumbase/google-genai minor/patch. It is False for major, for every other package and for github-actions. The workflow policy test covers rules (a) through (i) for every .github/workflows/*.yml file. I read ci.yml, and it meets each rule without being modified: SHA pins, contents: read, persist-credentials false, no GEMINI, no canary/live, and pytest runs only through scripts/verify.py. The addopts regex matches pyproject.toml line 79. pyproject.toml and uv.lock are unchanged. The tests use no tomllib and no print, and no tests/__init__.py was added. verify.py exits 0 with 416 passed (26 new). Hard boundaries, layering, verify.py and the SB snapshot are untouched. The only other modified files are loop metadata (.agents/loop/*, docs/PLAN.md).
- **Değiştirilen Dosyalar**:
  - `.agents/loop/plan.json`
  - `.agents/loop/state.json`
  - `docs/PLAN.md`
  - `renovate.json`
  - `tests/unit/test_workflows_and_renovate.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - PyYAML parses the workflow key `on:` as the boolean True. Use _triggers(doc), which reads doc.get('on', doc.get(True)).; Rule (i) rejects secrets.GEMINI_API_KEY in any workflow except live-eval.yml. The ci.yml-specific test also rejects the plain substring 'GEMINI' anywhere in ci.yml.; Rule (g) rejects ${{ inputs. }}, ${{ github.event. }} and ${{ github.head_ref }} inside run: strings. Pass these through env: variables instead.; Rule (h) requires `with: persist-credentials: false` on every actions/checkout step (a YAML boolean, not a string).; Rule (e): no continue-on-error anywhere, including the canary report job.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 17:43] | Konu: Faz 2 - Nightly canary workflow (.github/workflows/canary.yml) & tests/canary/
- **Görev / Amaç**: Add a nightly canary that runs the compat, E2E and Turnstile-test-sitekey suites against locked, latest-PyPI and GitHub-master SeleniumBase without changing the committed uv.lock. On failure it only opens or comments on a GitHub issue that carries the doctor output and capability diff.
- **Yapılan Değişiklikler**:
  - Step 2 meets every task and acceptance criterion. canary.yml triggers only on schedule and workflow_dispatch. Top-level permissions are contents: read and concurrency group is canary. The canary job uses the locked/latest-pypi/sb-master matrix with fail-fast false and timeout 30. The SeleniumBase upgrade installs into the venv only, the `git diff --exit-code -- uv.lock pyproject.toml` guard runs right after it, and every later command uses `uv run --no-sync`. All actions are pinned to the planned SHAs, the artifact upload runs with `if: always()`, and there is no continue-on-error and no `secrets.` reference. The report-failure job has `if: failure()` and permissions {contents: read, issues: write}; its github-script only lists, comments on or creates issues. scripts/capability_diff.py never writes the snapshot. It exits 0 on diffs and 2 on a missing or bad snapshot. Its unit tests cover the matching, removed, altered and missing cases and check that the committed snapshot's sha256 is unchanged. tests/canary has `pytestmark = canary`, and default addopts deselect it (`--strict-markers -m "not canary and not live"`; the marker is registered). The tests serve inline HTML from a 127.0.0.1:0 ThreadingHTTPServer and allow only the 3 documented sitekeys. They wait with bounded `cdp.wait_for_text(timeout=30)`, never `time.sleep`, and call quit in finally. The conftest socket guard skips canary-marked tests, so the tests can reach Cloudflare in CI. `Capability('captcha.auto')` resolves to `CAPTCHA_AUTO`, and `SeleniumBaseAdapter.run` accepts it. ci.yml is unchanged and has no canary/live references. Doctor `--json` exits 0 when SeleniumBase is installed, so the diff and pytest steps still run on drift. verify.py exits 0 (422 passed, 4 deselected).
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `tests/unit/test_workflows_and_renovate.py`
  - `.github/workflows/canary.yml`
  - `scripts/capability_diff.py`
  - `tests/canary/`
  - `tests/unit/test_capability_diff.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - The canary page title must not contain an ellipsis: sb_cdp.Chrome.__init__ (sb_cdp.py L4080-L4088) auto-solves otherwise, which would defeat the forced-interaction test.; CDPMethods has no get_value; the canary reads the cf-turnstile-response .value via cdp.evaluate.; The conftest socket guard is bypassed for canary/live markers; never run tests/canary locally.; Doctor exits 0 when SeleniumBase is installed, 2 otherwise; it does not fail on drift.; Default addopts: '--strict-markers -m "not canary and not live"'; collection shows 4 deselected (3 canary + 1 live).
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 17:53] | Konu: Faz 3 - Weekly live Vision eval workflow (.github/workflows/live-eval.yml) & multi-sample eval runner
- **Görev / Amaç**: Add a deterministic in-memory generator of N seeded VisualQA cases, a live eval test gated on SV_LIVE=1 that writes an accuracy-only JSON report, and a weekly/manual workflow that runs it only inside the protected `live` environment.
- **Yapılan Değişiklikler**:
  - Step 3 of Roadmap Phase 4 meets every acceptance criterion. `tests/fixtures/generate.py` moves the drawing code into `_render_color_number`, and the committed color_plus_number PNG and meta still regenerate byte for byte (`test_fixtures_deterministic` passes). `generate_visual_qa_eval_cases` is seeded, works in memory, raises ValueError for n<1 and is not added to GENERATORS. `tests/unit/test_eval_generator.py` covers determinism, the default of 50, consecutive seeds, answer/parts invariants, a 460x120 RGB PNG, rejection of n<=0, and an unchanged mtime snapshot of PAGES_ROOT. `tests/live/test_vision_eval.py` is marked live, so default addopts deselect it. It fails fast without SV_LIVE=1 or key/model from `Settings()` (env_prefix SV_, no .env file). It uses the real contract fields (`InputField.field_id`/`selector`, `VisionRequest.context_text`/`expected_fields`, `VisionResponse.fields`/`refused`) and records only `StealthVerifyError.code`. It writes the 10-key report listed in its docstring, with no answers, images or secrets. `live-eval.yml` runs only on schedule and workflow_dispatch, with `permissions: contents: read`, `environment: live`, SHA-pinned actions, `persist-credentials: false`, and inputs and the secret passed only through step env. It runs only `test_vision_eval.py` and uploads `eval-report.json` with `if: always()`. The policy tests are tightened: GEMINI_API_KEY may appear only in live-eval.yml, inside a job with environment live. pyproject.toml and uv.lock are unchanged. verify.py exits 0 (429 passed, 5 deselected). No rubric item is violated.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `tests/fixtures/generate.py`
  - `tests/unit/test_workflows_and_renovate.py`
  - `.github/workflows/live-eval.yml`
  - `tests/live/test_vision_eval.py`
  - `tests/unit/test_eval_generator.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - GitHub Actions passes '' for unset `vars.*`. The live eval treats empty SV_EVAL_SAMPLES, SV_EVAL_MIN_ACCURACY and SV_EVAL_REPORT_PATH as unset.; EVAL_COLORS and EVAL_NAMES must stay ASCII because Pillow's `load_default` font may lack Turkish glyphs.; Long color/name pairs can overlap the divider at x≈318 in some seeds.; The accuracy target (SV_EVAL_MIN_ACCURACY) is still an open question. The eval only reports until the user sets the repository variable.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 18:01] | Konu: Faz 4 - Release workflow (.github/workflows/release.yml) & v0.1.0 packaging prep
- **Görev / Amaç**: Add tag-triggered trusted-publishing release automation, re-check the PyPI name, and bump the package to 0.1.0 with PyPI metadata, without changing any dependency.
- **Yapılan Değişiklikler**:
  - Roadmap Phase 4, loop step "Release workflow & v0.1.0 packaging prep" (attempt 1) meets its acceptance criteria. release.yml triggers only on push of tags matching v*. Top-level permissions are contents: read, and concurrency is set to the release group with cancel-in-progress false. Every action is pinned to the same 40-char SHA used in ci.yml and canary.yml, and checkout sets persist-credentials: false. github.ref_name reaches the tag check only through step env (the check runs as a heredoc script). The upload sets if-no-files-found: error. The publish job needs build-and-verify, uses environment pypi, has job permissions exactly {id-token: write}, and calls pypa/gh-action-pypi-publish with no with: block, so publishing is OIDC trusted publishing only and no secrets are referenced. The generic test_workflow_policy test covers release.yml because it globs every workflow file, and the allowlist entry is limited to ('release.yml', 'publish'). The new test_release_workflow_policy covers every release-specific requirement. ADR 0002 has the dated 2026-12-22 re-check section recorded with httpx (both names returned 404). pyproject.toml is at 0.1.0 with generic authors, keywords and classifiers. Typing :: Typed is correctly included because src/stealth_verify/py.typed exists. [project.urls] is omitted rather than invented, and the dependency lists, extras, entry points and tool sections are unchanged. The uv.lock diff stays inside the stealth-verify package entry. test_packaging.py uses importlib.metadata plus regex only (no tomllib) and covers everything the step listed. No policy, stealth, secret, layer or Python 3.10 compatibility issues. verify.py exits 0 with 433 tests passing.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `docs/decisions/0002-package-name.md`
  - `pyproject.toml`
  - `tests/unit/test_workflows_and_renovate.py`
  - `uv.lock`
  - `.github/workflows/release.yml`
  - `tests/unit/test_packaging.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - PyYAML parses the unquoted `on:` key as True; use the _triggers() helper.; The local uv may normalize requires-dist specifiers in uv.lock (e.g. drop trailing '.0'). Expect small metadata-only lock churn on any `uv sync`.; The PyPI name is not reserved until the first upload; the 2026-12-22 re-check returned 404 for both stealth-verify and stealth_verify.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### 🕒 [2026-12-22] | Konu: Phase 4 (Faz 5) — Production README.md, CHANGELOG.md (v0.1.0), & final Phase 4 verification
- **Görev / Amaç**: Gerçek kaynak API'siyle birebir uyumlu `v0.1.0` kullanıcı dokümantasyonunu (`README.md`), `CHANGELOG.md` `0.1.0` sürüm bölümünü ve `tests/unit/test_docs.py` testlerini eklemek; Phase 4 tasarım kararlarını, bilinen tuzakları ve açık kullanıcı sorularını mühendislik kayıtlarına işleyerek tüm doğrulamayı yeşil bırakmak.
- **Yapılan Değişiklikler**:
  - `README.md` `v0.1.0` (alpha) için yeniden yazıldı: kurulum (`uv add stealth-verify`, `cv`/`audio`/`audio-local` Phase 5 yer tutucuları), dört SeleniumBase oturum türü için ayrı `python` kod blokları (`SB()`, `BaseCase`, `Driver()`, `sb_cdp.Chrome()`), varsayılan red (`Policy()` → `BLOCKED`) ve açık alan adı allowlist örneği, `ExternalAIPolicy` + `ChallengeHint(image_selector=..., input_selectors=..., submit_selector=...)` ile `VisualQAPlugin` örneği, `SV_GEMINI_API_KEY`/`SV_VISION_MODEL_PRIMARY`/`SV_VISION_MODEL_FALLBACK` ortam değişkenleri (anahtar veya sabit model adı yok), `python -m stealth_verify doctor [--json]`, desteklenen challenge tablosu, otomatik güncelleme hattı (`renovate.json`, `canary.yml`, `live-eval.yml`, `release.yml`), tek seferlik maintainer kurulumu, yetkili kullanım/güvenlik sınırları, geliştirme komutları ve SeleniumBase referansı.
  - `CHANGELOG.md`: üstte boş `## [Unreleased]` korundu, altına `## [0.1.0] - 2026-12-22` eklendi, tüm önceki `Unreleased` maddeleri `### Added` altına taşındı; `0.1.0` paketleme metadatası, `renovate.json`, `canary.yml`/`live-eval.yml`/`release.yml` ve `README.md` maddeleri eklendi (depo URL'si henüz tanımlı olmadığı için compare-link eklenmedi).
  - `tests/unit/test_docs.py` oluşturuldu: `README.md` zorunlu ifadeler, tüm `` ```python `` bloklarının `ast.parse` doğrulaması, `AIza`/`sk-`/`pypi-` belirteç deseni yasağı, `CHANGELOG.md` başlık sırası/tekilliği ve `importlib.metadata.version("stealth-verify")` eşleşmesi kontrol ediliyor.
  - `.agents/memory/ledger.md` içine Phase 4 milestone ve `Design Choices (Phase 4)`, `Known Gotchas`, `Open User Questions` ve `Next Actions` kayıtları eklendi.
  - **Korunan Dosyalar ve Sınırlar**: `tests/compatibility/sb_api_snapshot.json`, `.importlinter`, `.github/workflows/ci.yml`, `src/`, `.reference/` ve bağımlılık listeleri (`pyproject.toml` / `uv.lock`) değiştirilmedi. Hiçbir canlı (`tests/live/`), canary (`tests/canary/`) veya Gemini API çağrısı yapılmadı; hiçbir git push veya tag oluşturulmadı.
- **Değiştirilen Dosyalar**:
  - `README.md`
  - `CHANGELOG.md`
  - `tests/unit/test_docs.py`
  - `.agents/memory/ledger.md`
  - `CHANGE_HISTORY.md`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Yalnızca kullanıcı dokümantasyonu, doküman testleri ve mühendislik belleği güncellendi; çalışma zamanı davranışı ve paket bağımlılıkları değişmedi.
  - `v0.1.0` etiketlemesinden önce kullanıcının maintainer kurulumunu, `LICENSE` dosyasını ve `[project.urls]` alanlarını tamamlaması gerekir.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> **PASS** (`436 passed, 5 deselected`, `ruff`, `mypy`, `lint-imports` 6/6, `sync_agent_config`, `sync_sb_reference`, `doctor --json`; canlı/canary/Gemini çalıştırılmadı)

### 🕒 [2026-12-22 18:08] | Konu: Faz 5 - Production README.md, CHANGELOG.md (v0.1.0), & final Phase 4 verification
- **Görev / Amaç**: Publish user-facing v0.1.0 docs that match the real API, cut the 0.1.0 changelog section, record the Phase 4 design choices and open questions in the engineering logs, and leave the full verification green.
- **Yapılan Değişiklikler**:
  - Phase 5 (step 5 of roadmap Phase 4) passes. I checked the README against the source and every name it uses is real. The package exports `StealthVerifier`, `Policy`, `ExternalAIPolicy`, `ChallengeHint`, `Settings` and `Status` from `src/stealth_verify/__init__.py`. `StealthVerifier.__init__` takes `(settings, policy, *, plugins, vision_provider, ...)` and `verify(session, hint=None)` (`verifier.py:63`, `verifier.py:129`). The fields `Policy.allowed_domains`, `Policy.plugins`, `Policy.external_ai`, `ExternalAIPolicy.enabled`, `ExternalAIPolicy.provider` and `ExternalAIPolicy.send='crop_only'`, and `ChallengeHint.image_selector`, `ChallengeHint.input_selectors` and `ChallengeHint.submit_selector` all exist in `contracts/models.py`. `Settings` uses `env_prefix='SV_'` with `gemini_api_key` as a `SecretStr`, plus `vision_model_primary` and `vision_model_fallback`. The `SV_POLICY_DOMAIN` error code exists, and the doctor exit codes 0 and 2 match `__main__.py`. CHANGELOG has an empty `## [Unreleased]` followed by `## [0.1.0] - 2026-12-22` holding the moved entries under `### Added`, with no compare links. `test_docs.py` covers the required snippets, `ast.parse` on each python block, the token patterns, heading order and uniqueness, and the version match against `importlib.metadata`. The ledger has `Design Choices (Phase 4)`, Known Gotchas, Open User Questions and Next Actions, and CHANGE_HISTORY has the Phase 4 entry with the list of unchanged files. The step touched nothing under `src/`, `.importlinter`, the snapshot, `ci.yml` or the dependency files; the only other change is loop bookkeeping in `state.json`. The `verify.py` run reported exit 0 with 436 tests passed, the `lint-imports` contracts 6/6 kept, and mypy and ruff clean. No hard boundary or import rule is broken.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `.agents/memory/ledger.md`
  - `CHANGELOG.md`
  - `CHANGE_HISTORY.md`
  - `README.md`
  - `tests/unit/test_docs.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Renaming any public name used in the README breaks the docs only if test_docs.py checks it; ast.parse does not validate names, so update the README by hand when the API changes.; Bumping the version in pyproject requires a new CHANGELOG heading, otherwise test_docs fails. The test hardcodes the date 2026-12-22 and the 0.1.0 heading, so it has to be generalized at the next release.; PyYAML parses the `on:` key as True; TurnstilePlugin.verify() needs the widget to vanish, but real Cloudflare widgets persist after passing.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 19:59] | Konu: Faz 1 - AsyncStealthVerifier & async provider support
- **Görev / Amaç**: Provide an immutable async verifier that reuses the existing sync pipeline in a dedicated thread pool. Native async providers run on the caller's event loop. The sync API, core/ and the layer rules stay unchanged.
- **Yapılan Değişiklikler**:
  - Step 1 (AsyncStealthVerifier and async provider support) passes. The verifier ran `scripts/verify.py`: it exited 0 with 474 tests passed, lint-imports 6/6 kept, and mypy and ruff clean. I checked the code with read-only tools. In contracts/providers.py, the new AsyncVisionProvider and AsyncAudioProvider are plain Protocols without runtime_checkable. Both are exported from contracts/__init__ and its __all__. The sync protocols are unchanged, and the AudioProvider docstring no longer says the plugin is deferred. GeminiVisionProvider.aanalyze shares its helpers with analyze: _prepare_call_meta, _cache_get/_cache_put, _build_generate_args, _map_call_error, _extract_raw_text and _finish_response. It awaits client.aio.models.generate_content and runs _downscale through asyncio.to_thread. The cache lock is only taken inside the sync helpers, never across an await. The google, PIL and httpx imports stay lazy. AsyncStealthVerifier uses __slots__, and setting or deleting an attribute raises AttributeError. Its constructor mirrors StealthVerifier's signature, with sleep replaced by async_sleep and max_workers added. The bridged vision, audio and sleep proxies are driven by a ContextVar. averify sets the ContextVar, then runs self._sync.verify in the executor through copy_context().run. So default-deny, SessionLockRegistry, audit-in-finally and DebugPolicy come from the unchanged sync path. The ContextVar token is reset in finally. core/ and verifier.py are unchanged. The tests cover these points: the loop thread versus worker thread split (by thread id), SV_SESSION_BUSY on concurrent calls, the audit sink on an exception, the injected async sleep running on the loop thread, aclose, and lazy imports in a subprocess. aanalyze has tests for parity, a cache hit (and a cache shared with the sync path), fallback, error classification, sanitization and lazy imports, all through fake clients. No 3.11+ syntax: Self comes from typing_extensions. No new dependencies.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/plan.json`
  - `.agents/loop/state.json`
  - `CHANGELOG.md`
  - `docs/PLAN.md`
  - `src/stealth_verify/contracts/__init__.py`
  - `src/stealth_verify/contracts/providers.py`
  - `src/stealth_verify/providers/gemini_vision.py`
  - `tests/unit/contracts/test_protocols.py`
  - `tests/unit/providers/test_gemini_vision.py`
  - `src/stealth_verify/async_verifier.py`
  - `tests/unit/test_async_verifier.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Calling averify after aclose raises RuntimeError from the executor; a test relies on this.; The google-genai aio client is cached per thread through threading.local and may be tied to the first event loop that used it. Repeated asyncio.run() on one thread is untested against the real SDK.; The tests import fakes with `from conftest import ...` and `from .adapters.conftest import fake_sb`. Keep that import style.; CHANGE_HISTORY.md and the ledger were not updated by the implementer in step 1.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 20:14] | Konu: Faz 2 - GridPlugin (core, no extra)
- **Görev / Amaç**: Add an additive GRID contract and a policy-gated, Vision-backed GridPlugin. It detects purely, solves through the adapter and vision protocols only, and verifies on a fresh snapshot.
- **Yapılan Değişiklikler**:
  - Phase 2 (GridPlugin, core, no extra) meets every task and acceptance criterion. ChallengeType.GRID and ChallengeHint.tile_selectors are additive (frozen, extra=forbid), and both snapshots changed only additively. grid.py imports only stdlib, stealth_verify.contracts and the same-layer plugins._text helper; lint-imports is green. detect() is pure, and a hint is authoritative over heuristics. solve() checks vision and the hint first, crops through the adapter, sends a sanitized context with one strict 'tiles' field, rejects empty, out-of-range, non-ASCII or refused answers with RetryableError(SV_VISION_LOW_CONFIDENCE), clicks tiles in order and then the optional submit, has no retry loop and logs nothing. verify() takes a fresh snapshot and fails closed. Tests prove the default Policy() blocks solve(), external-AI-disabled gives BLOCKED, and a missing capability gives UNSUPPORTED/SV_CAP_MISSING. verify.py exits 0 with 506 passed. The task's CHANGE_HISTORY and ledger entries are written by the loop at checkpoint, as was done for Phase 1, so their absence is not a blocker. No rubric violations.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `CHANGELOG.md`
  - `src/stealth_verify/contracts/models.py`
  - `src/stealth_verify/plugins/AGENTS.md`
  - `tests/unit/contracts/snapshots/enum_values.json`
  - `tests/unit/contracts/snapshots/model_schemas.json`
  - `tests/unit/contracts/test_models.py`
  - `src/stealth_verify/plugins/grid.py`
  - `tests/unit/plugins/test_grid.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Through the orchestrator, verify() gets the post-solve snapshot in ctx.snapshot, so the plugin cannot compare against pre-solve state; hint-path grid verify is effectively always False unless detect records an iframe_selector.; GridPlugin is not in plugins/__init__.py builtin_plugins().; solve() checks ctx.vision before the hint, so a missing vision provider gives SV_CONFIG_INVALID even when the hint is also invalid.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)


### 🕒 [2026-12-22] | Konu: `tests/compatibility/sb_api_snapshot.json` — Faz 3 `drag.offset` eklentisi (Rubric #4)
- **Görev / Amaç**: Faz 3 kapsamında `drag.offset` yeteneği için 3 yeni SeleniumBase `4.60.4` metod imzasını `tests/compatibility/sb_api_snapshot.json` dosyasına eklemek (mevcut 33 kayıt byte-birebir değişmeden korundu: `OLD=33, NEW=36, CHANGED=0`).
- **Eklenen Snapshot Kayıtları**:
  - `seleniumbase.fixtures.base_case.BaseCase.drag_and_drop_with_offset` (`base_case.py` L3066, `class_method`) — WebDriver/UC `drag.offset` yolu.
  - `seleniumbase.core.sb_cdp.CDPMethods.gui_drag_drop_points` (`sb_cdp.py` L2977, `browser_launcher.py` L882, `via_sb_cdp_namespace`) — CDP/PURE_CDP `drag.offset` yolu.
  - `seleniumbase.core.sb_cdp.CDPMethods.get_gui_element_center` (`sb_cdp.py` L1951, `browser_launcher.py` L910, `via_sb_cdp_namespace`) — CDP `drag.center` yardımcı kaydı (`Capability` enum dışı).
- **Not (Upstream İmza Doğrulaması)**: `CDPMethods.drag_and_drop` (`sb_cdp.py` L1024, `browser_launcher.py` L836) `(drag_selector, drop_selector, timeout=None, scroll=True)` biçiminde iki CSS seçici aldığı için koordinat taşıyamıyor; bu nedenle CDP yolu gerçekten `(x1, y1, x2, y2)` kabul eden `gui_drag_drop_points` + ekran merkezi döndüren `get_gui_element_center` ikilisine bağlandı.
- **Doğrulama / Test**:
  - `uv run pytest tests/compatibility/test_seleniumbase_contract.py --update-snapshot` -> PASS (`1 passed`).

### 🕒 [2026-12-22 20:32] | Konu: Faz 3 - SliderPlugin ([cv] extra) & drag.offset adapter capability
- **Görev / Amaç**: Add the drag.offset capability, delegated to upstream SeleniumBase, and a lazily-imported CV SliderPlugin with an injectable offset seam, without breaking existing snapshot entries.
- **Yapılan Değişiklikler**:
  - Phase 3 (SliderPlugin [cv] + drag.offset) passes. No rubric blockers. verify.py exits 0 (524 tests passed, lint-imports 6/6 kept, mypy clean, sync_sb_reference OK at v4.60.4). Upstream citations checked against .reference/seleniumbase: CDPMethods.drag_and_drop at sb_cdp.py:1024 takes (drag_selector, drop_selector), so the plan's CDP path could not carry coordinates. The implementer's switch to gui_drag_drop_points (sb_cdp.py:2977, assigned at browser_launcher.py:882) plus get_gui_element_center (sb_cdp.py:1951, assigned at browser_launcher.py:910) is correct. The WebDriver/UC path uses BaseCase.drag_and_drop_with_offset (base_case.py:3066), as planned. The adapter adds argument shims only, with no movement, easing or humanizer logic. The snapshot change is additive: 3 new entries, no existing entries in the diff, and a matching CHANGE_HISTORY.md entry (Rubric #4 satisfied). slider.py imports only stdlib and contracts at module level. cv2/numpy are imported only inside _cv_gap_offset, and the exact SV_EXTRA_MISSING message is tested through sys.modules['cv2']=None. The lazy-import subprocess test covers cv2 and numpy. SV_EXTRA_MISSING, SV_RETRYABLE and SV_CONFIG_INVALID already exist in the core/exceptions.py table. The default-deny policy is unchanged, and the orchestrator test confirms BLOCKED under the default Policy. probe() skips the non-enum 'drag.center' row through _CAPABILITY_BY_VALUE, so it never resolves on its own (tested).
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `CHANGELOG.md`
  - `CHANGE_HISTORY.md`
  - `src/stealth_verify/adapters/seleniumbase/adapter.py`
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `src/stealth_verify/contracts/adapter.py`
  - `src/stealth_verify/contracts/models.py`
  - `src/stealth_verify/plugins/AGENTS.md`
  - `tests/compatibility/sb_api_snapshot.json`
  - `tests/conftest.py`
  - `tests/unit/adapters/test_adapter.py`
  - `tests/unit/adapters/test_capabilities.py`
  - `tests/unit/contracts/snapshots/enum_values.json`
  - `tests/unit/contracts/snapshots/model_schemas.json`
  - `tests/unit/contracts/test_models.py`
  - `tests/unit/contracts/test_protocols.py`
  - `tests/unit/test_lazy_imports.py`
  - `src/stealth_verify/plugins/slider.py`
  - `tests/unit/plugins/test_slider.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Orchestrator verify() receives the post-solve snapshot as ctx.snapshot, so hint-only detections without iframe_selector fail closed (Grid and Slider).; gui_* CDP methods use PyAutoGUI screen coordinates and FileLock upstream, so they need a display.; Simulate a missing extra with monkeypatch.setitem(sys.modules, 'cv2', None).; The ledger.md entry for phase 3 is still pending.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 20:51] | Konu: Faz 4 - AudioPlugin & lightweight AudioProviders ([audio] / [audio-local])
- **Görev / Amaç**: Add the media.read capability, offline-safe lazy STT providers and a policy-gated AudioPlugin that never logs audio or transcripts and never touches the network directly.
- **Yapılan Değişiklikler**:
  - Phase 4 (AudioPlugin and the lightweight audio providers) passes. verify.py exits 0: lint-imports 6/6, mypy clean, 549 tests passed. No rubric blocker was found.

What was checked:
- **Contracts:** `AUDIO`, `audio_selector`, `MEDIA_READ` and `read_media` were added without changing any existing entry. `sb_api_snapshot.json` is unchanged, so `CHANGE_HISTORY.md` did not need an entry.
- **`media.read`:** it reuses the existing `dom.read` script-evaluation rows through `probe_media_read`, and the strategy table is untouched.
- **CDP path:** I read `CDPMethods.evaluate` (`.reference/seleniumbase/seleniumbase/core/sb_cdp.py` L1463). It strips a leading `return ` from the last line. The script is one line and `json.dumps` escapes newlines in the selector, so the CDP path works.
- **Size limit:** checked in the JS and again in Python on both the base64 length and the decoded bytes.
- **Providers:** both load their backends lazily. The exact `SV_EXTRA_MISSING` messages are asserted with `sys.modules[...] = None`. The Whisper model is cached per instance, and `atranscribe` uses `asyncio.to_thread`.
- **Plugin:** imports only contracts and has no retry loop. Default policy returns BLOCKED. Missing `media.read` returns UNSUPPORTED.
- **Logging:** caplog assertions in the adapter, provider and plugin tests show no bytes, transcript or URL in logs.
- **Lazy imports:** a subprocess test confirms that importing the package, `audio_stt` and `audio` loads none of torch, whisper, faster_whisper or speech_recognition.
- **Docs and dependencies:** the `plugins/AGENTS.md` row is updated and synced, CHANGELOG has its entries, and no new dependency was added (the `audio` and `audio-local` extras are still empty).
- **Ledger:** no entry yet. In earlier phases the loop orchestrator wrote it, so this is not a blocker.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `CHANGELOG.md`
  - `src/stealth_verify/adapters/seleniumbase/adapter.py`
  - `src/stealth_verify/adapters/seleniumbase/capabilities.py`
  - `src/stealth_verify/contracts/adapter.py`
  - `src/stealth_verify/contracts/models.py`
  - `src/stealth_verify/plugins/AGENTS.md`
  - `src/stealth_verify/providers/__init__.py`
  - `tests/conftest.py`
  - `tests/unit/adapters/test_adapter.py`
  - `tests/unit/adapters/test_capabilities.py`
  - `tests/unit/contracts/snapshots/enum_values.json`
  - `tests/unit/contracts/snapshots/model_schemas.json`
  - `tests/unit/contracts/test_models.py`
  - `tests/unit/contracts/test_protocols.py`
  - `tests/unit/test_lazy_imports.py`
  - `src/stealth_verify/plugins/audio.py`
  - `src/stealth_verify/providers/audio_stt.py`
  - `tests/unit/plugins/test_audio.py`
  - `tests/unit/providers/test_audio_stt.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Orchestrator verify() gets the post-solve snapshot, so hint-only detections pass only when the URL changes (Grid, Slider and Audio all have this).; Simulate a missing extra with monkeypatch.setitem(sys.modules, 'speech_recognition' or 'faster_whisper', None).; The pyproject extras audio and audio-local are empty lists. Adding real dependencies needs user approval.; The redirect same-origin gap: xhr.responseURL is not rechecked.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-22 21:06] | Konu: Faz 5 - Registration, extras, golden, synthetic fixtures, offline E2E & docs
- **Görev / Amaç**: Wire the new plugins and the async API into the package, declare the approved optional extras, and prove everything end to end with deterministic local fixtures and offline tests. Then update the user docs.
- **Yapılan Değişiklikler**:
  - Step 5 of Phase 5 (registration, extras, golden, fixtures, offline E2E, docs) meets the acceptance criteria and has no rubric blockers. pyproject keeps version 0.1.0 and the 7 runtime deps unchanged. The extras and the grid/slider/audio entry points match the plan, and the `all` extra is kept. `default_plugins()` returns all 5 plugins, and the registry orders them by priority: turnstile, visual_qa, slider, grid, audio. `AsyncStealthVerifier` is exported lazily from the root through a module `__getattr__`, and a subprocess lazy-import test checks that no heavy modules load. Test expectations were extended, not weakened. `test_default_policy_blocks_new_builtin_plugins` (parametrized over grid, slider and audio) checks SV_POLICY_DOMAIN with no clicks, typing, drags or media reads. The golden grid replay runs offline through `GeminiVisionProvider` with a fake client and checks the schema, the parts and the clicks [#tile1, #tile4, #submitBtn]. Fixtures are seeded, regenerate byte-identically and contain no `http`. The server adds a `.wav` MIME type and an optional integer tolerance for the slider. The E2E tests use `fixture_server` with `SB(headless=True)` on loopback only. CHANGELOG keeps `[Unreleased]` above `[0.1.0]`. README python blocks use valid constructors (`LocalWhisperAudioProvider()` defaults are valid). `verify.py` exited 0 with 563 tests passing.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `CHANGELOG.md`
  - `README.md`
  - `pyproject.toml`
  - `src/stealth_verify/__init__.py`
  - `src/stealth_verify/plugins/AGENTS.md`
  - `src/stealth_verify/plugins/__init__.py`
  - `tests/fixtures/generate.py`
  - `tests/fixtures/server.py`
  - `tests/unit/plugins/test_entry_points.py`
  - `tests/unit/test_fixture_server.py`
  - `tests/unit/test_fixtures_deterministic.py`
  - `tests/unit/test_lazy_imports.py`
  - `tests/unit/test_packaging.py`
  - `tests/unit/test_verifier.py`
  - `tests/unit/test_verifier_phase3_wiring.py`
  - `uv.lock`
  - `tests/e2e/test_async_verifier_e2e.py`
  - `tests/e2e/test_audio_e2e.py`
  - `tests/e2e/test_grid_e2e.py`
  - `tests/e2e/test_slider_e2e.py`
  - `tests/fixtures/pages/audio/`
  - `tests/fixtures/pages/grid/`
  - `tests/fixtures/pages/slider/`
  - `tests/golden/grid/`
  - `tests/golden/test_grid_golden.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Audio hints must set `challenge_type=ChallengeType.AUDIO`. Otherwise VisualQAPlugin (priority 50) claims the `input_selectors` first.; Slider E2E simulates a missing cv extra by monkeypatching sys.modules['cv2'] and sys.modules['numpy'] to None and using the `offset_calculator` seam.; OPEN QUESTION (user decision): should AudioPlugin keep `sends_to_external_ai=True` when used with LocalWhisperAudioProvider (fully local)? Today, enabling audio requires `external_ai.enabled=True` even for local Whisper. This is not yet recorded in the ledger or CHANGE_HISTORY.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-23 19:07] | Konu: Faz 1 - Contracts additive expansion & single-pass HTML snapshot enrichment
- **Görev / Amaç**: Show plugins images, buttons, audios, controls, textarea token fields and iframe data-attribute names in one sanitized HTML pass, with additive-only contract changes.
- **Yapılan Değişiklikler**:
  - Phase 1 meets its acceptance criteria. PageElement is frozen, uses extra='forbid' and describes every field. Text is sanitized and cut to 200 characters. width, height and data_index are ge=0. Every new field on PageSnapshot (images, buttons, audios, controls), IframeInfo.data_attrs and Detection (tile_selectors, slider_selector, track_selector, audio_selector) has a default. The five new ChallengeType members come after AUDIO. enum_values.json only gains entries. PageElement is exported from contracts and from the package root and is listed in EXPECTED_EXPORTS. _sanitize.py keeps a tag stack, handles void elements and counts siblings per parent for nth-of-type. Selector order is #id, then escaped [id=...], then [data-testid], then tag[name], then nth-of-type. Each category is capped at 64. Textarea elements become InputFields, and their content is kept out of dom_summary. Iframe data_attrs holds names only, sorted, deduplicated and capped at 16. Values from value/src/href/srcset/poster are dropped before attributes are stored. adapter.snapshot() passes the new tuples through and makes no new SeleniumBase calls. The privacy test covers value, src and srcset query strings, data-sitekey values, cookie script text and textarea secrets. verify.py exits 0: 572 tests passed and lint-imports kept 6 of 6 contracts.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/plan.json`
  - `.agents/loop/state.json`
  - `docs/PLAN.md`
  - `src/stealth_verify/__init__.py`
  - `src/stealth_verify/adapters/seleniumbase/_sanitize.py`
  - `src/stealth_verify/adapters/seleniumbase/adapter.py`
  - `src/stealth_verify/contracts/__init__.py`
  - `src/stealth_verify/contracts/models.py`
  - `src/stealth_verify/contracts/plugin.py`
  - `tests/unit/adapters/test_adapter.py`
  - `tests/unit/adapters/test_sanitize.py`
  - `tests/unit/contracts/snapshots/enum_values.json`
  - `tests/unit/contracts/snapshots/model_schemas.json`
  - `tests/unit/contracts/test_models.py`
  - `tests/unit/test_verifier.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Textareas now appear in snap.inputs. In Phase 2, _auto_select.find_answer_inputs must exclude provider token fields (g-recaptcha-response, h-captcha-response and the rest), or VisualQA may try to type into them.; The input InputField selector does not escape ids (old behavior), but PageElement selectors do. Do not assume the two selector strings are equal for the same element when the id has special characters.; The controls list includes every <input>, even hidden ones and submit buttons. Use input_type to filter.; The audio>source parent branch in the parser is dead code. Audios are recorded from the <audio> tag itself.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-23 19:42] | Konu: Faz 2 - Shared auto-selector engine & zero-hint VisualQAPlugin + AudioPlugin
- **Görev / Amaç**: Let VisualQA and Audio work with hint=None through a scored, threshold-gated discovery helper, while keeping explicit-hint behavior identical.
- **Yapılan Değişiklikler**:
  - Phase 2 (attempt 2) passes, and every acceptance criterion is met. `_auto_select.py` imports only `re` and `stealth_verify.contracts`; lint-imports kept all 6 contracts, and a test checks the imports by parsing the file (AST). VisualQA and Audio fill in their selectors automatically for zero-hint synthetic snapshots. Both return None for a login form with a logo, for a Turnstile token page, and for a plain podcast audio element; VisualQA also declines when an audio challenge is present. The explicit-hint detect path in VisualQA (hint has image_selector or input_selectors) is unchanged. The Audio hint path is unchanged too: the attempt-1 regression, where a URL change made verify succeed while audio markers remained, is fixed and covered by a new test. solve() now takes selectors from the hint first, then from the Detection, and still raises the same SV_CONFIG_INVALID terminal errors when neither has them. Zero-hint verify() returns False when the challenge image or answer input is still there on the same URL, and returns True only when they are gone or the URL changed after solve(). The diff only adds tests; no existing test was edited, deleted or skipped. There are no new dependencies, no stealth code, no secrets, and nothing that needs Python 3.11+. verify.py exited 0 with 614 tests passing. One concurrency issue in verify() is listed as the first warning; it is not a rubric item, so it does not block.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `src/stealth_verify/plugins/audio.py`
  - `src/stealth_verify/plugins/visual_qa.py`
  - `tests/unit/plugins/test_audio.py`
  - `tests/unit/plugins/test_visual_qa.py`
  - `src/stealth_verify/plugins/_auto_select.py`
  - `tests/unit/plugins/test_auto_select.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - VisualQAPlugin and AudioPlugin store `_last_solve_url` on the plugin instance, which is not safe under concurrency. Move this per-call state to the context in a later step.; is_dangerous treats 'logo' as dangerous, so any image or button whose id, class or text contains a whole-word 'logo' (camelCase is split) is never picked.; find_answer_inputs filters out inputs with type hidden/email/password, textarea controls, provider token fields and dangerous fields. When any eligible input shares the anchor's form_id or parent_group, only those co-located inputs are returned, in snapshot order.; find_submit_button excludes 'login/sign in/refresh/reset' texts unless a positive word also matches. Dangerous buttons are always excluded.; The explicit-hint path in VisualQA.detect() applies only when the hint has image_selector or input_selectors. A hint with only challenge_type set (VISUAL_QA or None) falls through to auto-discovery.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 2)

### 🕒 [2026-12-23 19:56] | Konu: Faz 3 - Zero-hint GridPlugin + SliderPlugin & concrete verify()
- **Görev / Amaç**: Extend auto-discovery to grid tile groups and slider handles so Grid and Slider work with hint=None, keeping ChallengeHint precedence and the [cv] lazy-import behavior.
- **Yapılan Değişiklikler**:
  - Phase 3 meets every task and acceptance criterion. find_grid accepts groups of 4/6/9/12/16 non-dangerous tiles. It orders them by data_index when all are present, otherwise by DOM order. It rejects nav/menu groups, tiny icon groups and plain button groups, and resolves the submit button through find_submit_button. find_slider scores role='slider', non-form controls, range inputs and the slider/handle/knob/thumb tokens, rejects dangerous controls and provider widgets, and resolves the track/piece and background image. has_grid_challenge and has_slider_challenge now call the real finders, so VisualQA's cross-type exclusion is real. A new test (test_zero_hint_visual_qa_real_grid_and_slider_guards) confirms VisualQA does not claim grid or slider snapshots. Grid and Slider detect() use the hint first; a typed hint without selectors is auto-filled. hint=None uses auto-discovery at confidence 0.75, then falls back to the old heuristics at 0.55. solve() uses hint selectors first, then det selectors. verify() succeeds only on concrete clearance: the URL changed, or the tracked selectors are gone, and challenge text markers always force False. The cv2/numpy import is still lazy inside _cv_gap_offset, the offset_calculator seam is kept, and a zero-hint test confirms SV_EXTRA_MISSING. _auto_select imports only re and contracts, and lint-imports kept all 6 contracts. Existing grid/slider/visual_qa tests are still there and pass. verify.py exited 0 with 631 tests passed. No hard-boundary violation and no new dependencies.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `src/stealth_verify/plugins/_auto_select.py`
  - `src/stealth_verify/plugins/grid.py`
  - `src/stealth_verify/plugins/slider.py`
  - `tests/unit/plugins/test_auto_select.py`
  - `tests/unit/plugins/test_grid.py`
  - `tests/unit/plugins/test_slider.py`
  - `tests/unit/plugins/test_visual_qa.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Plugin instances keep _last_solve_url between solve() and verify(), so they are not safe for concurrent runs.; In find_grid, dangerous tiles are filtered before the size check.; The slider image picker leaves out the chosen track_selector so the background and the piece stay distinct.
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-23 20:09] | Konu: Faz 4 - UpstreamCaptchaPlugin (reCAPTCHA, hCaptcha, DataDome, Friendly Captcha + F1 FunCaptcha) & registration
- **Görev / Amaç**: Delegate SeleniumBase-supported standard widgets to SOLVE_CHAIN with concrete verification, classify FunCaptcha and return UNSUPPORTED cleanly, and register the plugin.
- **Yapılan Değişiklikler**:
  - Phase 4 meets its acceptance criteria. UpstreamCaptchaPlugin has the required attributes: name 'upstream_captcha', ClassVar challenge_type UNKNOWN, priority 90, requires frozenset(), and sends_to_external_ai False. It imports SOLVE_CHAIN from plugins.turnstile, and turnstile.py is unmodified. The provider table is pure data. google.com and gstatic.com iframes match only with corroboration from an iframe title, a g-recaptcha-response token or a g-recaptcha control. FunCaptcha is checked first, so it wins when its markers are present. Detection confidences are 1.0 for a hint, 0.95 for an iframe, 0.9 for a token and 0.8 for a control. A FunCaptcha detection makes solve() raise CapabilityMissingError with the exact message and SV_CAP_MISSING before it touches the adapter. Other providers run the first SOLVE_CHAIN capability once, or raise SV_CAP_MISSING if none is present. verify() follows the Turnstile pattern and always returns False for FunCaptcha. The plugin is registered in default_plugins(), __all__ and the pyproject entry points. uv.lock, the version and the dependencies are unchanged. The plugins layer has no SeleniumBase or google.genai import, and lint-imports kept all 6 contracts. I confirmed with Grep that the v4.60.4 reference under seleniumbase/ contains no 'funcaptcha' or 'arkose', which supports the docstring's claim. The orchestrator maps CapabilityMissingError to SV_CAP_MISSING / UNSUPPORTED. Tests cover every required scenario, including the Orchestrator and StealthVerifier UNSUPPORTED flow with adapter.ran == []. verify.py exits 0 with 697 tests passing.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `pyproject.toml`
  - `src/stealth_verify/plugins/__init__.py`
  - `tests/unit/core/test_registry.py`
  - `tests/unit/plugins/test_entry_points.py`
  - `tests/unit/test_lazy_imports.py`
  - `tests/unit/test_packaging.py`
  - `tests/unit/test_verifier_phase3_wiring.py`
  - `src/stealth_verify/plugins/upstream_captcha.py`
  - `tests/unit/plugins/test_upstream_captcha.py`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - A hint whose challenge_type is any other non-None type (including TURNSTILE, NONE and UNKNOWN) makes detect() return None. A hint with challenge_type=None falls through to the heuristics.; verify() returns True as soon as a matching token input has filled=True, even if the provider iframe is still present.; Any later change to the entry points needs `uv sync --locked` to refresh editable metadata; uv.lock must stay byte-identical (test_packaging checks this).
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

### 🕒 [2026-12-23 20:23] | Konu: Faz 5 - Zero-hint E2E, upstream_captcha synthetic fixtures & E2E, documentation
- **Görev / Amaç**: Prove zero-hint operation end to end with real headless SeleniumBase on loopback fixtures, cover upstream_captcha detection, delegation, verify and FunCaptcha UNSUPPORTED offline, and document the change.
- **Yapılan Değişiklikler**:
  - Phase 5 meets every acceptance criterion. verify.py exited 0 with 703 tests passed, and sync_agent_config, ruff, mypy, lint-imports and doctor are all green. Zero-hint (hint=None) E2E tests for visual_qa, grid, slider and audio were added alongside the existing hint tests and assert Status.SOLVED. The diff only adds to the four E2E files; the hint tests are untouched. The grid and audio index.html changes (the #gridTiles container and the input placeholder) now come from generate.py, and test_fixtures_deterministic checks them byte-for-byte. Five upstream_captcha fixtures are generated deterministically. They use srcdoc iframes, title and data-* markers, and token inputs or textareas, with inline JS that fills the token on a local click. They contain no 'http' strings, and the existing rglob guard now also scans them. test_upstream_captcha_e2e.py uses real SeleniumBaseAdapter snapshots over loopback. It checks detection, checks that verify() is False before the simulated clearance and True after it, and checks UNSUPPORTED/SV_CAP_MISSING for the token providers and for FunCaptcha (F1), with no GUI or CDP solve. README, plugins/AGENTS.md and CHANGELOG [Unreleased] are updated, and the docs and CHANGELOG tests pass. No hard boundary is crossed, there are no new dependencies, nothing is weakened, and nothing needs Python 3.11+.
- **Değiştirilen Dosyalar**:
  - `.agents/loop/state.json`
  - `CHANGELOG.md`
  - `README.md`
  - `src/stealth_verify/plugins/AGENTS.md`
  - `tests/e2e/test_audio_e2e.py`
  - `tests/e2e/test_grid_e2e.py`
  - `tests/e2e/test_slider_e2e.py`
  - `tests/e2e/test_visual_qa_e2e.py`
  - `tests/fixtures/generate.py`
  - `tests/fixtures/pages/audio/challenge/index.html`
  - `tests/fixtures/pages/grid/challenge/index.html`
  - `tests/unit/test_fixtures_deterministic.py`
  - `tests/e2e/test_upstream_captcha_e2e.py`
  - `tests/fixtures/pages/upstream_captcha/`
- **Etki Alanı & Potansiyel Riskler (Blast Radius)**:
  - Offline fixtures cannot hold provider hostnames because the guard test rejects any 'http' in fixture HTML/JSON. DataDome matches only on iframe src_domain, so its E2E injects src_domain through model_copy, and the raw snapshot must not detect.; A headless SB(headless=True) session in WEBDRIVER mode has none of the SOLVE_CHAIN capabilities, so supported upstream providers return UNSUPPORTED/SV_CAP_MISSING in E2E.; verify() sees a token as filled from InputField.filled, and the raw token value must never appear in model_dump_json().
- **Doğrulama / Test**:
  - Test komutu: `uv run python scripts/verify.py` -> PASS | Claude Review (`claude-opus-5-5`): **PASS** (deneme: 1)

