"""The real server and tools on a fake graph. ``python -m tests.unit.mcp_server.kit`` serves it on
stdio, with a paper source that prints, to prove a stray print cannot reach the protocol stream.
"""

from __future__ import annotations

from typing import Any

from papertrail.api.schemas import PaperClaim, PaperResponse
from papertrail.mcp_server.server import PaperTrailServer, create_server, serve
from papertrail.mcp_server.tools import PaperTools
from papertrail.retrieval.hybrid import HybridGraphRetriever
from papertrail.retrieval.store import PaperRow
from tests.unit.agent.kit import TOPIC, FakeStore, row
from tests.unit.llm.fakes import make_settings

PAPER_ID = "2206.07682v2"


class FakePapers:
    def __init__(self, error: Exception | None = None, claims: int = 3) -> None:
        self.error, self.claims = error, claims
        self.asked: list[str] = []

    async def paper(self, arxiv_id: str) -> PaperResponse | None:
        print("a library that prints")
        self.asked.append(arxiv_id)
        if self.error is not None:
            raise self.error
        if arxiv_id != PAPER_ID:
            return None
        claims = [
            PaperClaim(claim_id=f"h{i}", text=f"Claim {i}.", section="abstract", kind="finding")
            for i in range(self.claims)
        ]
        return PaperResponse(
            arxiv_id=arxiv_id, title="T", year="2022", topic="t", stance="real", claims=claims
        )


class TopicStore(FakeStore):
    """Three papers hold ``real``, one ``an_artifact``, one is neutral."""

    async def topic_papers(self, topic: str) -> list[PaperRow]:
        stances = ("real", "real", "real", "an_artifact", "neutral")
        return [PaperRow(f"p{i}", f"Paper {i}", "2024", s) for i, s in enumerate(stances)]


def make_server(
    papers: FakePapers | None = None, loads: list[str] | None = None, **settings: Any
) -> PaperTrailServer:
    store = TopicStore(
        [row("a", "real"), row("b")], opposite=[row("r", "real"), row("x", "an_artifact")]
    )

    def load() -> HybridGraphRetriever:
        if loads is not None:
            loads.append("loaded")
        return HybridGraphRetriever(
            store=store,
            embed=lambda q: [0.0],
            topics={"t": TOPIC},
            leg_k=8,
            direct_max=8,
            rrf_k=60,
            concept_max=3,
            stance_max=3,
            max_docs=12,
        )

    topics = {"t": TOPIC}
    tools = PaperTools(make_settings(**settings), load, papers or FakePapers(), topics)
    return create_server(tools, topics)


if __name__ == "__main__":
    serve(make_server())
