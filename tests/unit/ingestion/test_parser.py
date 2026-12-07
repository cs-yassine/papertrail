"""Parser on synthetic LaTeXML-shaped fixtures (no real paper text is committed).

Would fail to catch: layout drift on real papers unlike these fixtures. The ingest report
counts abstract-only papers so such drift is visible in a run.
"""

from __future__ import annotations

from pathlib import Path

from papertrail.domain.models import PaperMeta
from papertrail.ingestion.arxiv_client import FetchedHtml
from papertrail.ingestion.parser import ChunkingRules, find_sections, parse_paper

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "html"
RULES = ChunkingRules(chunk_chars=6000, max_chunks=4, min_section_chars=200)
META = PaperMeta(
    arxiv_id="2001.00001v1",
    title="A Synthetic Study of Widgets",
    abstract="We study widgets. Blue widgets win.",
    published="2020-01-01T00:00:00Z",
    authors=("A. Author",),
    topic="widgets",
    anchor=False,
)


def _html(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_arxiv_html_yields_abstract_intro_and_conclusion() -> None:
    parsed = parse_paper(META, FetchedHtml("arxiv_html", _html("arxiv_html.html")), RULES)
    assert parsed.source == "arxiv_html"
    assert [s.name for s in parsed.sections] == ["abstract", "introduction", "conclusion"]
    assert parsed.sections[0].text == META.abstract  # from the API, not the page
    intro = parsed.sections[1].text
    assert intro.startswith("Widgets are small devices.")  # heading stripped
    assert "12 percent on the WidgetBench" in intro
    assert "k = 3" in intro  # math text kept, TeX annotation dropped
    assert "k=3" not in intro
    assert "Figure 1" not in intro
    assert "not extracted in this phase" not in " ".join(s.text for s in parsed.sections)
    assert parsed.dropped_chunks == {}


def test_without_a_conclusion_the_closing_discussion_is_read_and_labelled() -> None:
    parsed = parse_paper(META, FetchedHtml("ar5iv", _html("ar5iv.html")), RULES)
    assert parsed.source == "ar5iv"
    assert [s.name for s in parsed.sections] == ["abstract", "introduction", "discussion"]


def test_a_discussion_is_ignored_when_a_conclusion_exists() -> None:
    page = _html("arxiv_html.html").replace("2 </span>Method", "2 </span>Discussion")
    parsed = parse_paper(META, FetchedHtml("arxiv_html", page), RULES)
    assert [s.name for s in parsed.sections] == ["abstract", "introduction", "conclusion"]


def test_h3_section_headings_are_found() -> None:
    page = _html("arxiv_html.html").replace("<h2 ", "<h3 ").replace("</h2>", "</h3>")
    parsed = parse_paper(META, FetchedHtml("arxiv_html", page), RULES)
    assert [s.name for s in parsed.sections] == ["abstract", "introduction", "conclusion"]


def test_page_without_section_headings_falls_back_to_abstract_only() -> None:
    parsed = parse_paper(META, FetchedHtml("arxiv_html", _html("no_sections.html")), RULES)
    assert parsed.source == "abstract_only"
    assert [s.name for s in parsed.sections] == ["abstract"]


def test_no_html_at_all_is_abstract_only() -> None:
    parsed = parse_paper(META, None, RULES)
    assert parsed.source == "abstract_only"
    assert [s.name for s in parsed.sections] == ["abstract"]


def _long_page(words: int) -> str:
    body = " ".join(f"word{i}." for i in range(words))
    return (
        '<section class="ltx_section"><h2 class="ltx_title ltx_title_section">'
        f"1 Introduction</h2><p>{body}</p></section>"
    )


def test_long_section_is_split_not_truncated() -> None:
    rules = ChunkingRules(chunk_chars=500, max_chunks=100, min_section_chars=200)
    page = _long_page(400)
    full = find_sections(page, 200)["introduction"]
    parsed = parse_paper(META, FetchedHtml("arxiv_html", page), rules)
    chunks = [s for s in parsed.sections if s.name == "introduction"]
    assert len(chunks) > 1
    assert all(len(c.text) <= 500 for c in chunks)
    assert [c.chunk for c in chunks] == list(range(len(chunks)))
    assert " ".join(c.text for c in chunks).split() == full.split()  # every word kept
    assert parsed.dropped_chunks == {}


def test_chunks_past_the_cap_are_counted_as_dropped() -> None:
    page = FetchedHtml("arxiv_html", _long_page(400))
    uncapped = ChunkingRules(chunk_chars=500, max_chunks=100, min_section_chars=200)
    total = len(parse_paper(META, page, uncapped).sections) - 1  # minus the abstract
    rules = ChunkingRules(chunk_chars=500, max_chunks=2, min_section_chars=200)
    parsed = parse_paper(META, page, rules)
    kept = [s for s in parsed.sections if s.name == "introduction"]
    assert len(kept) == 2
    assert parsed.dropped_chunks == {"introduction": total - 2}
