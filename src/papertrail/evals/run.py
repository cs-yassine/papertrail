"""Run one system over the gold set and write a results file: `make eval-smoke` / `eval-full`.

    uv run python -m papertrail.evals.run --system stub --label smoke-stub --slice smoke

- The results file records the dataset's sha256, the exact judge model ID and prompt version,
  every generator model seen, and per-item scores, so every reported number has a source.
- A judge failure excludes that item and is counted. If the judge model ever served a
  generator call for the item, the item is excluded as ``judge_is_generator``.
- A quota stop aborts the run and writes no results file: a partial run is not a result. A full
  run keeps each finished item in ``var/evals/<label>.partial.jsonl``, so re-running the same
  command resumes with the latencies and costs really measured, instead of replaying the
  response cache (which made the v05.1 row's latency and cost unusable). Any change to the code,
  the dataset or the settings makes that file stale, and the run refuses it.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hashlib
import io
import json
import subprocess
import sys
import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from neo4j import READ_ACCESS, AsyncDriver, AsyncGraphDatabase

from papertrail import catalog
from papertrail.agent.answerer import agent_config, build_agent
from papertrail.agent.nodes.deps import AgentDeps
from papertrail.answer.answerers import BaselineAnswerer, V05Answerer, answer_budget
from papertrail.config import Settings, get_settings
from papertrail.domain.budget import Budget
from papertrail.domain.evals import (
    ClaimMeta,
    GoldItem,
    ItemScore,
    JudgeOutcome,
    SystemAnswer,
    deterministic_correctness,
    score_item,
    summarize_by_slice,
    validate_dataset,
)
from papertrail.domain.failures import QuotaExhaustedError
from papertrail.evals.judge import JUDGE_PROMPT_VERSION, judge_answer, judge_budget
from papertrail.evals.systems import StubSystem, System
from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
from papertrail.llm.client import LLMRuntime
from papertrail.llm.router import default_runtime
from papertrail.observability.tracing import OFF, Tracing, tracing_from_settings
from papertrail.retrieval.hybrid import retriever_from_settings
from papertrail.retrieval.rewrite import REWRITE_PROMPT_VERSION

MetaLookup = Callable[[Sequence[str]], Awaitable[Mapping[str, ClaimMeta]]]
Judge = Callable[[GoldItem, str], Awaitable[JudgeOutcome]]

_META = """
MATCH (p:Paper)-[:HAS_CLAIM]->(c:Claim) WHERE c.content_hash IN $hashes
RETURN c.content_hash AS h, p.arxiv_id AS arxiv_id, p.topic AS topic, p.stance AS stance
"""


def load_dataset(path: Path) -> list[GoldItem]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [GoldItem.model_validate_json(line) for line in lines if line.strip()]


async def graph_meta(
    driver: AsyncDriver, database: str, hashes: Sequence[str]
) -> dict[str, ClaimMeta]:
    async with driver.session(database=database, default_access_mode=READ_ACCESS) as session:
        result = await session.run(_META, hashes=list(hashes))
        return {r["h"]: ClaimMeta(r["arxiv_id"], r["topic"], r["stance"]) async for r in result}


class Progress:
    """Finished items of one full run, one JSON line each, under a key naming the exact run."""

    def __init__(self, path: Path, key: str) -> None:
        self.path = path
        self.done: dict[str, tuple[ItemScore, SystemAnswer]] = {}
        if path.exists():
            head, *lines = path.read_text(encoding="utf-8").splitlines()
            if json.loads(head) != {"key": key}:
                raise SystemExit(
                    f"{path} is from a run with other code, data or settings. "
                    "Move it away to start a new run."
                )
            for line in lines:
                row = json.loads(line)
                score = ItemScore.model_validate(row["score"])
                self.done[score.item_id] = (score, SystemAnswer.model_validate(row["answer"]))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"key": key}) + "\n", encoding="utf-8")

    def add(self, score: ItemScore, answer: SystemAnswer) -> None:
        row = {"score": score.model_dump(mode="json"), "answer": answer.model_dump(mode="json")}
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.done[score.item_id] = (score, answer)


def quota_stop_message(exc: QuotaExhaustedError, progress: Progress | None, total: int) -> str:
    """What a quota stop means for this run: what is saved, and how to carry on."""
    if progress is None:
        return f"{exc}\nNothing saved: a smoke run starts over."
    return (
        f"{exc}\n{len(progress.done)} of {total} items saved in {progress.path.as_posix()}. "
        "No results file yet.\nResume: run the same command again, with the same code and settings."
    )


async def evaluate(
    items: Sequence[GoldItem],
    system: System,
    *,
    judge: Judge,
    judge_model: str,
    meta_lookup: MetaLookup,
    positions: Mapping[str, tuple[str, str]],
    progress: Progress | None = None,
    tracing: Tracing = OFF,
) -> list[tuple[ItemScore, SystemAnswer]]:
    """Answer, judge and score each item, in dataset order (sequential: free-tier TPM)."""
    out: list[tuple[ItemScore, SystemAnswer]] = []
    for item in items:
        if progress is not None and item.id in progress.done:
            out.append(progress.done[item.id])
            continue
        with tracing.question(
            item.question, request_id=item.id, system=system.name, source="eval"
        ) as trace:
            t0 = time.perf_counter()
            answer = await system.answer(item.question)
            latency = time.perf_counter() - t0
            facts = {
                "confidence": answer.confidence,
                "degraded": answer.degraded,
                "llm_calls": answer.llm_calls,
                "citations": len(answer.cited),
                "error": answer.error,
            }
            trace.finish(answer.answer, facts)
        fixed = deterministic_correctness(item, answer)
        if answer.error is not None:
            outcome = JudgeOutcome(None, excluded=f"system_failed: {answer.error}")
        elif judge_model in answer.served_by:
            outcome = JudgeOutcome(None, excluded="judge_is_generator")
        elif fixed is not None:
            outcome = JudgeOutcome(fixed)
        else:
            outcome = await judge(item, answer.answer)
        meta = await meta_lookup(answer.cited)
        score = score_item(
            item, answer, latency_s=latency, meta=meta, positions=positions, judge=outcome
        )
        out.append((score, answer))
        if progress is not None:
            progress.add(score, answer)
    return out


REPO_ROOT = Path(__file__).resolve().parents[3]


def git_commit(repo: Path = REPO_ROOT) -> str | None:
    """The checked-out commit of ``repo``, or None with git's own error printed to stderr.

    It runs from the repository root, not the process's working directory. A failure is
    reported, never silently recorded as null: the v05-retrieval row (2026-12-18) has
    ``git_commit: null`` because the old lookup discarded git's error, so the cause is unknown.
    """
    try:
        done = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True, cwd=repo
        )
    except subprocess.CalledProcessError as exc:
        print(f"warning: git_commit not recorded: {exc.stderr.strip()}", file=sys.stderr)
        return None
    except OSError as exc:
        print(f"warning: git_commit not recorded: {exc}", file=sys.stderr)
        return None
    return done.stdout.strip()


def run_key(dataset: Path, commit: str | None, config: Mapping[str, object]) -> str:
    """Identifies what a run measures, uncommitted changes to tracked files included."""
    diff = subprocess.run(["git", "diff", "HEAD"], capture_output=True, cwd=REPO_ROOT).stdout
    parts = [dataset.read_bytes(), diff, json.dumps([commit, config], sort_keys=True).encode()]
    return hashlib.sha256(b"\0".join(hashlib.sha256(p).digest() for p in parts)).hexdigest()


def results_document(
    *,
    label: str,
    system: str,
    slice_name: str,
    dataset: Path,
    judge_model: str,
    rows: Sequence[tuple[ItemScore, SystemAnswer]],
    prompt_version: str = "none",
    commit: str | None = None,
    retrieval: Mapping[str, int | str] | None = None,
    agent: Mapping[str, int | float | str | bool] | None = None,
) -> dict[str, Any]:
    scores = [s for s, _ in rows]
    return {
        "label": label,
        "system": system,
        "slice": slice_name,
        "dataset": str(dataset.as_posix()),
        "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "judge_model": judge_model,
        "judge_prompt_version": JUDGE_PROMPT_VERSION,
        "system_prompt_version": prompt_version,
        "generator_models": sorted({m for _, a in rows for m in a.served_by}),
        "git_commit": commit,
        "retrieval": dict(retrieval) if retrieval is not None else None,
        "agent": dict(agent) if agent is not None else None,
        "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "cost_note": "list-price equivalent; real spend on free tiers is $0",
        "summary": summarize_by_slice(scores),
        # Items with a replayed call: their latency and cost are not measurements.
        "items_with_cached_calls": sum(1 for _, a in rows if a.cached_calls),
        "degraded_answers": sum(1 for _, a in rows if a.degraded and a.error is None),
        "system_failures": sum(1 for _, a in rows if a.error is not None),
        "items": [
            {
                **s.model_dump(),
                "answer": a.answer,
                "cited": list(a.cited),
                "confidence": a.confidence,
                "error": a.error,
                "degraded": a.degraded,
                "cached_calls": a.cached_calls,
                "rewritten_query": a.rewritten_query,
                "rewrite_error": a.rewrite_error,
            }
            for s, a in rows
        ],
    }


def eval_runtime(base: LLMRuntime, tracing: Tracing = OFF) -> tuple[LLMRuntime, ListRecorder]:
    calls = ListRecorder()
    recorder = TeeRecorder((LoggingRecorder(), calls, tracing))
    return dataclasses.replace(base, recorder=recorder), calls


SYSTEMS = ("stub", "baseline", "v05", "agent")


def retrieval_config(system: str, s: Settings) -> dict[str, int | str]:
    """The retrieval settings a row ran with: provenance, not memory (ADR-0020)."""
    if system == "baseline":
        return {"vector_k": s.baseline_k}
    return {
        "leg_k": s.retrieval_leg_k,
        "direct_max": s.retrieval_direct_max,
        "rrf_k": s.rrf_k,
        "concept_max": s.retrieval_concept_max,
        "stance_max": s.retrieval_stance_max,
        "max_docs": s.retrieval_max_docs,
        "rewrite": s.retrieval_rewrite,
        "rewrite_prompt_version": REWRITE_PROMPT_VERSION
        if s.retrieval_rewrite != "off"
        else "none",
    }


def build_system(
    name: str, s: Settings, driver: AsyncDriver, runtime: LLMRuntime, calls: ListRecorder
) -> System:
    """The system under test. Answerers share the eval runtime, so ``served_by`` is checked."""
    if name not in SYSTEMS:
        raise SystemExit(f"unknown system {name!r}; choose from {', '.join(SYSTEMS)}")
    retriever = retriever_from_settings(s, driver, runtime)
    if name == "stub":
        return StubSystem(retriever)
    if name == "agent":
        deps = AgentDeps(runtime, retriever, catalog.load_topics(s.topics_path))
        return build_agent(s, deps, calls, strict=True)
    budget = answer_budget(
        s.answer_max_input_tokens,
        s.answer_max_output_tokens,
        s.answer_max_llm_calls,
        s.answer_max_cost_usd,
    )
    if name == "baseline":
        # Same store and embedder as the hybrid retriever; only its vector leg is used.
        return BaselineAnswerer(
            retriever.store,
            retriever.embed,
            s.baseline_k,
            runtime=runtime,
            calls=calls,
            budget=budget,
        )
    return V05Answerer(
        retriever, catalog.load_topics(s.topics_path), runtime=runtime, calls=calls, budget=budget
    )


async def main(args: argparse.Namespace, s: Settings) -> Path:
    items = load_dataset(args.dataset)
    problems = validate_dataset(items, frozen_counts=not args.dev)
    if problems:
        raise SystemExit("dataset invalid:\n  " + "\n  ".join(problems))
    if args.slice == "smoke":
        items = [i for i in items if i.smoke]
    commit = git_commit()  # at the start, so a failed lookup shows before the run, not after
    tracing = tracing_from_settings(s)
    runtime, calls = eval_runtime(default_runtime(), tracing)
    budget: Budget = judge_budget(
        s.eval_judge_max_input_tokens,
        s.eval_judge_max_output_tokens,
        s.eval_judge_max_llm_calls,
        s.eval_judge_max_cost_usd,
    )
    topics = catalog.load_topics(s.topics_path)
    retrieval = retrieval_config(args.system, s)
    agent = agent_config(s) if args.system == "agent" else None
    progress = None
    if args.slice == "full":
        models = [s.model_large, s.model_small, s.model_judge]
        key = run_key(args.dataset, commit, {"r": retrieval, "a": agent, "m": models})
        progress = Progress(s.eval_progress_dir / f"{args.label}.partial.jsonl", key)
        if progress.done:
            print(f"resuming: {len(progress.done)} of {len(items)} items already done")
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        system = build_system(args.system, s, driver, runtime, calls)
        rows = await evaluate(
            items,
            system,
            judge=lambda item, ans: judge_answer(
                item, ans, runtime=runtime, calls=calls, budget=budget
            ),
            judge_model=s.model_judge,
            meta_lookup=lambda hs: graph_meta(driver, s.neo4j_database, hs),
            positions={t: d.positions for t, d in topics.items()},
            progress=progress,
            tracing=tracing,
        )
    except QuotaExhaustedError as exc:
        # Expected on a free tier. Exits non-zero: a partial run is not a result.
        raise SystemExit(quota_stop_message(exc, progress, len(items))) from exc
    finally:
        await driver.close()
        tracing.close()
    doc = results_document(
        label=args.label,
        system=system.name,
        slice_name=args.slice,
        dataset=args.dataset,
        judge_model=s.model_judge,
        rows=rows,
        prompt_version=system.prompt_version,
        commit=commit,
        retrieval=retrieval,
        agent=agent,
    )
    out = args.out or s.eval_results_dir / f"{args.label}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if progress is not None:
        progress.path.unlink()  # every item is in the results file now
    return out


def cli() -> None:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    s = get_settings()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--system", choices=SYSTEMS, default="stub")
    p.add_argument("--label", required=True)
    p.add_argument("--slice", choices=("smoke", "full"), default="smoke")
    p.add_argument("--dataset", type=Path, default=s.eval_dataset_path)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--dev", action="store_true", help="skip the 40-item mix check (dev fixture)")
    out = asyncio.run(main(p.parse_args(), s))
    print(f"wrote {out}")


if __name__ == "__main__":
    cli()
