"""Hybrid retrieval on a fixture graph: two papers of opposite stance, one neutral paper.

Fixture IDs start with ``test-`` and concepts with ``test-``; both are removed before and after
each test, so the local graph's real papers stay. Fixture vectors sit on axes far from the
dense real embeddings, so real claims never outrank them.

Would fail to catch: Aura-specific vector post-filter behaviour (correction #11 says verify on
the instance; this runs on the docker image).
"""

from __future__ import annotations

import json
import math
import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from neo4j import AsyncDriver, AsyncGraphDatabase

from papertrail.domain.topics import TopicDef
from papertrail.ingestion.schema import ensure_schema
from papertrail.retrieval.hybrid import HybridGraphRetriever, format_hits
from papertrail.retrieval.rewrite import RewriteOutcome
from papertrail.retrieval.store import RetrievalStore

DIM = 384
DB = "neo4j"
A, B, C = "test-ret-a", "test-ret-b", "test-ret-c"
TOPIC = TopicDef(id="test-topic", question="q?", positions=("yes", "no"), rules="r")


def _vec(main: int, w: float, other: int) -> list[float]:
    v = [0.0] * DIM
    v[main], v[other] = math.sqrt(1 - w * w), w
    return v


QUERY = _vec(0, 0.0, 1)
CLAIMS = [
    # hash, paper, text, status, vector, concepts
    ("test-a1", A, "Zorblaxian widgets scale sharply.", "active", _vec(0, 0.10, 5), ["test-c"]),
    ("test-a2", A, "Widgets jump at size ten.", "active", _vec(0, 0.20, 6), []),
    ("test-as", A, "Old superseded widget claim.", "superseded", QUERY, ["test-c"]),
    ("test-b1", B, "Widget curves are smooth.", "active", _vec(1, 0.40, 0), []),
    ("test-b2", B, "The jump is a metric effect.", "active", _vec(2, 0.30, 0), []),
    ("test-bs", B, "Superseded smooth claim.", "superseded", _vec(1, 0.90, 0), []),
    *[
        (f"test-c{i}", C, f"Neutral widget note {i}.", "active", _vec(3, 0.0, 4), ["test-c"])
        for i in range(5)
    ],
]


async def _cleanup(driver: AsyncDriver) -> None:
    async with driver.session(database=DB) as s:
        await s.run(
            "MATCH (n) WHERE ((n:Paper OR n:Claim) AND n.arxiv_id STARTS WITH 'test-ret-') "
            "OR (n:Concept AND n.name STARTS WITH 'test-') DETACH DELETE n"
        )


@pytest.fixture
async def driver() -> AsyncIterator[AsyncDriver]:
    drv = AsyncGraphDatabase.driver(
        os.environ["NEO4J_URI"], auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"])
    )
    await ensure_schema(drv, DB, DIM)
    await _cleanup(drv)
    async with drv.session(database=DB) as s:
        for pid, stance in ((A, "yes"), (B, "no"), (C, "neutral")):
            await s.run(
                "CREATE (:Paper {arxiv_id: $id, title: $id, topic: 'test-topic', "
                "stance: $stance, published: '2024-01-01T00:00:00Z'})",
                id=pid,
                stance=stance,
            )
        for h, pid, text, status, vec, concepts in CLAIMS:
            await s.run(
                "MATCH (p:Paper {arxiv_id: $pid}) "
                "CREATE (p)-[:HAS_CLAIM]->(c:Claim {content_hash: $h, arxiv_id: $pid, "
                "text: $text, section: 'abstract', kind: 'finding', status: $status, "
                "embedding: $vec, concepts: $concepts}) "
                "WITH c UNWIND $concepts AS name MERGE (k:Concept {name: name}) "
                "MERGE (c)-[:ABOUT]->(k)",
                pid=pid,
                h=h,
                text=text,
                status=status,
                vec=vec,
                concepts=concepts,
            )
    try:
        yield drv
    finally:
        await _cleanup(drv)
        await drv.close()


def _retriever(
    driver: AsyncDriver, concept_max: int = 2, max_docs: int = 4
) -> HybridGraphRetriever:
    return HybridGraphRetriever(
        store=RetrievalStore(driver, DB, overfetch=4),
        embed=lambda q: QUERY,
        topics={TOPIC.id: TOPIC},
        leg_k=2,
        direct_max=2,
        rrf_k=60,
        concept_max=concept_max,
        stance_max=2,
        max_docs=max_docs,
    )


async def test_a_query_on_one_side_returns_the_opposite_stance(driver: AsyncDriver) -> None:
    docs = await _retriever(driver).ainvoke("zorblaxian widgets")
    direct = [d.metadata["content_hash"] for d in docs if d.metadata["via"] == "direct"]
    stance = [d for d in docs if d.metadata["via"] == "stance"]
    assert direct == ["test-a1", "test-a2"]
    assert stance
    assert {d.metadata["arxiv_id"] for d in stance} == {B}
    assert stance[0].metadata["content_hash"] == "test-b1"  # closest to the query first
    assert docs[0].metadata["leg"] == "both"  # a1 matched by vector and by fulltext


async def test_superseded_claims_are_never_returned(driver: AsyncDriver) -> None:
    store = RetrievalStore(driver, DB, overfetch=4)
    assert "test-as" not in [r.content_hash for r in await store.vector(QUERY, 2)]
    assert [r.content_hash for r in await store.fulltext("superseded", 5)] == []
    docs = await _retriever(driver, concept_max=10).ainvoke("superseded widget")
    assert not {"test-as", "test-bs"} & {d.metadata["content_hash"] for d in docs}


async def test_concept_expansion_respects_the_cap_and_skips_hit_papers(
    driver: AsyncDriver,
) -> None:
    store = RetrievalStore(driver, DB, overfetch=4)
    rows = await store.concept_neighbours(["test-a1"], [A], 10)
    assert {r.content_hash for r in rows} == {f"test-c{i}" for i in range(5)}
    assert len(await store.concept_neighbours(["test-a1"], [A], 2)) == 2
    docs = await _retriever(driver, concept_max=2, max_docs=20).ainvoke("zorblaxian widgets")
    concept = [d for d in docs if d.metadata["via"] == "concept"]
    assert len(concept) == 2
    assert {d.metadata["arxiv_id"] for d in concept} <= {C}


async def test_debug_view_prints_score_leg_and_via(driver: AsyncDriver) -> None:
    out = format_hits(await _retriever(driver).ainvoke("zorblaxian widgets"))
    assert "both" in out and "direct" in out and "stance" in out
    assert "test-ret-b" in out


async def test_stub_eval_scores_conflict_from_graph_stances(driver: AsyncDriver) -> None:
    """P5 end to end on the fixture graph: stub system, real retriever, stances read back."""
    from papertrail.domain.evals import GoldItem, JudgeOutcome
    from papertrail.evals.run import evaluate, graph_meta
    from papertrail.evals.systems import StubSystem

    item = GoldItem(
        id="c1",
        slice="conflict",
        question="zorblaxian widgets",
        topic=TOPIC.id,
        sides={"yes": ("test-a1",), "no": ("test-b1",)},
        key_points=("k",),
        author="claude",
    )

    async def judge(i: GoldItem, ans: str) -> JudgeOutcome:
        return JudgeOutcome(1.0)

    [(score, answer)] = await evaluate(
        [item],
        StubSystem(_retriever(driver)),
        judge=judge,
        judge_model="judge-model",
        meta_lookup=lambda hs: graph_meta(driver, DB, hs),
        positions={TOPIC.id: TOPIC.positions},
    )
    assert answer.retrieved[:2] == ("test-a1", "test-a2")
    assert answer.cited == ("test-a1", "test-a2", "test-b1")
    assert (score.hit_at_5, score.cites_both_sides, score.is_conflicted) == (True, True, True)
    assert score.conflict_surfaced is True


async def test_v05_answerer_on_the_graph_scores_conflict_from_stances(
    driver: AsyncDriver, tmp_path: Path
) -> None:
    """P6 end to end: real retriever and graph, the real llm/ pipeline over a fake transport.
    The model cites one card per side; is_conflicted comes from the graph's stances."""
    from papertrail.answer.answerers import V05Answerer, answer_budget
    from papertrail.domain.evals import GoldItem, JudgeOutcome
    from papertrail.evals.run import evaluate, graph_meta
    from tests.unit.llm.fakes import LARGE, FakeTransport, Reply, make_runtime

    probe = await _retriever(driver).ainvoke("zorblaxian widgets")
    n_by_hash = {d.metadata["content_hash"]: i for i, d in enumerate(probe, start=1)}
    ids = [n_by_hash["test-a1"], n_by_hash["test-b1"]]
    reply = Reply(
        content=json.dumps(
            {
                "answer": "Papers holding yes report [x]; papers holding no report [y].",
                "used_ids": ids,
                "confidence": "grounded",
            }
        )
    )
    transport = FakeTransport({LARGE: [reply]})
    runtime, calls, _ = make_runtime(tmp_path, transport)
    answerer = V05Answerer(
        _retriever(driver),
        {TOPIC.id: TOPIC},
        runtime=runtime,
        calls=calls,
        budget=answer_budget(100_000, 100_000, 3, 1.0),
    )
    item = GoldItem(
        id="c1",
        slice="conflict",
        question="zorblaxian widgets",
        topic=TOPIC.id,
        sides={"yes": ("test-a1",), "no": ("test-b1",)},
        key_points=("k",),
        author="claude",
    )

    async def judge(i: GoldItem, ans: str) -> JudgeOutcome:
        return JudgeOutcome(1.0)

    [(score, answer)] = await evaluate(
        [item],
        answerer,
        judge=judge,
        judge_model="judge-model",
        meta_lookup=lambda hs: graph_meta(driver, DB, hs),
        positions={TOPIC.id: TOPIC.positions},
    )
    assert answer.cited == ("test-a1", "test-b1")
    assert (answer.llm_calls, answer.served_by) == (1, (LARGE,))
    assert (score.cites_both_sides, score.is_conflicted, score.conflict_surfaced) == (
        True,
        True,
        True,
    )
    [(_, messages)] = transport.calls
    human = str(messages[-1].content)
    assert "position 'yes'" in human and "position 'no'" in human


async def test_add_mode_fuses_the_rewrite_legs_on_the_real_indexes(driver: AsyncDriver) -> None:
    # ADR-0021, with a fake rewriter (no LLM): the original query matches nothing in fulltext,
    # the rewrite does, and add mode still returns the opposite-stance pins.
    async def rewrite(q: str) -> RewriteOutcome:
        return RewriteOutcome("zorblaxian widgets")

    retriever = _retriever(driver, max_docs=6).model_copy(
        update={"rewrite": rewrite, "rewrite_mode": "add"}
    )
    docs = await retriever.ainvoke("qqqnomatch")
    hashes = [d.metadata["content_hash"] for d in docs]
    assert "test-a1" in hashes
    assert {d.metadata["arxiv_id"] for d in docs if d.metadata["via"] == "stance"} == {B}
    assert {d.metadata["rewritten_query"] for d in docs} == {"zorblaxian widgets"}


async def test_the_agent_expands_on_the_graph_and_logs_what_it_answered(
    driver: AsyncDriver, tmp_path: Path
) -> None:
    """P7 end to end: real graph, retriever, LangGraph, checkpointer and question log; only the
    model replies are scripted. The gate rejects all but one card, so the agent expands."""
    import sqlite3

    from papertrail.agent.harness import AgentHarness
    from papertrail.agent.nodes.deps import AgentDeps
    from papertrail.agent.repo import SqliteQueryRepo
    from tests.unit.agent.kit import critique, draft, grade, rewrite
    from tests.unit.llm.fakes import LARGE, SMALL, FakeTransport, make_runtime

    retriever = _retriever(driver, concept_max=0, max_docs=4)
    probe = [d.metadata["content_hash"] for d in await retriever.ainvoke("zorblaxian widgets")]
    a1, b1 = probe.index("test-a1") + 1, probe.index("test-b1") + 1
    new = len(probe) + 1
    small = [rewrite("zorblaxian"), grade(a1), grade(new), critique()]
    cited = f"Sharp [{a1}]; smooth [{b1}]; a note [{new}]."
    transport = FakeTransport({SMALL: small, LARGE: [draft(cited, a1, b1, new)]})
    log = tmp_path / "log.sqlite"
    runtime, _, _ = make_runtime(
        tmp_path,
        transport,
        sqlite_path=log,
        checkpoint_path=tmp_path / "cp.sqlite",
        agent_expand_max=2,
    )
    deps = AgentDeps(runtime, retriever, {TOPIC.id: TOPIC})
    got = await AgentHarness(deps, SqliteQueryRepo(log)).run("zorblaxian widgets", "s")

    assert got.failure is None and got.state.expansions_used == 1
    added = got.state.cards[len(probe) :]
    assert [c.n for c in added] == [new, new + 1]  # capped at agent_expand_max
    assert {c.arxiv_id for c in added} == {C}  # concept neighbours, never superseded claims
    assert got.state.retrieved == tuple(probe)  # hit@5 still reads retrieval before grading
    # b1 was rejected by the gate, but it is the other side of a1: pinned, cited, flagged.
    assert got.state.cited == ("test-a1", "test-b1", added[0].content_hash)
    assert got.is_conflicted and got.persisted
    with sqlite3.connect(log) as db:
        [(status, stored)] = db.execute("SELECT status, cited_claim_ids FROM query_log").fetchall()
    assert (status, json.loads(stored)) == ("answered", list(got.state.cited))
