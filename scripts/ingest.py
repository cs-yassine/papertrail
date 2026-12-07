"""Ingest the first N manifest papers into the local Neo4j (`make ingest N=30`).

    uv run python scripts/ingest.py --limit 30            # fetch, extract, embed, write
    uv run python scripts/ingest.py --limit 30 --fetch-only  # check parsing, no LLM call

Resumable: re-running skips papers already written at the current prompt version, and every
fetch, LLM reply and embedding is cached, so a second run makes no LLM call and no HTTP
request. On quota exhaustion it stops cleanly, prints how far it got and how to resume, and
exits 0 (a quota stop is expected on the free tier, not an error).

The printed report is what goes into docs/costs.md and the PR: every number in it comes from
this run.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
from dataclasses import replace
from pathlib import Path

import httpx
from neo4j import AsyncGraphDatabase

from papertrail.config import Settings, get_settings
from papertrail.domain.budget import Budget
from papertrail.domain.models import ManifestEntry
from papertrail.ingestion.arxiv_client import ArxivClient, httpx_getter
from papertrail.ingestion.fetch_cache import FetchCache
from papertrail.ingestion.parser import ChunkingRules
from papertrail.ingestion.pipeline import IngestDeps, IngestReport, ingest
from papertrail.ingestion.schema import ensure_schema
from papertrail.ingestion.writer import GraphWriter
from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
from papertrail.llm.clock import SystemClock
from papertrail.llm.router import default_runtime
from papertrail.retrieval.embedder import local_embedder


def load_manifest(path: Path) -> list[ManifestEntry]:
    lines = path.read_text(encoding="utf-8").splitlines()
    entries = [ManifestEntry.model_validate(json.loads(line)) for line in lines if line.strip()]
    ids = [e.arxiv_id for e in entries]
    if len(ids) != len(set(ids)):
        raise SystemExit(f"{path}: duplicate arxiv_id in the manifest")
    return entries


def paper_budget(s: Settings) -> Budget:
    return Budget(
        max_input_tokens=s.ingest_paper_max_input_tokens,
        max_output_tokens=s.ingest_paper_max_output_tokens,
        max_llm_calls=s.ingest_paper_max_llm_calls,
        max_cost_usd=s.ingest_paper_max_cost_usd,
    )


def print_report(
    report: IngestReport, total_in_manifest: int, limit: int, min_mean_claims: float
) -> None:
    written = [o for o in report.outcomes if o.status == "written"]
    print(f"\n=== Ingest report (limit {limit} of {total_in_manifest} in the manifest) ===")
    for o in report.outcomes:
        extra = f" dropped_chunks={o.dropped_chunks}" if o.dropped_chunks else ""
        print(
            f"  {o.arxiv_id:<16} {o.status:<8} source={o.source or '-':<13} "
            f"sections={o.sections:<2} claims={o.claims:<3} calls={o.llm_calls} "
            f"(live {o.live_llm_calls}){extra}{'  ' + o.reason if o.reason else ''}"
        )
    print("\nThis run:")
    for status in ("written", "skipped", "failed", "fetched"):
        print(f"  papers {status}: {report.count(status)}")
    print(f"  LLM calls made (not cached): {len(report.live_calls)}")
    print(f"  HTTP requests made: {report.http_requests}")
    print(f"  embeddings computed: {report.embeddings_computed}")
    tin = sum(r.usage.input_tokens for r in report.live_calls)
    tout = sum(r.usage.output_tokens for r in report.live_calls)
    treason = sum(r.usage.reasoning_tokens for r in report.live_calls)
    print(f"  tokens (live calls): {tin} in, {tout} out ({treason} reasoning), {tin + tout} total")
    served = sorted({r.served_by for r in report.live_calls})
    print(f"  served by: {served or '-'}")
    if written:
        per_paper = [o.claims for o in written]
        print(
            f"  claims per written paper: mean {statistics.mean(per_paper):.2f}, "
            f"min {min(per_paper)}, max {max(per_paper)}"
        )
        if statistics.mean(per_paper) < min_mean_claims:
            print(
                f"  BELOW THE PRE-REGISTERED FLOOR of {min_mean_claims} claims per paper: "
                "stop and ask before going on (docs/costs.md)"
            )
        print(f"  abstract-only papers: {sum(o.source == 'abstract_only' for o in written)}")
        with_drops = {o.arxiv_id: o.dropped_chunks for o in written if o.dropped_chunks}
        print(f"  papers with dropped chunks: {with_drops or 'none'}")
    if report.quota_stop is not None:
        q = report.quota_stop
        resets = f" (resets at {q.resets_at:%Y-%m-%d %H:%M} UTC)" if q.resets_at else ""
        done = report.count("written") + report.count("skipped")
        print(f"\nQuota exhausted on {q.model}: {q}{resets}")
        print(f"{done}/{limit} papers done. Resume: make ingest N={limit}")


async def run(limit: int, fetch_only: bool) -> None:
    s = get_settings()
    entries = load_manifest(s.ingest_manifest_path)[:limit]
    calls_log = ListRecorder()
    runtime = replace(default_runtime(), recorder=TeeRecorder((LoggingRecorder(), calls_log)))
    embedder = local_embedder(s.embedding_model, s.ingest_embed_cache_dir)
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        await ensure_schema(driver, s.neo4j_database, s.embedding_dim)
        async with httpx.AsyncClient(timeout=s.ingest_http_timeout_s) as http:
            deps = IngestDeps(
                arxiv=ArxivClient(
                    FetchCache(s.ingest_raw_dir),
                    httpx_getter(http),
                    SystemClock(),
                    s.arxiv_min_interval_s,
                    s.ingest_min_html_chars,
                ),
                writer=GraphWriter(driver, s.neo4j_database, s.embedding_dim),
                embedder=embedder,
                runtime=runtime,
                calls_log=calls_log,
                rules=ChunkingRules(
                    s.ingest_section_chunk_chars,
                    s.ingest_max_chunks_per_section,
                    s.ingest_min_section_chars,
                ),
                paper_budget=paper_budget(s),
            )
            report = await ingest(entries, deps, fetch_only=fetch_only)
        report.embeddings_computed = embedder.computed
        print_report(
            report,
            len(load_manifest(s.ingest_manifest_path)),
            limit,
            s.extract_v2_min_claims_per_paper,
        )
        counts = await GraphWriter(driver, s.neo4j_database, s.embedding_dim).graph_counts()
        print(
            f"\nGraph now: {counts.papers} Paper, {counts.claims} Claim "
            f"({counts.active_claims} active), {counts.has_claim} HAS_CLAIM"
        )
    finally:
        await driver.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--limit", type=int, required=True, help="first N manifest papers")
    parser.add_argument("--fetch-only", action="store_true", help="fetch and parse; no LLM")
    args = parser.parse_args()
    if args.limit <= 0:
        raise SystemExit("--limit must be positive")
    asyncio.run(run(args.limit, args.fetch_only))


if __name__ == "__main__":
    main()
