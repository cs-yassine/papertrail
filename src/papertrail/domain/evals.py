"""Gold items, system outputs and every eval metric, exactly as docs/evaluation.md defines them.

Pure: no graph, no LLM. The runner (``papertrail.evals.run``) gathers the inputs; everything
that turns them into a number lives here so each definition has one implementation, shared by
every system, the baseline included.

- Claims are identified by ``content_hash`` (correction #9), never by a UUID.
- ``hit@5`` reads the retriever's output **before** any grading.
- ``is_conflicted`` is computed from the cited papers' owner-labelled stances (ADR-0017), by
  the same function for every system; no system reports it about itself.
- A judge failure is excluded and counted, never scored 0.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from statistics import mean
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Slice = Literal["direct", "multi_hop", "conflict", "paraphrase", "unanswerable"]
SLICES: tuple[Slice, ...] = ("direct", "multi_hop", "conflict", "paraphrase", "unanswerable")
GOLD_SLICE_COUNTS: dict[Slice, int] = {
    "direct": 12,
    "multi_hop": 8,
    "conflict": 8,
    "paraphrase": 6,
    "unanswerable": 6,
}
SMOKE_MIN_PER_SLICE: dict[Slice, int] = {"unanswerable": 2, "conflict": 2, "paraphrase": 2}
Author = Literal["owner", "claude", "llm_draft_reviewed"]
HIT_K = 5
JUDGE_SCORES = (0.0, 0.5, 1.0)


class GoldItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    slice: Slice
    question: str = Field(min_length=1)
    topic: str | None = None
    gold_claims: tuple[str, ...] = ()  # content_hash
    key_points: tuple[str, ...] = ()
    sides: dict[str, tuple[str, ...]] = Field(default_factory=dict)  # stance -> content_hashes
    author: Author
    smoke: bool = False

    @property
    def answerable(self) -> bool:
        return self.slice != "unanswerable"

    def gold_set(self) -> frozenset[str]:
        """Every claim a correct answer may cite: gold claims plus both conflict sides."""
        return frozenset(self.gold_claims).union(*self.sides.values())

    @model_validator(mode="after")
    def _shape(self) -> GoldItem:
        if self.answerable and not self.gold_set():
            raise ValueError(f"{self.id}: an answerable item needs at least one gold claim")
        if self.answerable and not self.key_points:
            raise ValueError(f"{self.id}: an answerable item needs key_points for the judge")
        if not self.answerable and self.gold_set():
            raise ValueError(f"{self.id}: an unanswerable item has no gold claims")
        if self.slice == "conflict":
            if self.topic is None or len(self.sides) != 2 or not all(self.sides.values()):
                raise ValueError(f"{self.id}: a conflict item needs a topic and 2 non-empty sides")
        elif self.sides:
            raise ValueError(f"{self.id}: only conflict items have sides")
        return self


class SystemAnswer(BaseModel):
    """What a system returns for one question. Systems never report ``is_conflicted``."""

    retrieved: tuple[str, ...]  # content_hash, retriever order, before any grading
    answer: str
    cited: tuple[str, ...]  # content_hash
    refused: bool
    llm_calls: int = Field(ge=0)
    list_cost_usd: float = Field(ge=0)
    priced: bool = True
    served_by: tuple[str, ...] = ()  # every generator model that answered a call
    confidence: Literal["grounded", "hedged", "refused"] | None = None
    error: str | None = None  # the system failed (budget, empty or unparseable reply)
    rewritten_query: str | None = None  # the retrieval query, when the question was rewritten
    rewrite_error: str | None = None  # the rewrite failed; retrieval used the question as is
    cached_calls: int = 0  # of llm_calls, replayed from cache: latency and cost are not real
    degraded: bool = False  # the agent showed claim cards instead of a written answer


@dataclass(frozen=True)
class ClaimMeta:
    arxiv_id: str
    topic: str | None
    stance: str | None


@dataclass(frozen=True)
class JudgeOutcome:
    score: float | None  # None: excluded
    excluded: str | None = None  # why: judge_failed, judge_is_generator, ...
    judge_model: str | None = None


class ItemScore(BaseModel):
    item_id: str
    slice: Slice
    hit_at_5: bool | None
    citation_precision: float | None
    citation_recall: float | None
    correct_refusal: bool | None  # unanswerable items only
    false_answer: bool | None  # unanswerable items only
    false_refusal: bool | None  # answerable items only
    is_conflicted: bool
    cites_both_sides: bool | None  # conflict items only
    conflict_surfaced: bool | None  # conflict items only
    conflict_false_alarm: bool | None  # non-conflict items only
    correctness: float | None
    excluded: str | None
    latency_s: float
    llm_calls: int
    list_cost_usd: float
    priced: bool


def validate_dataset(items: Sequence[GoldItem], *, frozen_counts: bool = True) -> list[str]:
    """Problems with a dataset; empty means valid. ``frozen_counts`` enforces the 40-item mix."""
    problems: list[str] = []
    ids = [i.id for i in items]
    problems += [f"duplicate id {d}" for d in sorted({i for i in ids if ids.count(i) > 1})]
    if frozen_counts:
        for s, want in GOLD_SLICE_COUNTS.items():
            got = sum(1 for i in items if i.slice == s)
            if got != want:
                problems.append(f"slice {s}: {got} items, expected {want}")
        smoke = [i for i in items if i.smoke]
        for s, least in SMOKE_MIN_PER_SLICE.items():
            got = sum(1 for i in smoke if i.slice == s)
            if got < least:
                problems.append(f"smoke slice has {got} {s} items, needs >= {least}")
    return problems


def is_conflicted(
    cited: Iterable[str],
    meta: Mapping[str, ClaimMeta],
    positions: Mapping[str, tuple[str, str]],
) -> bool:
    """True when the cited claims include papers holding *both* positions on some topic."""
    seen: dict[str, set[str]] = {}
    for h in cited:
        m = meta.get(h)
        if m is None or m.topic is None or m.stance is None:
            continue
        if m.stance in positions.get(m.topic, ()):
            seen.setdefault(m.topic, set()).add(m.stance)
    return any(len(stances) == 2 for stances in seen.values())


def _cites_both_sides(item: GoldItem, cited: Iterable[str], meta: Mapping[str, ClaimMeta]) -> bool:
    stances = {meta[h].stance for h in cited if h in meta and meta[h].topic == item.topic}
    return set(item.sides) <= stances


def score_item(
    item: GoldItem,
    answer: SystemAnswer,
    *,
    latency_s: float,
    meta: Mapping[str, ClaimMeta],
    positions: Mapping[str, tuple[str, str]],
    judge: JudgeOutcome,
) -> ItemScore:
    gold = item.gold_set()
    cited = set(answer.cited)
    hit = any(h in gold for h in answer.retrieved[:HIT_K]) if item.answerable else None
    precision = len(cited & gold) / len(cited) if cited and item.answerable else None
    recall = len(cited & gold) / len(gold) if gold and not answer.refused else None
    if item.answerable and answer.refused:
        recall = 0.0
    conflicted = is_conflicted(answer.cited, meta, positions)
    both = _cites_both_sides(item, answer.cited, meta) if item.slice == "conflict" else None
    return ItemScore(
        item_id=item.id,
        slice=item.slice,
        hit_at_5=hit,
        citation_precision=precision,
        citation_recall=recall,
        correct_refusal=answer.refused if not item.answerable else None,
        false_answer=(not answer.refused) if not item.answerable else None,
        false_refusal=answer.refused if item.answerable else None,
        is_conflicted=conflicted,
        cites_both_sides=both,
        conflict_surfaced=(both and conflicted) if both is not None else None,
        conflict_false_alarm=conflicted if item.slice != "conflict" else None,
        correctness=judge.score,
        excluded=judge.excluded,
        latency_s=latency_s,
        llm_calls=answer.llm_calls,
        list_cost_usd=answer.list_cost_usd,
        priced=answer.priced,
    )


def deterministic_correctness(item: GoldItem, answer: SystemAnswer) -> float | None:
    """Correctness that needs no judge: refusals. None means the judge must score it."""
    if not item.answerable:
        return 1.0 if answer.refused else 0.0
    if answer.refused:
        return 0.0
    return None


def _rate(values: Iterable[bool | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def _avg(values: Iterable[float | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return mean(vals) if vals else None


def _pct(values: Sequence[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, round(q * (len(ordered) - 1))))]


def summarize(scores: Sequence[ItemScore]) -> dict[str, float | int | None]:
    """One row of the results table. Excluded items count in ``excluded`` and nowhere else."""
    kept = [s for s in scores if s.excluded is None]
    latencies = [s.latency_s for s in scores]
    return {
        "items": len(scores),
        "excluded": len(scores) - len(kept),
        "hit_at_5": _rate(s.hit_at_5 for s in kept),
        "citation_precision": _avg(s.citation_precision for s in kept),
        "citation_recall": _avg(s.citation_recall for s in kept),
        "correctness": _avg(s.correctness for s in kept),
        "correct_refusal_rate": _rate(s.correct_refusal for s in kept),
        "false_answer_rate": _rate(s.false_answer for s in kept),
        "false_refusal_rate": _rate(s.false_refusal for s in kept),
        "cites_both_sides": _rate(s.cites_both_sides for s in kept),
        "conflict_surfaced": _rate(s.conflict_surfaced for s in kept),
        "conflict_false_alarm_rate": _rate(s.conflict_false_alarm for s in kept),
        "latency_p50_s": _pct(latencies, 0.5),
        "latency_p95_s": _pct(latencies, 0.95),
        "llm_calls_per_query": _avg(float(s.llm_calls) for s in scores),
        "list_cost_per_query_usd": (
            _avg(s.list_cost_usd for s in scores) if all(s.priced for s in scores) else None
        ),
    }


def summarize_by_slice(scores: Sequence[ItemScore]) -> dict[str, dict[str, float | int | None]]:
    out = {"overall": summarize(scores)}
    for s in SLICES:
        part = [x for x in scores if x.slice == s]
        if part:
            out[s] = summarize(part)
    return out


def check_judge_score(score: float) -> float:
    if score not in JUDGE_SCORES:
        raise ValueError(f"judge score must be one of {JUDGE_SCORES}, got {score}")
    return score


class JudgeVerdict(BaseModel):
    """The judge's structured reply."""

    score: float
    rationale: str = Field(min_length=1)

    @field_validator("score")
    @classmethod
    def _allowed(cls, v: float) -> float:
        return check_judge_score(v)
