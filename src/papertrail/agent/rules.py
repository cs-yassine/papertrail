"""The agent's decisions that need no model: routing, pinning, draft checks, degraded answers.

Every function is pure. Termination is provable from the three ``route_after_*`` functions and
two counters: expansion happens at most ``max_expansions`` times, revision at most
``max_revisions`` times, and no other edge of the graph goes backwards.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal

from papertrail.agent.state import AgentState
from papertrail.answer.cards import position_label
from papertrail.domain.answer import AnswerDraft, Card, Confidence
from papertrail.domain.topics import TopicDef

REFUSAL = "This question is not covered by this corpus."
DEGRADED_BANNER = (
    "I could not produce a verified answer to this question. "
    "These are the closest claims found, quoted as extracted from the papers:"
)

_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")

AfterGrade = Literal["sufficient", "expand", "hedge", "refuse"]
AfterSynthesize = Literal["critique", "accept", "refuse"]
AfterRevise = Literal["critique", "give_up"]
AfterCritique = Literal["pass", "revise", "give_up"]


def route_after_grade(state: AgentState, min_relevant: int, max_expansions: int) -> AfterGrade:
    """Enough relevant cards, one more look, one card left (correction #2), or nothing."""
    if len(state.relevant) >= min_relevant:
        return "sufficient"
    if state.cards and state.expansions_used < max_expansions:
        return "expand"
    return "hedge" if state.relevant else "refuse"


def route_after_synthesize(state: AgentState, critique_on: bool) -> AfterSynthesize:
    """A relevant card is not always an answer, so the writer may still refuse."""
    if state.draft is None or state.draft.confidence == "refused":
        return "refuse"
    return "critique" if critique_on else "accept"


def route_after_critique(state: AgentState, max_revisions: int) -> AfterCritique:
    if state.verdict == "grounded":
        return "pass"
    return "revise" if state.revisions_used < max_revisions else "give_up"


def route_after_revise(state: AgentState) -> AfterRevise:
    """An unchanged or withdrawn draft would fail the same critique again: do not pay for it."""
    refused = state.draft is None or state.draft.confidence == "refused"
    return "critique" if state.revision_changed and not refused else "give_up"


def _side(card: Card, topics: Mapping[str, TopicDef]) -> tuple[str, str] | None:
    """(topic, position) when the card's paper holds a position on a contested topic."""
    tdef = topics.get(card.topic) if card.topic is not None else None
    if tdef is None or card.stance not in tdef.positions:
        return None
    return tdef.id, card.stance


def sides_of(cards: Sequence[Card], topics: Mapping[str, TopicDef]) -> dict[str, set[str]]:
    """topic -> the positions these cards' papers hold on it."""
    out: dict[str, set[str]] = {}
    for c in cards:
        if (side := _side(c, topics)) is not None:
            out.setdefault(side[0], set()).add(side[1])
    return out


def context_cards(state: AgentState, topics: Mapping[str, TopicDef]) -> tuple[Card, ...]:
    """What the writer sees: the relevant cards, plus pinned opposite-stance cards.

    A rejected card survives only while a relevant card holds the opposite position on the same
    topic, and then only if retrieval pinned it as the other side, or if the gate left its side
    with no card at all (however it was found). It never counts as relevant: if it did, a
    question about nothing in the corpus could not be refused.
    """
    keep = set(state.relevant)
    held = sides_of([c for c in state.cards if c.n in keep], topics)

    def pinned(card: Card) -> bool:
        if (side := _side(card, topics)) is None:
            return False
        positions = held.get(side[0], set())
        unheard = side[1] not in positions
        return bool(positions - {side[1]}) and (card.via == "stance" or unheard)

    return tuple(c for c in state.cards if c.n in keep or pinned(c))


def cited_numbers(draft: AnswerDraft) -> tuple[int, ...]:
    """``used_ids`` plus any number written as [n] in the text that the model did not list."""
    inline = [int(n) for group in _CITATION.findall(draft.answer) for n in group.split(",")]
    return tuple(dict.fromkeys([*draft.used_ids, *inline]))


def draft_problems(
    state: AgentState, draft: AnswerDraft, topics: Mapping[str, TopicDef]
) -> list[str]:
    """Faults code can prove, so no critique call is spent on them."""
    context = {c.n: c for c in context_cards(state, topics)}
    numbers = cited_numbers(draft)
    problems = []
    if unknown := [n for n in numbers if n not in context]:
        problems.append(f"It cites claim numbers that are not in the context: {unknown}.")
    if not _CITATION.search(draft.answer):
        problems.append("It has no inline citations. Cite each finding as [n].")
    relevant = [c for n, c in context.items() if n in set(state.relevant)]
    shown = sides_of([context[n] for n in numbers if n in context], topics)
    for topic, held in sides_of(relevant, topics).items():
        for missing in sorted(held - shown.get(topic, set())) if len(held) == 2 else []:
            problems.append(
                "Relevant claims come from papers on both positions, but none is cited for "
                f"the position '{position_label(missing)}'."
            )
    return problems


def final_confidence(state: AgentState, draft: AnswerDraft, min_relevant: int) -> Confidence:
    """The lower of what the evidence allows and what the writer claimed."""
    enough = len(state.relevant) >= min_relevant
    return "grounded" if enough and draft.confidence == "grounded" else "hedged"


def accept(state: AgentState, draft: AnswerDraft, min_relevant: int) -> dict[str, Any]:
    """The draft becomes the answer. Citations resolve through the card → claim map."""
    claims = state.card_claims
    cited = [claims[n] for n in cited_numbers(draft) if n in claims]
    return {
        "answer": draft.answer,
        "confidence": final_confidence(state, draft, min_relevant),
        "cited": tuple(dict.fromkeys(cited)),
    }


def degraded_answer(
    state: AgentState, topics: Mapping[str, TopicDef], limit: int
) -> dict[str, Any] | None:
    """Claim cards verbatim under a banner; None when nothing was retrieved.

    Both sides are shown when both are among the candidates. The unverified draft never is.
    """
    keep = set(state.relevant)
    pool = context_cards(state, topics) if keep else state.cards
    if not pool:
        return None
    ranked = sorted(pool, key=lambda c: c.n not in keep)  # stable: relevant cards first
    first_per_side: dict[tuple[str, str], Card] = {}
    for c in ranked:
        if (side := _side(c, topics)) is not None and len(sides_of(pool, topics)[side[0]]) == 2:
            first_per_side.setdefault(side, c)
    chosen = list(dict.fromkeys([*list(first_per_side.values())[:limit], *ranked]))[:limit]
    chosen.sort(key=lambda c: c.n)
    lines = [f"[{c.n}] {c.text} ({c.paper_title}, {c.year})" for c in chosen]
    return {
        "answer": "\n".join([DEGRADED_BANNER, *lines]),
        "confidence": "hedged",
        "cited": tuple(state.card_claims[c.n] for c in chosen),
        "degraded": True,
    }


def fingerprint(node: str, state: AgentState) -> str:
    """Identifies entering ``node`` with this evidence and this draft."""
    draft = state.draft.model_dump() if state.draft else None
    key = [node, [c.content_hash for c in state.cards], state.graded, state.relevant, draft]
    return hashlib.sha256(json.dumps(key).encode()).hexdigest()
