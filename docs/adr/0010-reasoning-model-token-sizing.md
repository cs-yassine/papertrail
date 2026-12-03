# ADR-0010: Size max_tokens for reasoning models from measurement; treat empty output as a failure

**Status:** accepted
**Date:** 2026-12-03
**Phase:** P1

## Context
Every routed model is a reasoning model. Hidden reasoning counts against `max_tokens`, so a
budget sized for a non-reasoning model returns **empty content** with `finish_reason="length"`.
Fail-open defaults then hide that as normal operation (the incident in `docs/incidents.md`).
Separately, `GuardedChatModel` needed rate-limit headers and reasoning-token usage from Groq.

## Decision
- **Empty is an error, never a value.** Empty content with `finish_reason="length"` gets
  **one** escalation (`max_tokens` × `LLM_REASONING_ESCALATION_FACTOR`, capped at
  `LLM_MAX_TOKENS_CEILING`), then `ReasoningBudgetExhaustedError`. Empty content for any other
  reason raises `EmptyCompletionError` at once.
- **Sizing comes from `make audit-budgets`:** recommended `max_tokens` = p95(output incl.
  reasoning) × `LLM_AUDIT_SAFETY_FACTOR`. Results with dates go in `docs/costs.md`.
- **Configured values:** 2026-12-03 audit, n=10 per variant, `low` effort. Recommendations were
  1300 for EXTRACTION and 700 for ADJUDICATE, with 0 empties in 41 calls. `max_tokens` stays at
  **2000** for both: the prompts are drafts and P2 sends longer sections, so the margin is kept.
  Both are re-audited when P2/P3 finalise their prompts.
- **Transport:** wrap `ChatGroq` rather than a custom httpx model. A Phase 1 probe showed it
  takes an injected `http_async_client`, so a response hook reads `x-ratelimit-*` and
  `retry-after`. It passes `reasoning_effort` and reports `reasoning_tokens`. `max_retries=0`
  hands retries to our limiter (ADR-0009).

## Consequences
- A starved call costs at most two attempts and fails loudly, never as silent blank output.
- Each call reserves its full `max_tokens` against the budget. The query envelope
  (`BUDGET_MAX_OUTPUT_TOKENS=1800`) is therefore already too small for one call. It is re-derived
  from an audit of the query-path tasks before the agent exists (`docs/costs.md`).
