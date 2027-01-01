"""The two P6 systems. Each retrieves, numbers the claims as context cards and makes ONE
structured SYNTHESIZE call (plus whatever repair/escalation llm/ does inside that call).

- ``BaselineAnswerer`` (naive RAG): vector top-k only. No fulltext, no expansion, no gate.
- ``V05Answerer``: the P4 hybrid retriever (vector + fulltext + RRF + concept and
  opposite-stance expansion), cards grouped by position, and the v0.5 stance rules.

A failed synthesis (budget, empty or unparseable reply) returns ``error`` and no answer, never
a made-up one. ``QuotaExhaustedError`` and ``CacheMissError`` propagate: a run that cannot
call the model must stop, not record a row of exclusions.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from langchain_core.prompts import ChatPromptTemplate

from papertrail.answer.cards import (
    cards_from_docs,
    cards_from_rows,
    render_by_position,
    render_flat,
)
from papertrail.answer.prompts import (
    BASELINE_PROMPT,
    BASELINE_PROMPT_VERSION,
    V05_PROMPT,
    V05_PROMPT_VERSION,
)
from papertrail.domain.answer import AnswerDraft, Card, resolve_citations
from papertrail.domain.budget import Budget
from papertrail.domain.evals import SystemAnswer
from papertrail.domain.failures import BudgetExceeded, EmptyCompletionError, StructuredParseError
from papertrail.domain.tasks import Task
from papertrail.domain.topics import TopicDef
from papertrail.llm.budget import budget_scope
from papertrail.llm.callbacks import ListRecorder
from papertrail.llm.client import LLMRuntime
from papertrail.llm.structured import call_structured
from papertrail.observability.tracing import enter_stage
from papertrail.retrieval.hybrid import HybridGraphRetriever
from papertrail.retrieval.store import RetrievalStore

SYNTHESIS_FAILURES = (StructuredParseError, EmptyCompletionError, BudgetExceeded)

# Told the name of each stage as it starts. Names only: a draft never reaches a listener.
OnStage = Callable[[str], None]


def no_listener(stage: str) -> None:
    """The default: nobody is watching."""


@dataclass(frozen=True)
class AnswerResult:
    """One answered question: everything the eval and the demo API need."""

    question: str
    cards: tuple[Card, ...]
    answer: SystemAnswer
    dropped_ids: tuple[int, ...] = ()

    @property
    def cited_cards(self) -> tuple[Card, ...]:
        by_hash = {c.content_hash: c for c in self.cards}
        return tuple(by_hash[h] for h in self.answer.cited)


def answer_budget(max_input: int, max_output: int, max_calls: int, max_cost: float) -> Budget:
    return Budget(
        max_input_tokens=max_input,
        max_output_tokens=max_output,
        max_llm_calls=max_calls,
        max_cost_usd=max_cost,
    )


@dataclass
class _Synth:
    runtime: LLMRuntime
    calls: ListRecorder  # the runtime's recorder: it says which model served each call
    budget: Budget

    async def run(
        self,
        question: str,
        cards: Sequence[Card],
        rendered: str,
        prompt: ChatPromptTemplate,
        version: str,
        *,
        start: int | None = None,
        rewritten_query: str | None = None,
        rewrite_error: str | None = None,
    ) -> AnswerResult:
        """``start``: the recorder index this answer's calls begin at (before a rewrite)."""
        retrieved = tuple(c.content_hash for c in cards)
        start = len(self.calls.calls) if start is None else start
        draft: AnswerDraft | None = None
        error: str | None = None
        if not cards:
            # Nothing retrieved: refuse without a call. Not a model judgement, so no cost.
            draft = AnswerDraft(
                answer="This question is not covered by this corpus.", confidence="refused"
            )
        else:
            try:
                with budget_scope(self.budget):
                    draft = await call_structured(
                        Task.SYNTHESIZE,
                        prompt,
                        {"cards": rendered, "question": question},
                        AnswerDraft,
                        prompt_version=version,
                        runtime=self.runtime,
                    )
            except SYNTHESIS_FAILURES as exc:
                error = type(exc).__name__
        records = self.calls.calls[start:]
        common = {
            "retrieved": retrieved,
            "llm_calls": len(records),
            "cached_calls": sum(r.cached for r in records),
            "list_cost_usd": sum(r.list_cost_usd for r in records),
            "priced": all(r.priced for r in records),
            "served_by": tuple(dict.fromkeys(r.served_by for r in records)),
            "rewritten_query": rewritten_query,
            "rewrite_error": rewrite_error,
        }
        if draft is None:
            answer = SystemAnswer(answer="", cited=(), refused=False, error=error, **common)
            return AnswerResult(question, tuple(cards), answer)
        resolved = resolve_citations(draft, cards)
        answer = SystemAnswer(
            answer=draft.answer,
            cited=resolved.cited,
            refused=draft.confidence == "refused",
            confidence=draft.confidence,
            **common,
        )
        return AnswerResult(question, tuple(cards), answer, resolved.dropped)


class BaselineAnswerer:
    name = "baseline"
    prompt_version = BASELINE_PROMPT_VERSION

    def __init__(
        self,
        store: RetrievalStore,
        embed: Callable[[str], list[float]],
        k: int,
        *,
        runtime: LLMRuntime,
        calls: ListRecorder,
        budget: Budget,
    ) -> None:
        self._store, self._embed, self._k = store, embed, k
        self._synth = _Synth(runtime, calls, budget)

    async def run(self, question: str) -> AnswerResult:
        enter_stage("retrieve")
        embedding = await asyncio.to_thread(self._embed, question)
        cards = cards_from_rows(await self._store.vector(embedding, self._k))
        enter_stage("synthesize")
        return await self._synth.run(
            question, cards, render_flat(cards), BASELINE_PROMPT, BASELINE_PROMPT_VERSION
        )

    async def answer(self, question: str) -> SystemAnswer:
        return (await self.run(question)).answer


class V05Answerer:
    name = "v05"
    prompt_version = V05_PROMPT_VERSION

    def __init__(
        self,
        retriever: HybridGraphRetriever,
        topics: Mapping[str, TopicDef],
        *,
        runtime: LLMRuntime,
        calls: ListRecorder,
        budget: Budget,
    ) -> None:
        self._retriever, self._topics = retriever, topics
        self._synth = _Synth(runtime, calls, budget)

    async def run(self, question: str, *, on_stage: OnStage = no_listener) -> AnswerResult:
        start = len(self._synth.calls.calls)  # so a REWRITE call (ADR-0021) is counted too
        enter_stage("retrieve")
        on_stage("retrieve")  # the query rewrite happens inside the retriever
        docs = await self._retriever.ainvoke(question)
        cards = cards_from_docs(docs)
        rendered = render_by_position(cards, self._topics)
        meta = docs[0].metadata if docs else {}
        if cards:  # with none, the refusal below makes no call
            enter_stage("synthesize")
            on_stage("synthesize")
        return await self._synth.run(
            question,
            cards,
            rendered,
            V05_PROMPT,
            V05_PROMPT_VERSION,
            start=start,
            rewritten_query=meta.get("rewritten_query"),
            rewrite_error=meta.get("rewrite_error"),
        )

    async def answer(self, question: str) -> SystemAnswer:
        return (await self.run(question)).answer
