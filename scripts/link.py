"""Link the local graph: concepts, then SUPPORTS/CONTRADICTS/DISPUTES (`make link`).

Claim-to-claim relations are OFF by default (ADR-0017): the adjudicator did not reach the
owner's agreement bar, so a plain run writes concepts only and makes no LLM call. Setting
LINK_CLAIM_RELATIONS=true turns the relation pass back on deliberately.

    uv run python -m scripts.link                # concepts (+ relations if enabled)
    uv run python -m scripts.link --limit 20     # at most 20 adjudication calls
    uv run python -m scripts.link --dry-run      # candidates only: no LLM call, no write

Every run recomputes candidates for every active claim, and the ledger skips pairs already
done. So re-running is how linking resumes after a quota stop, and a re-run over an unchanged
graph makes no call and writes nothing. Live adjudications go through Groq (free tier) and are
cached.

Every number printed comes from this run or from the graph after it.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
from collections import Counter
from dataclasses import replace

from neo4j import AsyncDriver, AsyncGraphDatabase

from papertrail.config import Settings, get_settings
from papertrail.domain.budget import Budget
from papertrail.domain.relations import DISAGREEMENTS
from papertrail.domain.tasks import Task
from papertrail.ingestion.candidates import CandidateStore
from papertrail.ingestion.concept_linker import link_concepts
from papertrail.ingestion.pair_ledger import PairLedger
from papertrail.ingestion.relation_linker import (
    LinkReport,
    LinkSettings,
    LLMAdjudicator,
    link_relations,
    over_failure_rate,
)
from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
from papertrail.llm.router import default_runtime, model_for
from papertrail.retrieval.relations import active_relations


def call_budget(s: Settings) -> Budget:
    return Budget(
        max_input_tokens=s.link_call_max_input_tokens,
        max_output_tokens=s.link_call_max_output_tokens,
        max_llm_calls=s.link_call_max_llm_calls,
        max_cost_usd=s.link_call_max_cost_usd,
    )


def link_settings(
    s: Settings, *, k: int | None = None, min_sim: float | None = None
) -> LinkSettings:
    return LinkSettings(
        candidates_k=k if k is not None else s.link_candidates_k,
        min_sim=min_sim if min_sim is not None else s.link_min_sim,
        overfetch=s.link_overfetch,
        max_failure_rate=s.link_max_failure_rate,
        failure_check_after=s.link_failure_check_after,
    )


def llm_adjudicator(s: Settings) -> LLMAdjudicator:
    calls_log = ListRecorder()
    runtime = replace(default_runtime(), recorder=TeeRecorder((LoggingRecorder(), calls_log)))
    return LLMAdjudicator(runtime, calls_log, call_budget(s))


def topic_of(row: dict[str, object]) -> str:
    lo, hi = str(row["lo_topic"]), str(row["hi_topic"])
    return lo if lo == hi else " x ".join(sorted((lo, hi)))


async def print_graph_relations(driver: AsyncDriver, database: str) -> None:
    rows = await active_relations(driver, database)
    by = Counter((str(r["relation"]), topic_of(r)) for r in rows)
    print("\nLive typed edges in the graph (both claims active):")
    for relation in ("CONTRADICTS", "DISPUTES", "SUPPORTS"):
        total = sum(n for (rel, _), n in by.items() if rel == relation)
        print(f"  {relation}: {total}")
        for (rel, topic), n in sorted(by.items()):
            if rel == relation:
                print(f"    {topic}: {n}")
    for relation in ("CONTRADICTS", "DISPUTES"):
        cos = [float(str(r["cosine"])) for r in rows if r["relation"] == relation]
        if cos:
            print(f"  {relation} cosine: min {min(cos):.3f}, median {statistics.median(cos):.3f}")


def print_report(report: LinkReport, s: Settings) -> None:
    print("\nThis run:")
    print(f"  active anchors: {report.anchors}")
    print(f"  anchors with >= 1 candidate: {report.anchors_with_candidates}")
    print(f"  anchors adjudicated: {report.anchors_called}")
    print(f"  anchors left by --limit: {report.anchors_skipped_by_limit}")
    print(f"  pairs recorded: {report.pairs_recorded}")
    print(f"  verdicts: {dict(sorted(report.verdicts.items())) or '-'}")
    rate = report.failure_rate()
    print(f"  failed pairs (retried next run): {report.failed_pairs} ({rate:.1%})")
    if over_failure_rate(report, s.link_max_failure_rate):
        print(f"  FAILURE RATE ABOVE {s.link_max_failure_rate:.0%}: fix before going on")
    live = report.live_calls
    tin = sum(c.usage.input_tokens for c in live)
    tout = sum(c.usage.output_tokens for c in live)
    print(f"  LLM calls: {len(report.calls)} ({len(live)} live), tokens {tin} in / {tout} out")
    print(f"  answered by: {dict(report.answered_by) or '-'}")
    fallback = s.model_fallback
    share = report.answered_share(fallback)
    print(f"  fallback share ({fallback}): {share:.1%}")
    if share > s.link_fallback_warn_share:
        print(
            f"  FALLBACK SHARE ABOVE {s.link_fallback_warn_share:.0%}: verdicts come from two "
            "models; report it"
        )
    for relation in sorted(DISAGREEMENTS):
        summary = report.cosine_summary(relation)
        if summary:
            name = relation.value.upper()
            print(f"  this run's {name} cosine: min {summary[0]:.3f}, median {summary[1]:.3f}")
    if report.candidate_counts:
        print(f"  candidates per anchor: mean {statistics.mean(report.candidate_counts):.2f}")
    if report.quota_stop is not None:
        q = report.quota_stop
        when = (
            f" (local estimate: frees from {q.resets_at:%Y-%m-%d %H:%M} UTC)" if q.resets_at else ""
        )
        print(f"\nQuota exhausted on both ADJUDICATE buckets: {q}{when}. Resume: make link")


async def run(limit: int | None, dry_run: bool) -> None:
    s = get_settings()
    print(f"ADJUDICATE: {model_for(Task.ADJUDICATE, s)} (fallback {s.model_fallback})")
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        if not dry_run:
            concepts = await link_concepts(driver, s.neo4j_database)
            print(
                f"Concepts: {concepts.concepts} nodes, {concepts.about} ABOUT edges from active "
                f"claims (expected {concepts.expected_about})"
            )
        if not (s.link_claim_relations or dry_run):
            print(
                "Claim relations: OFF (LINK_CLAIM_RELATIONS=false, ADR-0017). No adjudication "
                "call made."
            )
            await print_graph_relations(driver, s.neo4j_database)
            return
        report = await link_relations(
            CandidateStore(driver, s.neo4j_database),
            PairLedger(driver, s.neo4j_database),
            llm_adjudicator(s),
            link_settings(s),
            limit=limit,
            dry_run=dry_run,
        )
        print_report(report, s)
        await print_graph_relations(driver, s.neo4j_database)
    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, default=None, help="max adjudication calls")
    parser.add_argument("--dry-run", action="store_true", help="candidates only, no LLM")
    args = parser.parse_args()
    asyncio.run(run(args.limit, args.dry_run))


if __name__ == "__main__":
    main()
