"""Client-side rate limiting that *waits* instead of retrying into 429s (ADR-0009).

Every admitted call is an event ``(provider, model, ts, tokens)`` in SQLite, so the day
counters survive restarts of a multi-day ingest. Per-minute (RPM/TPM) and per-day (RPD/TPD)
usage are both read from those events over a sliding window.

- RPM/TPM full → sleep until the window frees up (bounded loop), then admit.
- RPD/TPD full → ``QuotaExhaustedError`` immediately; waiting a day inline is never right.
- Server headers (``x-ratelimit-*``) override the configured limits and add hints: when the
  server says the bucket is empty, we wait for its reset instead of finding out via a 429.
- A 429 is waited out only if ``retry-after`` is short; otherwise it raises without
  spending a retry.

Known gap, measured rather than assumed later: the local day window is a rolling 24h count,
while Groq appears to replenish requests gradually. The local count is the conservative one.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import NoReturn

from papertrail.domain.failures import QuotaExhaustedError
from papertrail.llm.clock import Clock
from papertrail.llm.spec import ModelKey

MINUTE_S = 60.0
DAY_S = 86_400.0

_DURATION_PART = re.compile(r"(\d+(?:\.\d+)?)(ms|h|m|s)")


def parse_duration_s(value: str | None) -> float | None:
    """Parse Groq's reset/retry formats: ``"2"``, ``"1.537s"``, ``"1m26.4s"``, ``"250ms"``."""
    if value is None:
        return None
    text = value.strip()
    try:
        return float(text)
    except ValueError:
        pass
    parts = _DURATION_PART.findall(text)
    if not parts or "".join(n + u for n, u in parts) != text:
        return None
    scale = {"h": 3600.0, "m": 60.0, "s": 1.0, "ms": 0.001}
    return sum(float(n) * scale[u] for n, u in parts)


@dataclass(frozen=True)
class Limits:
    rpm: int
    rpd: int
    tpm: int
    tpd: int


@dataclass
class _ServerHint:
    remaining_requests: int | None = None
    requests_reset_at: float | None = None
    remaining_tokens: int | None = None
    tokens_reset_at: float | None = None


class RateLimiter:
    def __init__(
        self, store_path: Path, defaults: Limits, clock: Clock, max_inline_wait_s: float
    ) -> None:
        store_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(store_path, check_same_thread=False)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, provider TEXT, "
            "model TEXT, ts REAL, tokens INTEGER)"
        )
        self._conn.commit()
        self._defaults = defaults
        self._limits: dict[ModelKey, Limits] = {}
        self._hints: dict[ModelKey, _ServerHint] = {}
        self._clock = clock
        self._max_inline_wait_s = max_inline_wait_s

    def limits_for(self, key: ModelKey) -> Limits:
        return self._limits.get(key, self._defaults)

    def _window(self, key: ModelKey, since: float) -> tuple[int, int, float | None]:
        count, tokens, oldest = self._conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(tokens), 0), MIN(ts) FROM events "
            "WHERE provider = ? AND model = ? AND ts > ?",
            (key.provider, key.model, since),
        ).fetchone()
        return int(count), int(tokens), oldest

    def _exhausted(self, key: ModelKey, reason: str, resets_at_ts: float | None) -> NoReturn:
        resets_at = datetime.fromtimestamp(resets_at_ts, UTC) if resets_at_ts else None
        raise QuotaExhaustedError(key.model, reason, resets_at)

    async def acquire(self, key: ModelKey, est_tokens: int) -> int:
        """Admit one call of ``est_tokens``, waiting on per-minute limits. Returns a ticket."""
        limits = self.limits_for(key)
        if est_tokens > limits.tpm:
            self._exhausted(key, f"one call needs ~{est_tokens} tokens > TPM {limits.tpm}", None)
        # Each wait lets at least one event leave the minute window, so this many
        # passes always suffice; the bound makes termination explicit.
        for _ in range(limits.rpm + 2):
            now = self._clock.now()
            day_n, day_tokens, day_oldest = self._window(key, now - DAY_S)
            day_reset = (day_oldest + DAY_S) if day_oldest is not None else None
            if day_n + 1 > limits.rpd:
                self._exhausted(key, f"RPD {limits.rpd} reached", day_reset)
            if day_tokens + est_tokens > limits.tpd:
                self._exhausted(key, f"TPD {limits.tpd} would be exceeded", day_reset)

            wait = self._server_wait(key, est_tokens, now)
            if wait is None:
                min_n, min_tokens, min_oldest = self._window(key, now - MINUTE_S)
                if min_oldest is not None and (
                    min_n + 1 > limits.rpm or min_tokens + est_tokens > limits.tpm
                ):
                    wait = min_oldest + MINUTE_S - now
            if wait is None:
                cur = self._conn.execute(
                    "INSERT INTO events (provider, model, ts, tokens) VALUES (?, ?, ?, ?)",
                    (key.provider, key.model, now, est_tokens),
                )
                self._conn.commit()
                assert cur.lastrowid is not None
                return cur.lastrowid
            await self._clock.sleep(max(wait, 0.0))
        self._exhausted(key, "rate window did not free up within the wait bound", None)

    def _server_wait(self, key: ModelKey, est_tokens: int, now: float) -> float | None:
        """Wait the server's own reset when its headers say the bucket can't take this call."""
        hint = self._hints.get(key)
        if hint is None:
            return None
        if (
            hint.remaining_requests == 0
            and hint.requests_reset_at is not None
            and hint.requests_reset_at > now
        ):
            wait = hint.requests_reset_at - now
            if wait > self._max_inline_wait_s:
                # The server's own limit, so a stop our ledger cannot explain (2026-12-18) can be.
                reason = f"server reports no requests left (its limit: {self.limits_for(key).rpd})"
                self._exhausted(key, reason, hint.requests_reset_at)
            return wait
        if (
            hint.remaining_tokens is not None
            and hint.remaining_tokens < est_tokens
            and hint.tokens_reset_at is not None
            and hint.tokens_reset_at > now
        ):
            return hint.tokens_reset_at - now
        return None

    def record(self, ticket: int, actual_tokens: int) -> None:
        """Replace an admitted call's estimate with what it really used (0 if it failed)."""
        self._conn.execute("UPDATE events SET tokens = ? WHERE id = ?", (actual_tokens, ticket))
        self._conn.commit()

    def observe_headers(self, key: ModelKey, headers: Mapping[str, str]) -> None:
        """Take limits and remaining-capacity hints from ``x-ratelimit-*`` response headers."""
        h = {k.lower(): v for k, v in headers.items()}
        now = self._clock.now()
        limits = self.limits_for(key)
        if (v := h.get("x-ratelimit-limit-requests")) and v.isdigit():
            limits = replace(limits, rpd=int(v))
        if (v := h.get("x-ratelimit-limit-tokens")) and v.isdigit():
            limits = replace(limits, tpm=int(v))
        self._limits[key] = limits

        hint = _ServerHint()
        if (v := h.get("x-ratelimit-remaining-requests")) and v.isdigit():
            hint.remaining_requests = int(v)
        if (d := parse_duration_s(h.get("x-ratelimit-reset-requests"))) is not None:
            hint.requests_reset_at = now + d
        if (v := h.get("x-ratelimit-remaining-tokens")) and v.isdigit():
            hint.remaining_tokens = int(v)
        if (d := parse_duration_s(h.get("x-ratelimit-reset-tokens"))) is not None:
            hint.tokens_reset_at = now + d
        self._hints[key] = hint

    def server_state(self, key: ModelKey) -> dict[str, float | int | None]:
        """What the server last said about this bucket, with resets as seconds from now."""
        hint = self._hints.get(key, _ServerHint())
        now = self._clock.now()

        def until(ts: float | None) -> float | None:
            return None if ts is None else max(ts - now, 0.0)

        return {
            "remaining_requests": hint.remaining_requests,
            "requests_reset_in_s": until(hint.requests_reset_at),
            "remaining_tokens": hint.remaining_tokens,
            "tokens_reset_in_s": until(hint.tokens_reset_at),
        }

    def on_429(self, key: ModelKey, retry_after_s: float | None) -> float:
        """How long to wait before retrying a 429, or raise if it is not worth waiting inline."""
        wait = retry_after_s if retry_after_s is not None else MINUTE_S
        if wait > self._max_inline_wait_s:
            self._exhausted(key, f"429 with retry-after {wait:.0f}s", self._clock.now() + wait)
        return wait
