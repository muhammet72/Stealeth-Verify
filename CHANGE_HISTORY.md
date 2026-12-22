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

