"""Stances reach (:Paper) at write time and through apply_stances, idempotently (ADR-0017)."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import Any

import pytest
from neo4j import AsyncDriver, AsyncGraphDatabase

from papertrail.domain.models import ManifestEntry, PaperMeta, ParsedPaper, Section
from papertrail.ingestion.schema import ensure_schema
from papertrail.ingestion.stances import apply_stances
from papertrail.ingestion.writer import GraphWriter
from tests.integration.test_writer import DB, DIM, _claim, _cleanup, _vec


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


PID = "test-2001.00001v1"


def _paper(stance: str | None) -> ParsedPaper:
    meta = PaperMeta(
        arxiv_id=PID,
        title="Widgets",
        abstract="We study widgets.",
        published="2020-01-01T00:00:00Z",
        authors=("A. Author",),
        topic="widgets",
        anchor=False,
        stance=stance,
        stance_source="owner" if stance else None,
    )
    return ParsedPaper(
        meta=meta, source="arxiv_html", sections=(Section(name="abstract", chunk=0, text="x"),)
    )


async def _stance(driver: AsyncDriver) -> Any:
    async with driver.session(database=DB) as session:
        rec = await (
            await session.run(
                "MATCH (p:Paper {arxiv_id: $id}) RETURN p.stance AS s, p.stance_source AS src",
                id=PID,
            )
        ).single(strict=True)
    return rec["s"], rec["src"]


async def test_writer_stores_the_stance(driver: AsyncDriver) -> None:
    await GraphWriter(driver, DB, DIM).write_paper(
        _paper("pro"), [_claim("Widgets exist.", "v1", PID)], [_vec(0.1)], "v1"
    )
    assert await _stance(driver) == ("pro", "owner")


async def test_apply_sets_a_late_stance_once_then_changes_nothing(
    driver: AsyncDriver,
) -> None:
    await GraphWriter(driver, DB, DIM).write_paper(
        _paper(None), [_claim("Widgets exist.", "v1", PID)], [_vec(0.1)], "v1"
    )
    assert await _stance(driver) == (None, None)
    entry = ManifestEntry(
        arxiv_id=PID,
        title="Widgets",
        topic="widgets",
        anchor=False,
        stance="con",
        stance_source="owner",
    )
    unlabelled = ManifestEntry(arxiv_id="test-missing", title="X", topic="widgets", anchor=False)
    first = await apply_stances(driver, DB, [entry, unlabelled])
    second = await apply_stances(driver, DB, [entry, unlabelled])
    assert (first.matched, first.changed) == (1, 1)
    assert (second.matched, second.changed) == (1, 0)
    assert await _stance(driver) == ("con", "owner")
