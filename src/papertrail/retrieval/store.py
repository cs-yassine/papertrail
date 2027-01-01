"""Read-only Cypher for hybrid retrieval: vector, fulltext, concept and opposite-stance legs.

- **Active only.** Every leg returns ``status = 'active'`` claims. The vector index
  post-filters (correction #11), so the vector leg overfetches and filters after the call.
- **No relation edges.** Nothing here follows SUPPORTS, CONTRADICTS, DISPUTES or ADJUDICATED
  (ADR-0017); a unit test scans this file for those names.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from neo4j import READ_ACCESS, AsyncDriver

from papertrail.ingestion.schema import FULLTEXT_INDEX, VECTOR_INDEX

_RETURN = """
RETURN c.content_hash AS content_hash, c.arxiv_id AS arxiv_id, c.text AS text,
       c.section AS section, c.kind AS kind, p.title AS paper_title,
       left(coalesce(p.published, ''), 4) AS year, p.topic AS topic, p.stance AS stance,
       score
"""

_VECTOR = (
    """
CALL db.index.vector.queryNodes($index, $n, $embedding) YIELD node AS c, score
WHERE c.status = 'active'
MATCH (p:Paper)-[:HAS_CLAIM]->(c)
WITH c, p, 2.0 * score - 1.0 AS score
ORDER BY score DESC, c.content_hash
LIMIT $k
"""
    + _RETURN
)

_FULLTEXT = (
    """
CALL db.index.fulltext.queryNodes($index, $q, {limit: $n}) YIELD node AS c, score
WHERE c.status = 'active'
MATCH (p:Paper)-[:HAS_CLAIM]->(c)
WITH c, p, score
ORDER BY score DESC, c.content_hash
LIMIT $k
"""
    + _RETURN
)

_CONCEPT = (
    """
MATCH (h:Claim {status: 'active'})-[:ABOUT]->(:Concept)<-[:ABOUT]-(c:Claim {status: 'active'})
WHERE h.content_hash IN $hashes AND NOT c.content_hash IN $hashes
  AND NOT c.arxiv_id IN $papers
MATCH (p:Paper)-[:HAS_CLAIM]->(c)
WITH c, p, toFloat(count(*)) AS score
ORDER BY score DESC, c.content_hash
LIMIT $k
"""
    + _RETURN
)

_STANCE = (
    """
MATCH (p:Paper {topic: $topic, stance: $stance})-[:HAS_CLAIM]->(c:Claim {status: 'active'})
WHERE NOT c.content_hash IN $hashes AND c.embedding IS NOT NULL
WITH c, p, vector.similarity.cosine(c.embedding, $embedding) AS raw
WITH c, p, 2.0 * raw - 1.0 AS score
ORDER BY score DESC, c.content_hash
LIMIT $k
"""
    + _RETURN
)

_TOPIC_PAPERS = """
MATCH (p:Paper {topic: $topic}) WHERE p.stance IS NOT NULL
RETURN p.arxiv_id AS arxiv_id, coalesce(p.title, p.arxiv_id) AS title,
       left(coalesce(p.published, ''), 4) AS year, p.stance AS stance
ORDER BY p.published, p.arxiv_id
"""

_LUCENE_SPECIAL = re.compile(r'([+\-&|!(){}\[\]^"~*?:\\/])')


def lucene_escape(text: str) -> str:
    """Escape Lucene query syntax so user text is searched as words, never as operators."""
    return _LUCENE_SPECIAL.sub(r"\\\1", text)


@dataclass(frozen=True)
class ClaimRow:
    content_hash: str
    arxiv_id: str
    text: str
    section: str
    kind: str
    paper_title: str
    year: str
    topic: str | None
    stance: str | None
    score: float


@dataclass(frozen=True)
class PaperRow:
    arxiv_id: str
    title: str
    year: str
    stance: str


class RetrievalStore:
    def __init__(self, driver: AsyncDriver, database: str, overfetch: int) -> None:
        if overfetch < 1:
            raise ValueError(f"overfetch must be >= 1, got {overfetch}")
        self._driver = driver
        self._database = database
        self._overfetch = overfetch

    async def _rows(self, query: str, **params: Any) -> list[ClaimRow]:
        async with self._driver.session(
            database=self._database, default_access_mode=READ_ACCESS
        ) as session:
            result = await session.run(query, **params)
            return [ClaimRow(**r.data()) async for r in result]

    async def vector(self, embedding: Sequence[float], k: int) -> list[ClaimRow]:
        """Top ``k`` active claims by cosine (overfetched, then filtered to active)."""
        return await self._rows(
            _VECTOR, index=VECTOR_INDEX, n=k * self._overfetch, k=k, embedding=list(embedding)
        )

    async def fulltext(self, query: str, k: int) -> list[ClaimRow]:
        """Top ``k`` active claims by BM25 over claim text. Blank queries return nothing."""
        if not query.strip():
            return []
        return await self._rows(
            _FULLTEXT, index=FULLTEXT_INDEX, q=lucene_escape(query), n=k * self._overfetch, k=k
        )

    async def concept_neighbours(
        self, hashes: Sequence[str], papers: Sequence[str], k: int
    ) -> list[ClaimRow]:
        """Up to ``k`` active claims from *other* papers sharing a concept with ``hashes``.

        Score is the number of shared (hit, concept) paths.
        """
        if not hashes or k <= 0:
            return []
        return await self._rows(_CONCEPT, hashes=list(hashes), papers=list(papers), k=k)

    async def stance_claims(
        self,
        topic: str,
        stance: str,
        embedding: Sequence[float],
        exclude: Sequence[str],
        k: int,
    ) -> list[ClaimRow]:
        """The ``k`` active claims closest to the query from papers with ``stance`` on ``topic``."""
        if k <= 0:
            return []
        return await self._rows(
            _STANCE,
            topic=topic,
            stance=stance,
            embedding=list(embedding),
            hashes=list(exclude),
            k=k,
        )

    async def topic_papers(self, topic: str) -> list[PaperRow]:
        """Every paper labelled with a stance on ``topic``, neutral ones included, oldest first."""
        async with self._driver.session(
            database=self._database, default_access_mode=READ_ACCESS
        ) as session:
            result = await session.run(_TOPIC_PAPERS, topic=topic)
            return [PaperRow(**r.data()) async for r in result]
