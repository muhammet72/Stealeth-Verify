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
