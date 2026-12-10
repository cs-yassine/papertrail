"""Reading claim relations: the one query every later reader must use.

- It follows **only** the typed edges, SUPPORTS, CONTRADICTS and DISPUTES, undirected. It never
  follows ADJUDICATED, which is the pair ledger (it holds NEITHER verdicts and failed pairs).
- **Both ends must be active.** An edge whose claim was later superseded by re-extraction is
  stale and is skipped (ADR-0004: nothing is deleted, so filtering is how it is ignored).

Phase 4's one-hop expansion reuses ``RELATED`` rather than writing its own traversal.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from neo4j import AsyncDriver

RELATION_TYPES = ("SUPPORTS", "CONTRADICTS", "DISPUTES")

RELATED = """
MATCH (a:Claim {status: 'active'})-[r:SUPPORTS|CONTRADICTS|DISPUTES]-(b:Claim {status: 'active'})
WHERE a.content_hash IN $hashes
RETURN a.content_hash AS source, b.content_hash AS target, type(r) AS relation,
       r.rationale AS rationale, r.cosine AS cosine
ORDER BY source, relation, target
"""

ALL_ACTIVE = """
MATCH (a:Claim {status: 'active'})-[r:SUPPORTS|CONTRADICTS|DISPUTES]->(b:Claim {status: 'active'})
MATCH (pa:Paper)-[:HAS_CLAIM]->(a), (pb:Paper)-[:HAS_CLAIM]->(b)
RETURN a.content_hash AS lo, b.content_hash AS hi, type(r) AS relation,
       r.rationale AS rationale, r.cosine AS cosine, r.adjudicated_by AS adjudicated_by,
       a.text AS lo_text, b.text AS hi_text, pa.arxiv_id AS lo_paper, pb.arxiv_id AS hi_paper,
       coalesce(pa.topic, '') AS lo_topic, coalesce(pb.topic, '') AS hi_topic
ORDER BY relation, lo, hi
"""


@dataclass(frozen=True)
class Related:
    source: str
    target: str
    relation: str
    rationale: str | None
    cosine: float | None


async def related_claims(
    driver: AsyncDriver, database: str, hashes: Sequence[str]
) -> list[Related]:
    async with driver.session(database=database) as session:
        result = await session.run(RELATED, hashes=list(hashes))
        return [Related(**r.data()) async for r in result]


async def active_relations(driver: AsyncDriver, database: str) -> list[dict[str, object]]:
    """Every live typed edge once (stored direction), with both claims and papers."""
    async with driver.session(database=database) as session:
        result = await session.run(ALL_ACTIVE)
        return [r.data() async for r in result]
