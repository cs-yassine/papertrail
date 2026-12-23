"""Builds a real agent on a fake graph store and a scripted transport.

Only the network and the database are fake: prompts, parsing, the budget ledger, LangGraph, the
checkpointer file and the SQLite question log are the real ones.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from papertrail.agent.harness import AgentHarness, AgentResult, AnswerEvent, StatusEvent
from papertrail.agent.nodes.deps import AgentDeps
from papertrail.agent.repo import SqliteQueryRepo
from papertrail.domain.topics import TopicDef
from papertrail.llm.callbacks import ListRecorder
from papertrail.retrieval.hybrid import HybridGraphRetriever
from papertrail.retrieval.store import ClaimRow, RetrievalStore
from tests.unit.llm.fakes import LARGE, SMALL, FakeClock, FakeTransport, Reply, make_runtime

TOPIC = TopicDef(id="t", question="Is it real?", positions=("real", "an_artifact"), rules="r")


def row(h: str, stance: str | None = None, text: str | None = None) -> ClaimRow:
    topic = "t" if stance else None
    body = text or f"Finding {h}."
    return ClaimRow(
        h, f"p-{h}", body, "abstract", "finding", f"Paper {h}", "2024", topic, stance, 0.9
    )


class FakeStore(RetrievalStore):
    """Direct hits, then concept neighbours (first retrieval gets none), then opposite stances."""

    def __init__(
        self,
        direct: Sequence[ClaimRow],
        neighbours: Sequence[ClaimRow] = (),
        opposite: Sequence[ClaimRow] = (),
    ) -> None:
        self.direct, self.neighbours, self.opposite = direct, neighbours, opposite
        self.queries: list[str] = []
        self.concept_calls: list[list[str]] = []

    async def vector(self, embedding: Sequence[float], k: int) -> list[ClaimRow]:
        return list(self.direct[:k])

    async def fulltext(self, query: str, k: int) -> list[ClaimRow]:
        self.queries.append(query)
        return []

    async def concept_neighbours(
        self, hashes: Sequence[str], papers: Sequence[str], k: int
    ) -> list[ClaimRow]:
        self.concept_calls.append(list(hashes))
        return [] if len(self.concept_calls) == 1 else list(self.neighbours[:k])

    async def stance_claims(
        self, topic: str, stance: str, embedding: Sequence[float], exclude: Sequence[str], k: int
    ) -> list[ClaimRow]:
        return [r for r in self.opposite if r.stance == stance and r.content_hash not in exclude][
            :k
        ]


def rewrite(query: str = "technical query") -> Reply:
    return Reply(content=json.dumps({"query": query}))


def follow_up(question: str, query: str = "technical query") -> Reply:
    return Reply(content=json.dumps({"standalone_question": question, "query": query}))


def grade(*ids: int) -> Reply:
    return Reply(content=json.dumps({"relevant_ids": list(ids)}))


def draft(answer: str, *ids: int, confidence: str = "grounded") -> Reply:
    body = {"answer": answer, "used_ids": list(ids), "confidence": confidence}
    return Reply(content=json.dumps(body))


def critique(verdict: str = "grounded", *reasons: str) -> Reply:
    return Reply(content=json.dumps({"verdict": verdict, "reasons": list(reasons)}))


@dataclass
class Kit:
    harness: AgentHarness
    transport: FakeTransport
    store: FakeStore
    calls: ListRecorder
    clock: FakeClock
    log_path: Path
    checkpoint_path: Path
    events: list[StatusEvent | AnswerEvent] = field(default_factory=list)

    async def ask(
        self, question: str = "Is it real?", session: str = "s", **kw: Any
    ) -> AgentResult:
        return await self.harness.run(question, session, on_event=self.events.append, **kw)

    @property
    def path(self) -> list[str]:
        return [e.node for e in self.events if isinstance(e, StatusEvent)]

    def prompts(self, model: str) -> list[tuple[str, str]]:
        """(system text, human text) of each call made to ``model``."""
        return [
            (
                "\n".join(m.text for m in messages if isinstance(m, SystemMessage)),
                "\n".join(m.text for m in messages if isinstance(m, HumanMessage)),
            )
            for spec, messages in self.transport.calls
            if spec.model == model
        ]


def make_kit(
    tmp_path: Path,
    small: Sequence[Reply | Exception],
    large: Sequence[Reply | Exception] = (),
    *,
    direct: Sequence[ClaimRow] | None = None,
    neighbours: Sequence[ClaimRow] = (),
    opposite: Sequence[ClaimRow] = (),
    strict: bool = False,
    **settings: Any,
) -> Kit:
    transport = FakeTransport({SMALL: small, LARGE: large})
    paths = {
        "sqlite_path": tmp_path / "log.sqlite",
        "checkpoint_path": tmp_path / "checkpoints.sqlite",
    }
    runtime, calls, clock = make_runtime(tmp_path, transport, **{**paths, **settings})
    store = FakeStore(
        [row("a"), row("b"), row("c")] if direct is None else direct, neighbours, opposite
    )
    retriever = HybridGraphRetriever(
        store=store,
        embed=lambda q: [0.0],
        topics={"t": TOPIC},
        leg_k=8,
        direct_max=8,
        rrf_k=60,
        concept_max=3,
        stance_max=3,
        max_docs=12,
        rewrite_mode="add",
    )
    deps = AgentDeps(runtime, retriever, {"t": TOPIC})
    harness = AgentHarness(deps, SqliteQueryRepo(paths["sqlite_path"]), strict=strict)
    return Kit(
        harness, transport, store, calls, clock, paths["sqlite_path"], paths["checkpoint_path"]
    )
