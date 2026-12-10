"""Row shape of the workbench's read-only queries, on a fixture paper."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from neo4j import Driver, GraphDatabase

from papertrail.review.queries import paper_claims, paper_overview

DB = "neo4j"
PID = "test-review-0001v1"


@pytest.fixture
def driver() -> Iterator[Driver]:
    drv = GraphDatabase.driver(
        os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"])
    )
    cleanup = "MATCH (n) WHERE n.arxiv_id = $id DETACH DELETE n"
    with drv.session(database=DB) as s:
        s.run(cleanup, id=PID).consume()
        s.run(
            "CREATE (p:Paper {arxiv_id: $id, title: 'T', topic: 'widgets', stance: 'real', "
            "section_source: 'arxiv_html'}) "
            "CREATE (p)-[:HAS_CLAIM]->(:Claim {arxiv_id: $id, content_hash: 'h1', "
            "section: 'abstract', kind: 'finding', text: 'A.', status: 'active', "
            "extraction_prompt_version: 'extract-v2', concepts: ['widgets']}) "
            "CREATE (p)-[:HAS_CLAIM]->(:Claim {arxiv_id: $id, content_hash: 'h0', "
            "section: 'abstract', kind: 'finding', text: 'Old.', status: 'superseded', "
            "extraction_prompt_version: 'extract-v1', concepts: []})",
            id=PID,
        ).consume()
    try:
        yield drv
    finally:
        with drv.session(database=DB) as s:
            s.run(cleanup, id=PID).consume()
        drv.close()


def test_overview_counts_only_active_claims(driver: Driver) -> None:
    row = next(r for r in paper_overview(driver, DB) if r["arxiv_id"] == PID)
    assert row == {
        "arxiv_id": PID,
        "title": "T",
        "topic": "widgets",
        "stance": "real",
        "section_source": "arxiv_html",
        "active_claims": 1,
    }


def test_paper_claims_lists_active_and_superseded(driver: Driver) -> None:
    rows = paper_claims(driver, DB, PID)
    assert [(r["content_hash"], r["status"]) for r in rows] == [
        ("h1", "active"),
        ("h0", "superseded"),
    ]
    assert set(rows[1]) == {
        "content_hash",
        "section",
        "kind",
        "text",
        "status",
        "prompt_version",
        "concepts",
    }
