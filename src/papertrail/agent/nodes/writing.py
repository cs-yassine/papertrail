"""Writing and checking: synthesize, critique, revise, refuse, degrade."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, Field

from papertrail.agent.nodes.deps import AgentDeps
from papertrail.agent.prompts.templates import (
    CRITIQUE_PROMPT,
    CRITIQUE_PROMPT_VERSION,
    REVISE_NARROW_PROMPT,
    REVISE_PROMPT,
    REVISE_PROMPT_VERSION,
    SYNTH_PARTIAL_PROMPT,
    SYNTH_PROMPT,
    SYNTH_PROMPT_VERSION,
)
from papertrail.agent.rules import (
    REFUSAL,
    accept,
    cited_numbers,
    context_cards,
    degraded_answer,
    draft_problems,
)
from papertrail.agent.state import AgentState
from papertrail.answer.cards import render_by_position
from papertrail.domain.answer import AnswerDraft, Card
from papertrail.domain.tasks import Task
from papertrail.llm.structured import call_structured


class Critique(BaseModel):
    verdict: Literal["grounded", "ungrounded"]
    reasons: list[str] = Field(default_factory=list)


def _render(cards: Sequence[Card], deps: AgentDeps) -> str:
    return render_by_position(cards, deps.topics, tags=True)


async def synthesize(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    version = deps.settings.agent_writer_prompt
    draft = await call_structured(
        Task.SYNTHESIZE,
        SYNTH_PROMPT if version == SYNTH_PROMPT_VERSION else SYNTH_PARTIAL_PROMPT,
        {"cards": _render(context_cards(state, deps.topics), deps), "question": state.asked},
        AnswerDraft,
        prompt_version=version,
        runtime=deps.runtime,
    )
    update: dict[str, Any] = {"draft": draft}
    if not deps.settings.agent_critique and draft.confidence != "refused":
        update |= accept(state, draft, deps.settings.gate_min_relevant)
    return update


async def critique(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """Code checks first; the model is asked only about what code cannot decide."""
    draft = state.draft
    assert draft is not None, "the graph only reaches critique with a draft"
    if problems := draft_problems(state, draft, deps.topics):
        return {"verdict": "ungrounded", "reasons": tuple(problems)}
    cited = set(cited_numbers(draft))
    got = await call_structured(
        Task.CRITIQUE,
        CRITIQUE_PROMPT,
        {
            "cards": _render([c for c in state.cards if c.n in cited], deps),
            "question": state.asked,
            "draft": draft.answer,
        },
        Critique,
        prompt_version=CRITIQUE_PROMPT_VERSION,
        runtime=deps.runtime,
    )
    if got.verdict == "grounded":
        done = accept(state, draft, deps.settings.gate_min_relevant)
        return {"verdict": "grounded", "reasons": (), **done}
    reasons = tuple(got.reasons) or ("A finding is not supported by the claims it cites.",)
    return {"verdict": "ungrounded", "reasons": reasons}


async def revise(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    old = state.draft
    assert old is not None, "the graph only reaches revise with a draft"
    version = deps.settings.agent_revise_prompt
    new = await call_structured(
        Task.SYNTHESIZE,
        REVISE_PROMPT if version == REVISE_PROMPT_VERSION else REVISE_NARROW_PROMPT,
        {
            "cards": _render(context_cards(state, deps.topics), deps),
            "question": state.asked,
            "draft": old.answer,
            "reasons": "\n".join(f"- {r}" for r in state.reasons),
        },
        AnswerDraft,
        prompt_version=version,
        runtime=deps.runtime,
    )
    return {
        "draft": new,
        "revision_changed": new.model_dump() != old.model_dump(),
        "revisions_used": state.revisions_used + 1,
        "verdict": None,
    }


async def refuse(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    return {"answer": REFUSAL, "confidence": "refused", "cited": ()}


async def degrade(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """The critique failed for good: show the evidence, not the draft."""
    update = degraded_answer(state, deps.topics, deps.settings.agent_degraded_cards)
    assert update is not None, "a rejected draft implies there were cards"
    return update
