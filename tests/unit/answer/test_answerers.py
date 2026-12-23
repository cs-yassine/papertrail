"""P6 answerers on a fake transport: the real llm/ pipeline, no network, no graph.

Would fail to catch: whether the live model follows the stance rules (the judge key_points on
conflict items and the eval rows measure that), and Cypher bugs (tests/integration).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from papertrail.answer.answerers import BaselineAnswerer, answer_budget
from papertrail.answer.cards import cards_from_rows, render_by_position, render_flat
from papertrail.answer.prompts import BASELINE_SYSTEM, V05_RULES
from papertrail.domain.answer import AnswerDraft, Card, resolve_citations
from papertrail.domain.evals import ClaimMeta, GoldItem, JudgeOutcome
from papertrail.domain.topics import TopicDef
from papertrail.evals.run import evaluate
from papertrail.retrieval.store import ClaimRow, RetrievalStore
from tests.unit.llm.fakes import JUDGE, LARGE, FakeTransport, Reply, make_runtime, roomy_budget

TOPIC = TopicDef(id="t", question="Is it real?", positions=("real", "artifact"), rules="r")


def _row(h: str, text: str, topic: str | None = None, stance: str | None = None) -> ClaimRow:
    return ClaimRow(
        h, f"p-{h}", text, "abstract", "finding", f"Paper {h}", "2024", topic, stance, 0.9
    )


ROWS = [_row("h1", "Widgets scale smoothly."), _row("h2", "Gadgets jump at size X.")]


class FakeStore(RetrievalStore):
    def __init__(self, rows: Sequence[ClaimRow]) -> None:
        self.rows = list(rows)
        self.vector_calls: list[int] = []

    async def vector(self, embedding: Sequence[float], k: int) -> list[ClaimRow]:
        self.vector_calls.append(k)
        return self.rows[:k]

    async def fulltext(self, query: str, k: int) -> list[ClaimRow]:
        raise AssertionError("the baseline never uses fulltext")


def _draft(answer: str, ids: list[int], confidence: str = "grounded") -> Reply:
    return Reply(content=json.dumps({"answer": answer, "used_ids": ids, "confidence": confidence}))


def _baseline(
    tmp_path: Path, replies: list[Reply], rows: Sequence[ClaimRow] = ROWS, **budget: Any
) -> tuple[BaselineAnswerer, FakeStore, FakeTransport]:
    transport = FakeTransport({LARGE: replies})
    runtime, calls, _ = make_runtime(tmp_path, transport)
    store = FakeStore(rows)
    b = roomy_budget()
    limits = (b.max_input_tokens, b.max_output_tokens, b.max_llm_calls, b.max_cost_usd)
    answerer = BaselineAnswerer(
        store,
        lambda q: [0.0],
        8,
        runtime=runtime,
        calls=calls,
        budget=answer_budget(*budget.get("limits", limits)),
    )
    return answerer, store, transport


def test_citations_map_card_numbers_to_hashes_and_drop_unknown_numbers() -> None:
    cards = cards_from_rows(ROWS)
    resolved = resolve_citations(
        AnswerDraft(answer="a", used_ids=[2, 9, 2, 1], confidence="grounded"), cards
    )
    assert resolved.cited == ("h2", "h1")
    assert resolved.dropped == (9,)


def test_a_refusal_cites_nothing_even_if_the_model_listed_ids() -> None:
    draft = AnswerDraft(answer="Not covered.", used_ids=[1], confidence="refused")
    assert resolve_citations(draft, cards_from_rows(ROWS)).cited == ()


async def test_baseline_makes_one_vector_query_and_one_call(tmp_path: Path) -> None:
    answerer, store, transport = _baseline(tmp_path, [_draft("Smooth [1].", [1])])
    result = await answerer.run("Do widgets scale?")
    a = result.answer
    assert store.vector_calls == [8]
    assert len(transport.calls) == 1
    assert (a.retrieved, a.cited, a.refused, a.confidence) == (
        ("h1", "h2"),
        ("h1",),
        False,
        "grounded",
    )
    assert (a.llm_calls, a.served_by, a.error) == (1, (LARGE,), None)
    assert [c.content_hash for c in result.cited_cards] == ["h1"]


async def test_claim_text_goes_only_in_the_human_message(tmp_path: Path) -> None:
    answerer, _, transport = _baseline(tmp_path, [_draft("x [1].", [1])])
    await answerer.run("Do widgets scale?")
    [(_, messages)] = transport.calls
    system = " ".join(str(m.content) for m in messages if isinstance(m, SystemMessage))
    human = " ".join(str(m.content) for m in messages if isinstance(m, HumanMessage))
    assert "Widgets scale smoothly." not in system
    assert "Widgets scale smoothly." in human and "<context>" in human


async def test_nothing_retrieved_refuses_without_a_call(tmp_path: Path) -> None:
    answerer, _, transport = _baseline(tmp_path, [], rows=[])
    a = (await answerer.run("anything")).answer
    assert (a.refused, a.confidence, a.cited, a.llm_calls) == (True, "refused", (), 0)
    assert transport.calls == []


async def test_a_failed_synthesis_is_an_error_and_excluded_never_a_fake_answer(
    tmp_path: Path,
) -> None:
    answerer, _, _ = _baseline(tmp_path, [Reply(content="not json")] * 2)
    a = (await answerer.run("q")).answer
    assert (a.error, a.answer, a.cited, a.confidence) == ("StructuredParseError", "", (), None)

    judged: list[str] = []

    async def judge(item: GoldItem, ans: str) -> JudgeOutcome:
        judged.append(ans)
        return JudgeOutcome(1.0)

    async def meta(hashes: Any) -> dict[str, ClaimMeta]:
        return {}

    item = GoldItem(
        id="d1",
        slice="direct",
        question="q",
        gold_claims=("h1",),
        key_points=("k",),
        author="claude",
    )
    answerer, _, _ = _baseline(tmp_path / "2", [Reply(content="not json")] * 2)
    [(score, _)] = await evaluate(
        [item], answerer, judge=judge, judge_model=JUDGE, meta_lookup=meta, positions={}
    )
    assert score.excluded == "system_failed: StructuredParseError"
    assert judged == []


async def test_a_budget_overrun_is_an_error_not_an_answer(tmp_path: Path) -> None:
    answerer, _, transport = _baseline(tmp_path, [_draft("x", [1])], limits=(1, 1, 1, 1.0))
    a = (await answerer.run("q")).answer
    assert a.error == "BudgetExceeded"
    assert transport.calls == []


def test_v05_prompt_carries_the_stance_rules_and_the_baseline_does_not() -> None:
    rules = V05_RULES.lower()
    assert "present each position separately" in rules
    assert "do not decide which position is right" in rules
    assert "do not say that one paper contradicts, refutes or disproves another" in rules
    assert "do not call a position the consensus" in rules
    assert "not covered by this corpus" in rules
    # every mention of contradiction or consensus is inside a prohibition
    for word in ("contradict", "consensus", "disprove"):
        for sentence in rules.split("\n"):
            if word in sentence:
                assert sentence.startswith("do not"), sentence
    base = BASELINE_SYSTEM.lower()
    assert "position" not in base and "consensus" not in base
    assert "refused" in base  # same output schema, refusal included (D-a)


def test_v05_cards_are_grouped_under_each_position() -> None:
    cards = [
        Card(1, "a", "A says yes.", "PA", "2024", "pa", "abstract", "t", "real"),
        Card(2, "n", "Neutral note.", "PN", "2024", "pn", "abstract", "t", "neutral"),
        Card(3, "b", "B says no.", "PB", "2024", "pb", "abstract", "t", "artifact"),
    ]
    text = render_by_position(cards, {"t": TOPIC})
    real, artifact = text.index("position 'real'"), text.index("position 'artifact'")
    # declared order (real, artifact), each card under its own heading
    assert real < text.index("[1] PA") < artifact < text.index("[3] PB")
    assert text.index("Other evidence") < text.index("[2] PN")
    assert "position" not in render_flat(cards)


def test_v05_headings_name_positions_in_words_not_identifiers() -> None:
    topic = TOPIC.model_copy(update={"positions": ("retrieval_still_helps", "lc_suffices")})
    cards = [Card(1, "a", "A.", "PA", "2024", "pa", "abstract", "t", "retrieval_still_helps")]
    text = render_by_position(cards, {"t": topic})
    assert "position 'retrieval still helps'" in text
    assert "retrieval_still_helps" not in text


def test_v05_rules_require_inline_citations_and_worded_positions() -> None:
    rules = V05_RULES.lower()
    assert "end every sentence that reports a finding with its citations" in rules
    assert "[n, m]" in rules
    assert "never as an identifier with underscores" in rules.replace("\n", " ")


def test_v05_card_text_is_frozen_and_only_the_agent_adds_the_stance_tag() -> None:
    """The exact text the v0.5 rows were scored on: any change must be a new labelled row."""
    cards = [
        Card(1, "a", "A says yes.", "PA", "2024", "pa", "abstract", "t", "real"),
        Card(2, "n", "Neutral note.", "PN", "2024", "pn", "abstract", "t", "neutral"),
    ]
    heading = f"Papers holding the position 'real' on: {TOPIC.question}"
    rest = (
        "\n\nOther evidence (papers taking no position on a contested question):\n"
        "[2] PN (2024), abstract: Neutral note."
    )
    assert render_by_position(cards, {"t": TOPIC}) == (
        f"{heading}\n[1] PA (2024), abstract: A says yes.{rest}"
    )
    assert render_by_position(cards, {"t": TOPIC}, tags=True) == (
        f"{heading}\n[1] PA (2024 · t: real), abstract: A says yes.{rest}"
    )
