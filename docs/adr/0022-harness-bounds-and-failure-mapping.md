# ADR-0022: Harness bounds, and which failures are scored

**Status:** accepted
**Date:** 2026-12-23
**Phase:** P7

## Context
An agent can loop, overspend, hang or half-fail. On the free tier it also queues: the v05 row
had a p95 latency of 40.5 s, mostly rate-limit waiting. The spec's bounds (8 steps, 1,800 output
tokens) are below what one legal path needs.

## Decision
- **Order:** log the question, open the budget scope, run, log the outcome and check that the
  row changed. If the first write fails nothing is spent. If the last one fails the user still
  gets the answer, and the result says it was not persisted.
- **Budget:** one ledger per question in the contextvar of ADR-0008. The rewrite uses it too.
  The envelope is derived in `docs/costs.md`, "Agent envelope".
- **Two deadlines:** 30 s when serving, 600 s in evals (recorded in the results file).
  Otherwise the row would measure Groq's queue. A deadline cancels the call in flight.
- **An unchanged or withdrawn revision** goes straight to the degraded answer, without paying
  for a second critique that would fail the same way.
- **Failure mapping:**

| Failure | User sees | Eval |
|---|---|---|
| budget, deadline, step cap, no progress, unusable model reply | degraded answer | excluded and counted (`system_failed`) |
| critique fails twice | degraded answer, hedged | **scored**: a designed outcome |
| quota exhausted | degraded answer if anything was retrieved, else 503 | run stops, resumable |
| graph database down, replay-only cache miss, bug | error, logged | run stops |

- A **degraded answer** is up to 3 claim cards quoted verbatim under a banner, one per position
  when both are present. The rejected draft is never shown or sent to a listener.
- **Full eval runs save each finished item**, keyed by commit, dataset and settings. A resumed
  run keeps the latencies it measured; the v05.1 row lost its latency and cost to cache replay.

## Consequences
- Every run ends, leaves a row, and shows something true.
- Scoring twice-failed critiques can lower the row's correctness. Hiding them would flatter it.
- The eval's latency still includes rate-limit waiting, and the 30 s serving deadline is not
  exercised by the row. On a busy free tier real users will see degraded answers more often than
  the row suggests.
- Seen live (demo API, 2026-12-23, every call on the one 20b bucket, minutes after a smoke run):
  2 of 4 questions hit the 30 s deadline and got a degraded answer. The demo therefore keeps
  `v05` as its default until the agent's serving latency is measured with 120b as the writer.
- `query_log` is SQLite. Whether it stays there is a P9 decision (scale-to-zero hosts lose it).
