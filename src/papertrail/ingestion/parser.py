"""Fetched HTML → the sections extraction reads: abstract, introduction, conclusion
(or a closing discussion when there is no conclusion).

arXiv's HTML and ar5iv are both LaTeXML output: each top-level section is a ``<section>``
whose ``<h2 class="ltx_title ltx_title_section">`` names it (the spike proved this split).
The abstract always comes from the arXiv API, never from the page.

Long sections are **split, not truncated**: each chunk becomes its own extraction call. Only
chunks beyond ``max_chunks`` are left out, and those are counted in ``dropped_chunks`` so the
run report can say exactly what was not read.
"""

from __future__ import annotations

from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag
from langchain_text_splitters import RecursiveCharacterTextSplitter

from papertrail.domain.models import PaperMeta, ParsedPaper, Section, SectionName
from papertrail.ingestion.arxiv_client import FetchedHtml

# Heading keyword → section. First match wins, in document order. "discussion" is a fallback:
# it is kept only when the paper has no conclusion section (some papers close with a
# Discussion instead), and its claims are labelled "discussion", not "conclusion".
_WANTED: tuple[tuple[SectionName, str], ...] = (
    ("introduction", "introduction"),
    ("conclusion", "conclusion"),
    ("discussion", "discussion"),
)
# LaTeXML puts section titles in h2 or, under a "part" level, in h3/h4.
_SECTION_HEADINGS = ("h2", "h3", "h4")
_NOISE_TAGS = ("script", "style", "annotation", "annotation-xml", "figure", "table")


@dataclass(frozen=True)
class ChunkingRules:
    chunk_chars: int
    max_chunks: int
    min_section_chars: int


def _clean(text: str) -> str:
    return " ".join(text.split())


def find_sections(html: str, min_chars: int) -> dict[SectionName, str]:
    """Introduction and conclusion (or, failing that, discussion) text, whichever exist."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(_NOISE_TAGS):
        tag.decompose()
    found: dict[SectionName, str] = {}
    for heading in soup.find_all(_SECTION_HEADINGS, class_="ltx_title_section"):
        title = _clean(heading.get_text(" ")).lower()
        for name, keyword in _WANTED:
            if name in found or keyword not in title:
                continue
            container = heading.find_parent("section")
            if not isinstance(container, Tag):
                continue
            body = _clean(container.get_text(" "))
            heading_text = _clean(heading.get_text(" "))
            if body.startswith(heading_text):
                body = body[len(heading_text) :].strip()
            if len(body) >= min_chars:
                found[name] = body
    if "conclusion" in found:
        found.pop("discussion", None)
    return found


def parse_paper(meta: PaperMeta, fetched: FetchedHtml | None, rules: ChunkingRules) -> ParsedPaper:
    splitter = RecursiveCharacterTextSplitter(chunk_size=rules.chunk_chars, chunk_overlap=0)
    sections: list[Section] = [Section(name="abstract", chunk=0, text=meta.abstract)]
    dropped: dict[str, int] = {}
    found = find_sections(fetched.html, rules.min_section_chars) if fetched else {}
    for name, text in found.items():
        chunks = splitter.split_text(text)
        kept = chunks[: rules.max_chunks]
        sections.extend(Section(name=name, chunk=i, text=c) for i, c in enumerate(kept))
        if len(chunks) > len(kept):
            dropped[name] = len(chunks) - len(kept)
    source = fetched.source if (fetched and found) else "abstract_only"
    return ParsedPaper(meta=meta, source=source, sections=tuple(sections), dropped_chunks=dropped)
