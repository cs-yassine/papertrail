"""Finding evidence: rewrite, retrieve, grade, expand. Each returns only what it changes."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from papertrail.agent.nodes.deps import AgentDeps
from papertrail.agent.prompts.templates import (
    GRADE_PROMPT,
    GRADE_PROMPT_VERSION,
    GRADE_SCORED_PROMPT,
    GRADE_SCORED_PROMPT_VERSION,
    REWRITE_HISTORY_PROMPT,
    REWRITE_HISTORY_PROMPT_VERSION,
)
from papertrail.agent.state import AgentState
from papertrail.answer.cards import cards_from_docs, render_flat
from papertrail.domain.answer import Card
from papertrail.domain.tasks import Task
from papertrail.llm.structured import call_structured
from papertrail.retrieval.rewrite import (
    REWRITE_FAILURES,
    RewriteOutcome,
    clean_rewrite,
    rewrite_query,
)


class FollowUp(BaseModel):
    standalone_question: str = Field(min_length=1)
    query: str = Field(min_length=1)


class Relevance(BaseModel):
    relevant_ids: list[int] = Field(default_factory=list)


class CardScore(BaseModel):
    id: int
    score: int = Field(ge=0, le=3)


class ScoredRelevance(BaseModel):
    scores: list[CardScore] = Field(default_factory=list)


async def rewrite(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """The question's only REWRITE call. Without history it is exactly v0.5.1's call."""
    s = deps.settings
    if state.history:
        return await _rewrite_follow_up(state, deps)
    if s.retrieval_rewrite == "off":
        return {}
    out = await rewrite_query(
        state.question, runtime=deps.runtime, budget=None, max_chars=s.rewrite_max_chars
    )
    return {"rewritten_query": out.query, "rewrite_error": out.error}


async def _rewrite_follow_up(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    s = deps.settings
    turns = "\n".join(
        f"Q: {t.question}\nA: {t.answer[: s.agent_history_answer_chars]}" for t in state.history
    )
    try:
        got = await call_structured(
            Task.REWRITE,
            REWRITE_HISTORY_PROMPT,
            {"history": turns, "question": state.question},
            FollowUp,
            prompt_version=REWRITE_HISTORY_PROMPT_VERSION,
            runtime=deps.runtime,
        )
    except REWRITE_FAILURES as exc:
        return {"rewrite_error": type(exc).__name__}
    standalone = " ".join(got.standalone_question.split())[: s.api_max_question_chars]
    update: dict[str, Any] = {"standalone_question": standalone or None}
    if s.retrieval_rewrite != "off":
        out = clean_rewrite(got.query, s.rewrite_max_chars)
        update |= {"rewritten_query": out.query, "rewrite_error": out.error}
    return update


def _numbered(state: AgentState, new: list[Card]) -> dict[str, Any]:
    return {
        "cards": (*state.cards, *new),
        "card_claims": {**state.card_claims, **{c.n: c.content_hash for c in new}},
    }


async def retrieve(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    outcome = RewriteOutcome(state.rewritten_query, state.rewrite_error)
    cards = cards_from_docs(await deps.retriever.retrieve(state.asked, outcome))
    return {**_numbered(state, cards), "retrieved": tuple(c.content_hash for c in cards)}


async def grade(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """The relevance gate: one batched call over the cards it has not judged yet."""
    new = [c for c in state.cards if c.n not in state.graded]
    if not new:
        return {}
    offered = [c.n for c in new]
    if deps.settings.agent_gate:
        chosen = await _relevant_ids(new, state.asked, deps)
        kept = [n for n in offered if n in chosen]  # unknown numbers are dropped
    else:
        kept = offered
    return {"graded": (*state.graded, *offered), "relevant": (*state.relevant, *kept)}


async def _relevant_ids(cards: list[Card], question: str, deps: AgentDeps) -> set[int]:
    values = {"cards": render_flat(cards), "question": question}
    s = deps.settings
    if s.gate_prompt == GRADE_PROMPT_VERSION:
        got = await call_structured(
            Task.GRADE,
            GRADE_PROMPT,
            values,
            Relevance,
            prompt_version=GRADE_PROMPT_VERSION,
            runtime=deps.runtime,
        )
        return set(got.relevant_ids)
    scored = await call_structured(
        Task.GRADE,
        GRADE_SCORED_PROMPT,
        values,
        ScoredRelevance,
        prompt_version=GRADE_SCORED_PROMPT_VERSION,
        runtime=deps.runtime,
    )
    return {c.id for c in scored.scores if c.score >= s.gate_min_score}


async def expand(state: AgentState, deps: AgentDeps) -> dict[str, Any]:
    """One hop over shared concepts, from the relevant cards or, with none, the direct hits."""
    keep = set(state.relevant)
    anchors = [c for c in state.cards if (c.n in keep if keep else c.via == "direct")]
    docs = await deps.retriever.expand(
        [c.content_hash for c in anchors],
        sorted({c.arxiv_id for c in anchors}),
        {c.content_hash for c in state.cards},
        deps.settings.agent_expand_max,
    )
    cards = cards_from_docs(docs, first=len(state.cards) + 1)
    return {**_numbered(state, cards), "expansions_used": state.expansions_used + 1}
