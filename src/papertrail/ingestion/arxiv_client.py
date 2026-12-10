"""arXiv metadata and full-text HTML, cached and paced.

Every network request waits until ``arxiv_min_interval_s`` has passed since the previous one
(arXiv's API terms ask for 3 s). Responses go through ``FetchCache`` first, so a re-run makes
no request at all; ``requests_made`` counts the real ones for the run report.

HTML is tried at arxiv.org/html first, then ar5iv. A page shorter than
``ingest_min_html_chars`` is an error or redirect page, recorded as absent.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Protocol

import httpx

from papertrail.domain.models import ManifestEntry, PaperMeta, SectionSource
from papertrail.ingestion.fetch_cache import FetchCache
from papertrail.llm.clock import Clock

API_URL = "https://export.arxiv.org/api/query"
HTML_SOURCES: tuple[tuple[SectionSource, str], ...] = (
    ("arxiv_html", "https://arxiv.org/html/{id}"),
    ("ar5iv", "https://ar5iv.labs.arxiv.org/html/{id}"),
)
USER_AGENT = "papertrail-ingest/0.1"
_ATOM = {"a": "http://www.w3.org/2005/Atom"}
HTTP_OK = 200


class ArxivError(Exception):
    """The arXiv API answered, but not with the paper that was asked for."""


@dataclass(frozen=True)
class FetchedHtml:
    source: SectionSource
    html: str


class HttpGet(Protocol):
    async def __call__(self, url: str, params: dict[str, str] | None) -> tuple[int, str]: ...


def httpx_getter(client: httpx.AsyncClient) -> HttpGet:
    async def get(url: str, params: dict[str, str] | None) -> tuple[int, str]:
        resp = await client.get(url, params=params, headers={"User-Agent": USER_AGENT})
        return resp.status_code, resp.text

    return get


class ArxivClient:
    def __init__(
        self,
        cache: FetchCache,
        http: HttpGet,
        clock: Clock,
        min_interval_s: float,
        min_html_chars: int,
    ) -> None:
        self.cache = cache
        self.http = http
        self.clock = clock
        self.min_interval_s = min_interval_s
        self.min_html_chars = min_html_chars
        self.requests_made = 0
        self._last_request: float | None = None

    async def _get(self, url: str, params: dict[str, str] | None = None) -> tuple[int, str]:
        if self._last_request is not None:
            wait = self._last_request + self.min_interval_s - self.clock.now()
            if wait > 0:
                await self.clock.sleep(wait)
        try:
            return await self.http(url, params)
        finally:
            self._last_request = self.clock.now()
            self.requests_made += 1

    async def fetch_metadata(self, entry: ManifestEntry) -> PaperMeta:
        cached = self.cache.get("atom", entry.arxiv_id)
        if cached is not None and cached.body is not None:
            atom = cached.body
        else:
            status, atom = await self._get(API_URL, {"id_list": entry.arxiv_id})
            if status != HTTP_OK:
                raise ArxivError(f"{entry.arxiv_id}: arXiv API returned HTTP {status}")
            self.cache.put("atom", entry.arxiv_id, atom)
        return parse_atom(atom, entry)

    async def fetch_html(self, arxiv_id: str) -> FetchedHtml | None:
        for source, template in HTML_SOURCES:
            cached = self.cache.get(source, arxiv_id)
            if cached is None:
                try:
                    status, body = await self._get(template.format(id=arxiv_id))
                except httpx.HTTPError:
                    status, body = 0, ""
                usable = status == HTTP_OK and len(body) >= self.min_html_chars
                # A transport error is not cached: it says nothing about the paper.
                if status != 0:
                    self.cache.put(source, arxiv_id, body if usable else None)
                cached_body = body if usable else None
            else:
                cached_body = cached.body
            if cached_body is not None:
                return FetchedHtml(source, cached_body)
        return None


def _text(node: ET.Element | None) -> str:
    return " ".join((node.text or "").split()) if node is not None else ""


def parse_atom(atom: str, entry: ManifestEntry) -> PaperMeta:
    """One Atom feed entry → PaperMeta. The returned ID must be the one that was requested."""
    root = ET.fromstring(atom)
    node = root.find("a:entry", _ATOM)
    if node is None:
        raise ArxivError(f"{entry.arxiv_id}: arXiv API returned no entry")
    returned_id = _text(node.find("a:id", _ATOM)).rsplit("/abs/", 1)[-1]
    if returned_id != entry.arxiv_id:
        raise ArxivError(f"asked for {entry.arxiv_id}, arXiv returned {returned_id!r}")
    return PaperMeta(
        arxiv_id=entry.arxiv_id,
        title=_text(node.find("a:title", _ATOM)),
        abstract=_text(node.find("a:summary", _ATOM)),
        published=_text(node.find("a:published", _ATOM)),
        authors=tuple(_text(a.find("a:name", _ATOM)) for a in node.findall("a:author", _ATOM)),
        topic=entry.topic,
        anchor=entry.anchor,
        pair_key=entry.pair_key,
        stance=entry.stance,
        stance_source=entry.stance_source,
    )
