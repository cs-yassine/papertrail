"""The blind relabel's pure parts: contested pairs, exclusion, equal shares, scoring.

Would fail to catch: a wrong candidate query (the integration tests cover the store) or a
model that labels badly (that is what the relabel itself measures).
"""

from __future__ import annotations

import json

import pytest
from scripts.relabel_pairs import (
    Pair,
    agreement,
    collapse,
    contested_papers,
    draw,
    owner_labels,
    render_sheet,
    seen_text_pairs,
    was_seen,
)

from papertrail.ingestion.candidates import LinkClaim


def _pair(key: str, i: int) -> Pair:
    lo = LinkClaim(f"{key}lo{i}", "p1", f"claim lo {i}", "t")
    hi = LinkClaim(f"{key}hi{i}", "p2", f"claim hi {i}", "t")
    return Pair(key, lo, hi, 0.8)


def test_contested_pairs_come_from_the_manifest_anchor_flags() -> None:
    lines = [
        json.dumps({"arxiv_id": "a1", "anchor": True, "pair_key": "x"}),
        json.dumps({"arxiv_id": "a2", "anchor": True, "pair_key": "x"}),
        json.dumps({"arxiv_id": "d1", "anchor": False, "pair_key": None}),
        "",
    ]
    assert contested_papers(lines) == {"x": frozenset({"a1", "a2"})}


def test_reworded_spot_check_pairs_count_as_seen_in_either_order() -> None:
    sheet = (
        "| 1 | `p::1` LC demonstrate superior performance in long-context understanding. "
        "| `q::2` A 4K LLM with retrieval performs comparable to a 16K long-context LLM | 0.8 |\n"
    )
    seen = seen_text_pairs(sheet)
    assert len(seen) == 1
    reworded = "The 4K LLMs with simple retrieval perform comparable to 16K long-context LLMs"
    lc = "LC demonstrate superior performance in long-context understanding compared to RAG."
    assert was_seen(reworded, lc, seen, 0.6)
    assert not was_seen(reworded, "Emergent abilities are a mirage.", seen, 0.6)


def test_draw_gives_each_contested_pair_an_equal_share_reproducibly() -> None:
    pool = {k: [_pair(k, i) for i in range(10)] for k in ("a", "b", "c")}
    picked = draw(pool, 12, seed=0)
    assert len(picked) == 12 and picked == draw(pool, 12, seed=0)
    assert sorted(p.pair_key for p in picked) == ["a"] * 4 + ["b"] * 4 + ["c"] * 4


def test_sheet_shows_no_score_and_owner_labels_parse_back() -> None:
    sheet = render_sheet([_pair("a", 0), _pair("b", 1)], seed=0)
    assert "0.8" not in sheet and "cosine" not in sheet.lower().split("| # |")[-1]
    filled = sheet.replace("(p2) | |", "(p2) | Disputes |", 1)
    assert owner_labels(filled) == {1: "disputes"}
    with pytest.raises(ValueError):
        owner_labels(sheet.replace("(p2) | |", "(p2) | maybe |", 1))


def test_agreement_collapses_both_disagreements_to_one_class() -> None:
    assert collapse("contradicts") == collapse("disputes") == "disagree"
    owner = {1: "contradicts", 2: "supports", 3: "neither"}
    model = {1: "disputes", 2: "supports", 3: "supports"}
    assert agreement(owner, model) == (3, 2, 1)


def test_a_short_topic_hands_its_share_to_the_others() -> None:
    pool = {"a": [_pair("a", i) for i in range(10)], "b": [_pair("b", 0)], "c": []}
    picked = draw(pool, 12, seed=0)
    assert sorted(p.pair_key for p in picked) == ["a"] * 10 + ["b"]
    big = {"a": [_pair("a", i) for i in range(10)], "b": [_pair("b", i) for i in range(10)]}
    assert sorted(p.pair_key for p in draw(big, 5, seed=0)) == ["a"] * 3 + ["b"] * 2
