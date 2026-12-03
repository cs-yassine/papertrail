# ADR-0009: The rate limiter waits for capacity; it does not retry into 429s

**Status:** accepted
**Date:** 2026-12-03
**Phase:** P1

## Context
Groq's free tier limits each model separately, to 30 RPM / 1K RPD / 8K TPM / 200K TPD (console, 2026-12-03).
Ingestion will span days. A generic retry-with-backoff (e.g. `tenacity` on 429) spends requests
and RPD on calls that are certain to fail, and it can burn a day's quota on retries alone.

## Decision
`llm/ratelimit.py` records every admitted call as an event in SQLite, keyed by `(provider, model)`.
It reads usage over sliding minute and 24-hour windows, so counters survive restarts.
- **Minute limits (RPM/TPM):** `acquire` sleeps until the window frees up. The loop is bounded by `rpm + 2` passes.
- **Day limits (RPD/TPD):** raises `QuotaExhaustedError(resets_at)` immediately, and the caller stops cleanly.
- **Server headers:** `x-ratelimit-*` override configured limits. When the server says the bucket is empty, the call waits for the server's reset.
- **429 responses:** a 429 with a short `retry-after` (≤ `ratelimit_max_inline_wait_s`) is waited out and counts toward `llm_max_attempts`. A longer one raises without spending a retry.
- **Errors:** only 5xx and network errors get exponential backoff. `tenacity` is not used, since this one hand-written loop covers all three cases.

## Consequences
- An ingest run can be killed and restarted without losing count of the day's usage.
- The local day window is a rolling 24-hour count. Groq appears to refill gradually (`reset-requests` "1m26.4s"), so the local count is conservative and may stop slightly early.
- Estimated tokens are replaced by real usage after each call, so the limiter's TPM view stays honest.
