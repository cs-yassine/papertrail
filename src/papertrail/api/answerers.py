"""What the API calls to answer a question.

- ``FakeDemoAnswerer`` serves hand-written fixtures (tests/fixtures/demo_answers.json) so the UI
  can be built without quota. Its metrics are its own, truthfully: 0 LLM calls, $0.
- ``LiveDemoAnswerer`` wraps ``V05Answerer`` or ``AgentAnswerer``: the systems the eval scores.

Both compute ``is_conflicted`` with ``domain.evals.is_conflicted`` from the cited papers'
stances, the function every eval row uses, so the UI and the scores can never disagree.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel

from papertrail.answer.answerers import AnswerResult
from papertrail.api.schemas import AnswererKind, AskResponse, Citation
from papertrail.domain.answer import Confidence
from papertrail.domain.evals import ClaimMeta, is_conflicted
from papertrail.llm.callbacks import ListRecorder


class AnswerFailed(Exception):
    """The answerer could not produce an answer (budget, empty or unparseable reply)."""


@dataclass(frozen=True)
class Answered:
    answer: str
    confidence: Confidence
    citations: list[Citation]
    cost_list_price_usd: float | None
    llm_calls: int


class DemoAnswerer(Protocol):
    kind: AnswererKind

    async def ask(self, question: str) -> Answered: ...


def conflicted(citations: Sequence[Citation], positions: Mapping[str, tuple[str, str]]) -> bool:
    meta = {c.claim_id: ClaimMeta(c.arxiv_id, c.topic, c.stance) for c in citations}
    return is_conflicted([c.claim_id for c in citations], meta, positions)


async def respond(
    answerer: DemoAnswerer,
    question: str,
    request_id: str,
    positions: Mapping[str, tuple[str, str]],
) -> AskResponse:
    t0 = time.perf_counter()
    got = await answerer.ask(question)
    return AskResponse(
        request_id=request_id,
        question=question,
        answer=got.answer,
        citations=got.citations,
        confidence=got.confidence,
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


class _FixtureFile(BaseModel):
    note: str
    answers: list[_Fixture]


def _norm(q: str) -> str:
    return " ".join(q.lower().split()).rstrip("?")


class FakeDemoAnswerer:
    kind: AnswererKind = "fake"

    def __init__(self, path: Path) -> None:
        data = _FixtureFile.model_validate(json.loads(path.read_text(encoding="utf-8")))
        self._by_q = {_norm(f.question): f for f in data.answers}
        refusals = [f for f in data.answers if f.confidence == "refused"]
        if not refusals:
            raise ValueError(f"{path}: needs one refused fixture for unknown questions")
        self._unknown = refusals[0]

    async def ask(self, question: str) -> Answered:
        f = self._by_q.get(_norm(question), self._unknown)
        return Answered(f.answer, f.confidence, list(f.citations), 0.0, 0)


class Answerer(Protocol):
    async def run(self, question: str) -> AnswerResult: ...


class LiveDemoAnswerer:
    def __init__(self, answerer: Answerer, calls: ListRecorder, kind: AnswererKind = "v05") -> None:
        self.kind: AnswererKind = kind
        self._answerer, self._calls = answerer, calls
        # One question at a time: the answerer reads this question's calls off the shared
        # recorder, so overlapping requests would mix their costs. Free-tier TPM makes
        # concurrency worthless anyway. The recorder is emptied after each question so a
        # long-running server does not grow it.
        self._lock = asyncio.Lock()

    async def ask(self, question: str) -> Answered:
        async with self._lock:
            try:
                result = await self._answerer.run(question)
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
        return Answered(a.answer, a.confidence, citations, cost, a.llm_calls)
