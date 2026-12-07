"""The resumable ingest loop: manifest → fetch → parse → extract → embed → write, per paper.

- **Resume:** a paper already written at the current prompt version is skipped with no fetch
  and no LLM call. Fetches, LLM replies and embeddings are all cached, so a paper interrupted
  half-way costs nothing to redo up to where it stopped.
- **Quota:** ``QuotaExhaustedError`` ends the run cleanly with a report; it is never retried
  here (the rate limiter already waited out what could be waited out, ADR-0009).
- **One bad paper does not stop the run:** an empty completion, a parse failure, a budget
  overrun or an arXiv error marks that paper failed and moves on. A failed write verification
  *does* stop the run: it means the graph cannot be trusted.
- Each paper runs under its own ``budget_scope`` (ADR-0008).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol

from papertrail.domain.budget import Budget
from papertrail.domain.failures import (
    BudgetExceeded,
    EmptyCompletionError,
    QuotaExhaustedError,
    StructuredParseError,
)
from papertrail.domain.models import Claim, ManifestEntry, ParsedPaper, SectionSource
from papertrail.domain.tasks import Task
from papertrail.ingestion.arxiv_client import ArxivClient, ArxivError
from papertrail.ingestion.claim_extractor import (
    EXTRACTION_PROMPT_VERSION,
    MixedExtractorsError,
    extract_claims,
)
from papertrail.ingestion.parser import ChunkingRules, parse_paper
from papertrail.ingestion.writer import PaperCounts
from papertrail.llm.budget import budget_scope
from papertrail.llm.callbacks import CallRecord, ListRecorder
from papertrail.llm.client import LLMRuntime

PAPER_FAILURES = (
    EmptyCompletionError,
    StructuredParseError,
    BudgetExceeded,
    ArxivError,
    MixedExtractorsError,
)

Status = Literal["written", "skipped", "failed", "fetched"]


class Writer(Protocol):
    async def written_version(self, arxiv_id: str) -> str | None: ...

    async def write_paper(
        self,
        paper: ParsedPaper,
        claims: Sequence[Claim],
        embeddings: Sequence[Sequence[float]],
        prompt_version: str,
    ) -> PaperCounts: ...


class Embedder(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class PaperOutcome:
    arxiv_id: str
    status: Status
    source: SectionSource | None = None
    sections: int = 0
    dropped_chunks: dict[str, int] = field(default_factory=dict)
    claims: int = 0
    duplicates: int = 0
    llm_calls: int = 0
    live_llm_calls: int = 0
    reason: str = ""


@dataclass
class IngestReport:
    requested: int
    outcomes: list[PaperOutcome] = field(default_factory=list)
    quota_stop: QuotaExhaustedError | None = None
    live_calls: list[CallRecord] = field(default_factory=list)
    http_requests: int = 0
    embeddings_computed: int = 0

    def count(self, status: Status) -> int:
        return sum(o.status == status for o in self.outcomes)


@dataclass
class IngestDeps:
    arxiv: ArxivClient
    writer: Writer
    embedder: Embedder
    runtime: LLMRuntime
    calls_log: ListRecorder  # must be (or be teed into) runtime.recorder
    rules: ChunkingRules
    paper_budget: Budget
    prompt_version: str = EXTRACTION_PROMPT_VERSION


async def _parse(entry: ManifestEntry, deps: IngestDeps) -> ParsedPaper:
    meta = await deps.arxiv.fetch_metadata(entry)
    fetched = await deps.arxiv.fetch_html(entry.arxiv_id)
    return parse_paper(meta, fetched, deps.rules)


async def _ingest_one(entry: ManifestEntry, deps: IngestDeps) -> PaperOutcome:
    if await deps.writer.written_version(entry.arxiv_id) == deps.prompt_version:
        return PaperOutcome(entry.arxiv_id, "skipped")
    paper = await _parse(entry, deps)
    with budget_scope(deps.paper_budget):
        extraction = await extract_claims(paper, deps.calls_log, runtime=deps.runtime)
    embeddings = deps.embedder.embed([c.text for c in extraction.claims])
    await deps.writer.write_paper(paper, extraction.claims, embeddings, deps.prompt_version)
    return PaperOutcome(
        arxiv_id=entry.arxiv_id,
        status="written",
        source=paper.source,
        sections=len(paper.sections),
        dropped_chunks=dict(paper.dropped_chunks),
        claims=len(extraction.claims),
        duplicates=extraction.duplicates,
        llm_calls=extraction.calls,
        live_llm_calls=extraction.live_calls,
    )


async def ingest(
    entries: Sequence[ManifestEntry], deps: IngestDeps, *, fetch_only: bool = False
) -> IngestReport:
    """Ingest ``entries`` in order. Returns on completion or on quota; never loops on quota.

    ``fetch_only`` fetches and parses without any LLM call or write, to check section
    parsing on real papers before spending tokens.
    """
    report = IngestReport(requested=len(entries))
    start = len(deps.calls_log.calls)
    requests_before = deps.arxiv.requests_made
    try:
        for entry in entries:
            if fetch_only:
                paper = await _parse(entry, deps)
                report.outcomes.append(
                    PaperOutcome(
                        entry.arxiv_id,
                        "fetched",
                        source=paper.source,
                        sections=len(paper.sections),
                        dropped_chunks=dict(paper.dropped_chunks),
                    )
                )
                continue
            try:
                report.outcomes.append(await _ingest_one(entry, deps))
            except QuotaExhaustedError as exc:
                report.quota_stop = exc
                break
            except PAPER_FAILURES as exc:
                report.outcomes.append(
                    PaperOutcome(entry.arxiv_id, "failed", reason=f"{type(exc).__name__}: {exc}")
                )
    finally:
        report.live_calls = [
            r for r in deps.calls_log.calls[start:] if r.task is Task.EXTRACTION and not r.cached
        ]
        report.http_requests = deps.arxiv.requests_made - requests_before
    return report
