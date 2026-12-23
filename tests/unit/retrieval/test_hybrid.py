"""RRF, the pinned stance budget and the retriever's wiring, on a fake store (no graph, no net).

Would fail to catch: Cypher errors and index behaviour (tests/integration/test_retrieval.py).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

import pytest

from papertrail.domain.fusion import rrf, truncate
from papertrail.domain.topics import TopicDef
from papertrail.retrieval.hybrid import HybridGraphRetriever, format_hits, opposite
from papertrail.retrieval.store import ClaimRow, RetrievalStore, lucene_escape

SRC = Path(__file__).resolve().parents[3] / "src/papertrail/retrieval"
TOPIC = TopicDef(id="t", question="q?", positions=("yes", "no"), rules="r")


def _row(h: str, paper: str, stance: str | None = "yes", score: float = 0.5) -> ClaimRow:
    return ClaimRow(h, paper, f"text {h}", "abstract", "finding", "T", "2024", "t", stance, score)


class FakeStore(RetrievalStore):
    def __init__(self, vec: list[ClaimRow], ft: list[ClaimRow], other: list[ClaimRow]) -> None:
        self.vec, self.ft, self.other = vec, ft, other
        self.stance_calls: list[tuple[str, str]] = []
        self.leg_ks: list[int] = []

    async def vector(self, embedding: Sequence[float], k: int) -> list[ClaimRow]:
        self.leg_ks.append(k)
        return self.vec[:k]

    async def fulltext(self, query: str, k: int) -> list[ClaimRow]:
        self.leg_ks.append(k)
        return self.ft[:k]

    async def concept_neighbours(
        self, hashes: Sequence[str], papers: Sequence[str], k: int
    ) -> list[ClaimRow]:
        return []

    async def stance_claims(
        self, topic: str, stance: str, embedding: Sequence[float], exclude: Sequence[str], k: int
    ) -> list[ClaimRow]:
        self.stance_calls.append((topic, stance))
        return [r for r in self.other if r.content_hash not in exclude][:k]


def _retriever(
    store: RetrievalStore, max_docs: int, leg_k: int = 4, direct_max: int = 4
) -> HybridGraphRetriever:
    return HybridGraphRetriever(
        store=store,
        embed=lambda q: [0.0],
        topics={"t": TOPIC},
        leg_k=leg_k,
        direct_max=direct_max,
        rrf_k=60,
        concept_max=2,
        stance_max=2,
        max_docs=max_docs,
    )


def test_rrf_sums_reciprocal_ranks_and_tags_legs() -> None:
    fused = rrf({"vector": ["a", "b"], "fulltext": ["b", "c"]}, k=60)
    assert [f.key for f in fused] == ["b", "a", "c"]
    assert fused[0].score == pytest.approx(1 / 62 + 1 / 61)
    assert [f.leg for f in fused] == ["both", "vector", "fulltext"]
    with pytest.raises(ValueError):
        rrf({}, k=0)


def test_truncate_cuts_ranked_hits_never_pinned_ones() -> None:
    assert truncate(["a", "b", "c"], ["x", "y"], max_docs=3) == ["a", "x", "y"]
    assert truncate(["a"], ["x", "y", "z"], max_docs=2) == ["x", "y", "z"]


def test_opposite_is_the_other_position_only() -> None:
    assert opposite(TOPIC, "yes") == "no"
    assert opposite(TOPIC, "no") == "yes"
    assert opposite(TOPIC, "neutral") is None
    assert opposite(TOPIC, None) is None


async def test_opposite_stance_claims_are_pinned_through_the_budget() -> None:
    direct = [_row(h, "p1") for h in "abcd"]
    store = FakeStore(direct, [], [_row("x", "p2", "no"), _row("y", "p2", "no")])
    docs = await _retriever(store, max_docs=3).ainvoke("q")
    assert store.stance_calls == [("t", "no")]
    assert [(d.metadata["content_hash"], d.metadata["via"]) for d in docs] == [
        ("a", "direct"),
        ("x", "stance"),
        ("y", "stance"),
    ]
    assert {"claim_id", "paper_title", "year", "leg", "topic", "stance"} <= set(docs[0].metadata)


async def test_each_leg_fetches_leg_k_and_the_fused_cut_is_direct_max() -> None:
    # ADR-0020: two disjoint 8-lists interleave, so cutting the fused list at 8 kept a leg's
    # 7th hit out (the paraphrase misses: leg rank 7 -> fused rank 13-14). Cutting at 14 keeps it.
    vec = [_row(f"v{i}", "p1", None) for i in range(8)]
    ft = [_row(f"f{i}", "p2", None) for i in range(8)]
    store = FakeStore(vec, ft, [])
    narrow = await _retriever(store, max_docs=20, leg_k=8, direct_max=8).ainvoke("q")
    assert store.leg_ks == [8, 8]
    wide = await _retriever(store, max_docs=20, leg_k=8, direct_max=14).ainvoke("q")
    narrow_ids = [d.metadata["content_hash"] for d in narrow]
    wide_ids = [d.metadata["content_hash"] for d in wide]
    assert len(narrow_ids) == 8 and "f6" not in narrow_ids
    assert len(wide_ids) == 14 and {"f6", "v6"} <= set(wide_ids)
    assert wide_ids[:8] == narrow_ids  # widening appends; it never reorders the top


async def test_a_wider_cut_still_never_drops_a_pinned_stance_claim() -> None:
    direct = [_row(f"d{i}", "p1") for i in range(8)]
    store = FakeStore(direct, [], [_row("x", "p2", "no"), _row("y", "p2", "no")])
    docs = await _retriever(store, max_docs=5, leg_k=8, direct_max=8).ainvoke("q")
    vias = [d.metadata["via"] for d in docs]
    assert vias == ["direct", "direct", "direct", "stance", "stance"]


async def test_neutral_or_unlabelled_hits_trigger_no_stance_expansion() -> None:
    store = FakeStore([_row("a", "p1", None), _row("b", "p1", "neutral")], [], [_row("x", "p2")])
    docs = await _retriever(store, max_docs=10).ainvoke("q")
    assert store.stance_calls == []
    assert {d.metadata["via"] for d in docs} == {"direct"}


async def test_format_hits_shows_score_leg_and_via() -> None:
    store = FakeStore([_row("a", "p1")], [_row("a", "p1")], [_row("x", "p2", "no")])
    out = format_hits(await _retriever(store, max_docs=10).ainvoke("q"))
    assert re.search(r"0\.\d{4}\s+both\s+direct\s+p1", out)
    assert re.search(r"graph\s+stance\s+p2", out)


def test_sync_invoke_is_refused() -> None:
    with pytest.raises(NotImplementedError):
        _retriever(FakeStore([], [], []), max_docs=1).invoke("q")


def test_lucene_operators_are_escaped() -> None:
    assert lucene_escape('RAG (vs) "long" context?') == r"RAG \(vs\) \"long\" context\?"


def test_retrieval_never_names_a_relation_edge() -> None:
    for name in ("store.py", "hybrid.py"):
        code = (SRC / name).read_text(encoding="utf-8")
        cypher = "\n".join(re.findall(r'"""(.*?)"""', code, re.S)[1:])  # skip the docstring
        for rel in ("SUPPORTS", "CONTRADICTS", "DISPUTES", "ADJUDICATED"):
            assert rel not in cypher, (name, rel)
        assert "relations" not in code.split('"""', 2)[2], name  # never imports relations.py


async def test_expand_returns_only_unseen_claims_and_overfetches_past_seen_ones() -> None:
    class Neighbours(FakeStore):
        async def concept_neighbours(
            self, hashes: Sequence[str], papers: Sequence[str], k: int
        ) -> list[ClaimRow]:
            assert (list(hashes), list(papers)) == (["a"], ["p-a"])
            return [_row(h, f"p-{h}") for h in ("s1", "s2", "n1", "n2", "n3")][:k]

    docs = await _retriever(Neighbours([], [], []), 12).expand(["a"], ["p-a"], {"s1", "s2"}, 2)
    assert [d.metadata["content_hash"] for d in docs] == ["n1", "n2"]
    assert {d.metadata["via"] for d in docs} == {"concept"}
