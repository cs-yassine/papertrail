"""Candidate generation: for each active claim, the most similar active claims of OTHER papers.

``select_candidates`` is the pure rule:
- other papers only, active only, at or above ``min_sim`` (raw cosine);
- the top ``k`` by cosine;
- **then** minus pairs the ledger already holds.

The order is deliberate. Removing ledgered pairs *before* the top-k cut would hand an anchor
an ever-deeper candidate list on each re-run; after the cut, a re-run over an unchanged graph
asks nothing. A paper ingested later still gets a fair chance: its claims enter old anchors'
top-k, and **every run recomputes candidates for every active anchor** (no "anchor done"
state), so A↔C is asked even when C appears only in A's list.

``CandidateStore`` reads Neo4j's vector index. The index holds superseded and same-paper
claims too and filters nothing itself (correction #11), so it overfetches and post-filters.
Neo4j reports cosine similarity as ``(1 + cos) / 2``; it is converted back to raw cosine
here, the scale every threshold in config uses.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from neo4j import AsyncDriver

from papertrail.domain.relations import canonical_pair
from papertrail.ingestion.schema import VECTOR_INDEX


@dataclass(frozen=True)
class LinkClaim:
    """A claim as linking sees it."""

    content_hash: str
    arxiv_id: str
    text: str
    topic: str


@dataclass(frozen=True)
class Neighbour:
    claim: LinkClaim
    cosine: float  # raw cosine in [-1, 1]
    active: bool


@dataclass(frozen=True)
class Candidate:
    claim: LinkClaim
    cosine: float


def neo4j_score_to_cosine(score: float) -> float:
    """Neo4j's cosine vector score is ``(1 + cos) / 2``."""
    return 2.0 * score - 1.0


def select_candidates(
    anchor: LinkClaim,
    neighbours: Sequence[Neighbour],
    *,
    k: int,
    min_sim: float,
    ledgered: Collection[tuple[str, str]],
) -> list[Candidate]:
    eligible = [
        n
        for n in neighbours
        if n.active
        and n.claim.arxiv_id != anchor.arxiv_id
        and n.claim.content_hash != anchor.content_hash
        and n.cosine >= min_sim
    ]
    # Ties broken by hash, so the cut is deterministic.
    eligible.sort(key=lambda n: (-n.cosine, n.claim.content_hash))
    top = eligible[:k]
    return [
        Candidate(n.claim, n.cosine)
        for n in top
        if canonical_pair(anchor.content_hash, n.claim.content_hash) not in ledgered
    ]


_ANCHORS = """
MATCH (p:Paper)-[:HAS_CLAIM]->(c:Claim {status: 'active'})
WHERE c.embedding IS NOT NULL
RETURN c.content_hash AS content_hash, c.arxiv_id AS arxiv_id, c.text AS text,
       coalesce(p.topic, '') AS topic
ORDER BY c.content_hash
"""

_NEIGHBOURS = """
MATCH (a:Claim {content_hash: $hash})
CALL db.index.vector.queryNodes($index, $n, a.embedding) YIELD node, score
MATCH (p:Paper)-[:HAS_CLAIM]->(node)
RETURN node.content_hash AS content_hash, node.arxiv_id AS arxiv_id, node.text AS text,
       coalesce(p.topic, '') AS topic, node.status = 'active' AS active, score
"""


class CandidateStore:
    def __init__(self, driver: AsyncDriver, database: str) -> None:
        self._driver = driver
        self._database = database

    async def active_anchors(self) -> list[LinkClaim]:
        async with self._driver.session(database=self._database) as session:
            result = await session.run(_ANCHORS)
            return [LinkClaim(**r.data()) async for r in result]

    async def neighbours(self, anchor_hash: str, n: int) -> list[Neighbour]:
        """The ``n`` nearest claims by vector score, unfiltered except for the anchor itself."""
        async with self._driver.session(database=self._database) as session:
            result = await session.run(_NEIGHBOURS, hash=anchor_hash, index=VECTOR_INDEX, n=n)
            rows = [r.data() async for r in result]
        return [
            Neighbour(
                claim=LinkClaim(
                    content_hash=r["content_hash"],
                    arxiv_id=r["arxiv_id"],
                    text=r["text"],
                    topic=r["topic"],
                ),
                cosine=neo4j_score_to_cosine(r["score"]),
                active=bool(r["active"]),
            )
            for r in rows
            if r["content_hash"] != anchor_hash
        ]
