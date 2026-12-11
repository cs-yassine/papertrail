"""Row shape of the gold-draft seed query: active claims only, with their concept names."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

import pytest
from neo4j import AsyncDriver, AsyncGraphDatabase

from papertrail.evals.gold_draft import load_seed_claims

DB = "neo4j"
PID = "test-golddraft-0001v1"
CONCEPT = "test-golddraft-concept"


@pytest.fixture
async def driver() -> AsyncIterator[AsyncDriver]:
    drv = AsyncGraphDatabase.driver(
        os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"])
    )
    cleanup = "MATCH (n) WHERE n.arxiv_id = $id OR n.name = $concept DETACH DELETE n"
    async with drv.session(database=DB) as s:
        await (await s.run(cleanup, id=PID, concept=CONCEPT)).consume()
        await (
            await s.run(
                "CREATE (p:Paper {arxiv_id: $id, title: 'T', topic: 'widgets'}) "
                "CREATE (k:Concept {name: $concept}) "
                "CREATE (p)-[:HAS_CLAIM]->(a:Claim {arxiv_id: $id, content_hash: 'gd-h1', "
                "section: 'abstract', kind: 'finding', text: 'A.', status: 'active'}) "
                "CREATE (p)-[:HAS_CLAIM]->(o:Claim {arxiv_id: $id, content_hash: 'gd-h0', "
                "section: 'abstract', kind: 'finding', text: 'Old.', status: 'superseded'}) "
                "CREATE (a)-[:ABOUT]->(k) CREATE (o)-[:ABOUT]->(k)",
                id=PID,
                concept=CONCEPT,
            )
        ).consume()
    yield drv
    async with drv.session(database=DB) as s:
        await (await s.run(cleanup, id=PID, concept=CONCEPT)).consume()
    await drv.close()


async def test_seed_query_returns_active_claims_with_concepts(driver: AsyncDriver) -> None:
    rows = [c for c in await load_seed_claims(driver, DB) if c.arxiv_id == PID]
    assert len(rows) == 1  # the superseded claim is not a seed
    (c,) = rows
    assert (c.content_hash, c.topic, c.kind, c.title) == ("gd-h1", "widgets", "finding", "T")
    assert c.concepts == frozenset({CONCEPT})
