"""Linking against dockerized Neo4j: vector candidates, the ledger, typed edges, concepts.

Isolation: the local graph also holds the real ingested papers. Test claims use ``test-``
paper IDs and embeddings in a 3-dimension subspace. That puts them close to each other and far
from real (dense) embeddings. Runs are scoped to test anchors by a small wrapper here, not by
a test-only switch in the code under test. Everything ``test-`` is deleted before and after.

Every assertion reads persisted rows back.

Would fail to catch: Aura's vector behaviour (checked in P4 / P11), and the real model's
verdict quality (owner review).
"""

from __future__ import annotations

import math
import os
from collections.abc import AsyncIterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from neo4j import AsyncDriver, AsyncGraphDatabase

from papertrail.domain.hashing import claim_content_hash
from papertrail.domain.models import Claim, PaperMeta, ParsedPaper, Section
from papertrail.domain.relations import Relation
from papertrail.ingestion.candidates import Candidate, CandidateStore, LinkClaim
from papertrail.ingestion.concept_linker import link_concepts
from papertrail.ingestion.pair_ledger import ADJUDICATED, FAILED, PairLedger, PairRecord
from papertrail.ingestion.relation_linker import AdjudicationResult, LinkSettings, link_relations
from papertrail.ingestion.schema import ensure_schema
from papertrail.ingestion.snapshot import export_records, import_records, read_jsonl, write_jsonl
from papertrail.ingestion.writer import GraphWriter
from papertrail.retrieval.relations import related_claims

DIM = 384
DB = "neo4j"
SETTINGS = LinkSettings(
    candidates_k=5, min_sim=0.5, overfetch=10, max_failure_rate=0.5, failure_check_after=100
)


def _vec(*head: float) -> list[float]:
    return [*head, *([0.0] * (DIM - len(head)))]


def _meta(arxiv_id: str) -> ParsedPaper:
    meta = PaperMeta(
        arxiv_id=arxiv_id,
        title="T",
        abstract="A",
        published="2020-01-01T00:00:00Z",
        authors=("X",),
        topic="test-topic",
        anchor=False,
    )
    return ParsedPaper(
        meta=meta, source="arxiv_html", sections=(Section(name="abstract", chunk=0, text="x"),)
    )


def _claim(arxiv_id: str, text: str, version: str = "v1") -> Claim:
    return Claim(
        content_hash=claim_content_hash(arxiv_id, text),
        arxiv_id=arxiv_id,
        text=text,
        kind="finding",
        concepts=("Test-Concept Widgets.",),
        section="abstract",
        extracted_by="fake-large",
        extraction_prompt_version=version,
    )


async def _write(
    driver: AsyncDriver,
    arxiv_id: str,
    items: Sequence[tuple[str, list[float]]],
    version: str = "v1",
) -> list[Claim]:
    claims = [_claim(arxiv_id, t, version) for t, _ in items]
    await GraphWriter(driver, DB, DIM).write_paper(
        _meta(arxiv_id), claims, [v for _, v in items], version
    )
    return claims


async def _scalar(driver: AsyncDriver, query: str, **params: Any) -> Any:
    async with driver.session(database=DB) as session:
        record = await (await session.run(query, **params)).single(strict=True)
        return record[0]


async def _cleanup(driver: AsyncDriver) -> None:
    async with driver.session(database=DB) as session:
        await session.run(
            "MATCH (n) WHERE (n:Paper OR n:Claim) AND n.arxiv_id STARTS WITH 'test-' "
            "DETACH DELETE n"
        )
        await session.run("MATCH (k:Concept) WHERE k.name STARTS WITH 'test-' DETACH DELETE k")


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


class ScopedStore(CandidateStore):
    """Anchors limited to test papers; neighbour search is the real one, unchanged."""

    async def active_anchors(self) -> list[LinkClaim]:
        return [a for a in await super().active_anchors() if a.arxiv_id.startswith("test-")]


class Fixed:
    """Adjudicator double: one fixed relation for every pair, every ask recorded."""

    def __init__(self, relation: Relation = Relation.NEITHER, status: str = ADJUDICATED) -> None:
        self.relation, self.status = relation, status
        self.asked: list[tuple[str, set[str]]] = []

    async def __call__(
        self, anchor: LinkClaim, candidates: Sequence[Candidate]
    ) -> AdjudicationResult:
        self.asked.append((anchor.content_hash, {c.claim.content_hash for c in candidates}))
        failed = self.status == FAILED
        return AdjudicationResult(
            [
                PairRecord(
                    anchor.content_hash,
                    c.claim.content_hash,
                    self.status,
                    None if failed else self.relation,
                    None if failed else "r",
                    c.cosine,
                    "fake-small",
                    "adjudicate-v2",
                )
                for c in candidates
            ],
            [],
        )


async def test_vector_scores_are_raw_cosine_and_inactive_or_same_paper_are_marked(
    driver: AsyncDriver,
) -> None:
    (a,) = await _write(driver, "test-p1", [("anchor", _vec(1, 0, 0))])
    await _write(driver, "test-p1", [("anchor", _vec(1, 0, 0)), ("sibling", _vec(1, 0.1, 0))])
    (b,) = await _write(driver, "test-p2", [("other", _vec(1, 1, 0))])  # cos = 1/sqrt(2)
    await _write(driver, "test-p3", [("old", _vec(1, 0.05, 0))], "v1")
    await _write(driver, "test-p3", [("new", _vec(0, 0, 1))], "v2")  # supersedes "old"

    got = {n.claim.text: n for n in await CandidateStore(driver, DB).neighbours(a.content_hash, 50)}
    assert got["other"].cosine == pytest.approx(1 / math.sqrt(2), abs=1e-3)
    assert got["old"].active is False  # superseded claims are in the index, flagged
    assert got["sibling"].claim.arxiv_id == "test-p1"
    assert "anchor" not in got  # never the anchor itself
    assert b.content_hash in {n.claim.content_hash for n in got.values()}


@pytest.mark.parametrize("relation", [Relation.CONTRADICTS, Relation.DISPUTES])
async def test_disagreement_written_once_canonical_and_found_from_both_ends(
    driver: AsyncDriver, relation: Relation
) -> None:
    name = relation.value.upper()
    (a,) = await _write(driver, "test-p1", [("x", _vec(1, 0, 0))])
    (b,) = await _write(driver, "test-p2", [("y", _vec(1, 0.1, 0))])
    store, ledger, adj = ScopedStore(driver, DB), PairLedger(driver, DB), Fixed(relation)
    for _ in range(2):
        await link_relations(store, ledger, adj, SETTINGS)
    assert len(adj.asked) == 1  # second run and the other side both skip the done pair

    lo, hi = sorted([a.content_hash, b.content_hash])
    assert (
        await _scalar(
            driver,
            f"MATCH ()-[r:{name}]->() WHERE startNode(r).arxiv_id STARTS WITH 'test-' "
            "RETURN count(r)",
        )
        == 1
    )
    assert (
        await _scalar(
            driver,
            f"MATCH (x:Claim {{content_hash: $lo}})-[r:{name}]->(y:Claim {{content_hash: $hi}}) "
            "RETURN count(r)",
            lo=lo,
            hi=hi,
        )
        == 1
    )
    from_a = await related_claims(driver, DB, [a.content_hash])
    from_b = await related_claims(driver, DB, [b.content_hash])
    assert [(r.target, r.relation) for r in from_a] == [(b.content_hash, name)]
    assert [(r.target, r.relation) for r in from_b] == [(a.content_hash, name)]
    assert await ledger.done_pairs() >= {(lo, hi)}


async def test_late_arrival_is_adjudicated_from_the_old_anchor(driver: AsyncDriver) -> None:
    (a,) = await _write(driver, "test-p1", [("a", _vec(1, 0, 0))])
    await _write(driver, "test-p2", [("b", _vec(1, 0.2, 0))])
    store, ledger, adj = ScopedStore(driver, DB), PairLedger(driver, DB), Fixed()
    await link_relations(store, ledger, adj, SETTINGS)
    (c,) = await _write(driver, "test-p3", [("c", _vec(1, 0.1, 0))])
    await link_relations(store, ledger, adj, SETTINGS)
    pairs = await ledger.done_pairs()
    assert tuple(sorted([a.content_hash, c.content_hash])) in pairs


async def test_failed_pairs_are_retried_and_never_duplicated(driver: AsyncDriver) -> None:
    (a,) = await _write(driver, "test-p1", [("a", _vec(1, 0, 0))])
    (b,) = await _write(driver, "test-p2", [("b", _vec(1, 0.1, 0))])
    store, ledger = ScopedStore(driver, DB), PairLedger(driver, DB)
    failing = Fixed(status=FAILED)
    report = await link_relations(store, ledger, failing, SETTINGS)
    assert report.failed_pairs == 2  # a asks b, then b asks a: still not done
    pair = tuple(sorted([a.content_hash, b.content_hash]))
    assert pair not in await ledger.done_pairs()
    await link_relations(store, ledger, Fixed(Relation.SUPPORTS), SETTINGS)
    assert pair in await ledger.done_pairs()
    q = (
        "MATCH (x:Claim {content_hash: $lo})-[r:ADJUDICATED]-(y:Claim {content_hash: $hi}) "
        "RETURN count(r)"
    )
    assert await _scalar(driver, q, lo=pair[0], hi=pair[1]) == 1
    assert await _scalar(driver, q.replace("ADJUDICATED", "SUPPORTS"), lo=pair[0], hi=pair[1]) == 1


async def test_relations_skip_superseded_ends_and_never_follow_the_ledger(
    driver: AsyncDriver,
) -> None:
    (a,) = await _write(driver, "test-p1", [("a", _vec(1, 0, 0))])
    (b,) = await _write(driver, "test-p2", [("b", _vec(1, 0.1, 0))])
    await link_relations(ScopedStore(driver, DB), PairLedger(driver, DB), Fixed(), SETTINGS)
    assert await related_claims(driver, DB, [a.content_hash]) == []  # NEITHER: ledger only

    await PairLedger(driver, DB).record(
        [
            PairRecord(
                a.content_hash,
                b.content_hash,
                ADJUDICATED,
                Relation.CONTRADICTS,
                "r",
                0.9,
                "m",
                "v",
            )
        ]
    )
    assert len(await related_claims(driver, DB, [a.content_hash])) == 1
    await _write(driver, "test-p2", [("b2", _vec(0, 1, 0))], "v2")  # supersedes b
    assert await related_claims(driver, DB, [a.content_hash]) == []


async def test_concepts_merge_normalised_names_idempotently(driver: AsyncDriver) -> None:
    (a,) = await _write(driver, "test-p1", [("a", _vec(1, 0, 0))])
    first = await link_concepts(driver, DB)
    second = await link_concepts(driver, DB)
    assert (first.concepts, first.about) == (second.concepts, second.about)
    assert first.about == first.expected_about
    names = await _scalar(
        driver,
        "MATCH (:Claim {content_hash: $h})-[:ABOUT]->(k:Concept) RETURN collect(k.name)",
        h=a.content_hash,
    )
    assert names == ["test-concept widgets"]


async def test_concepts_drop_edges_a_kept_claim_no_longer_lists(driver: AsyncDriver) -> None:
    # Re-extraction can keep a claim node (same hash) and overwrite its concepts; the stale
    # ABOUT edge must go, or active-claim counts exceed what the claims list.
    (a,) = await _write(driver, "test-p1", [("a", _vec(1, 0, 0))])
    await link_concepts(driver, DB)
    await _scalar(
        driver,
        "MATCH (c:Claim {content_hash: $h}) SET c.concepts = ['test-concept gadgets'] "
        "RETURN count(c)",
        h=a.content_hash,
    )
    counts = await link_concepts(driver, DB)
    names = await _scalar(
        driver,
        "MATCH (:Claim {content_hash: $h})-[:ABOUT]->(k:Concept) RETURN collect(k.name)",
        h=a.content_hash,
    )
    assert names == ["test-concept gadgets"]
    assert counts.about == counts.expected_about


async def test_snapshot_round_trip_restores_identical_records(
    driver: AsyncDriver, tmp_path: Path
) -> None:
    await _write(driver, "test-p1", [("a", _vec(1, 0, 0))])
    await _write(driver, "test-p2", [("b", _vec(1, 0.1, 0))])
    await link_relations(
        ScopedStore(driver, DB), PairLedger(driver, DB), Fixed(Relation.CONTRADICTS), SETTINGS
    )
    await link_concepts(driver, DB)
    papers = ["test-p1", "test-p2"]
    before = await export_records(driver, DB, papers)
    path = tmp_path / "snap.jsonl"
    write_jsonl(before, path)
    assert before[0]["counts"] == {
        "ABOUT": 2,
        "ADJUDICATED": 1,
        "CONTRADICTS": 1,
        "Claim": 2,
        "Concept": 1,
        "HAS_CLAIM": 2,
        "Paper": 2,
    }

    await _cleanup(driver)  # the "fresh database" for these papers
    assert await export_records(driver, DB, papers) == [
        {"kind": "meta", "version": 1, "counts": {}}
    ]
    await import_records(driver, DB, read_jsonl(path), DIM)
    await import_records(driver, DB, read_jsonl(path), DIM)  # idempotent
    assert await export_records(driver, DB, papers) == before  # every property, embeddings too
