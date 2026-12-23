"""The pure rules, and a proof by enumeration that every route through the graph ends."""

from __future__ import annotations

from papertrail.agent.graph import NODES
from papertrail.agent.rules import (
    cited_numbers,
    context_cards,
    degraded_answer,
    route_after_critique,
    route_after_grade,
    route_after_revise,
    route_after_synthesize,
)
from papertrail.agent.state import AgentState
from papertrail.domain.answer import AnswerDraft, Card
from tests.unit.agent.kit import TOPIC
from tests.unit.llm.fakes import make_settings

TOPICS = {"t": TOPIC}


def _card(n: int, stance: str | None = None, via: str = "direct") -> Card:
    topic = "t" if stance else None
    return Card(n, f"h{n}", f"text {n}", "P", "2024", f"p{n}", "abstract", topic, stance, via)


def _state(*cards: Card, relevant: tuple[int, ...] = ()) -> AgentState:
    claims = {c.n: c.content_hash for c in cards}
    return AgentState(question="q", cards=cards, card_claims=claims, relevant=relevant)


def _draft(answer: str = "x [1].", confidence: str = "grounded") -> AnswerDraft:
    return AnswerDraft.model_validate({"answer": answer, "used_ids": [1], "confidence": confidence})


def _all_paths() -> list[list[str]]:
    """Walk the real routing functions over every outcome a node can produce."""
    s = make_settings()
    done: list[list[str]] = []

    def walk(node: str, state: AgentState, path: list[str]) -> None:
        assert len(path) < 50, f"unbounded path: {path}"
        path = [*path, node]
        if node == "rewrite":
            walk("retrieve", state, path)
        elif node == "retrieve":
            for cards in ((), (_card(1), _card(2))):
                walk("grade", state.model_copy(update={"cards": cards}), path)
        elif node == "grade":
            for n in range(len(state.cards) + 1):
                after = state.model_copy(update={"relevant": tuple(range(1, n + 1))})
                route = route_after_grade(after, s.gate_min_relevant, s.max_expansions)
                to = {"sufficient": "synthesize", "hedge": "synthesize"}.get(route, route)
                walk(to, after, path)
        elif node == "expand":
            walk(
                "grade",
                state.model_copy(update={"expansions_used": state.expansions_used + 1}),
                path,
            )
        elif node == "synthesize":
            for confidence in ("grounded", "refused"):
                after = state.model_copy(update={"draft": _draft(confidence=confidence)})
                walk(route_after_synthesize(after, True), after, path)
        elif node == "critique":
            for verdict in ("grounded", "ungrounded"):
                after = state.model_copy(update={"verdict": verdict})
                verdict_route = route_after_critique(after, s.max_revisions)
                walk(
                    {"pass": "END", "give_up": "degrade"}.get(verdict_route, verdict_route),
                    after,
                    path,
                )
        elif node == "revise":
            for changed in (True, False):
                for confidence in ("grounded", "refused"):
                    after = state.model_copy(
                        update={
                            "revisions_used": state.revisions_used + 1,
                            "revision_changed": changed,
                            "draft": _draft(confidence=confidence),
                        }
                    )
                    walk({"give_up": "degrade"}.get(r := route_after_revise(after), r), after, path)
        else:  # refuse, degrade and END are terminal
            done.append([p for p in path if p != "END"])

    walk("rewrite", AgentState(question="q"), [])
    return done


def test_every_route_ends_within_the_step_cap() -> None:
    paths = _all_paths()
    assert {n for p in paths for n in p} == set(NODES)  # the walk reaches every node
    longest = max(paths, key=len)
    assert longest == [
        "rewrite", "retrieve", "grade", "expand", "grade",
        "synthesize", "critique", "revise", "critique", "degrade",
    ]  # fmt: skip
    assert len(longest) == make_settings().max_steps  # not above it, and no slack to hide a loop


def test_route_after_grade_covers_all_four_outcomes() -> None:
    cards = (_card(1), _card(2))
    used = {"expansions_used": 1}
    assert route_after_grade(_state(*cards, relevant=(1, 2)), 2, 1) == "sufficient"
    assert route_after_grade(_state(*cards, relevant=(1,)), 2, 1) == "expand"
    assert route_after_grade(_state(*cards, relevant=(1,)).model_copy(update=used), 2, 1) == "hedge"
    assert route_after_grade(_state(*cards).model_copy(update=used), 2, 1) == "refuse"
    assert route_after_grade(_state(), 2, 1) == "refuse"  # nothing to expand from


def test_a_rejected_opposite_card_stays_only_opposite_a_relevant_one() -> None:
    real, other = _card(1, "real"), _card(2, "an_artifact", via="stance")
    neutral = _card(3)
    kept = context_cards(_state(real, other, neutral, relevant=(1,)), TOPICS)
    assert [c.n for c in kept] == [1, 2]
    assert context_cards(_state(real, other, neutral, relevant=(3,)), TOPICS) == (neutral,)
    assert context_cards(_state(real, other, neutral), TOPICS) == ()  # so it can still refuse


def test_a_side_the_gate_emptied_is_kept_however_its_cards_were_found() -> None:
    """Seen in the first smoke run: search found both sides, the gate dropped all of one."""
    real, found, also = _card(1, "real"), _card(2, "an_artifact"), _card(3, "an_artifact")
    kept = context_cards(_state(real, found, also, relevant=(1,)), TOPICS)
    assert [c.n for c in kept] == [1, 2, 3]
    # Once that side has a relevant card, the gate's word on the others is final.
    kept = context_cards(_state(real, found, also, relevant=(1, 2)), TOPICS)
    assert [c.n for c in kept] == [1, 2]


def test_citations_written_inline_count_even_if_not_listed() -> None:
    assert cited_numbers(_draft("One [2, 3]. Two [1].")) == (1, 2, 3)
    assert cited_numbers(_draft("In [2023] terms.")) == (1, 2023)  # then flagged as unknown


def test_a_degraded_answer_shows_both_sides_first() -> None:
    cards = [_card(i, "real") for i in range(1, 5)] + [_card(5, "an_artifact", via="stance")]
    got = degraded_answer(_state(*cards, relevant=(1, 2, 3, 4)), TOPICS, 3)
    assert got is not None
    assert got["cited"] == ("h1", "h2", "h5")
    assert degraded_answer(_state(), TOPICS, 3) is None
