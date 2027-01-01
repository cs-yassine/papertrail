"""The README's server command as a real process, a real stdio client and the real Cypher.

Fixture papers have IDs the tool accepts but arXiv never issued. ``search_claims`` needs the
embedding model, which CI does not download: its parts are covered by test_retrieval.py and
tests/unit/mcp_server.
"""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters
from neo4j import AsyncDriver, AsyncGraphDatabase

from papertrail.ingestion.schema import ensure_schema
from papertrail.retrieval.store import RetrievalStore

ROOT = Path(__file__).resolve().parents[2]
DB = "neo4j"
PAPER, NEUTRAL = "0001.00001v1", "0001.00002v1"
_CLEAN = "MATCH (n) WHERE (n:Paper OR n:Claim) AND n.arxiv_id STARTS WITH '0001.' DETACH DELETE n"


@pytest.fixture
async def driver() -> AsyncIterator[AsyncDriver]:
    drv = AsyncGraphDatabase.driver(
        os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"])
    )
    await ensure_schema(drv, DB, 384)
    await drv.execute_query(_CLEAN, database_=DB)
    for pid, stance in ((PAPER, "yes"), (NEUTRAL, "neutral")):
        await drv.execute_query(
            "CREATE (p:Paper {arxiv_id: $id, title: 'T', topic: 'test-mcp', stance: $stance, "
            "published: '2024-01-01T00:00:00Z'}) "
            "CREATE (p)-[:HAS_CLAIM]->(:Claim {content_hash: 'test-mcp-' + $id, arxiv_id: $id, "
            "text: 'A naïve claim.', section: 'abstract', kind: 'finding', status: 'active'})",
            id=pid,
            stance=stance,
            database_=DB,
        )
    try:
        yield drv
    finally:
        await drv.execute_query(_CLEAN, database_=DB)
        await drv.close()


def _server(**env: str) -> StdioServerParameters:
    required = {
        "GROQ_API_KEY": "dummy-groq-key",  # pragma: allowlist secret
        "MODEL_LARGE": "dummy/large",
        "MODEL_SMALL": "dummy/small",
        "MODEL_JUDGE": "dummy/judge",
        "MODEL_FALLBACK": "dummy/fallback",
        "EMBEDDING_MODEL": "dummy/embedder",
        **{k: os.environ[k] for k in ("NEO4J_URI", "NEO4J_USER", "NEO4J_PASSWORD")},
    }
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "papertrail.mcp_server"],
        env={**required, **env},
        cwd=ROOT,
        encoding_error_handler="strict",
    )


async def test_get_paper_over_stdio_reads_the_graph(driver: AsyncDriver) -> None:
    async with Client(_server()) as client:
        found = await client.call_tool("get_paper", {"arxiv_id": PAPER})
        missing = await client.call_tool("get_paper", {"arxiv_id": "0001.00009v1"})
    assert found.structured_content is not None and missing.structured_content is not None
    assert [c["text"] for c in found.structured_content["claims"]] == ["A naïve claim."]
    assert missing.structured_content["error"]["kind"] == "not_found"


async def test_a_graph_that_is_down_is_a_structured_error() -> None:
    async with Client(_server(NEO4J_URI="bolt://127.0.0.1:1")) as client:
        got = await client.call_tool("get_paper", {"arxiv_id": PAPER})
    assert got.is_error and got.structured_content is not None
    assert got.structured_content["error"]["kind"] == "graph_unavailable"
    assert "127.0.0.1" not in got.structured_content["error"]["message"]


async def test_topic_papers_lists_every_stance_of_one_topic(driver: AsyncDriver) -> None:
    rows = await RetrievalStore(driver, DB, 4).topic_papers("test-mcp")
    assert [(r.arxiv_id, r.year, r.stance) for r in rows] == [
        (PAPER, "2024", "yes"),
        (NEUTRAL, "2024", "neutral"),
    ]
