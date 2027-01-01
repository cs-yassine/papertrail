"""What the API calls to answer a question.

- ``FakeDemoAnswerer`` serves hand-written fixtures (tests/fixtures/demo_answers.json) so the UI
  can be built without quota. Its metrics are its own, truthfully: 0 LLM calls, $0.
- ``LiveDemoAnswerer`` wraps ``V05Answerer`` or ``AgentAnswerer``: the systems the eval scores.

- ``LoggedAnswerer`` gives ``V05Answerer`` the question log the agent's harness already keeps.

Every answerer reports the stages it enters. Both demo answerers compute ``is_conflicted`` with
``domain.evals.is_conflicted`` from the cited papers' stances, the function every eval row uses,
so the UI and the scores can never disagree.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from papertrail.agent.repo import Outcome, QueryRepo
from papertrail.answer.answerers import AnswerResult, OnStage, V05Answerer, no_listener
from papertrail.api.schemas import AnswererKind, AskResponse, Citation
from papertrail.domain.answer import Confidence
from papertrail.domain.evals import ClaimMeta, is_conflicted
from papertrail.llm.callbacks import ListRecorder
from papertrail.observability.tracing import OFF, Tracing, enter_stage

log = logging.getLogger(__name__)


class AnswerFailed(Exception):
    """The answerer could not produce an answer (budget, empty or unparseable reply)."""


@dataclass(frozen=True)
class Answered:
    answer: str
    confidence: Confidence
    citations: list[Citation]
    cost_list_price_usd: float | None
    llm_calls: int
    degraded: bool = False


class DemoAnswerer(Protocol):
    kind: AnswererKind

    async def ask(
        self, question: str, *, request_id: str, on_stage: OnStage = no_listener
    ) -> Answered: ...


def conflicted(citations: Sequence[Citation], positions: Mapping[str, tuple[str, str]]) -> bool:
    meta = {c.claim_id: ClaimMeta(c.arxiv_id, c.topic, c.stance) for c in citations}
    return is_conflicted([c.claim_id for c in citations], meta, positions)


async def respond(
    answerer: DemoAnswerer,
    question: str,
    request_id: str,
    positions: Mapping[str, tuple[str, str]],
    on_stage: OnStage = no_listener,
    tracing: Tracing = OFF,
) -> AskResponse:
    t0 = time.perf_counter()
    with tracing.question(
        question, request_id=request_id, system=answerer.kind, source="api"
    ) as trace:
        got = await answerer.ask(question, request_id=request_id, on_stage=on_stage)
        facts = {
            "confidence": got.confidence,
            "degraded": got.degraded,
            "llm_calls": got.llm_calls,
            "citations": len(got.citations),
        }
        trace.finish(got.answer, facts)
    return AskResponse(
        request_id=request_id,
        question=question,
        answer=got.answer,
        citations=got.citations,
        confidence=got.confidence,
        degraded=got.degraded,
        is_conflicted=conflicted(got.citations, positions),
        positions=dict(positions),
        cost_list_price_usd=got.cost_list_price_usd,
        latency_ms=round((time.perf_counter() - t0) * 1000),
        llm_calls=got.llm_calls,
        answerer=answerer.kind,
    )


class _Fixture(BaseModel):
    question: str
    answer: str
    confidence: Confidence
    citations: list[Citation]
    degraded: bool = False
    stages: list[str] = ["retrieve", "synthesize"]


class _FixtureFile(BaseModel):
    note: str
    answers: list[_Fixture]


def _norm(q: str) -> str:
    return " ".join(q.lower().split()).rstrip("?")


class FakeDemoAnswerer:
    kind: AnswererKind = "fake"

    def __init__(self, path: Path, stage_s: float = 0.0) -> None:
        self._stage_s = stage_s
        data = _FixtureFile.model_validate(json.loads(path.read_text(encoding="utf-8")))
        self._by_q = {_norm(f.question): f for f in data.answers}
        refusals = [f for f in data.answers if f.confidence == "refused"]
        if not refusals:
            raise ValueError(f"{path}: needs one refused fixture for unknown questions")
        self._unknown = refusals[0]

    async def ask(
        self, question: str, *, request_id: str, on_stage: OnStage = no_listener
    ) -> Answered:
        f = self._by_q.get(_norm(question), self._unknown)
        for stage in f.stages:
            on_stage(stage)
            await asyncio.sleep(self._stage_s)
        return Answered(f.answer, f.confidence, list(f.citations), 0.0, 0, f.degraded)


class Answerer(Protocol):
    async def run(self, question: str, *, request_id: str, on_stage: OnStage) -> AnswerResult: ...


class LoggedAnswerer:
    """``V05Answerer`` with the log rules of ADR-0022: the row is written before any spend, and a
    failed last write never costs the reader the answer. Evals do not go through here.

    A cancelled question (the reader left) keeps its row at ``started``.
    """

    def __init__(
        self,
        answerer: V05Answerer,
        repo: QueryRepo,
        calls: ListRecorder,
        positions: Mapping[str, tuple[str, str]],
    ) -> None:
        self._answerer, self._repo, self._calls = answerer, repo, calls
        self._positions = positions

    async def run(self, question: str, *, request_id: str, on_stage: OnStage) -> AnswerResult:
        start, t0 = len(self._calls.calls), time.perf_counter()
        # No conversation to continue, so each question is its own session, as for the agent.
        await self._repo.start(request_id, uuid.uuid4().hex, question)
        try:
            result = await self._answerer.run(question, on_stage=on_stage)
        except Exception as exc:
            await self._finish(request_id, self._outcome(None, type(exc).__name__, start, t0))
            raise
        outcome = self._outcome(result, result.answer.error, start, t0)
        await self._finish(request_id, outcome)
        return result

    def _outcome(
        self, result: AnswerResult | None, failure: str | None, start: int, t0: float
    ) -> Outcome:
        records = self._calls.calls[start:]
        done = result if failure is None else None
        a = done.answer if done else None
        cards = done.cited_cards if done else ()
        meta = {c.content_hash: ClaimMeta(c.arxiv_id, c.topic, c.stance) for c in cards}
        reason = None
        if a is not None and a.refused:
            reason = "synthesis" if a.retrieved else "retrieval"
        return Outcome(
            status="failed" if a is None else "refused" if a.refused else "answered",
            answer=a.answer if a else None,
            cited=a.cited if a else (),
            confidence=a.confidence if a else None,
            is_conflicted=is_conflicted(a.cited, meta, self._positions) if a else False,
            failure=failure,
            llm_calls=len(records),
            input_tokens=sum(r.usage.input_tokens for r in records),
            output_tokens=sum(r.usage.output_tokens for r in records),
            list_cost_usd=sum(r.list_cost_usd for r in records),
            latency_ms=round((time.perf_counter() - t0) * 1000),
            rewritten_question=a.rewritten_query if a else None,
            refusal_reason=reason,
        )

    async def _finish(self, request_id: str, outcome: Outcome) -> None:
        try:
            await self._repo.finish(request_id, outcome)
        except Exception:
            log.exception("query_log not completed for request %s", request_id)


class LiveDemoAnswerer:
    def __init__(
        self,
        answerer: Answerer,
        calls: ListRecorder,
        kind: AnswererKind = "v05",
        lock: asyncio.Lock | None = None,
    ) -> None:
        self.kind: AnswererKind = kind
        self._answerer, self._calls = answerer, calls
        # One question at a time: the answerer reads this question's calls off the shared
        # recorder, so overlapping requests would mix their costs. Free-tier TPM makes
        # concurrency worthless anyway. The recorder is emptied after each question so a
        # long-running server does not grow it. Engines that share a recorder share the lock.
        self._lock = lock or asyncio.Lock()

    async def ask(
        self, question: str, *, request_id: str, on_stage: OnStage = no_listener
    ) -> Answered:
        if self._lock.locked():
            enter_stage("queued")
            on_stage("queued")
        async with self._lock:
            try:
                result = await self._answerer.run(
                    question, request_id=request_id, on_stage=on_stage
                )
            finally:
                self._calls.calls.clear()
        a = result.answer
        if a.error is not None or a.confidence is None:
            raise AnswerFailed(a.error or "no confidence")
        citations = [
            Citation(
                n=c.n,
                claim_id=c.content_hash,
                text=c.text,
                paper_title=c.paper_title,
                year=c.year,
                arxiv_id=c.arxiv_id,
                section=c.section,
                topic=c.topic,
                stance=c.stance,
            )
            for c in result.cited_cards
        ]
        cost = a.list_cost_usd if a.priced else None
        return Answered(a.answer, a.confidence, citations, cost, a.llm_calls, a.degraded)
