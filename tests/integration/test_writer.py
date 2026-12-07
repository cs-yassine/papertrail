"""GraphWriter against dockerized Neo4j. Every assertion reads persisted state back with an
independent query; none trusts a return value alone.

Test papers use IDs starting with ``test-`` and are removed before and after each test, so the
local graph (also the dev ingest target) keeps its real papers.

Would fail to catch: Aura-specific behaviour (the vector index post-filter is P4's check).
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import Any

import pytest
from neo4j import AsyncDriver, AsyncGraphDatabase

from papertrail.domain.hashing import claim_content_hash
from papertrail.domain.models import Claim, PaperMeta, ParsedPaper, Section
from papertrail.ingestion.schema import ensure_schema
from papertrail.ingestion.writer import (
    EmbeddingDimensionError,
    GraphWriter,
    WriteVerificationError,
)

DIM = 384
DB = "neo4j"
PAPER_ID = "test-2001.00001v1"


def _paper(arxiv_id: str = PAPER_ID) -> ParsedPaper:
    meta = PaperMeta(
        arxiv_id=arxiv_id,
        title="Widgets",
        abstract="We study widgets.",
        published="2020-01-01T00:00:00Z",
        authors=("A. Author",),
        topic="widgets",
        anchor=True,
        pair_key=None,
    )
    return ParsedPaper(
        meta=meta, source="arxiv_html", sections=(Section(name="abstract", chunk=0, text="x"),)
    )


def _claim(text: str, version: str, arxiv_id: str = PAPER_ID) -> Claim:
    return Claim(
        content_hash=claim_content_hash(arxiv_id, text),
        arxiv_id=arxiv_id,
        text=text,
        kind="finding",
        concepts=("widgets",),
        section="abstract",
        extracted_by="fake-large",
        extraction_prompt_version=version,
    )


def _vec(seed: float) -> list[float]:
    return [seed] * DIM


async def _scalar(driver: AsyncDriver, query: str, **params: Any) -> Any:
    async with driver.session(database=DB) as session:
        result = await session.run(query, **params)
        record = await result.single(strict=True)
        return record[0]


async def _papers(driver: AsyncDriver, arxiv_id: str = PAPER_ID) -> Any:
    return await _scalar(driver, "MATCH (p:Paper {arxiv_id: $id}) RETURN count(p)", id=arxiv_id)


async def _claims(driver: AsyncDriver, arxiv_id: str = PAPER_ID) -> Any:
    return await _scalar(driver, "MATCH (c:Claim {arxiv_id: $id}) RETURN count(c)", id=arxiv_id)


async def _cleanup(driver: AsyncDriver) -> None:
    async with driver.session(database=DB) as session:
        await session.run(
            "MATCH (n) WHERE (n:Paper OR n:Claim) AND n.arxiv_id STARTS WITH 'test-' "
            "DETACH DELETE n"
        )


@pytest.fixture
async def driver() -> AsyncIterator[AsyncDriver]:
    drv = AsyncGraphDatabase.driver(
        os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"])
    )
    await ensure_schema(drv, DB, DIM)
    await _cleanup(drv)
    try:
        yield drv
    finally:
        await _cleanup(drv)
        await drv.close()


async def test_schema_creation_is_idempotent(driver: AsyncDriver) -> None:
    await ensure_schema(driver, DB, DIM)
    await ensure_schema(driver, DB, DIM)
    names = await _scalar(driver, "SHOW INDEXES YIELD name RETURN collect(name)")
    assert isinstance(names, list)
    assert {"claim_embedding", "claim_text"} <= set(names)


async def test_writing_twice_gives_identical_persisted_counts(driver: AsyncDriver) -> None:
    writer = GraphWriter(driver, DB, DIM)
    claims = [_claim("Blue beats red.", "v1"), _claim("Widgets exist.", "v1")]
    for _ in range(2):
        await writer.write_paper(_paper(), claims, [_vec(0.1), _vec(0.2)], "v1")

    q_claims = "MATCH (c:Claim {arxiv_id: $id}) RETURN count(c)"
    q_edges = "MATCH (:Paper {arxiv_id: $id})-[r:HAS_CLAIM]->() RETURN count(r)"
    q_papers = "MATCH (p:Paper {arxiv_id: $id}) RETURN count(p)"
    assert await _scalar(driver, q_claims, id=PAPER_ID) == 2
    assert await _scalar(driver, q_edges, id=PAPER_ID) == 2
    assert await _scalar(driver, q_papers, id=PAPER_ID) == 1
    assert await writer.written_version(PAPER_ID) == "v1"
    stored = await _scalar(
        driver,
        "MATCH (c:Claim {arxiv_id: $id}) RETURN collect(DISTINCT c.extracted_by)",
        id=PAPER_ID,
    )
    assert stored == ["fake-large"]


async def test_a_bumped_version_supersedes_old_claims_without_deleting(
    driver: AsyncDriver,
) -> None:
    writer = GraphWriter(driver, DB, DIM)
    await writer.write_paper(_paper(), [_claim("Old wording.", "v1")], [_vec(0.1)], "v1")
    await writer.write_paper(_paper(), [_claim("New wording.", "v2")], [_vec(0.2)], "v2")
    rows = await _scalar(
        driver,
        "MATCH (c:Claim {arxiv_id: $id}) RETURN collect([c.text, c.status, "
        "c.extraction_prompt_version])",
        id=PAPER_ID,
    )
    assert isinstance(rows, list)
    assert sorted(rows) == [["New wording.", "active", "v2"], ["Old wording.", "superseded", "v1"]]


async def test_an_unchanged_claim_survives_a_version_bump_as_active(driver: AsyncDriver) -> None:
    writer = GraphWriter(driver, DB, DIM)
    await writer.write_paper(
        _paper(),
        [_claim("Kept claim.", "v1"), _claim("Dropped claim.", "v1")],
        [_vec(0.1), _vec(0.2)],
        "v1",
    )
    v2 = [_claim("Kept claim.", "v2"), _claim("Added claim.", "v2")]
    counts = await writer.write_paper(_paper(), v2, [_vec(0.1), _vec(0.3)], "v2")

    kept = await _scalar(
        driver,
        "MATCH (c:Claim {content_hash: $h}) RETURN [c.status, c.extraction_prompt_version]",
        h=claim_content_hash(PAPER_ID, "Kept claim."),
    )
    assert kept == ["active", "v2"]
    active = await _scalar(
        driver,
        "MATCH (c:Claim {arxiv_id: $id, status: 'active'}) RETURN count(c)",
        id=PAPER_ID,
    )
    assert active == len(v2) == counts.active
    assert await _claims(driver) == 3


async def test_wrong_embedding_dimension_fails_and_persists_nothing(driver: AsyncDriver) -> None:
    writer = GraphWriter(driver, DB, DIM)
    with pytest.raises(EmbeddingDimensionError):
        await writer.write_paper(_paper(), [_claim("A claim.", "v1")], [[0.1] * 768], "v1")
    assert await _papers(driver) == 0


async def test_a_failure_mid_paper_rolls_back_everything(driver: AsyncDriver) -> None:
    other = "test-2001.00002v1"
    writer = GraphWriter(driver, DB, DIM)
    # A claim whose hash already belongs to another paper: MERGE matches that node, so the
    # in-transaction count for this paper comes up short and the transaction must roll back.
    foreign = _claim("Shared node.", "v1", arxiv_id=other)
    await writer.write_paper(_paper(other), [foreign], [_vec(0.1)], "v1")
    hijack = Claim(**{**_claim("Mine.", "v1").model_dump(), "content_hash": foreign.content_hash})

    with pytest.raises(WriteVerificationError):
        await writer.write_paper(_paper(), [_claim("Fine.", "v1"), hijack], [_vec(0.2)] * 2, "v1")

    assert await _papers(driver) == 0
    assert await _claims(driver) == 0
    assert await writer.written_version(PAPER_ID) is None
