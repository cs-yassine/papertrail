"""The guarded call end to end, with only the network faked.

Covers the spec's acceptance tests (429 honouring retry-after, BudgetExceeded *before* the
call, empty completion raises) plus the routing rules: EXTRACTION never falls back,
ADJUDICATE does and records who served it.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from papertrail.domain.budget import Budget
from papertrail.domain.failures import (
    BudgetExceeded,
    BudgetScopeMissingError,
    CacheMissError,
    EmptyCompletionError,
    QuotaExhaustedError,
    ReasoningBudgetExhaustedError,
    RetriableLLMError,
)
from papertrail.domain.tasks import Task
from papertrail.llm.budget import budget_scope
from papertrail.llm.cache import CacheMode
from papertrail.llm.router import get_model
from papertrail.llm.spec import RateLimitedError
from tests.unit.llm.fakes import (
    FALLBACK,
    LARGE,
    SMALL,
    FakeTransport,
    Reply,
    make_runtime,
    roomy_budget,
)


async def test_429_with_short_retry_after_waits_then_succeeds(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [RateLimitedError(2.0, {"retry-after": "2"}), Reply()]})
    runtime, _, clock = make_runtime(tmp_path, transport)

    with budget_scope(roomy_budget()):
        msg = await get_model(Task.GRADE, runtime).ainvoke("q")

    assert msg.text == '{"ok": true}'
    assert len(transport.calls) == 2
    assert clock.slept == [2.0]


async def test_429_with_long_retry_after_raises_without_retrying(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [RateLimitedError(3600.0, {})]})
    runtime, _, clock = make_runtime(tmp_path, transport)

    with budget_scope(roomy_budget()), pytest.raises(QuotaExhaustedError):
        await get_model(Task.GRADE, runtime).ainvoke("q")

    assert len(transport.calls) == 1
    assert clock.slept == []


async def test_adjudicate_falls_back_on_quota_and_records_who_served(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [RateLimitedError(3600.0, {})], FALLBACK: [Reply()]})
    runtime, recorder, _ = make_runtime(tmp_path, transport)

    with budget_scope(roomy_budget()):
        msg = await get_model(Task.ADJUDICATE, runtime).ainvoke("q")

    assert msg.response_metadata["served_by"] == FALLBACK
    assert [r.served_by for r in recorder.calls] == [FALLBACK]
    assert recorder.calls[0].requested_model == FALLBACK


async def test_extraction_never_falls_back(tmp_path: Path) -> None:
    # A fallback model is scripted; if routing ever used it, this test would not raise.
    transport = FakeTransport({LARGE: [RateLimitedError(3600.0, {})], FALLBACK: [Reply()]})
    runtime, _, _ = make_runtime(tmp_path, transport)

    with budget_scope(roomy_budget()), pytest.raises(QuotaExhaustedError):
        await get_model(Task.EXTRACTION, runtime).ainvoke("q")

    assert transport.calls_to(FALLBACK) == []


async def test_budget_exceeded_is_raised_before_any_call(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [Reply()]})
    runtime, _, _ = make_runtime(tmp_path, transport)
    tight = Budget(
        max_input_tokens=1_000, max_output_tokens=100, max_llm_calls=8, max_cost_usd=1.0
    )  # GRADE's max_tokens (2000) cannot fit in 100

    with budget_scope(tight), pytest.raises(BudgetExceeded):
        await get_model(Task.GRADE, runtime).ainvoke("q")

    assert transport.calls == []


async def test_no_budget_scope_means_no_call(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [Reply()]})
    runtime, _, _ = make_runtime(tmp_path, transport)

    with pytest.raises(BudgetScopeMissingError):
        await get_model(Task.GRADE, runtime).ainvoke("q")

    assert transport.calls == []


async def test_empty_length_escalates_once_then_raises(tmp_path: Path) -> None:
    empty = Reply(content="", finish_reason="length", output_tokens=2000, reasoning_tokens=2000)
    transport = FakeTransport({LARGE: [empty, empty]})
    runtime, recorder, _ = make_runtime(tmp_path, transport)

    with budget_scope(roomy_budget()) as ledger, pytest.raises(ReasoningBudgetExhaustedError):
        await get_model(Task.EXTRACTION, runtime).ainvoke("q")

    sizes = [spec.max_tokens for spec in transport.calls_to(LARGE)]
    assert sizes == [2000, 4000]  # one escalation by the configured factor, never a same-size retry
    assert ledger.budget.used_output_tokens == 4000  # empty calls still spend tokens
    # ...and both appear in the call log, so audits and eval accounting see the wasted tokens.
    assert [c.usage.reasoning_tokens for c in recorder.calls] == [2000, 2000]


async def test_empty_length_recovers_after_escalation(tmp_path: Path) -> None:
    empty = Reply(content="", finish_reason="length")
    transport = FakeTransport({LARGE: [empty, Reply(content="claims")]})
    runtime, _, _ = make_runtime(tmp_path, transport)

    with budget_scope(roomy_budget()):
        msg = await get_model(Task.EXTRACTION, runtime).ainvoke("q")

    assert msg.text == "claims"


async def test_escalation_is_capped_by_the_ceiling(tmp_path: Path) -> None:
    empty = Reply(content="", finish_reason="length")
    transport = FakeTransport({LARGE: [empty]})
    runtime, _, _ = make_runtime(tmp_path, transport, llm_max_tokens_ceiling=2000)

    with budget_scope(roomy_budget()), pytest.raises(ReasoningBudgetExhaustedError):
        await get_model(Task.EXTRACTION, runtime).ainvoke("q")

    assert len(transport.calls) == 1  # already at the ceiling: no escalation possible


async def test_empty_stop_raises_and_falls_back_where_allowed(tmp_path: Path) -> None:
    empty = Reply(content="  ", finish_reason="stop")

    transport = FakeTransport({SMALL: [empty]})
    runtime, _, _ = make_runtime(tmp_path, transport)
    with budget_scope(roomy_budget()), pytest.raises(EmptyCompletionError):
        await get_model(Task.GRADE, runtime).ainvoke("q")

    transport = FakeTransport({SMALL: [empty], FALLBACK: [Reply()]})
    runtime, _, _ = make_runtime(tmp_path, transport)
    with budget_scope(roomy_budget()):
        msg = await get_model(Task.ADJUDICATE, runtime).ainvoke("q")
    assert msg.response_metadata["served_by"] == FALLBACK


async def test_server_errors_back_off_then_give_up_at_the_attempt_cap(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [RetriableLLMError("503")] * 3})
    runtime, _, clock = make_runtime(tmp_path, transport)

    with budget_scope(roomy_budget()), pytest.raises(RetriableLLMError):
        await get_model(Task.GRADE, runtime).ainvoke("q")

    assert len(transport.calls) == 3
    assert clock.slept == [2.0, 4.0]


async def test_cache_hit_makes_no_call_and_replay_miss_fails(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [Reply(content="first")]})
    runtime, _, _ = make_runtime(tmp_path, transport, cache_mode=CacheMode.READ_WRITE)
    with budget_scope(roomy_budget()):
        model = get_model(Task.GRADE, runtime)
        await model.ainvoke("q")
        again = await model.ainvoke("q")
    assert again.text == "first"
    assert again.response_metadata["cached"] is True
    assert len(transport.calls) == 1

    replay_transport = FakeTransport({})
    replay, _, _ = make_runtime(tmp_path, replay_transport, cache_mode=CacheMode.REPLAY_ONLY)
    with budget_scope(roomy_budget()):
        assert (await get_model(Task.GRADE, replay).ainvoke("q")).text == "first"
        with pytest.raises(CacheMissError):
            await get_model(Task.GRADE, replay).ainvoke("a question never recorded")
    assert replay_transport.calls == []


async def test_budget_is_shared_across_concurrent_calls_through_fallbacks(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [Reply(input_tokens=10, output_tokens=5)] * 4})
    runtime, _, _ = make_runtime(tmp_path, transport)

    with budget_scope(roomy_budget()) as ledger:
        model = get_model(Task.ADJUDICATE, runtime)  # RunnableWithFallbacks
        await model.abatch([f"q{i}" for i in range(4)], config={"max_concurrency": 4})

    assert ledger.budget.llm_calls == 4
    assert ledger.budget.used_input_tokens == 40
    assert ledger.budget.used_output_tokens == 20


async def test_concurrent_calls_cannot_jointly_overspend(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [Reply()] * 4})
    runtime, _, _ = make_runtime(tmp_path, transport)
    two_calls = Budget(
        max_input_tokens=1_000_000, max_output_tokens=4_000, max_llm_calls=8, max_cost_usd=1.0
    )  # room for exactly two GRADE calls at max_tokens 2000

    with budget_scope(two_calls):
        model = get_model(Task.GRADE, runtime)
        results = await asyncio.gather(
            *(model.ainvoke(f"q{i}") for i in range(4)), return_exceptions=True
        )

    assert sum(isinstance(r, BudgetExceeded) for r in results) == 2
    assert len(transport.calls) == 2


async def test_list_price_cost_is_recorded_and_unpriced_is_flagged(tmp_path: Path) -> None:
    transport = FakeTransport({SMALL: [Reply(input_tokens=1_000_000, output_tokens=0)]})
    runtime, recorder, _ = make_runtime(
        tmp_path, transport, llm_list_prices_per_mtok={SMALL: (0.5, 1.0)}
    )
    with budget_scope(roomy_budget()) as ledger:
        await get_model(Task.GRADE, runtime).ainvoke("q")
    assert recorder.calls[0].priced is True
    assert recorder.calls[0].list_cost_usd == pytest.approx(0.5)
    assert ledger.budget.cost_usd == pytest.approx(0.5)

    transport = FakeTransport({LARGE: [Reply()]})
    runtime, recorder, _ = make_runtime(tmp_path, transport)
    with budget_scope(roomy_budget()):
        await get_model(Task.EXTRACTION, runtime).ainvoke("q")
    assert recorder.calls[0].priced is False
