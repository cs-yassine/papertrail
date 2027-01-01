"""The gate's dev set: assembling it, and the owner's blind relevance labels. Pure, no LLM.

Tuning-only: the frozen gold set is never part of it, and its numbers are never reported as
results. Items come from review sheets the owner filled in, so nothing the owner did not accept
can enter.

The labelling page must not hint at an answer. ``blind_order`` therefore mixes the questions, so
that answerable and unanswerable ones do not come in blocks, and mixes each question's cards, so
that their order does not show how retrieval ranked them.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["paraphrase", "direct", "multi_hop", "contested", "trap", "ood"]
KIND_COUNTS: dict[Kind, int] = {
    "paraphrase": 11,
    "direct": 4,
    "multi_hop": 6,
    "contested": 3,
    "trap": 8,
    "ood": 4,
}
Answers = Literal["yes", "partly", "no"]
ANSWERS: tuple[Answers, ...] = ("yes", "partly", "no")
YES = "yes"  # what the owner writes under ``approved``


class DevGateItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    kind: Kind
    topic: str | None = None
    question: str = Field(min_length=1)
    key_points: tuple[str, ...] = ()
    gold_claims: tuple[str, ...] = ()  # content_hash
    author: Literal["owner", "claude", "llm_draft_reviewed"]

    @property
    def answerable(self) -> bool:
        return self.kind not in ("trap", "ood")


class GateCard(BaseModel):
    """One retrieved claim as the labelling page shows it: no rank, score, route or stance."""

    content_hash: str
    text: str
    paper_title: str
    year: int


class CardSet(BaseModel):
    item_id: str
    question: str
    rewritten_query: str | None
    cards: tuple[GateCard, ...]


def assemble(
    paraphrase: Iterable[Mapping[str, Any]],
    contested: Iterable[Mapping[str, Any]],
    review: Iterable[Mapping[str, str]],
    drafts: Iterable[Mapping[str, Any]],
    unanswerable: Iterable[Mapping[str, str]],
) -> list[DevGateItem]:
    """Every item that is ready: accepted drafts, written traps, approved out-of-domain ones."""
    items = [
        DevGateItem(
            id=p["id"],
            kind="paraphrase",
            topic=p["topic"],
            question=p["question"],
            key_points=tuple(p["key_points"]),
            gold_claims=tuple(p["gold_claims"]),
            author="claude",
        )
        for p in paraphrase
    ]
    items += [
        DevGateItem(
            id=f"dev-contested-{i:02}",
            kind="contested",
            topic=c["topic"],
            question=c["question"],
            author="claude",
        )
        for i, c in enumerate(contested, start=1)
    ]
    claims = {d["draft_id"]: d["gold_claims"] for d in drafts}
    for r in review:
        if r["verdict"].strip().lower() not in ("keep", "edit"):
            continue
        items.append(
            DevGateItem.model_validate(
                {
                    "id": f"dev-{r['draft_id'].removeprefix('draft-')}",
                    "kind": r["slice"],
                    "topic": r["topic"],
                    "question": r["question"].strip(),
                    "key_points": [k.strip() for k in r["key_points"].split("|") if k.strip()],
                    "gold_claims": claims[r["draft_id"]],
                    "author": "llm_draft_reviewed",
                }
            )
        )
    for u in unanswerable:
        # The owner's own questions need no approval; Claude's do.
        approved = u["author"] == "owner" or u["approved"].strip().lower() == YES
        if u["question"].strip() and approved:
            items.append(
                DevGateItem.model_validate(
                    {
                        "id": u["id"],
                        "kind": "trap" if u["topic"].strip() else "ood",
                        "topic": u["topic"].strip() or None,
                        "question": u["question"].strip(),
                        "author": u["author"],
                    }
                )
            )
    return items


def _norm(question: str) -> str:
    return " ".join(question.lower().split())


def problems(items: Sequence[DevGateItem], gold_questions: Iterable[str]) -> list[str]:
    """Reasons not to write the set. A gold question in it would make tuning cheat."""
    counts = Counter(i.kind for i in items)
    out = [
        f"{kind}: {counts[kind]} of {want} ready"
        for kind, want in KIND_COUNTS.items()
        if counts[kind] != want
    ]
    gold = {_norm(q) for q in gold_questions}
    asked = [_norm(i.question) for i in items]
    out += [f"{i.id} is a gold question" for i in items if _norm(i.question) in gold]
    out += [f"asked twice: {q}" for q, n in Counter(asked).items() if n > 1]
    out += [f"duplicate id: {i}" for i, n in Counter(i.id for i in items).items() if n > 1]
    return out


def _mix(*parts: str) -> str:
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()


def blind_order(sets: Iterable[CardSet]) -> list[CardSet]:
    """Questions and cards in a fixed order that depends on neither kind nor retrieval rank."""
    return [
        s.model_copy(
            update={"cards": tuple(sorted(s.cards, key=lambda c: _mix(s.item_id, c.content_hash)))}
        )
        for s in sorted(sets, key=lambda s: _mix(s.item_id))
    ]


@dataclass(frozen=True)
class GateLabel:
    """Which cards are relevant, and whether the cards together answer the question."""

    answers: Answers
    relevant: frozenset[str]

    def encode(self) -> str:
        return " ".join([self.answers, *sorted(self.relevant)])

    @classmethod
    def decode(cls, value: str) -> GateLabel:
        head, *hashes = value.split()
        for known in ANSWERS:
            if head == known:
                return cls(known, frozenset(hashes))
        raise ValueError(f"not a gate label: {value[:40]!r}")


def label_problem(answers: str | None, relevant: Iterable[str]) -> str | None:
    """Why this label cannot be saved, or None."""
    if answers is None:
        return "Say whether the claims answer the question."
    if answers != "no" and not list(relevant):
        return "If the claims answer it, at least one must be relevant."
    return None


def owner_sample(sets: Iterable[CardSet], n: int) -> list[CardSet]:
    """The questions the owner labels: the first ``n`` in blind order, so nobody picks them."""
    return blind_order(sets)[:n]


@dataclass(frozen=True)
class Agreement:
    questions: int
    same_answer: int  # both "no", or both not "no"
    cards: int
    same_card: int
    kappa: float | None  # None: undefined, everyone gave every card the same label

    def holds(self, min_kappa: float, min_same_answer: int) -> bool:
        return (
            self.kappa is not None
            and self.kappa >= min_kappa
            and self.same_answer >= min_same_answer
        )


def agreement(
    sets: Sequence[CardSet], a: Mapping[str, GateLabel], b: Mapping[str, GateLabel]
) -> Agreement:
    """How far two labellers agree. Cohen's kappa corrects for most cards being irrelevant."""
    pairs = [
        (c.content_hash in a[s.item_id].relevant, c.content_hash in b[s.item_id].relevant)
        for s in sets
        for c in s.cards
    ]
    n = len(pairs)
    same = sum(x == y for x, y in pairs)
    kappa = None
    if n:
        pa, pb = sum(x for x, _ in pairs) / n, sum(y for _, y in pairs) / n
        chance = pa * pb + (1 - pa) * (1 - pb)
        kappa = None if chance == 1 else (same / n - chance) / (1 - chance)
    answers = sum((a[s.item_id].answers == "no") == (b[s.item_id].answers == "no") for s in sets)
    return Agreement(len(sets), answers, n, same, kappa)
