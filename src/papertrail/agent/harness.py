"""Runs one question through the graph, inside every bound, and always leaves a record.

Order: log the question → open the budget scope → run the graph → log the outcome.

Failure mapping (ADR-0022):

- A bound, the budget, or a model reply that stayed unusable: stop, and show the best evidence
  found so far as a degraded answer. ``failure`` names the cause.
- Quota: degrade too, unless ``strict`` (an eval must stop rather than score it) or nothing was
  retrieved yet.
- Anything else (graph database down, replay-only cache miss, a bug) is logged and re-raised.

Listeners get a status event per node and one answer event at the end, never a draft
(correction #5). ``on_event`` is a callback rather than an async generator because a contextvar
scope opened inside a generator leaks into whoever consumes it.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.errors import GraphRecursionError

from papertrail.agent.graph import Guard, build_graph
from papertrail.agent.nodes.deps import AgentDeps
from papertrail.agent.repo import Outcome, QueryRepo
from papertrail.agent.rules import degraded_answer
from papertrail.agent.state import AgentState, Turn
from papertrail.config import Settings
from papertrail.domain.answer import AnswerDraft, Card
from papertrail.domain.budget import Budget
from papertrail.domain.evals import ClaimMeta, is_conflicted
from papertrail.domain.failures import (
    AgentBoundError,
    BudgetExceeded,
    EmptyCompletionError,
    QuotaExhaustedError,
    RetriableLLMError,
    StructuredParseError,
)
from papertrail.llm.budget import budget_scope
from papertrail.observability.tracing import enter_stage

log = logging.getLogger(__name__)

DEGRADE_ON = (
    AgentBoundError,
    GraphRecursionError,
    BudgetExceeded,
    StructuredParseError,
    EmptyCompletionError,
    RetriableLLMError,
)
CHECKPOINT_TYPES = (AgentState, Card, AnswerDraft, Turn)


@dataclass(frozen=True)
class StatusEvent:
    node: str


@dataclass(frozen=True)
class AnswerEvent:
    answer: str
    confidence: str
    degraded: bool


Listener = Callable[[StatusEvent | AnswerEvent], None]


@dataclass(frozen=True)
class AgentResult:
    request_id: str
    state: AgentState  # final, or the last one reached before ``failure``
    is_conflicted: bool
    failure: str | None  # the exception's name when the run was cut short
    budget: Budget  # limits and what was spent
    persisted: bool


def agent_budget(s: Settings) -> Budget:
    return Budget(
        max_input_tokens=s.budget_max_input_tokens,
        max_output_tokens=s.budget_max_output_tokens,
        max_llm_calls=s.budget_max_llm_calls,
        max_cost_usd=s.budget_max_cost_usd,
    )


def checkpoint_serde() -> JsonPlusSerializer:
    """Only our own state types may be rebuilt from a checkpoint file."""
    return JsonPlusSerializer(allowed_msgpack_modules=list(CHECKPOINT_TYPES))


class AgentHarness:
    def __init__(
        self,
        deps: AgentDeps,
        repo: QueryRepo,
        *,
        deadline_s: float | None = None,
        strict: bool = False,
    ) -> None:
        s = deps.settings
        self._deps, self._repo, self._strict = deps, repo, strict
        self._deadline_s = s.budget_deadline_s if deadline_s is None else deadline_s

    async def run(
        self,
        question: str,
        session_id: str,
        *,
        request_id: str | None = None,
        on_event: Listener | None = None,
    ) -> AgentResult:
        s, clock = self._deps.settings, self._deps.runtime.clock
        rid = request_id or uuid.uuid4().hex
        emit: Listener = on_event or (lambda event: None)

        def on_enter(node: str) -> None:
            enter_stage(node)
            emit(StatusEvent(node))

        started = clock.now()
        await self._repo.start(rid, session_id, question)  # write-ahead: before any spend
        state = AgentState(question=question)
        failure: str | None = None
        with budget_scope(agent_budget(s)) as ledger:
            try:
                history = await self._repo.recent_turns(session_id, s.agent_history_turns)
                state = AgentState(question=question, history=history)
                guard = Guard(
                    clock,
                    started + self._deadline_s,
                    s.max_steps,
                    on_enter,
                )
                async for reached in self._states(state, guard, f"{session_id}:{rid}"):
                    state = reached  # kept, so a cut-short run can still show its evidence
            except DEGRADE_ON as exc:
                failure = type(exc).__name__
                log.warning("agent run %s cut short: %s: %s", rid, failure, exc)
            except QuotaExhaustedError as exc:
                failure = type(exc).__name__
                if self._strict or not state.cards:
                    await self._finish(rid, state, failure, ledger.budget, started)
                    raise
                log.warning("agent run %s cut short by quota: %s", rid, exc)
            except Exception as exc:
                log.exception("agent run %s failed", rid)
                await self._finish(rid, state, type(exc).__name__, ledger.budget, started)
                raise
            if failure is not None:
                update = degraded_answer(state, self._deps.topics, s.agent_degraded_cards)
                state = state.model_copy(update=update or {})
        persisted = await self._finish(rid, state, failure, ledger.budget, started)
        if state.answer is not None and state.confidence is not None:
            emit(AnswerEvent(state.answer, state.confidence, state.degraded))
        return AgentResult(rid, state, self._conflicted(state), failure, ledger.budget, persisted)

    async def _states(
        self, state: AgentState, guard: Guard, thread_id: str
    ) -> AsyncIterator[AgentState]:
        """The state after each node. The budget scope is already open, so none is opened here."""
        s = self._deps.settings
        config: RunnableConfig = {
            "configurable": {"thread_id": thread_id},
            # A backstop only: Guard's step cap is lower and fires first.
            "recursion_limit": s.max_steps + 2,
        }
        s.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        async with AsyncSqliteSaver.from_conn_string(str(s.checkpoint_path)) as saver:
            saver.serde = checkpoint_serde()
            graph = build_graph(self._deps, guard, saver)
            async for values in graph.astream(state, config, stream_mode="values"):
                yield AgentState(**values)

    def _conflicted(self, state: AgentState) -> bool:
        meta = {c.content_hash: ClaimMeta(c.arxiv_id, c.topic, c.stance) for c in state.cards}
        positions = {t: d.positions for t, d in self._deps.topics.items()}
        return is_conflicted(state.cited, meta, positions)

    async def _finish(
        self, rid: str, state: AgentState, failure: str | None, spent: Budget, started: float
    ) -> bool:
        """Complete the log row. A failed write is reported, but never costs the user the answer."""
        refused = state.confidence == "refused"
        status = "failed" if state.answer is None else "answered"
        if state.answer is not None and (refused or state.degraded):
            status = "refused" if refused else "degraded"
        reason = ("synthesis" if state.draft is not None else "gate") if refused else None
        outcome = Outcome(
            status=status,
            answer=state.answer,
            cited=state.cited,
            confidence=state.confidence,
            is_conflicted=self._conflicted(state),
            degraded=state.degraded,
            failure=failure,
            llm_calls=spent.llm_calls,
            input_tokens=spent.used_input_tokens,
            output_tokens=spent.used_output_tokens,
            list_cost_usd=spent.cost_usd,
            latency_ms=round((self._deps.runtime.clock.now() - started) * 1000),
            rewritten_question=state.rewritten_query,
            refusal_reason=reason,
        )
        try:
            await self._repo.finish(rid, outcome)
        except Exception:
            log.exception("query_log not completed for request %s", rid)
            return False
        return True
