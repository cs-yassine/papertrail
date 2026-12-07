"""Pipeline: clean stop on quota, and a resume that repeats no call and no fetch.

Real guarded LLM stack and real cache; fakes only for the network (transport, HTTP) and the
graph (an in-memory writer). Would fail to catch: multi-process races (single process only)
and Neo4j behaviour (the integration tests cover the real writer).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from papertrail.domain.budget import Budget
from papertrail.domain.failures import QuotaExhaustedError
from papertrail.domain.models import Claim, ManifestEntry, ParsedPaper
from papertrail.ingestion.arxiv_client import API_URL, ArxivClient
from papertrail.ingestion.fetch_cache import FetchCache
from papertrail.ingestion.parser import ChunkingRules
from papertrail.ingestion.pipeline import IngestDeps, ingest
from papertrail.ingestion.writer import PaperCounts
from papertrail.llm.cache import CacheMode
from tests.unit.llm.fakes import LARGE, FakeClock, FakeTransport, Reply, make_runtime

ENTRIES = [
    ManifestEntry(arxiv_id=f"2001.0000{i}v1", title=f"Paper {i}", topic="t", anchor=i == 1)
    for i in range(1, 7)
]
ATOM = (
    '<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/{id}</id>'
    "<published>2020-01-01T00:00:00Z</published><title>Paper</title>"
    "<summary>Abstract of {id}.</summary><author><name>A</name></author></entry></feed>"
)


class AtomHttp:
    """Serves metadata for any requested ID; no HTML anywhere (abstract-only papers)."""

    def __init__(self) -> None:
        self.calls = 0

    async def __call__(self, url: str, params: dict[str, str] | None) -> tuple[int, str]:
        self.calls += 1
        if url == API_URL and params:
            return 200, ATOM.format(id=params["id_list"])
        return 404, ""


class MemoryWriter:
    def __init__(self) -> None:
        self.papers: dict[str, str] = {}
        self.claims: dict[str, Claim] = {}

    async def written_version(self, arxiv_id: str) -> str | None:
        return self.papers.get(arxiv_id)

    async def write_paper(
        self,
        paper: ParsedPaper,
        claims: Sequence[Claim],
        embeddings: Sequence[Sequence[float]],
        prompt_version: str,
    ) -> PaperCounts:
        self.papers[paper.meta.arxiv_id] = prompt_version
        self.claims.update({c.content_hash: c for c in claims})
        return PaperCounts(len(claims), len(claims), len(claims))


class ZeroEmbedder:
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [[0.0] for _ in texts]


def _reply(arxiv_id: str) -> Reply:
    claim = {"text": f"Claim of {arxiv_id}.", "kind": "finding", "concepts": ["x"]}
    return Reply(content=json.dumps({"claims": [claim]}))


def _deps(tmp_path: Path, transport: FakeTransport, writer: MemoryWriter) -> IngestDeps:
    runtime, recorder, _ = make_runtime(tmp_path, transport, cache_mode=CacheMode.READ_WRITE)
    http = AtomHttp()
    arxiv = ArxivClient(FetchCache(tmp_path / "raw"), http, FakeClock(), 0.0, 2000)
    return IngestDeps(
        arxiv=arxiv,
        writer=writer,
        embedder=ZeroEmbedder(),
        runtime=runtime,
        calls_log=recorder,
        rules=ChunkingRules(chunk_chars=6000, max_chunks=4, min_section_chars=200),
        paper_budget=Budget(
            max_input_tokens=100_000, max_output_tokens=100_000, max_llm_calls=20, max_cost_usd=1
        ),
    )


async def test_quota_stops_cleanly_and_a_rerun_repeats_nothing(tmp_path: Path) -> None:
    writer = MemoryWriter()
    quota = QuotaExhaustedError(LARGE, "daily tokens exhausted")
    first = FakeTransport({LARGE: [_reply(e.arxiv_id) for e in ENTRIES[:3]] + [quota]})
    report = await ingest(ENTRIES, _deps(tmp_path, first, writer))

    assert report.quota_stop is quota
    assert [o.status for o in report.outcomes] == ["written"] * 3
    assert len(report.live_calls) == 3
    assert set(writer.papers) == {e.arxiv_id for e in ENTRIES[:3]}

    second = FakeTransport({LARGE: [_reply(e.arxiv_id) for e in ENTRIES[3:]]})
    report = await ingest(ENTRIES, _deps(tmp_path, second, writer))

    assert report.quota_stop is None
    assert [o.status for o in report.outcomes] == ["skipped"] * 3 + ["written"] * 3
    assert len(second.calls) == 3  # only papers 4-6: nothing done before is called again
    # Paper 4 was fetched before the quota stop, so only papers 5-6 hit the network: metadata,
    # arxiv.org/html and ar5iv each (the HTML misses are cached as absent).
    assert report.http_requests == 6
    assert len(writer.claims) == 6

    third = FakeTransport({})
    report = await ingest(ENTRIES, _deps(tmp_path, third, writer))
    assert [o.status for o in report.outcomes] == ["skipped"] * 6
    assert (len(third.calls), report.http_requests, len(report.live_calls)) == (0, 0, 0)


async def test_a_failed_paper_is_reported_and_the_run_continues(tmp_path: Path) -> None:
    writer = MemoryWriter()
    bad = Reply(content="not json at all")
    transport = FakeTransport({LARGE: [bad, bad, _reply(ENTRIES[1].arxiv_id)]})
    report = await ingest(ENTRIES[:2], _deps(tmp_path, transport, writer))
    assert [o.status for o in report.outcomes] == ["failed", "written"]
    assert report.outcomes[0].reason.startswith("StructuredParseError")
    assert ENTRIES[0].arxiv_id not in writer.papers


async def test_fetch_only_makes_no_llm_call_and_writes_nothing(tmp_path: Path) -> None:
    writer = MemoryWriter()
    transport = FakeTransport({})
    report = await ingest(ENTRIES[:2], _deps(tmp_path, transport, writer), fetch_only=True)
    assert [o.status for o in report.outcomes] == ["fetched", "fetched"]
    assert [o.source for o in report.outcomes] == ["abstract_only", "abstract_only"]
    assert transport.calls == [] and writer.papers == {}
