"""Relation linking on fakes: candidate rule, prompt rendering, adjudicator, run loop.

The adjudicator tests run the real guarded LLM stack with a scripted transport. The run-loop
tests use an in-memory store and ledger.

Would fail to catch:
- Cypher bugs and Neo4j's score scale (tests/integration/test_linking.py covers both);
- whether the real model is position-invariant or right (the reviewed pairs measure that).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from papertrail.domain.failures import QuotaExhaustedError
from papertrail.domain.relations import Relation, canonical_pair
from papertrail.ingestion.candidates import (
    Candidate,
    LinkClaim,
    Neighbour,
    neo4j_score_to_cosine,
    select_candidates,
)
from papertrail.ingestion.pair_ledger import ADJUDICATED, FAILED, PairRecord
from papertrail.ingestion.relation_linker import (
    ADJUDICATION_PROMPT,
    AdjudicationResult,
    LinkAbortedError,
    LinkSettings,
    LLMAdjudicator,
    link_relations,
    over_failure_rate,
    render_inputs,
)
from tests.unit.llm.fakes import FALLBACK, SMALL, FakeTransport, Reply, make_runtime, roomy_budget


def claim(h: str, paper: str = "p1", text: str | None = None) -> LinkClaim:
    return LinkClaim(content_hash=h, arxiv_id=paper, text=text or f"claim {h}", topic="t")


def nb(h: str, paper: str, cos: float, active: bool = True) -> Neighbour:
    return Neighbour(claim(h, paper), cos, active)


A = claim("a", "p1")

# --- candidate rule -----------------------------------------------------------------------


def test_candidates_are_other_papers_active_above_threshold_top_k() -> None:
    neighbours = [
        nb("s", "p1", 0.99),  # same paper
        nb("x", "p2", 0.98, active=False),  # superseded
        nb("b", "p2", 0.90),
        nb("c", "p3", 0.85),
        nb("d", "p3", 0.80),
        nb("e", "p4", 0.60),  # below threshold
    ]
    got = select_candidates(A, neighbours, k=2, min_sim=0.7, ledgered=())
    assert [c.claim.content_hash for c in got] == ["b", "c"]


def test_ledger_is_subtracted_after_the_k_cut_so_reruns_do_not_dig_deeper() -> None:
    neighbours = [nb("b", "p2", 0.9), nb("c", "p3", 0.8), nb("d", "p3", 0.7)]
    got = select_candidates(A, neighbours, k=2, min_sim=0.5, ledgered={canonical_pair("a", "b")})
    assert [c.claim.content_hash for c in got] == ["c"]  # not ["c", "d"]


def test_neo4j_cosine_score_scale_is_converted() -> None:
    assert neo4j_score_to_cosine(1.0) == 1.0
    assert neo4j_score_to_cosine(0.5) == 0.0
    assert neo4j_score_to_cosine(0.9) == pytest.approx(0.8)


# --- prompt rendering ------------------------------------------------------------------------

CANDS = [Candidate(claim("c", "p3"), 0.8), Candidate(claim("b", "p2"), 0.9)]


def test_rendering_ignores_input_order_and_shows_no_scores() -> None:
    one = render_inputs(A, CANDS)
    two = render_inputs(A, list(reversed(CANDS)))
    assert one == two
    assert one["candidates"] == "1. claim b\n2. claim c"  # by hash, not by score
    assert "0.9" not in one["candidates"] and "0.8" not in one["candidates"]


def test_claim_text_stays_out_of_the_system_role() -> None:
    msgs = ADJUDICATION_PROMPT.format_messages(
        **render_inputs(claim("a", text="ANCHOR-MARKER"), CANDS)
    )
    assert msgs[0].type == "system" and "ANCHOR-MARKER" not in msgs[0].content
    assert "ANCHOR-MARKER" in msgs[1].content
    assert "cannot both be true as stated" in msgs[0].content


# --- the real adjudicator on a scripted transport -------------------------------------------


def _batch(*items: tuple[int, str]) -> Reply:
    verdicts = [{"candidate": i, "relation": r, "rationale": "because"} for i, r in items]
    return Reply(content=json.dumps({"verdicts": verdicts}))


async def _adjudicate(
    tmp_path: Path, script: dict[str, list[Reply | Exception]]
) -> tuple[AdjudicationResult, FakeTransport]:
    transport = FakeTransport(script)
    runtime, recorder, _ = make_runtime(tmp_path, transport)
    adj = LLMAdjudicator(runtime, recorder, roomy_budget())
    return await adj(A, CANDS), transport


async def test_verdicts_map_to_the_hash_ordered_candidates(tmp_path: Path) -> None:
    result, _ = await _adjudicate(tmp_path, {SMALL: [_batch((1, "contradicts"), (2, "neither"))]})
    by_hash = {r.candidate_hash: r for r in result.records}
    assert by_hash["b"].relation is Relation.CONTRADICTS  # label 1 is hash "b"
    assert by_hash["c"].relation is Relation.NEITHER
    assert {r.status for r in result.records} == {ADJUDICATED}
    assert {r.adjudicated_by for r in result.records} == {SMALL}
    assert by_hash["b"].cosine == 0.9


async def test_wrong_verdict_set_fails_every_pair_never_silent_neither(tmp_path: Path) -> None:
    result, _ = await _adjudicate(tmp_path, {SMALL: [_batch((1, "contradicts"))]})
    assert {r.status for r in result.records} == {FAILED}
    assert {r.relation for r in result.records} == {None}


async def test_unparseable_twice_fails_the_pairs(tmp_path: Path) -> None:
    result, transport = await _adjudicate(
        tmp_path, {SMALL: [Reply(content="not json"), Reply(content="still not json")]}
    )
    assert {r.status for r in result.records} == {FAILED}
    assert len(transport.calls) == 2  # the call plus its one repair


async def test_primary_quota_exhaustion_is_answered_by_the_fallback(tmp_path: Path) -> None:
    result, _ = await _adjudicate(
        tmp_path,
        {
            SMALL: [QuotaExhaustedError(SMALL, "TPD")],
            FALLBACK: [_batch((1, "supports"), (2, "neither"))],
        },
    )
    assert {r.adjudicated_by for r in result.records} == {FALLBACK}
    assert {r.status for r in result.records} == {ADJUDICATED}


# --- the run loop -----------------------------------------------------------------------------


class Store:
    def __init__(self, anchors: list[LinkClaim], graph: dict[str, list[Neighbour]]) -> None:
        self.anchors, self.graph = anchors, graph

    async def active_anchors(self) -> list[LinkClaim]:
        return list(self.anchors)

    async def neighbours(self, anchor_hash: str, n: int) -> list[Neighbour]:
        return self.graph.get(anchor_hash, [])[:n]


class MemLedger:
    def __init__(self) -> None:
        self.rows: dict[tuple[str, str], PairRecord] = {}

    async def done_pairs(self) -> set[tuple[str, str]]:
        return {k for k, r in self.rows.items() if r.status == ADJUDICATED}

    async def record(self, records: Sequence[PairRecord]) -> None:
        for r in records:
            self.rows[canonical_pair(r.anchor_hash, r.candidate_hash)] = r


class FakeAdjudicator:
    def __init__(self, relation: Relation = Relation.NEITHER, fail: bool = False) -> None:
        self.asked: list[tuple[str, tuple[str, ...]]] = []
        self.relation, self.fail = relation, fail
        self.quota_after: int | None = None

    async def __call__(
        self, anchor: LinkClaim, candidates: Sequence[Candidate]
    ) -> AdjudicationResult:
        if self.quota_after is not None and len(self.asked) >= self.quota_after:
            raise QuotaExhaustedError("m", "TPD")
        self.asked.append((anchor.content_hash, tuple(c.claim.content_hash for c in candidates)))
        return AdjudicationResult(
            [
                PairRecord(
                    anchor.content_hash,
                    c.claim.content_hash,
                    FAILED if self.fail else ADJUDICATED,
                    None if self.fail else self.relation,
                    None if self.fail else "r",
                    c.cosine,
                    "m",
                    "adjudicate-v2",
                )
                for c in candidates
            ],
            [],
        )


SETTINGS = LinkSettings(
    candidates_k=5, min_sim=0.5, overfetch=10, max_failure_rate=0.05, failure_check_after=2
)
B, C = claim("b", "p2"), claim("c", "p3")


async def test_a_pair_is_asked_once_and_a_rerun_asks_nothing() -> None:
    store = Store([A, B], {"a": [nb("b", "p2", 0.9)], "b": [nb("a", "p1", 0.9)]})
    ledger, adj = MemLedger(), FakeAdjudicator(Relation.CONTRADICTS)
    first = await link_relations(store, ledger, adj, SETTINGS)
    assert adj.asked == [("a", ("b",))]  # b's turn finds the pair already done
    assert first.verdicts == {"contradicts": 1}
    assert first.disagreement_cosines == {"contradicts": [0.9]}
    again = await link_relations(store, ledger, adj, SETTINGS)
    assert len(adj.asked) == 1 and again.anchors_called == 0


async def test_late_arrival_is_asked_from_the_old_anchor_side() -> None:
    # Top-k is asymmetric: C sees nothing of A, but A sees C once C exists.
    store = Store([A, B], {"a": [nb("b", "p2", 0.9)]})
    ledger, adj = MemLedger(), FakeAdjudicator()
    await link_relations(store, ledger, adj, SETTINGS)
    store.anchors.append(C)
    store.graph["a"] = [nb("b", "p2", 0.9), nb("c", "p3", 0.8)]
    await link_relations(store, ledger, adj, SETTINGS)
    assert adj.asked[-1] == ("a", ("c",))


async def test_failed_pairs_are_retried_next_run() -> None:
    store = Store([A], {"a": [nb("b", "p2", 0.9)]})
    ledger = MemLedger()
    report = await link_relations(store, ledger, FakeAdjudicator(fail=True), SETTINGS)
    assert report.failed_pairs == 1 and over_failure_rate(report, 0.05)
    retry = FakeAdjudicator()
    await link_relations(store, ledger, retry, SETTINGS)
    assert retry.asked == [("a", ("b",))]


async def test_failure_rate_aborts_once_enough_calls_are_made() -> None:
    anchors = [claim(f"a{i}", f"p{i}") for i in range(5)]
    graph = {a.content_hash: [nb("z", "pz", 0.9)] for a in anchors}
    with pytest.raises(LinkAbortedError):
        await link_relations(
            Store(anchors, graph), MemLedger(), FakeAdjudicator(fail=True), SETTINGS
        )


async def test_quota_stop_is_clean_and_resumes_without_repeats() -> None:
    anchors = [claim(f"a{i}", f"p{i}") for i in range(4)]
    graph = {a.content_hash: [nb(f"z{i}", "pz", 0.9)] for i, a in enumerate(anchors)}
    store, ledger = Store(anchors, graph), MemLedger()
    adj = FakeAdjudicator()
    adj.quota_after = 2
    report = await link_relations(store, ledger, adj, SETTINGS)
    assert report.quota_stop is not None and report.anchors_called == 2
    adj.quota_after = None
    await link_relations(store, ledger, adj, SETTINGS)
    assert [a for a, _ in adj.asked] == ["a0", "a1", "a2", "a3"]  # no repeats


async def test_dry_run_and_limit_bound_the_calls() -> None:
    anchors = [claim(f"a{i}", f"p{i}") for i in range(3)]
    graph = {a.content_hash: [nb(f"z{i}", "pz", 0.9)] for i, a in enumerate(anchors)}
    adj = FakeAdjudicator()
    dry = await link_relations(Store(anchors, graph), MemLedger(), adj, SETTINGS, dry_run=True)
    assert adj.asked == [] and dry.anchors_with_candidates == 3
    capped = await link_relations(Store(anchors, graph), MemLedger(), adj, SETTINGS, limit=1)
    assert capped.anchors_called == 1 and capped.anchors_skipped_by_limit == 2


async def test_answered_share_counts_anchors_by_model() -> None:
    store = Store([A], {"a": [nb("b", "p2", 0.9)]})
    report = await link_relations(store, MemLedger(), FakeAdjudicator(), SETTINGS)
    assert report.answered_share("m") == 1.0


async def test_disputes_is_tracked_as_its_own_disagreement() -> None:
    store = Store([A], {"a": [nb("b", "p2", 0.8)]})
    report = await link_relations(store, MemLedger(), FakeAdjudicator(Relation.DISPUTES), SETTINGS)
    assert report.verdicts == {"disputes": 1}
    assert report.cosine_summary(Relation.DISPUTES) == (0.8, 0.8)
    assert report.cosine_summary(Relation.CONTRADICTS) is None
