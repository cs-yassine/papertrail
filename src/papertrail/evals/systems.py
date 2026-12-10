"""Systems under evaluation. Each answers one question and reports what it retrieved and cited.

``stub`` is deterministic and makes no LLM call: it retrieves with the real hybrid retriever,
quotes the top claim and cites the top three. It exists so the harness runs end-to-end before
any answerer does (P5 acceptance); its numbers are never a reported row.
"""

from __future__ import annotations

from typing import Protocol

from papertrail.domain.evals import SystemAnswer
from papertrail.retrieval.hybrid import HybridGraphRetriever

STUB_CITES = 3


class System(Protocol):
    name: str
    prompt_version: str  # recorded in every results file

    async def answer(self, question: str) -> SystemAnswer: ...


class StubSystem:
    name = "stub"
    prompt_version = "none"

    def __init__(self, retriever: HybridGraphRetriever) -> None:
        self.retriever = retriever

    async def answer(self, question: str) -> SystemAnswer:
        docs = await self.retriever.ainvoke(question)
        hashes = tuple(d.metadata["content_hash"] for d in docs)
        return SystemAnswer(
            retrieved=hashes,
            answer=docs[0].page_content if docs else "",
            cited=hashes[:STUB_CITES],
            refused=not docs,
            llm_calls=0,
            list_cost_usd=0.0,
        )
