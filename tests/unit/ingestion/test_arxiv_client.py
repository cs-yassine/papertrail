"""arXiv client: cached, paced, and strict about the ID it gets back.

Would fail to catch: arXiv changing its Atom format or rate-limit policy (the client reports
HTTP errors loudly; it does not retry them).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from papertrail.domain.models import ManifestEntry
from papertrail.ingestion.arxiv_client import API_URL, ArxivClient, ArxivError
from papertrail.ingestion.fetch_cache import FetchCache
from tests.unit.llm.fakes import FakeClock

ENTRY = ManifestEntry(arxiv_id="2001.00001v1", title="Widgets", topic="widgets", anchor=True)
ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/abs/{id}</id><published>2020-01-01T00:00:00Z</published>
<title>A Synthetic
  Study of Widgets</title><summary>  We study widgets.
Blue widgets win. </summary>
<author><name>A. Author</name></author><author><name>B. Author</name></author>
</entry></feed>"""
PAGE = "<html>" + "x" * 3000 + "</html>"


class FakeHttp:
    def __init__(self, responses: dict[str, tuple[int, str]]) -> None:
        self.responses = responses
        self.calls: list[tuple[str, float]] = []
        self.clock: FakeClock | None = None

    async def __call__(self, url: str, params: dict[str, str] | None) -> tuple[int, str]:
        self.calls.append((url, self.clock.now() if self.clock else 0.0))
        return self.responses.get(url, (404, "not found"))


def _client(tmp_path: Path, responses: dict[str, tuple[int, str]]) -> tuple[ArxivClient, FakeHttp]:
    http = FakeHttp(responses)
    clock = FakeClock()
    http.clock = clock
    client = ArxivClient(FetchCache(tmp_path), http, clock, min_interval_s=3.0, min_html_chars=2000)
    return client, http


async def test_metadata_is_parsed_and_cached(tmp_path: Path) -> None:
    client, _ = _client(tmp_path, {API_URL: (200, ATOM.format(id=ENTRY.arxiv_id))})
    meta = await client.fetch_metadata(ENTRY)
    assert meta.title == "A Synthetic Study of Widgets"
    assert meta.abstract == "We study widgets. Blue widgets win."
    assert meta.authors == ("A. Author", "B. Author")
    assert (meta.topic, meta.anchor) == ("widgets", True)

    again, http2 = _client(tmp_path, {})
    assert await again.fetch_metadata(ENTRY) == meta
    assert http2.calls == [] and again.requests_made == 0


async def test_a_different_returned_id_is_an_error(tmp_path: Path) -> None:
    client, _ = _client(tmp_path, {API_URL: (200, ATOM.format(id="2001.00001v2"))})
    with pytest.raises(ArxivError, match=r"asked for 2001.00001v1"):
        await client.fetch_metadata(ENTRY)


async def test_html_falls_back_to_ar5iv_and_caches_both_answers(tmp_path: Path) -> None:
    ar5iv = "https://ar5iv.labs.arxiv.org/html/2001.00001v1"
    client, http = _client(tmp_path, {ar5iv: (200, PAGE)})
    fetched = await client.fetch_html(ENTRY.arxiv_id)
    assert fetched is not None and fetched.source == "ar5iv"
    assert [u for u, _ in http.calls] == ["https://arxiv.org/html/2001.00001v1", ar5iv]

    again, http2 = _client(tmp_path, {})
    assert await again.fetch_html(ENTRY.arxiv_id) == fetched
    assert http2.calls == []


async def test_short_pages_count_as_absent_and_are_not_refetched(tmp_path: Path) -> None:
    client, _ = _client(tmp_path, {"https://arxiv.org/html/2001.00001v1": (200, "<html/>")})
    assert await client.fetch_html(ENTRY.arxiv_id) is None
    again, http2 = _client(tmp_path, {})
    assert await again.fetch_html(ENTRY.arxiv_id) is None
    assert http2.calls == []


async def test_requests_are_spaced_by_the_minimum_interval(tmp_path: Path) -> None:
    client, http = _client(tmp_path, {})
    await client.fetch_html(ENTRY.arxiv_id)  # two misses, two requests
    times = [t for _, t in http.calls]
    assert len(times) == 2
    assert times[1] - times[0] >= 3.0
    assert client.requests_made == 2
