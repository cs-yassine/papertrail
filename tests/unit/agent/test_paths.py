"""Every path through the agent graph, on scripted model replies.

Would fail to catch: a gate or critic that judges badly on live text. The audit, the smoke run
and the eval row are what measure that.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from papertrail.agent.harness import AnswerEvent
from papertrail.agent.rules import DEGRADED_BANNER, REFUSAL
from tests.unit.agent.kit import critique, draft, grade, make_kit, rewrite, row
from tests.unit.llm.fakes import LARGE, SMALL, Reply


async def test_happy_path(tmp_path: Path) -> None:
    kit = make_kit(tmp_path, [rewrite(), grade(1, 2), critique()], [draft("A and B [1, 2].", 1, 2)])
    got = await kit.ask()
    assert kit.path == ["rewrite", "retrieve", "grade", "synthesize", "critique"]
    assert (got.state.answer, got.state.confidence) == ("A and B [1, 2].", "grounded")
    assert got.state.cited == ("a", "b")
    assert got.state.retrieved == ("a", "b", "c")  # before grading: hit@5 is defined on this
    assert (got.failure, got.persisted, got.state.degraded) == (None, True, False)
    # The writer saw the relevant cards only.
    [(_, human)] = kit.prompts(LARGE)
    assert "Finding a." in human and "Finding c." not in human


async def test_expansion_finds_enough_evidence_without_renumbering(tmp_path: Path) -> None:
    kit = make_kit(
        tmp_path,
        [rewrite(), grade(2), grade(4), critique()],
        [draft("B and N [2, 4].", 2, 4)],
        neighbours=[row("b"), row("n")],  # b was already retrieved, so only n is new
    )
    got = await kit.ask()
    assert kit.path == [
        "rewrite", "retrieve", "grade", "expand", "grade", "synthesize", "critique",
    ]  # fmt: skip
    assert got.state.card_claims == {1: "a", 2: "b", 3: "c", 4: "n"}
    assert got.state.cited == ("b", "n")
    assert got.state.confidence == "grounded"
    assert got.state.retrieved == ("a", "b", "c")
    assert kit.store.concept_calls[1] == ["b"]  # expanded from the relevant card
    regrade = kit.prompts(SMALL)[2][1]
    assert "Finding n." in regrade and "Finding a." not in regrade  # only new cards are judged


async def test_one_relevant_card_after_expansion_is_hedged(tmp_path: Path) -> None:
    kit = make_kit(
        tmp_path,
        [rewrite(), grade(2), grade(), critique()],
        [draft("Only B [2].", 2, confidence="grounded")],
        neighbours=[row("n")],
    )
    got = await kit.ask()
    assert got.state.confidence == "hedged"  # even though the writer claimed grounded
    assert got.state.answer == "Only B [2]."


async def test_nothing_relevant_is_refused_without_a_large_call(tmp_path: Path) -> None:
    kit = make_kit(tmp_path, [rewrite(), grade()])  # expansion finds nothing: no second call
    got = await kit.ask()
    assert kit.path == ["rewrite", "retrieve", "grade", "expand", "grade", "refuse"]
    assert (got.state.answer, got.state.confidence, got.state.cited) == (REFUSAL, "refused", ())
    assert kit.transport.calls_to(LARGE) == []
    assert kit.store.concept_calls[1] == ["a", "b", "c"]  # no relevant card: from direct hits


async def test_an_empty_corpus_is_refused_with_only_the_rewrite_call(tmp_path: Path) -> None:
    kit = make_kit(tmp_path, [rewrite()], direct=[])
    got = await kit.ask()
    assert kit.path == ["rewrite", "retrieve", "grade", "refuse"]
    assert (got.state.confidence, len(kit.transport.calls)) == ("refused", 1)


async def test_the_writer_can_still_refuse_relevant_but_insufficient_cards(tmp_path: Path) -> None:
    refusal = draft("Not covered.", 1, confidence="refused")
    kit = make_kit(tmp_path, [rewrite(), grade(1, 2)], [refusal])
    got = await kit.ask()
    assert kit.path[-2:] == ["synthesize", "refuse"]  # a refusal is not critiqued
    assert (got.state.answer, got.state.cited) == (REFUSAL, ())


async def test_a_failed_critique_is_revised_once_and_passes(tmp_path: Path) -> None:
    kit = make_kit(
        tmp_path,
        [rewrite(), grade(1, 2), critique("ungrounded", "'always' is too strong"), critique()],
        [draft("A always holds [1].", 1), draft("A holds here [1].", 1)],
    )
    got = await kit.ask()
    assert kit.path[-4:] == ["synthesize", "critique", "revise", "critique"]
    assert got.state.answer == "A holds here [1]."
    revise_prompt = kit.prompts(LARGE)[1][1]
    assert "'always' is too strong" in revise_prompt and "A always holds" in revise_prompt


async def test_two_failed_critiques_show_evidence_never_the_draft(tmp_path: Path) -> None:
    kit = make_kit(
        tmp_path,
        [rewrite(), grade(1, 2), critique("ungrounded", "r1"), critique("ungrounded", "r2")],
        [draft("BAD ONE [1].", 1), draft("BAD TWO [1].", 1)],
    )
    got = await kit.ask()
    st = got.state
    assert kit.path[-5:] == ["synthesize", "critique", "revise", "critique", "degrade"]
    assert st.answer is not None and st.answer.startswith(DEGRADED_BANNER)
    assert "[1] Finding a." in st.answer and "BAD" not in st.answer
    assert (st.confidence, st.degraded, st.cited, got.failure) == ("hedged", True, ("a", "b"), None)
    assert not any("BAD" in str(e) for e in kit.events)  # no listener ever saw a rejected draft
    assert isinstance(kit.events[-1], AnswerEvent) and kit.events[-1].degraded


async def test_an_unchanged_revision_skips_the_second_critique_call(tmp_path: Path) -> None:
    same = draft("BAD [1].", 1)
    kit = make_kit(tmp_path, [rewrite(), grade(1, 2), critique("ungrounded", "r")], [same, same])
    got = await kit.ask()
    assert kit.path[-3:] == ["critique", "revise", "degrade"]
    assert got.state.degraded and got.failure is None


async def test_faults_code_can_prove_cost_no_critique_call(tmp_path: Path) -> None:
    kit = make_kit(
        tmp_path,
        [rewrite(), grade(1, 2), critique()],
        [draft("A holds.", 1), draft("A holds [1].", 1)],
    )
    got = await kit.ask()
    assert got.state.answer == "A holds [1]."
    assert len(kit.transport.calls_to(SMALL)) == 3  # rewrite, grade, one critique
    assert "no inline citations" in kit.prompts(LARGE)[1][1]


async def test_both_sides_are_required_shown_and_flagged(tmp_path: Path) -> None:
    one_side, both = draft("It is real [1].", 1), draft("Real [1]; artifact [2].", 1, 2)
    kit = make_kit(
        tmp_path,
        [rewrite(), grade(1, 2), critique()],
        [one_side, both],
        direct=[row("r", "real")],
        opposite=[row("x", "an_artifact")],
    )
    got = await kit.ask()
    assert "the position 'an artifact'" in kit.prompts(LARGE)[1][1]
    assert got.state.cited == ("r", "x")
    assert got.is_conflicted
    assert "Paper x (2024 · t: an artifact)" in kit.prompts(LARGE)[0][1]  # the stance tag


# Limits chosen so that call number n (1-based) is the first the budget refuses.
@pytest.mark.parametrize("allowed", [1, 2, 3, 4, 5])
async def test_budget_exhaustion_at_each_later_call_degrades(tmp_path: Path, allowed: int) -> None:
    kit = make_kit(
        tmp_path,
        [rewrite(), grade(1, 2), critique("ungrounded", "r"), critique()],
        [draft("SECRET DRAFT [1].", 1), draft("SECOND DRAFT [1].", 1)],
        budget_max_llm_calls=allowed,
    )
    got = await kit.ask()
    assert len(kit.transport.calls) == allowed
    assert got.failure == "BudgetExceeded"
    assert got.state.degraded and got.state.answer is not None
    assert "Finding a." in got.state.answer and "DRAFT" not in got.state.answer
    assert got.budget.llm_calls == allowed


async def test_a_budget_too_small_for_the_rewrite_searches_the_question_as_is(
    tmp_path: Path,
) -> None:
    kit = make_kit(tmp_path, [], budget_max_output_tokens=1_800)  # the old, unusable envelope
    got = await kit.ask("Is it real?")
    assert kit.transport.calls == []
    assert kit.store.queries == ["Is it real?"]
    assert (got.state.rewrite_error, got.failure) == ("BudgetExceeded", "BudgetExceeded")


@pytest.mark.parametrize(
    ("bad", "name"),
    [
        ([Reply(content="nope"), Reply(content="nope")], "StructuredParseError"),
        ([Reply(content="", finish_reason="stop")], "EmptyCompletionError"),
        ([Reply(content="", finish_reason="length")] * 2, "ReasoningBudgetExhaustedError"),
    ],
)
async def test_an_unusable_grade_reply_degrades_and_names_the_cause(
    tmp_path: Path, bad: list[Reply], name: str
) -> None:
    got = await make_kit(tmp_path, [rewrite(), *bad]).ask()
    assert got.failure == name and got.state.degraded


async def test_switches_turn_the_gate_and_the_critique_off(tmp_path: Path) -> None:
    kit = make_kit(
        tmp_path, [rewrite()], [draft("A [1].", 1)], agent_gate=False, agent_critique=False
    )
    got = await kit.ask()
    assert kit.path == ["rewrite", "retrieve", "grade", "synthesize"]
    assert got.state.relevant == (1, 2, 3)
    assert (got.state.answer, got.state.confidence, got.state.cited) == (
        "A [1].",
        "grounded",
        ("a",),
    )


async def test_the_scored_gate_keeps_cards_at_or_above_the_cut(tmp_path: Path) -> None:
    given = {1: 3, 2: 2, 3: 1, 99: 3}
    body = {"scores": [{"id": i, "score": n} for i, n in given.items()]}
    scores = Reply(content=json.dumps(body))
    for cut, want in ((1, (1, 2, 3)), (2, (1, 2))):
        kit = make_kit(
            tmp_path / str(cut),
            [rewrite(), scores, critique()],
            [draft("A [1].", 1)],
            gate_prompt="grade-v2",
            gate_min_score=cut,
        )
        got = await kit.ask()
        assert got.state.relevant == want  # card 99 was never offered
        assert "score" in kit.prompts(SMALL)[1][0]


async def test_the_writer_prompt_follows_its_setting(tmp_path: Path) -> None:
    rule = "Refuse only when no claim answers any part."
    for version, there in (("agent-synth-v1", False), ("agent-synth-v2", True)):
        kit = make_kit(
            tmp_path / version,
            [rewrite(), grade(1, 2), critique()],
            [draft("A [1].", 1)],
            agent_writer_prompt=version,
        )
        await kit.ask()
        assert (rule in kit.prompts(LARGE)[0][0]) is there
        assert version in {c.prompt_version for c in kit.calls.calls}


async def test_the_revision_prompt_follows_its_setting(tmp_path: Path) -> None:
    rule = "leave it out instead"
    for version, there in (("revise-v1", False), ("revise-v2", True)):
        kit = make_kit(
            tmp_path / version,
            [rewrite(), grade(1, 2), critique("ungrounded", "too strong"), critique()],
            [draft("A always [1].", 1), draft("A [1].", 1)],
            agent_revise_prompt=version,
        )
        got = await kit.ask()
        first, revision = kit.prompts(LARGE)
        assert got.state.answer == "A [1]."
        assert rule not in first[0] and (rule in revision[0]) is there
        assert "too strong" in revision[1] and "A always [1]." in revision[1]
