"""Pure budget arithmetic: each limit trips on its own, reservations count, ``add`` is immutable."""

from __future__ import annotations

import pytest

from papertrail.domain.budget import Budget, Usage
from papertrail.domain.failures import EmptyCompletionError, ReasoningBudgetExhaustedError


def _budget(**used: float) -> Budget:
    return Budget(
        max_input_tokens=1000,
        max_output_tokens=500,
        max_llm_calls=3,
        max_cost_usd=0.01,
        **used,
    )


def test_fresh_budget_admits_a_call_that_fits() -> None:
    assert _budget().would_exceed(est_input=900, max_output=500) is None


@pytest.mark.parametrize(
    ("used", "est_input", "max_output", "expected"),
    [
        ({"llm_calls": 3}, 1, 1, "llm_calls"),
        ({"used_input_tokens": 200}, 801, 1, "input tokens"),
        ({"used_output_tokens": 100}, 1, 401, "output tokens"),
        ({"cost_usd": 0.01}, 1, 1, "cost"),
    ],
)
def test_each_limit_trips_on_its_own(
    used: dict[str, float], est_input: int, max_output: int, expected: str
) -> None:
    reason = _budget(**used).would_exceed(est_input=est_input, max_output=max_output)
    assert reason is not None and expected in reason


def test_reserved_but_uncommitted_calls_count() -> None:
    budget = _budget()
    assert budget.would_exceed(est_input=400, max_output=200) is None
    # Fits alone, but not on top of 700 input tokens already admitted by another call.
    reason = budget.would_exceed(
        est_input=400, max_output=200, reserved_input=700, reserved_output=0, reserved_calls=1
    )
    assert reason is not None and "input tokens" in reason


def test_add_returns_new_budget_and_tracks_reasoning() -> None:
    budget = _budget()
    after = budget.add(Usage(input_tokens=10, output_tokens=7, reasoning_tokens=5), 0.001)

    assert budget.llm_calls == 0  # original untouched
    assert (after.used_input_tokens, after.used_output_tokens, after.used_reasoning_tokens) == (
        10,
        7,
        5,
    )
    assert after.llm_calls == 1
    assert after.cost_usd == pytest.approx(0.001)


def test_reasoning_exhaustion_is_an_empty_completion() -> None:
    # Callers that catch EmptyCompletionError must also catch the reasoning-budget case.
    err = ReasoningBudgetExhaustedError("m", "length")
    assert isinstance(err, EmptyCompletionError)
    assert err.finish_reason == "length"
