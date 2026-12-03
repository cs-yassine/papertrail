"""The contextvar scope fails closed, nests correctly, and reservations are released."""

from __future__ import annotations

import pytest

from papertrail.domain.budget import Budget, Usage
from papertrail.domain.failures import BudgetExceeded, BudgetScopeMissingError
from papertrail.llm.budget import budget_scope, current_budget


def _budget(max_calls: int = 2) -> Budget:
    return Budget(
        max_input_tokens=1000, max_output_tokens=1000, max_llm_calls=max_calls, max_cost_usd=1.0
    )


def test_no_scope_fails_closed() -> None:
    with pytest.raises(BudgetScopeMissingError):
        current_budget()


def test_nested_scope_is_restored_on_exit() -> None:
    with budget_scope(_budget()) as outer:
        with budget_scope(_budget()) as inner:
            assert current_budget() is inner
        assert current_budget() is outer
    with pytest.raises(BudgetScopeMissingError):
        current_budget()


async def test_release_frees_room_and_commit_records_usage() -> None:
    with budget_scope(_budget(max_calls=1)) as ledger:
        r = await ledger.reserve(10, 10)
        with pytest.raises(BudgetExceeded):
            await ledger.reserve(10, 10)  # the only call slot is reserved

        await ledger.release(r)  # e.g. the call failed before completing
        r2 = await ledger.reserve(10, 10)
        await ledger.commit(r2, Usage(input_tokens=12, output_tokens=3, reasoning_tokens=1), 0.0)

    assert ledger.budget.llm_calls == 1
    assert ledger.budget.used_input_tokens == 12
    assert ledger.budget.used_reasoning_tokens == 1
