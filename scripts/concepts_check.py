"""Do concepts suppress claims? The P2 check (ran once, on extract-v1;
results in docs/costs.md), under the rule pre-registered there.

Two arms on the same cached sections of the first ``CONCEPTS_CHECK_PAPERS`` manifest papers:

- *with concepts*: the shipped extraction prompt via ``extract_claims``. These calls were
  made by the N=30 ingest and are served from the LLM cache.
- *without concepts*: the same prompt minus the concepts rule, with a schema that has no
  ``concepts`` field (``<version>-noconcepts``). These are live calls, cached afterwards.

The metric is mean claims per paper after per-paper de-duplication by content hash. Concepts
suppress claims if ``with < CONCEPTS_CHECK_MIN_RATIO x without``. Nothing is written to the
graph. Every fetch is a cache hit; a cache miss means the ingest has not run on these papers.

    uv run python -m scripts.concepts_check
"""

from __future__ import annotations

import asyncio
import statistics
from collections.abc import Sequence
from dataclasses import dataclass, replace

import httpx
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

from papertrail.config import get_settings
from papertrail.domain.budget import Budget
from papertrail.domain.hashing import claim_content_hash
from papertrail.domain.models import Kind, ParsedPaper
from papertrail.domain.tasks import Task
from papertrail.ingestion.arxiv_client import ArxivClient, httpx_getter
from papertrail.ingestion.claim_extractor import (
    EXTRACTION_HUMAN,
    EXTRACTION_PROMPT_VERSION,
    EXTRACTION_RULES,
    extract_claims,
)
from papertrail.ingestion.fetch_cache import FetchCache
from papertrail.ingestion.parser import ChunkingRules, parse_paper
from papertrail.llm.budget import budget_scope
from papertrail.llm.callbacks import ListRecorder, LoggingRecorder, TeeRecorder
from papertrail.llm.client import LLMRuntime
from papertrail.llm.clock import SystemClock
from papertrail.llm.router import default_runtime
from papertrail.llm.structured import call_structured
from scripts.ingest import load_manifest, paper_budget

NO_CONCEPTS_VERSION = f"{EXTRACTION_PROMPT_VERSION}-noconcepts"
_CONCEPTS_RULE = (
    "- concepts: 1-3 short noun phrases naming what the claim is about "
    '(e.g. "emergent abilities", "chain-of-thought faithfulness")\n'
)


def without_concepts_rules(rules: str) -> str:
    """The shipped rules minus the concepts line, and nothing else."""
    if rules.count(_CONCEPTS_RULE) != 1:
        raise ValueError("the concepts rule is not in the extraction rules exactly once")
    return rules.replace(_CONCEPTS_RULE, "")


NO_CONCEPTS_PROMPT = ChatPromptTemplate.from_messages(
    [("system", without_concepts_rules(EXTRACTION_RULES)), ("human", EXTRACTION_HUMAN)]
)


class PlainDraft(BaseModel):
    text: str = Field(min_length=1)
    kind: Kind


class PlainDraftList(BaseModel):
    claims: list[PlainDraft]


@dataclass(frozen=True)
class Verdict:
    with_mean: float
    without_mean: float
    ratio: float
    suppresses: bool


def judge(with_counts: Sequence[int], without_counts: Sequence[int], min_ratio: float) -> Verdict:
    """Apply the pre-registered rule to per-paper de-duplicated claim counts."""
    if not with_counts or len(with_counts) != len(without_counts):
        raise ValueError("both arms need one count per paper, for the same papers")
    with_mean = statistics.mean(with_counts)
    without_mean = statistics.mean(without_counts)
    ratio = with_mean / without_mean if without_mean else float("inf")
    return Verdict(with_mean, without_mean, ratio, with_mean < min_ratio * without_mean)


async def count_without_concepts(paper: ParsedPaper, runtime: LLMRuntime) -> int:
    hashes: set[str] = set()
    for section in paper.sections:
        drafts = await call_structured(
            Task.EXTRACTION,
            NO_CONCEPTS_PROMPT,
            {"title": paper.meta.title, "section": section.name, "content": section.text},
            PlainDraftList,
            prompt_version=NO_CONCEPTS_VERSION,
            runtime=runtime,
        )
        hashes.update(claim_content_hash(paper.meta.arxiv_id, d.text) for d in drafts.claims)
    return len(hashes)


async def main() -> None:
    s = get_settings()
    entries = load_manifest(s.ingest_manifest_path)[: s.concepts_check_papers]
    calls_log = ListRecorder()
    runtime = replace(default_runtime(), recorder=TeeRecorder((LoggingRecorder(), calls_log)))
    rules = ChunkingRules(
        s.ingest_section_chunk_chars, s.ingest_max_chunks_per_section, s.ingest_min_section_chars
    )
    budget: Budget = paper_budget(s)
    with_counts: list[int] = []
    without_counts: list[int] = []
    async with httpx.AsyncClient(timeout=s.ingest_http_timeout_s) as http:
        arxiv = ArxivClient(
            FetchCache(s.ingest_raw_dir),
            httpx_getter(http),
            SystemClock(),
            s.arxiv_min_interval_s,
            s.ingest_min_html_chars,
        )
        for entry in entries:
            paper = parse_paper(
                await arxiv.fetch_metadata(entry), await arxiv.fetch_html(entry.arxiv_id), rules
            )
            with budget_scope(budget):
                extraction = await extract_claims(paper, calls_log, runtime=runtime)
            with budget_scope(budget):
                without = await count_without_concepts(paper, runtime)
            with_counts.append(len(extraction.claims))
            without_counts.append(without)
            print(
                f"  {entry.arxiv_id:<16} units={len(paper.sections)} "
                f"with={len(extraction.claims)} without={without}"
            )
    if arxiv.requests_made:
        raise SystemExit(f"{arxiv.requests_made} HTTP requests: sections were not all cached")

    v = judge(with_counts, without_counts, s.concepts_check_min_ratio)
    live = [c for c in calls_log.calls if not c.cached]
    live_with = sum(c.prompt_version.split("+")[0] == EXTRACTION_PROMPT_VERSION for c in live)
    tokens = sum(c.usage.input_tokens + c.usage.output_tokens for c in live)
    print(f"\nPapers: {len(entries)}; served by: {sorted({c.served_by for c in calls_log.calls})}")
    print(f"Live calls: {len(live)} ({live_with} on the with-concepts arm), {tokens} tokens")
    print(f"Mean claims/paper: with {v.with_mean:.2f}, without {v.without_mean:.2f}")
    print(
        f"Ratio with/without: {v.ratio:.3f}; rule: suppress if < {s.concepts_check_min_ratio}"
        f" -> {'CONCEPTS SUPPRESS CLAIMS' if v.suppresses else 'concepts do not suppress claims'}"
    )


if __name__ == "__main__":
    asyncio.run(main())
