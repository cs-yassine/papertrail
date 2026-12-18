"""Dev paraphrase drafting: seed selection keeps the frozen gold set out, and the call uses the
dev prompt through the same guarded path as gold drafts.

What these do not catch: whether the drafts are good paraphrases. That is the owner's review of
docs/reviews/dev_paraphrase_drafts.md, helped by ``longest_shared_run``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from langchain_core.messages import SystemMessage

from papertrail.evals.dev_draft import (
    DEV_DRAFT_PROMPT,
    DEV_DRAFT_PROMPT_VERSION,
    gold_exclusions,
    longest_shared_run,
    pick_dev_paraphrase,
)
from papertrail.evals.gold_draft import Seed, SeedClaim, draft_all
from tests.unit.llm.fakes import SMALL, FakeTransport, make_runtime, roomy_budget
from tests.unit.test_gold_draft import _draft, claim

NONE: frozenset[str] = frozenset()


def test_gold_exclusions_take_every_gold_claim_and_only_paraphrase_papers() -> None:
    items: list[dict[str, Any]] = [
        {"slice": "direct", "gold_claims": ["d1"]},
        {"slice": "paraphrase", "gold_claims": ["p1", "p2"]},
        {"slice": "unanswerable", "gold_claims": []},
        {"slice": "conflict", "sides": {"a": ["s1"], "b": ["s2"]}},
    ]
    paper_of = {"d1": "paperD", "p1": "paperP", "p2": "paperP"}
    hashes, papers = gold_exclusions(items, paper_of)
    assert hashes == {"d1", "p1", "p2", "s1", "s2"}  # conflict sides are gold claims too
    assert papers == {"paperP"}  # a direct item's paper stays eligible


def test_seeds_skip_gold_claims_gold_paraphrase_papers_and_method_claims() -> None:
    claims = [
        claim("gold", "p1"),
        claim("ok1", "p1"),
        claim("x", "pp"),  # paper of a gold paraphrase claim
        claim("m", "p2", kind="method"),
        claim("ok2", "p3"),
    ]
    seeds = pick_dev_paraphrase(
        claims,
        per_topic=10,
        rng_seed=0,
        exclude_hashes=frozenset({"gold"}),
        exclude_papers=frozenset({"pp"}),
    )
    picked = sorted(s.claims[0].content_hash for s in seeds)
    assert picked == ["ok1", "ok2"]
    assert all(s.slice == "paraphrase_dev" and len(s.claims) == 1 for s in seeds)


def test_seeds_are_one_per_paper_capped_per_topic_and_reproducible() -> None:
    claims = [claim(f"a{i}", f"p{i % 6}") for i in range(18)]
    claims += [claim(f"b{i}", f"q{i}", topic="t2") for i in range(2)]

    def pick(cs: list[SeedClaim]) -> list[Seed]:
        return pick_dev_paraphrase(
            cs, per_topic=4, rng_seed=3, exclude_hashes=NONE, exclude_papers=NONE
        )

    one, two = pick(claims), pick(list(reversed(claims)))
    assert [s.draft_id for s in one] == [s.draft_id for s in two]
    t1 = [s.claims[0].arxiv_id for s in one if s.topic == "t1"]
    assert len(t1) == 4 and len(set(t1)) == 4
    assert len([s for s in one if s.topic == "t2"]) == 2


def test_longest_shared_run_counts_consecutive_copied_words() -> None:
    claim_text = "Self-consistency boosts accuracy on arithmetic reasoning tasks."
    assert longest_shared_run("Does asking several times help with maths?", claim_text) == 0
    assert longest_shared_run("Does it help on arithmetic reasoning tasks?", claim_text) == 4
    assert longest_shared_run("", claim_text) == 0


async def test_dev_drafts_use_the_dev_prompt_and_record_its_version(tmp_path: Path) -> None:
    seeds = pick_dev_paraphrase(
        [claim("a", "p1")], per_topic=1, rng_seed=0, exclude_hashes=NONE, exclude_papers=NONE
    )
    transport = FakeTransport({SMALL: [_draft("How often does X happen?")]})
    runtime, calls, _ = make_runtime(tmp_path, transport)
    run = await draft_all(
        seeds,
        runtime,
        calls,
        roomy_budget(),
        prompt=DEV_DRAFT_PROMPT,
        prompt_version=DEV_DRAFT_PROMPT_VERSION,
    )
    (row,) = run.rows
    assert row.status == "drafted" and row.prompt_version == DEV_DRAFT_PROMPT_VERSION
    assert row.slice == "paraphrase_dev" and row.drafted_by == [SMALL]
    ((_, messages),) = transport.calls
    system = "\n".join(str(m.content) for m in messages if isinstance(m, SystemMessage))
    assert "non-specialist" in system  # the dev prompt, not the gold one
