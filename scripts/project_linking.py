"""The linking-cost checkpoint: project, apply the pre-agreed levers, print the decision.

    uv run python -m scripts.project_linking            # zero LLM calls; needs --tokens-per-call
    uv run python -m scripts.project_linking --sample   # + LINK_SAMPLE_SIZE live adjudications

Inputs, all measured (docs/plan-p0-p3.md, "Linking-cost levers"):
- **claims per paper:** active claims over papers, from the graph.
- **anchors with >= 1 candidate:** the candidate rule run over every active claim, at each
  (k, min_sim) a lever tries. No LLM; each claim's neighbours are read once and re-filtered.
- **tokens per call:** ``--sample`` runs LINK_SAMPLE_SIZE real adjudications on seeded random
  anchors. They are recorded in the ledger like any other link call, so they are not wasted.
  ``--tokens-per-call`` reuses an earlier sample's measured value, so a re-run costs nothing.
- **daily buckets:** MODEL_SMALL and MODEL_FALLBACK, each at the configured RPD/TPD (console
  readings in docs/costs.md). The router falls back on quota exhaustion, so both are usable.

It writes nothing to config. The decision, and any lever that fired, go to docs/costs.md and
ADR-0011 by hand before the real link.
"""

from __future__ import annotations

import argparse
import asyncio
import random
import statistics

from neo4j import AsyncGraphDatabase

from papertrail.config import Settings, get_settings
from papertrail.domain.projection import (
    LeverPolicy,
    LeverState,
    LinkingInputs,
    LinkingProjection,
    ProviderQuota,
    apply_levers,
    project_linking,
)
from papertrail.domain.relations import canonical_pair
from papertrail.domain.tasks import Task
from papertrail.ingestion.candidates import CandidateStore, LinkClaim, Neighbour, select_candidates
from papertrail.ingestion.pair_ledger import PairLedger
from papertrail.llm.router import model_for
from scripts.link import llm_adjudicator

_PAPERS = "MATCH (p:Paper)-[:HAS_CLAIM]->(:Claim {status: 'active'}) RETURN count(DISTINCT p)"


def quotas(s: Settings) -> tuple[ProviderQuota, ...]:
    names = {model_for(Task.ADJUDICATE, s), s.model_fallback}
    return tuple(
        ProviderQuota(name=n, tpd=s.ratelimit_tpd, rpd=s.ratelimit_rpd) for n in sorted(names)
    )


def frac_with_candidates(
    neighbours: dict[str, tuple[LinkClaim, list[Neighbour]]], k: int, min_sim: float
) -> float:
    if not neighbours:
        return 0.0
    hits = sum(
        bool(select_candidates(a, ns, k=k, min_sim=min_sim, ledgered=()))
        for a, ns in neighbours.values()
    )
    return hits / len(neighbours)


async def measure_tokens(
    s: Settings,
    store: CandidateStore,
    ledger: PairLedger,
    neighbours: dict[str, tuple[LinkClaim, list[Neighbour]]],
) -> float:
    adjudicate = llm_adjudicator(s)
    done = await ledger.done_pairs()
    eligible = []
    for anchor, ns in neighbours.values():
        top = select_candidates(
            anchor, ns, k=s.link_candidates_k, min_sim=s.link_min_sim, ledgered=()
        )
        todo = [
            c for c in top if canonical_pair(anchor.content_hash, c.claim.content_hash) not in done
        ]
        if todo:
            eligible.append((anchor, todo))
    sample = random.Random(s.link_sample_seed).sample(
        eligible, min(s.link_sample_size, len(eligible))
    )
    per_anchor: list[int] = []
    for anchor, todo in sample:
        result = await adjudicate(anchor, todo)
        await ledger.record(result.records)
        per_anchor.append(sum(c.usage.input_tokens + c.usage.output_tokens for c in result.calls))
        failed = sum(r.status != "adjudicated" for r in result.records)
        print(
            f"  sample {anchor.content_hash[:10]}: {len(todo)} candidates, "
            f"{per_anchor[-1]} tokens, {len(result.calls)} calls, {failed} failed pairs"
        )
    if not per_anchor:
        raise SystemExit("no anchor with candidates to sample")
    print(
        f"  sampled {len(per_anchor)} anchors: tokens per anchor call mean "
        f"{statistics.mean(per_anchor):.0f}, max {max(per_anchor)}"
    )
    return statistics.mean(per_anchor)


def show(label: str, state: LeverState, p: LinkingProjection) -> None:
    print(
        f"  {label:<8} k={state.candidates_k} min_sim={state.min_sim:.3f} "
        f"papers={state.target_papers}: {p.calls} calls, {p.tokens} tokens, "
        f"{p.days_token_bound:.2f} d (tokens) / {p.days_request_bound:.2f} d (requests) "
        f"-> {p.days:.2f} d, {p.binding}-bound"
    )


async def run(sample: bool, tokens_per_call: float | None) -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        store, ledger = (
            CandidateStore(driver, s.neo4j_database),
            PairLedger(driver, s.neo4j_database),
        )
        anchors = await store.active_anchors()
        fetch_n = s.link_candidates_k * s.link_overfetch
        neighbours = {
            a.content_hash: (a, await store.neighbours(a.content_hash, fetch_n)) for a in anchors
        }
        async with driver.session(database=s.neo4j_database) as session:
            papers = (await (await session.run(_PAPERS)).single(strict=True))[0]
        claims_per_paper = len(anchors) / papers if papers else 0.0
        print(
            f"Graph: {papers} papers, {len(anchors)} active claims, "
            f"{claims_per_paper:.2f} per paper"
        )

        if sample and not s.link_claim_relations:
            # ADR-0017: --sample makes live adjudications and writes typed edges.
            print("--sample refused: claim relations are OFF (LINK_CLAIM_RELATIONS, ADR-0017).")
            return
        if sample:
            tpc = await measure_tokens(s, store, ledger, neighbours)
        elif tokens_per_call is not None:
            tpc = tokens_per_call
        else:
            raise SystemExit("pass --sample (live) or --tokens-per-call from an earlier sample")

        def project(state: LeverState) -> LinkingProjection:
            ratio = s.link_l1_token_ratio if state.candidates_k == s.link_l1_candidates_k else 1.0
            return project_linking(
                LinkingInputs(
                    claims_per_paper=claims_per_paper,
                    target_papers=state.target_papers,
                    frac_with_candidates=frac_with_candidates(
                        neighbours, state.candidates_k, state.min_sim
                    ),
                    frac_floor=s.link_frac_floor,
                    tokens_per_call=tpc * ratio,
                    quotas=quotas(s),
                    utilisation=s.link_quota_utilisation,
                )
            )

        start = LeverState(
            candidates_k=s.link_candidates_k,
            min_sim=s.link_min_sim,
            target_papers=s.corpus_target_papers,
        )
        measured = frac_with_candidates(neighbours, start.candidates_k, start.min_sim)
        print(
            f"Anchors with >= 1 candidate at k={start.candidates_k}, min_sim={start.min_sim}: "
            f"{measured:.1%} (floor {s.link_frac_floor:.0%})"
        )
        print(
            f"Tokens per anchor call: {tpc:.0f}; buckets: {[q.name for q in quotas(s)]} at "
            f"{s.ratelimit_tpd} TPD / {s.ratelimit_rpd} RPD each, "
            f"utilisation {s.link_quota_utilisation}"
        )
        policy = LeverPolicy(
            max_days=s.link_max_projected_days,
            l1_candidates_k=s.link_l1_candidates_k,
            min_sim_step=s.link_min_sim_step,
            min_sim_ceiling=s.link_min_sim_ceiling,
            l3_target_papers=s.link_l3_corpus,
        )
        decision = apply_levers(start, policy, project)
        print(f"\nTrigger: projected days > {policy.max_days}")
        show("initial", start, decision.initial)
        for step in decision.steps:
            show(step.lever, step.state, step.projection)
        print(f"\nOutcome: {decision.outcome}; levers fired: {decision.fired or 'none'}")
        f = decision.final_state
        print(
            f"Final: LINK_CANDIDATES_K={f.candidates_k} LINK_MIN_SIM={f.min_sim} "
            f"target papers={f.target_papers}"
        )
        if decision.outcome == "ask":
            print("Still over the trigger after L3: stop and ask the owner (no fourth lever).")
    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sample", action="store_true", help="measure tokens/call live")
    parser.add_argument("--tokens-per-call", type=float, default=None)
    args = parser.parse_args()
    asyncio.run(run(args.sample, args.tokens_per_call))


if __name__ == "__main__":
    main()
