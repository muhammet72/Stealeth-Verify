# ADR 0002: PyPI Package Name Check (`stealth-verify`)

- **Status:** Accepted
- **Date:** 2026-12-22

## Context

Phase 0 requires verifying whether the chosen distribution name `stealth-verify` (Python import package `stealth_verify`) is available on PyPI before locking public packaging metadata and documentation.

## Check Method and Results

Queried PyPI's JSON API on **2026-12-22** using Python `httpx.get(..., timeout=15, follow_redirects=False)` (no `curl`, no browser):

| Queried URL | HTTP Status | Interpretation |
| --- | --- | --- |
| `https://pypi.org/pypi/stealth-verify/json` | `404` | No published project found |
| `https://pypi.org/pypi/stealth_verify/json` | `404` | No published project found |

## PEP 503 Normalization Note

Per **PEP 503** (Simple Repository API), PyPI normalizes project names by lowercasing and collapsing runs of `-`, `_`, and `.` into a single `-`. Both `stealth-verify` and `stealth_verify` therefore map to the same canonical name (`stealth-verify`). Checking both spellings confirms neither variant is registered.

## Decision

Both spellings returned HTTP `404`. The name is currently **available** on PyPI — **keep `stealth-verify`** as the distribution name and `stealth_verify` as the import package name.

> **Caveat:** Availability reflects a point-in-time check on `2026-12-22`. The name is not reserved until the first release is uploaded. Re-check before publishing `v0.1.0` in Phase 4.

## Pre-release re-check (2026-12-22)

Re-queried PyPI's JSON API using Python `httpx.get(..., timeout=15, follow_redirects=False)` (no `curl`, no browser):

| Queried URL | HTTP Status | Interpretation |
| --- | --- | --- |
| `https://pypi.org/pypi/stealth-verify/json` | `404` | No published project found |
| `https://pypi.org/pypi/stealth_verify/json` | `404` | No published project found |

Both spellings still return HTTP `404`, so `stealth-verify` remains available for the `v0.1.0` release.
