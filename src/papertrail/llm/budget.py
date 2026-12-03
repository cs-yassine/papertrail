"""The budget ledger, reached through a ``ContextVar`` so no call site can forget it (ADR-0008).

Whoever owns a unit of work (the agent harness per request, ingestion per paper, linking per
anchor claim) opens ``budget_scope(budget)``. Every LLM call then does
``current_budget().reserve(...)`` *before* touching the network. With no scope open it raises
``BudgetScopeMissingError``: there is no silent unbudgeted mode.

asyncio tasks copy the context, so the variable holds a *mutable* ledger that children share;
they never re-set the variable. An ``asyncio.Lock`` makes concurrent reserve/commit safe.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from papertrail.domain.budget import Budget, Usage
from papertrail.domain.failures import BudgetExceeded, BudgetScopeMissingError

log = logging.getLogger(__name__)

_current: ContextVar[BudgetLedger | None] = ContextVar("papertrail_budget", default=None)


@dataclass(frozen=True)
class Reservation:
    id: int
    est_input: int
    max_output: int


class BudgetLedger:
    def __init__(self, budget: Budget) -> None:
        self._budget = budget
        self._reserved: dict[int, Reservation] = {}
        self._next_id = 0
        self._lock = asyncio.Lock()

    @property
    def budget(self) -> Budget:
        """Committed spend so far (reservations not included)."""
        return self._budget

    async def reserve(self, est_input: int, max_output: int) -> Reservation:
        """Admit one call or raise ``BudgetExceeded`` — before any network I/O."""
        async with self._lock:
            reason = self._budget.would_exceed(
                est_input,
                max_output,
                reserved_input=sum(r.est_input for r in self._reserved.values()),
                reserved_output=sum(r.max_output for r in self._reserved.values()),
                reserved_calls=len(self._reserved),
            )
            if reason is not None:
                raise BudgetExceeded(reason)
            self._next_id += 1
            reservation = Reservation(self._next_id, est_input, max_output)
            self._reserved[reservation.id] = reservation
            return reservation

    async def commit(self, reservation: Reservation, usage: Usage, list_cost_usd: float) -> None:
        """Record what the call really used. Logs when the input estimate was low."""
        async with self._lock:
            self._reserved.pop(reservation.id, None)
            if usage.input_tokens > reservation.est_input:
                log.warning(
                    "input estimate low: estimated %d, used %d",
                    reservation.est_input,
                    usage.input_tokens,
                )
            self._budget = self._budget.add(usage, list_cost_usd)

    async def release(self, reservation: Reservation) -> None:
        """Drop a reservation whose call never completed."""
        async with self._lock:
            self._reserved.pop(reservation.id, None)


@contextmanager
def budget_scope(budget: Budget) -> Iterator[BudgetLedger]:
    ledger = BudgetLedger(budget)
    token = _current.set(ledger)
    try:
        yield ledger
    finally:
        _current.reset(token)


def current_budget() -> BudgetLedger:
    ledger = _current.get()
    if ledger is None:
        raise BudgetScopeMissingError(
            "LLM call outside a budget_scope(); open one per request, paper or anchor claim"
        )
    return ledger
