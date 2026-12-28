"""The gate's dev set: only accepted items enter, no gold question can, and labelling is blind.

What these do not catch: whether a trap really has no answer in the corpus, or whether a label is
right. Both are the owner's judgement.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from scripts.dev_gate import to_fetch
from scripts.draft_dev_gate import excluded_claims, read_jsonl
from streamlit.testing.v1 import AppTest

from papertrail.config import Settings
from papertrail.evals.dev_gate import (
    KIND_COUNTS,
    CardSet,
    DevGateItem,
    GateCard,
    GateLabel,
    agreement,
    assemble,
    blind_order,
    label_problem,
    owner_sample,
    problems,
)
from papertrail.review.gate_cards import CARDS, load_cards

REPO = Path(__file__).resolve().parents[2]
WORKBENCH = REPO / "scripts/workbench.py"


def _review(draft: str, verdict: str) -> dict[str, str]:
    return {
        "draft_id": draft,
        "slice": "direct",
        "topic": "t1",
        "verdict": verdict,
        "question": f"Q {draft}?",
        "key_points": "A. | B.",
    }


def _question(id_: str, author: str, approved: str = "", topic: str = "", q: str = "Q?") -> Any:
    return {"id": id_, "author": author, "approved": approved, "topic": topic, "question": q}


def _cards(item: str, n: int = 4) -> CardSet:
    cards = [
        GateCard(content_hash=f"h{i}", text=f"claim {i}", paper_title="P", year=2024)
        for i in range(n)
    ]
    return CardSet(item_id=item, question=f"About {item}?", rewritten_query=None, cards=cards)


def test_only_accepted_drafts_and_approved_questions_enter() -> None:
    drafts = [{"draft_id": f"draft-{k}", "gold_claims": [k]} for k in "abc"]
    review = [_review("draft-a", "edit"), _review("draft-b", "reject"), _review("draft-c", "")]
    unanswerable = [
        _question("dev-trap-01", "owner", topic="t1"),
        _question("dev-trap-02", "owner", topic="t1", q="  "),  # not written yet
        _question("dev-ood-01", "claude", approved="Yes"),
        _question("dev-ood-02", "claude"),  # the owner has not approved it
    ]
    items = assemble([], [], review, drafts, unanswerable)
    assert [(i.id, i.kind, i.answerable) for i in items] == [
        ("dev-a", "direct", True),
        ("dev-trap-01", "trap", False),
        ("dev-ood-01", "ood", False),
    ]
    assert items[0].gold_claims == ("a",) and items[0].key_points == ("A.", "B.")


def _full_set() -> list[DevGateItem]:
    return [
        DevGateItem(id=f"{k}-{i}", kind=k, question=f"{k} {i}?", author="owner")
        for k, n in KIND_COUNTS.items()
        for i in range(n)
    ]


def test_a_complete_set_passes_and_gold_or_repeated_questions_do_not() -> None:
    items = _full_set()
    assert problems(items, ["Something else?"]) == []
    assert problems(items[:-1], []) == ["ood: 3 of 4 ready"]
    assert problems(items, ["  TRAP  0? "]) == ["trap-0 is a gold question"]
    twin = items[-1].model_copy(update={"question": items[0].question})
    assert problems([*items[:-1], twin], []) == ["asked twice: paraphrase 0?"]


def test_the_committed_set_is_complete_and_shares_nothing_with_gold() -> None:
    items = [DevGateItem.model_validate(i) for i in read_jsonl(REPO / "evals/dev_gate.jsonl")]
    gold = read_jsonl(REPO / "evals/dataset.jsonl")
    assert problems(items, [g["question"] for g in gold]) == []
    assert not {h for i in items for h in i.gold_claims} & excluded_claims(gold)
    assert all(bool(i.gold_claims) == (i.kind not in ("contested", "trap", "ood")) for i in items)


def test_the_labelling_order_hides_kind_and_retrieval_rank() -> None:
    ids = [i.id for i in _full_set()]
    sets = [_cards(i, 12) for i in ids]
    mixed = blind_order(sets)
    assert sorted(s.item_id for s in mixed) == sorted(ids)
    kinds = [s.item_id.split("-")[0] in ("trap", "ood") for s in mixed]
    assert kinds != sorted(kinds) and True in kinds[:12]  # unanswerable ones are not a block
    first = [s.cards[0].content_hash for s in mixed]
    assert len(set(first)) > 3  # rank 1 is not always on top
    assert all(len(s.cards) == 12 for s in mixed)
    assert blind_order(reversed(sets)) == mixed  # stable, so labelling resumes in place


def test_a_label_survives_the_csv_and_nonsense_is_refused() -> None:
    label = GateLabel("partly", frozenset({"h2", "h1"}))
    assert label.encode() == "partly h1 h2" and GateLabel.decode(label.encode()) == label
    assert GateLabel.decode("no") == GateLabel("no", frozenset())
    with pytest.raises(ValueError, match="not a gate label"):
        GateLabel.decode("maybe h1")
    assert label_problem(None, ["h1"]) and label_problem("yes", [])
    assert label_problem("no", ["h1"]) is None  # relevant, yet not an answer: a trap


def test_agreement_corrects_for_chance_and_ignores_yes_against_partly() -> None:
    sets = [_cards("x"), _cards("y")]
    a = {"x": GateLabel("yes", frozenset({"h0", "h1"})), "y": GateLabel("no", frozenset())}
    b = {"x": GateLabel("partly", frozenset({"h0"})), "y": GateLabel("no", frozenset())}
    got = agreement(sets, a, b)
    # 7 of 8 cards agree; chance is 2/8 * 1/8 + 6/8 * 7/8 = 0.6875
    assert (got.same_answer, got.same_card, got.cards) == (2, 7, 8)
    assert got.kappa == pytest.approx((0.875 - 0.6875) / (1 - 0.6875))
    assert got.holds(0.6, 2) and not got.holds(0.61, 2) and not got.holds(0.6, 3)

    # Ticking nothing agrees on most cards, yet must not pass.
    lazy = {k: GateLabel("no", frozenset()) for k in a}
    assert agreement(sets, a, lazy).kappa == 0
    assert agreement(sets, lazy, lazy).kappa is None
    assert not agreement(sets, lazy, lazy).holds(0, 0)


def test_the_owner_sample_is_a_fixed_prefix_of_the_blind_order() -> None:
    sets = [_cards(i.id) for i in _full_set()]
    assert owner_sample(sets, 12) == blind_order(sets)[:12]


def test_cards_are_kept_unless_the_question_changed() -> None:
    item = DevGateItem(id="x", kind="direct", question="About x?", author="owner")
    have = {"x": _cards("x")}
    assert to_fetch([item], have) == []
    reworded = item.model_copy(update={"question": "Other?"})
    assert to_fetch([reworded], have) == [reworded]


def test_the_page_saves_a_label_and_shows_no_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)  # the page writes under the working directory
    for field, info in Settings.model_fields.items():
        if info.is_required():  # no .env here, as in CI
            monkeypatch.setenv(field.upper(), "unused")
    CARDS.parent.mkdir(parents=True)
    sets = [_cards("dev-trap-01"), _cards("dev-direct-x")]
    CARDS.write_text("".join(s.model_dump_json() + "\n" for s in sets), encoding="utf-8")
    assert set(load_cards()) == {"dev-trap-01", "dev-direct-x"}

    page = AppTest.from_file(str(WORKBENCH), default_timeout=30).run()
    assert not page.exception
    shown = " ".join(
        str(e.value) for group in (page.caption, page.subheader, page.info) for e in group
    )
    assert "trap" not in shown.lower().replace("about dev-trap-01?", "")
    assert len(page.checkbox) == 4

    page.button[-1].click().run()  # saving with no answer is refused
    assert page.error and not (CARDS.parent / "dev_gate_labels.csv").exists()

    first = blind_order(sets)[0]
    page.checkbox[0].check()
    next(r for r in page.radio if "answer" in r.label).set_value("partly")
    page.button[-1].click().run()
    assert not page.exception
    saved = (CARDS.parent / "dev_gate_labels.csv").read_text(encoding="utf-8").splitlines()
    assert saved[1].startswith(f"{first.item_id},partly {first.cards[0].content_hash},")
    assert blind_order(sets)[1].question in [s.value for s in page.subheader]  # moved on
