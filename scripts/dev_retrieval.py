"""Sweep retrieval settings on the DEV paraphrase set (`make dev-retrieval`; ADR-0020, ADR-0021).

    uv run python -m scripts.dev_retrieval              # 0 LLM calls: the ADR-0020 grid
    uv run python -m scripts.dev_retrieval --rewrite    # + one REWRITE call per question (20b)

Local embedder + the local graph; the frozen gold set is not read. For each config it runs the
real HybridGraphRetriever over the dev items, the conflict-guard questions and the answerable
items of the wiring fixture, then applies the pre-registered selection rule
(``papertrail.evals.dev_retrieval``). With ``--rewrite``, each question is rewritten once
(``rewrite-v1``, cached) and the grid runs for both modes (replace, add), against the current
config with no rewrite as the reference. Writes ``var/dev_retrieval[_rewrite].json``. Every
number printed comes from this run.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
from dataclasses import replace
from functools import cache
from pathlib import Path

from neo4j import AsyncGraphDatabase

from papertrail import catalog
from papertrail.config import Settings, get_settings
from papertrail.domain.evals import GoldItem
from papertrail.evals.dev_retrieval import (
    GuardOutcome,
    ItemOutcome,
    SweepConfig,
    SweepRow,
    fixture_keeps_gold,
    grid,
    guard_passes,
    outcome,
    select,
)
from papertrail.evals.run import load_dataset
from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
from papertrail.llm.router import default_runtime
from papertrail.retrieval.embedder import local_embedder
from papertrail.retrieval.hybrid import HybridGraphRetriever, RewriteMode
from papertrail.retrieval.rewrite import (
    REWRITE_PROMPT_VERSION,
    RewriteOutcome,
    make_rewriter,
    rewrite_budget,
)
from papertrail.retrieval.store import RetrievalStore


def current(s: Settings) -> SweepConfig:
    return SweepConfig(s.retrieval_leg_k, s.retrieval_direct_max, s.retrieval_max_docs)


def p95(values: list[int]) -> int:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)] if ordered else 0


async def main(use_rewrite: bool) -> None:
    s = get_settings()
    dev = load_dataset(s.dev_paraphrase_path)
    fixture = [i for i in load_dataset(Path("evals/dev_dataset.jsonl")) if i.gold_set()]
    guard = [json.loads(line) for line in s.dev_guard_path.read_text("utf-8").splitlines() if line]
    topics = catalog.load_topics(s.topics_path)
    embedder = local_embedder(s.embedding_model, s.ingest_embed_cache_dir)

    @cache
    def embed(q: str) -> tuple[float, ...]:
        return tuple(embedder.embed([q])[0])

    calls = ListRecorder()
    rewrites: dict[str, RewriteOutcome] = {}
    questions = [i.question for i in dev] + [g["question"] for g in guard]
    questions += [i.question for i in fixture]
    if use_rewrite:
        runtime = replace(default_runtime(), recorder=TeeRecorder((LoggingRecorder(), calls)))
        rewriter = make_rewriter(runtime, rewrite_budget(s), s.rewrite_max_chars)
        for q in questions:  # once each, in order; QuotaExhaustedError stops the script
            rewrites[q] = await rewriter(q)

    async def lookup(q: str) -> RewriteOutcome:
        return rewrites[q]

    now = current(s)
    base = grid(
        s.dev_sweep_leg_k, s.dev_sweep_direct_max, s.dev_sweep_max_docs, s.retrieval_stance_max
    )
    modes: tuple[RewriteMode, ...] = ("replace", "add") if use_rewrite else ("off",)
    configs = sorted({*(replace(c, mode=m) for c in base for m in modes), now})
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    store = RetrievalStore(driver, s.neo4j_database, s.retrieval_overfetch)

    async def score(retr: HybridGraphRetriever, items: list[GoldItem]) -> tuple[ItemOutcome, ...]:
        out = []
        for it in items:
            docs = await retr.ainvoke(it.question)
            out.append(outcome(it.id, it.gold_set(), [d.metadata["content_hash"] for d in docs]))
        return tuple(out)

    async def run(
        cfg: SweepConfig,
    ) -> tuple[tuple[ItemOutcome, ...], list[GuardOutcome], tuple[ItemOutcome, ...]]:
        retr = HybridGraphRetriever(
            store=store,
            embed=lambda q: list(embed(q)),
            topics=topics,
            leg_k=cfg.leg_k,
            direct_max=cfg.direct_max,
            rrf_k=s.rrf_k,
            concept_max=s.retrieval_concept_max,
            stance_max=s.retrieval_stance_max,
            max_docs=cfg.max_docs,
            rewrite=lookup if cfg.mode != "off" else None,
            rewrite_mode=cfg.mode,
        )
        guards = []
        for g in guard:
            docs = await retr.ainvoke(g["question"])
            wanted = frozenset(topics[g["topic"]].positions)
            present = {d.metadata["stance"] for d in docs if d.metadata["topic"] == g["topic"]}
            stance_cards = sum(1 for d in docs if d.metadata["via"] == "stance")
            guards.append(
                GuardOutcome(g["question"], frozenset(present) & wanted, wanted, stance_cards)
            )
        return await score(retr, dev), guards, await score(retr, fixture)

    try:
        ref_items, ref_guard, ref_fixture = await run(now)
        rows: list[SweepRow] = []
        for cfg in configs:
            items, guards, fix = (
                (ref_items, ref_guard, ref_fixture) if cfg == now else await run(cfg)
            )
            rows.append(
                SweepRow(
                    cfg,
                    items,
                    guard_passes(guards, ref_guard),
                    fixture_keeps_gold(fix, ref_fixture),
                )
            )
    finally:
        await driver.close()

    chosen = select(rows, now)
    print(
        f"dev set: {s.dev_paraphrase_path} ({len(dev)} items) · guard: {len(guard)} questions"
        f" · fixture: {len(fixture)} answerable items"
    )
    print(
        f"fixed: rrf_k={s.rrf_k} concept_max={s.retrieval_concept_max} "
        f"stance_max={s.retrieval_stance_max} · reference: {now}"
    )
    if use_rewrite:
        live = [c for c in calls.calls if not c.cached]
        outs = [c.usage.output_tokens for c in calls.calls]
        print(
            f"\nREWRITE ({REWRITE_PROMPT_VERSION}): {len(calls.calls)} calls ({len(live)} live), "
            f"served by {sorted({c.served_by for c in calls.calls})}, "
            f"tokens {sum(c.usage.input_tokens for c in live)} in / "
            f"{sum(c.usage.output_tokens for c in live)} out (live), "
            f"output p95 {p95(outs)} max {max(outs, default=0)} (all calls)"
        )
        failed = {q: o.error for q, o in rewrites.items() if o.error}
        print(f"  failed rewrites: {failed or 'none'}")
        for it in dev:
            print(f"  {it.id}: {rewrites[it.question].query}")
    print(
        f"\n{'mode':>7} {'leg_k':>5} {'direct':>6} {'docs':>4}  {'found':>7} {'mean rank':>9} "
        f"{'cards':>5}  guard fixture"
    )
    for r in rows:
        mark = " <- reference" if r.config == now else ""
        mark += " <- SELECTED" if chosen is not None and r.config == chosen.config else ""
        mr = f"{r.mean_rank:.1f}" if r.mean_rank is not None else "-"
        print(
            f"{r.config.mode:>7} {r.config.leg_k:>5} {r.config.direct_max:>6} "
            f"{r.config.max_docs:>4}  {r.found:>3}/{len(r.items):<3} {mr:>9} {r.mean_cards:>5.1f}  "
            f"{'ok' if r.guard_ok else 'FAIL':>5} {'ok' if r.fixture_ok else 'FAIL':>7}{mark}"
        )
    print("\nguard at the reference config:")
    for g in ref_guard:
        print(f"  {sorted(g.positions_present)} stance cards={g.n_stance} · {g.question}")
    if chosen is None:
        print("\nno config passes the guard and the fixture")
    else:
        bar = s.dev_rewrite_min_found
        verdict = "MET" if use_rewrite and chosen.found >= bar else "NOT MET"
        print(
            f"\nselected {chosen.config}: {chosen.found}/{len(chosen.items)} dev items "
            f"(reference {sum(1 for i in ref_items if i.first_gold_rank)}/{len(ref_items)})"
        )
        if use_rewrite:
            print(f"ADR-0021 adopt bar (>= {bar}/{len(dev)}, guard ok, fixture ok): {verdict}")
        ref = {i.item_id: i.first_gold_rank for i in ref_items}
        for i in chosen.items:
            print(
                f"  {i.item_id}: first gold rank {i.first_gold_rank} (reference {ref[i.item_id]})"
            )
    out = Path("var/dev_retrieval_rewrite.json" if use_rewrite else "var/dev_retrieval.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {
                "reference": vars(now),
                "selected": vars(chosen.config) if chosen else None,
                "rewrites": {q: vars(o) for q, o in rewrites.items()},
                "rows": [
                    {
                        **vars(r.config),
                        "found": r.found,
                        "n": len(r.items),
                        "mean_rank": r.mean_rank,
                        "mean_cards": r.mean_cards,
                        "guard_ok": r.guard_ok,
                        "fixture_ok": r.fixture_ok,
                        "items": [vars(i) for i in r.items],
                    }
                    for r in rows
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\nwrote {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rewrite", action="store_true", help="add the REWRITE modes (20b)")
    asyncio.run(main(parser.parse_args().rewrite))
