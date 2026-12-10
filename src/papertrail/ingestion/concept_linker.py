"""Concepts: ``(:Concept {name})`` nodes and ``(:Claim)-[:ABOUT]->(:Concept)`` edges, no LLM.

Names come from each active claim's ``concepts`` property (filled at extraction, ADR-0012)
and are normalised in Python (``domain.concepts``), so "Emergent abilities." and "emergent
abilities" are one node. MERGE makes a re-run a no-op.

An active claim's ABOUT edges are reconciled to its current ``concepts``: a claim node that
re-extraction kept (same paper, same text, so same content hash) has its ``concepts``
overwritten, and its edges to names it no longer lists are removed. Superseded claims keep
their edges (soft delete, ADR-0004); every reader filters on ``status``.
Concept-to-concept ``RELATED_TO`` is deferred: nothing reads it before Phase 8.
"""

from __future__ import annotations

from dataclasses import dataclass

from neo4j import AsyncDriver

from papertrail.domain.concepts import normalize_concept_name

_ACTIVE_CONCEPTS = """
MATCH (c:Claim {status: 'active'}) WHERE c.concepts IS NOT NULL
RETURN c.content_hash AS hash, c.concepts AS concepts
"""
_LINK = """
UNWIND $rows AS row
MATCH (c:Claim {content_hash: row.hash})
MERGE (k:Concept {name: row.name})
MERGE (c)-[:ABOUT]->(k)
"""
_PRUNE = """
UNWIND $claims AS row
MATCH (c:Claim {content_hash: row.hash})-[r:ABOUT]->(k:Concept)
WHERE NOT k.name IN row.names
DELETE r
"""
_COUNTS = """
CALL () { MATCH (k:Concept) RETURN count(k) AS concepts }
CALL () { MATCH (:Claim {status: 'active'})-[r:ABOUT]->(:Concept) RETURN count(r) AS about }
RETURN concepts, about
"""
CONCEPT_CONSTRAINT = (
    "CREATE CONSTRAINT concept_name IF NOT EXISTS FOR (k:Concept) REQUIRE k.name IS UNIQUE"
)


@dataclass(frozen=True)
class ConceptCounts:
    concepts: int
    about: int  # ABOUT edges from active claims
    expected_about: int  # distinct (claim, normalised name) pairs this run asked for


async def link_concepts(driver: AsyncDriver, database: str) -> ConceptCounts:
    async with driver.session(database=database) as session:
        await session.run(CONCEPT_CONSTRAINT)
        result = await session.run(_ACTIVE_CONCEPTS)
        claims = [r.data() async for r in result]
    rows = sorted(
        {
            (c["hash"], name)
            for c in claims
            for raw in c["concepts"]
            if (name := normalize_concept_name(raw))
        }
    )
    names: dict[str, list[str]] = {c["hash"]: [] for c in claims}
    for h, n in rows:
        names[h].append(n)
    claim_rows = [{"hash": h, "names": ns} for h, ns in sorted(names.items())]
    async with driver.session(database=database) as session:
        await session.execute_write(
            lambda tx: tx.run(_LINK, rows=[{"hash": h, "name": n} for h, n in rows])
        )
        await session.execute_write(lambda tx: tx.run(_PRUNE, claims=claim_rows))
    async with driver.session(database=database) as session:
        record = await (await session.run(_COUNTS)).single()
    if record is None:
        raise RuntimeError("concept count query returned no row")
    return ConceptCounts(record["concepts"], record["about"], expected_about=len(rows))
