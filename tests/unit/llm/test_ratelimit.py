"""The limiter waits on per-minute limits, refuses on per-day limits, and survives restarts."""

from __future__ import annotations

from pathlib import Path

import pytest

from papertrail.domain.failures import QuotaExhaustedError
from papertrail.llm.ratelimit import Limits, RateLimiter, parse_duration_s
from papertrail.llm.spec import ModelKey
from tests.unit.llm.fakes import FakeClock

KEY = ModelKey("groq", "fake-small")
LIMITS = Limits(rpm=30, rpd=1000, tpm=8000, tpd=200_000)


def _limiter(tmp_path: Path, clock: FakeClock, limits: Limits = LIMITS) -> RateLimiter:
    return RateLimiter(tmp_path / "rl.sqlite", limits, clock, max_inline_wait_s=90.0)


async def test_full_tpm_window_waits_instead_of_calling(tmp_path: Path) -> None:
    clock = FakeClock()
    limiter = _limiter(tmp_path, clock)
    await limiter.acquire(KEY, 5000)
    clock.t += 10

    await limiter.acquire(KEY, 5000)  # 10 000 > 8 000 TPM: must wait for the first to age out

    assert clock.slept == [pytest.approx(50.0)]


async def test_full_rpm_window_waits(tmp_path: Path) -> None:
    clock = FakeClock()
    limiter = _limiter(tmp_path, clock, Limits(rpm=2, rpd=1000, tpm=8000, tpd=200_000))
    await limiter.acquire(KEY, 1)
    await limiter.acquire(KEY, 1)

    await limiter.acquire(KEY, 1)

    assert clock.slept == [pytest.approx(60.0)]


async def test_day_counters_persist_across_restarts(tmp_path: Path) -> None:
    clock = FakeClock()
    limits = Limits(rpm=30, rpd=2, tpm=8000, tpd=200_000)
    first = _limiter(tmp_path, clock, limits)
    await first.acquire(KEY, 1)
    clock.t += 61
    await first.acquire(KEY, 1)

    restarted = _limiter(tmp_path, clock, limits)  # new process, same store
    clock.t += 61
    with pytest.raises(QuotaExhaustedError) as exc:
        await restarted.acquire(KEY, 1)
    assert exc.value.resets_at is not None
    assert clock.slept == []  # a day limit is never waited out inline


async def test_tpd_refuses_and_record_reconciles_estimates(tmp_path: Path) -> None:
    clock = FakeClock()
    limiter = _limiter(tmp_path, clock, Limits(rpm=30, rpd=1000, tpm=8000, tpd=10_000))
    ticket = await limiter.acquire(KEY, 8000)
    limiter.record(ticket, 100)  # the call really used far less than estimated
    clock.t += 61

    await limiter.acquire(KEY, 8000)  # fits only because the estimate was replaced
    clock.t += 61
    with pytest.raises(QuotaExhaustedError):
        await limiter.acquire(KEY, 8000)


async def test_a_call_larger_than_tpm_is_refused_up_front(tmp_path: Path) -> None:
    limiter = _limiter(tmp_path, FakeClock())
    with pytest.raises(QuotaExhaustedError):
        await limiter.acquire(KEY, 9000)


def test_429_short_wait_is_returned_long_wait_raises(tmp_path: Path) -> None:
    limiter = _limiter(tmp_path, FakeClock())
    assert limiter.on_429(KEY, 2.0) == 2.0
    with pytest.raises(QuotaExhaustedError):
        limiter.on_429(KEY, 3600.0)


async def test_server_headers_override_limits_and_trigger_waits(tmp_path: Path) -> None:
    clock = FakeClock()
    limiter = _limiter(tmp_path, clock)
    # Header values as observed from Groq on 2026-12-03.
    limiter.observe_headers(
        KEY,
        {
            "x-ratelimit-limit-requests": "1000",
            "x-ratelimit-limit-tokens": "6000",
            "x-ratelimit-remaining-requests": "999",
            "x-ratelimit-remaining-tokens": "100",
            "x-ratelimit-reset-requests": "1m26.4s",
            "x-ratelimit-reset-tokens": "1.537s",
        },
    )
    assert limiter.limits_for(KEY).tpm == 6000

    await limiter.acquire(KEY, 500)  # server has only 100 tokens left: wait for its reset

    assert clock.slept == [pytest.approx(1.537)]


async def test_server_state_reports_resets_relative_to_now(tmp_path: Path) -> None:
    clock = FakeClock()
    limiter = _limiter(tmp_path, clock)
    assert limiter.server_state(KEY)["remaining_requests"] is None  # nothing observed yet

    limiter.observe_headers(
        KEY,
        {
            "x-ratelimit-remaining-requests": "980",
            "x-ratelimit-reset-requests": "28m48s",
            "x-ratelimit-remaining-tokens": "6238",
            "x-ratelimit-reset-tokens": "13s",
        },
    )
    await clock.sleep(20.0)

    state = limiter.server_state(KEY)
    assert state["remaining_requests"] == 980
    assert state["requests_reset_in_s"] == pytest.approx(1728.0 - 20.0)
    assert state["remaining_tokens"] == 6238
    assert state["tokens_reset_in_s"] == 0.0  # already past: clamped, never negative


async def test_server_says_no_requests_left_waits_short_resets(tmp_path: Path) -> None:
    clock = FakeClock()
    limiter = _limiter(tmp_path, clock)
    limiter.observe_headers(
        KEY, {"x-ratelimit-remaining-requests": "0", "x-ratelimit-reset-requests": "1m26.4s"}
    )
    await limiter.acquire(KEY, 1)
    assert clock.slept == [pytest.approx(86.4)]

    limiter.observe_headers(
        KEY, {"x-ratelimit-remaining-requests": "0", "x-ratelimit-reset-requests": "2h0m0s"}
    )
    with pytest.raises(QuotaExhaustedError):
        await limiter.acquire(KEY, 1)


@pytest.mark.parametrize(
    ("raw", "seconds"),
    [
        ("2", 2.0),
        ("1.537s", 1.537),
        ("1m26.4s", 86.4),
        ("250ms", 0.25),
        ("2h3m4s", 7384.0),
        (None, None),
        ("soon", None),
    ],
)
def test_parse_duration(raw: str | None, seconds: float | None) -> None:
    assert parse_duration_s(raw) == (pytest.approx(seconds) if seconds is not None else None)
