"""HybridGraphRetriever: vector + fulltext → RRF → concept and opposite-stance expansion.

Each leg fetches ``leg_k`` hits; the fused list is cut to ``direct_max`` direct hits (ADR-0020:
cutting at the leg depth kept only about half of each leg, and dropped paraphrase hits).

v0.5 has no claim-to-claim relation edges (ADR-0017), so expansion is (ADR-0018):

- **concept** (``via="concept"``): up to ``concept_max`` active claims from *other* papers that
  share a Concept with the direct hits;
- **stance** (``via="stance"``): when a direct hit's paper holds one position on a contested
  topic, up to ``stance_max`` claims closest to the query from papers holding the *other*
  position. These are pinned: the document budget never cuts them.

Every Document carries the claim's identity and provenance in its metadata. ``claim_id`` is the
claim's ``content_hash`` (ADR-0003: the hash is the identity; gold items key on it, #9).
With ``rewrite_mode`` other than ``off`` (ADR-0021), a REWRITE call restates the question in
paper vocabulary first: ``replace`` searches both legs with the rewrite (and ranks stance claims
by it); ``add`` fuses four legs, the original and the rewrite (stance ranked by the original).
A failed rewrite falls back to the original question; every document records the rewrite.
The gate is a stub here; the agent judges relevance in its own grade node.

The agent rewrites once itself, so it calls ``retrieve(question, outcome)`` and, at most once,
``expand`` for more concept neighbours. ``ainvoke`` is rewrite + retrieve + gate, as before.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Literal

from langchain_core.callbacks import (
    AsyncCallbackManagerForRetrieverRun,
    CallbackManagerForRetrieverRun,
)
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from neo4j import AsyncDriver
from pydantic import ConfigDict

from papertrail import catalog
from papertrail.config import Settings
from papertrail.domain.fusion import rrf, truncate
from papertrail.domain.topics import TopicDef
from papertrail.llm.client import LLMRuntime
from papertrail.retrieval.rewrite import RewriteOutcome, Rewriter, make_rewriter, rewrite_budget
from papertrail.retrieval.store import ClaimRow, RetrievalStore

RewriteMode = Literal["off", "replace", "add"]

# The relevance gate: (query, documents) -> the documents it keeps.
Gate = Callable[[str, list[Document]], Awaitable[list[Document]]]


async def passthrough_gate(query: str, docs: list[Document]) -> list[Document]:
    """P4's stub: keeps every document."""
    return docs


def opposite(topic: TopicDef, stance: str | None) -> str | None:
    """The other position on ``topic``, or None for neutral, unlabelled or unknown stances."""
    if stance not in topic.positions:
        return None
    first, second = topic.positions
    return second if stance == first else first


def _doc(row: ClaimRow, score: float, leg: str, via: str) -> Document:
    return Document(
        page_content=row.text,
        metadata={
            "claim_id": row.content_hash,
            "content_hash": row.content_hash,
            "arxiv_id": row.arxiv_id,
            "paper_title": row.paper_title,
            "year": row.year,
            "section": row.section,
            "kind": row.kind,
            "score": score,
            "leg": leg,
            "via": via,
            "topic": row.topic,
            "stance": row.stance,
        },
    )


class HybridGraphRetriever(BaseRetriever):
    """Async only: the graph driver is async. ``invoke`` raises; use ``ainvoke``."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    store: RetrievalStore
    embed: Callable[[str], list[float]]
    topics: Mapping[str, TopicDef]
    leg_k: int  # hits fetched per leg (vector, fulltext)
    direct_max: int  # fused direct hits kept, before expansion
    rrf_k: int
    concept_max: int
    stance_max: int
    max_docs: int
    gate: Gate = passthrough_gate
    rewrite: Rewriter | None = None
    rewrite_mode: RewriteMode = "off"

    def _get_relevant_documents(
        self, query: str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        raise NotImplementedError("HybridGraphRetriever is async only: use ainvoke")

    async def _aget_relevant_documents(
        self, query: str, *, run_manager: AsyncCallbackManagerForRetrieverRun
    ) -> list[Document]:
        outcome = RewriteOutcome(None)
        if self.rewrite_mode != "off":
            if self.rewrite is None:
                raise ValueError(f"rewrite_mode={self.rewrite_mode!r} needs a rewriter")
            outcome = await self.rewrite(query)
        return await self.gate(query, await self.retrieve(query, outcome))

    async def retrieve(self, query: str, outcome: RewriteOutcome) -> list[Document]:
        """Hybrid search and first expansion, with a rewrite already made (or not)."""
        embedding = await asyncio.to_thread(self.embed, query)
        searches: dict[str, tuple[str, Sequence[float]]] = {"": (query, embedding)}
        if outcome.query is not None:
            rewritten = await asyncio.to_thread(self.embed, outcome.query)
            if self.rewrite_mode == "replace":
                searches = {"": (outcome.query, rewritten)}
                embedding = rewritten
            else:
                searches["_rw"] = (outcome.query, rewritten)
        legs: dict[str, list[ClaimRow]] = {}
        for suffix, (text, emb) in searches.items():
            vec, ft = await asyncio.gather(
                self.store.vector(emb, self.leg_k), self.store.fulltext(text, self.leg_k)
            )
            legs[f"vector{suffix}"], legs[f"fulltext{suffix}"] = vec, ft
        rows = {r.content_hash: r for leg in legs.values() for r in leg}
        fused = rrf(
            {name: [r.content_hash for r in leg] for name, leg in legs.items()}, self.rrf_k
        )[: self.direct_max]
        direct = [_doc(rows[f.key], f.score, f.leg, "direct") for f in fused]
        seen = [f.key for f in fused]
        papers = sorted({rows[h].arxiv_id for h in seen})

        concept = await self.store.concept_neighbours(seen, papers, self.concept_max)
        seen += [r.content_hash for r in concept]
        stance = await self._stance(embedding, [rows[h] for h in seen if h in rows], seen)

        ranked = [*direct, *(_doc(r, r.score, "graph", "concept") for r in concept)]
        pinned = [_doc(r, r.score, "graph", "stance") for r in stance]
        docs = truncate(ranked, pinned, self.max_docs)
        for d in docs:
            d.metadata["rewritten_query"] = outcome.query
            d.metadata["rewrite_error"] = outcome.error
        return docs

    async def expand(
        self, hashes: Sequence[str], papers: Sequence[str], seen: set[str], k: int
    ) -> list[Document]:
        """Up to ``k`` unseen claims sharing a concept with ``hashes``, outside ``papers``."""
        # Ask for enough rows that dropping the already-seen ones cannot starve the result.
        rows = await self.store.concept_neighbours(hashes, papers, k + len(seen))
        new = [r for r in rows if r.content_hash not in seen][:k]
        return [_doc(r, r.score, "graph", "concept") for r in new]

    async def _stance(
        self, embedding: Sequence[float], hits: Sequence[ClaimRow], seen: Sequence[str]
    ) -> list[ClaimRow]:
        pairs: set[tuple[str, str]] = set()
        for h in hits:
            tdef = self.topics.get(h.topic or "")
            side = opposite(tdef, h.stance) if tdef else None
            if tdef and side:
                pairs.add((tdef.id, side))
        wanted = sorted(pairs)
        out: list[ClaimRow] = []
        for topic, other in wanted:
            room = self.stance_max - len(out)
            if room <= 0:
                break
            exclude = [*seen, *(r.content_hash for r in out)]
            out += await self.store.stance_claims(topic, other, embedding, exclude, room)
        return out


def format_hits(docs: Sequence[Document]) -> str:
    """The `/search` debug view: one line per document with score, leg and via."""
    lines = [f"{'#':>2}  {'score':>7}  {'leg':<8} {'via':<7} {'paper':<14} claim"]
    for i, d in enumerate(docs, start=1):
        m = d.metadata
        text = d.page_content if len(d.page_content) <= 90 else d.page_content[:87] + "..."
        lines.append(
            f"{i:>2}  {m['score']:>7.4f}  {m['leg']:<8} {m['via']:<7} {m['arxiv_id']:<14} {text}"
        )
    return "\n".join(lines)


def retriever_from_settings(
    settings: Settings, driver: AsyncDriver, runtime: LLMRuntime | None = None
) -> HybridGraphRetriever:
    """The production retriever: local embedder, topics.yaml, thresholds from config.

    ``runtime`` is required when ``retrieval_rewrite`` is not ``off``: the REWRITE call goes
    through it (and its recorder), with its own budget (ADR-0021).
    """
    from papertrail.retrieval.embedder import local_embedder  # loads torch: seconds

    embedder = local_embedder(settings.embedding_model, settings.ingest_embed_cache_dir)
    return HybridGraphRetriever(
        store=RetrievalStore(driver, settings.neo4j_database, settings.retrieval_overfetch),
        embed=lambda q: embedder.embed([q])[0],
        topics=catalog.load_topics(settings.topics_path),
        leg_k=settings.retrieval_leg_k,
        direct_max=settings.retrieval_direct_max,
        rrf_k=settings.rrf_k,
        concept_max=settings.retrieval_concept_max,
        stance_max=settings.retrieval_stance_max,
        max_docs=settings.retrieval_max_docs,
        rewrite=_rewriter(settings, runtime),
        rewrite_mode=settings.retrieval_rewrite,
    )


def _rewriter(settings: Settings, runtime: LLMRuntime | None) -> Rewriter | None:
    if settings.retrieval_rewrite == "off":
        return None
    if runtime is None:
        raise ValueError("retrieval_rewrite is on: pass the LLM runtime to the retriever")
    return make_rewriter(runtime, rewrite_budget(settings), settings.rewrite_max_chars)
