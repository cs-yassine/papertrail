# ADR-0006: The agent is a LangGraph state machine, bounded by our own counters

**Status:** accepted
**Date:** 2026-12-23
**Phase:** P7

## Context
The agent branches (sufficient, expand, hedge, refuse) and has two backward edges (expand, and
revise). A hand-written loop could do this. LangGraph adds conditional edges as data, a state
snapshot after every node, and a checkpoint per step for debugging.

## Decision
- A `StateGraph` over a pydantic `AgentState`. Nodes are `(state, deps) -> update`; routing and
  every other model-free decision are pure functions in `agent/rules.py`.
- **LangGraph does not provide the bounds.** One wrapper (`Guard`) runs before and around every
  node: step cap, deadline, no-progress fingerprint. `recursion_limit` is a backstop above the
  step cap. A test walks every route: the longest path is 10 nodes and `MAX_STEPS` is 10.
- LangGraph is imported only under `agent/` (enforced by a test).
- Checkpoints use `AsyncSqliteSaver`, one thread per request: `{session_id}:{request_id}`. Only
  our own state types may be rebuilt from the file. Conversation history comes from
  `query_log`, never from a checkpoint.
- `langgraph-checkpoint-sqlite` moves from 2.0.10 to `>=3.1,<3.2`. The locked version crashed
  with the locked `aiosqlite` 0.22.1 on first use; the old test only checked that methods
  existed, so it stayed green. It is replaced by a write and read-back. 3.2 is excluded for
  now: it adds `meteorjson`, a package with a single release.

## Consequences
- Each path is one readable test, and a cut-short run still has its last good state, which is
  what a degraded answer is built from.
- Cost: a heavy import (seconds on a cold start), and a framework whose checkpoint packages have
  already broken once under a version bump.
- The checkpoint file grows by one thread per request. Nothing prunes it yet.
