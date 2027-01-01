"""The agent behind the answerer interface the eval runner and the demo API already use.

``strict`` is for evals: a run cut short is reported as ``error`` (excluded and counted, never
scored, docs/evaluation.md) and a quota stop propagates. Without it (the API) the user gets the
degraded answer. A degraded answer after two failed critiques is a designed outcome, not an
error, and is scored like any other.
"""

from __future__ import annotations

import uuid

from papertrail.agent.harness import AgentHarness, AnswerEvent, StatusEvent
from papertrail.agent.nodes.deps import AgentDeps
from papertrail.agent.prompts.templates import (
    CRITIQUE_PROMPT_VERSION,
    GRADE_PROMPT_VERSION,
    REVISE_PROMPT_VERSION,
    SYNTH_PROMPT_VERSION,
)
from papertrail.agent.repo import SqliteQueryRepo
from papertrail.answer.answerers import AnswerResult, OnStage, no_listener
from papertrail.config import Settings
from papertrail.domain.evals import SystemAnswer
from papertrail.llm.callbacks import ListRecorder


class AgentAnswerer:
    name = "agent"
    prompt_version = "+".join(
        (GRADE_PROMPT_VERSION, SYNTH_PROMPT_VERSION, CRITIQUE_PROMPT_VERSION, REVISE_PROMPT_VERSION)
    )

    def __init__(self, harness: AgentHarness, calls: ListRecorder, *, strict: bool) -> None:
        self._harness, self._calls, self._strict = harness, calls, strict

    async def run(
        self, question: str, *, request_id: str | None = None, on_stage: OnStage = no_listener
    ) -> AnswerResult:
        """Each call is its own session: neither caller has a conversation to continue."""
        start = len(self._calls.calls)

        def on_event(event: StatusEvent | AnswerEvent) -> None:
            if isinstance(event, StatusEvent):  # the answer is returned, not announced
                on_stage(event.node)

        result = await self._harness.run(
            question, session_id=uuid.uuid4().hex, request_id=request_id, on_event=on_event
        )
        state, records = result.state, self._calls.calls[start:]
        error = result.failure if self._strict or state.answer is None else None
        failed = error is not None
        answer = SystemAnswer(
            retrieved=state.retrieved,
            answer="" if failed else state.answer or "",
            cited=() if failed else state.cited,
            refused=not failed and state.confidence == "refused",
            confidence=None if failed else state.confidence,
            error=error,
            degraded=state.degraded,
            llm_calls=len(records),
            cached_calls=sum(r.cached for r in records),
            list_cost_usd=sum(r.list_cost_usd for r in records),
            priced=all(r.priced for r in records),
            served_by=tuple(dict.fromkeys(r.served_by for r in records)),
            rewritten_query=state.rewritten_query,
            rewrite_error=state.rewrite_error,
        )
        return AnswerResult(question, state.cards, answer)

    async def answer(self, question: str) -> SystemAnswer:
        return (await self.run(question)).answer


def build_agent(
    settings: Settings, deps: AgentDeps, calls: ListRecorder, *, strict: bool
) -> AgentAnswerer:
    """``strict`` runs get the eval deadline; serving gets the interactive one."""
    harness = AgentHarness(
        deps,
        SqliteQueryRepo(settings.sqlite_path),
        deadline_s=settings.eval_agent_deadline_s if strict else settings.budget_deadline_s,
        strict=strict,
    )
    return AgentAnswerer(harness, calls, strict=strict)


def agent_config(s: Settings) -> dict[str, int | float | str | bool]:
    """The agent settings a row ran with, recorded in its results file."""
    return {
        "gate": s.agent_gate,
        "gate_prompt": s.gate_prompt,
        "gate_min_score": s.gate_min_score,
        "gate_min_relevant": s.gate_min_relevant,
        "writer_prompt": s.agent_writer_prompt,
        "revise_prompt": s.agent_revise_prompt,
        "critique": s.agent_critique,
        "critique_model": s.model_small if s.critique_model_role == "small" else s.model_large,
        "max_steps": s.max_steps,
        "max_expansions": s.max_expansions,
        "max_revisions": s.max_revisions,
        "expand_max": s.agent_expand_max,
        "budget_input_tokens": s.budget_max_input_tokens,
        "budget_output_tokens": s.budget_max_output_tokens,
        "budget_llm_calls": s.budget_max_llm_calls,
        "budget_cost_usd": s.budget_max_cost_usd,
        "deadline_s": s.eval_agent_deadline_s,
    }
