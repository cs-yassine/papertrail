# ADR-0008: The per-request budget travels in a contextvar, and its absence fails closed

**Status:** accepted
**Date:** 2026-12-03
**Phase:** P1

## Context
CLAUDE.md requires the budget envelope to be checked **before** every LLM call, inside
`llm/client.py`. But the client is reached through LangChain runnables and later LangGraph nodes,
which do not pass an application budget object down to the model (correction #6). The two
options were `RunnableConfig` metadata or a `contextvars.ContextVar` set by the harness.

## Decision
A `ContextVar` holds a `BudgetLedger`, opened with `with budget_scope(Budget(...)):` by whoever
owns the request (API handler, eval harness, ingest loop, audit script). `GuardedChatModel`
checks that a scope exists before anything else, including the cache lookup. On a cache miss it
reserves the estimated input plus the full `max_tokens` under an `asyncio.Lock`, **before** the
rate limiter and the provider. Afterwards it commits the real usage, or releases the reservation
if no tokens were spent. If no scope is open, the call raises `BudgetScopeMissingError`
(even on a cache hit) instead of running unbudgeted.

## Consequences
- Every caller must open a scope. A forgotten scope fails loudly in tests, so the budget cannot be skipped by accident.
- Concurrent calls in one request cannot overspend together, because each reserves its maximum up front (unit test).
- A contextvar is copied into `asyncio` tasks, so `gather` inside one request shares one ledger.
  A thread pool would not carry it over, and none is used.
- `RunnableConfig` was rejected because any runnable that rebuilds its config would silently drop the budget.
