"""Numbered context cards, rendered for the human message (they are untrusted data).

The v0.5 rendering groups cards under each position a paper holds, so the model sees which
side a claim comes from; the baseline gets a flat list (it improves nothing, P6 card).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from langchain_core.documents import Document

from papertrail.domain.answer import Card
from papertrail.domain.topics import TopicDef
from papertrail.retrieval.store import ClaimRow


def cards_from_rows(rows: Sequence[ClaimRow]) -> list[Card]:
    return [
        Card(
            i,
            r.content_hash,
            r.text,
            r.paper_title,
            r.year,
            r.arxiv_id,
            r.section,
            r.topic,
            r.stance,
        )
        for i, r in enumerate(rows, start=1)
    ]


def cards_from_docs(docs: Sequence[Document], first: int = 1) -> list[Card]:
    """Number the documents from ``first`` (the agent appends cards; it never renumbers)."""
    out = []
    for i, d in enumerate(docs, start=first):
        m = d.metadata
        out.append(
            Card(
                i,
                m["content_hash"],
                d.page_content,
                m["paper_title"],
                m["year"],
                m["arxiv_id"],
                m["section"],
                m["topic"],
                m["stance"],
                m["via"],
            )
        )
    return out


def _line(c: Card, tag: str = "") -> str:
    return f"[{c.n}] {c.paper_title} ({c.year}{tag}), {c.section}: {c.text}"


def render_flat(cards: Sequence[Card]) -> str:
    return "\n".join(_line(c) for c in cards)


def position_label(stance: str) -> str:
    """'retrieval_still_helps' -> 'retrieval still helps': the words the answer should use."""
    return stance.replace("_", " ")


def render_by_position(
    cards: Sequence[Card], topics: Mapping[str, TopicDef], *, tags: bool = False
) -> str:
    """Cards whose paper holds a position go under that position; the rest follow.

    ``tags`` also writes the paper's position on each card (the agent). Without it the text is
    exactly what the v0.5 rows were scored on.
    """
    groups: dict[tuple[str, str], list[Card]] = {}
    rest: list[Card] = []
    for c in cards:
        tdef = topics.get(c.topic) if c.topic is not None else None
        if tdef is not None and c.stance is not None and c.stance in tdef.positions:
            groups.setdefault((tdef.id, c.stance), []).append(c)
        else:
            rest.append(c)
    parts = []

    # Positions in the order topics.yaml declares them: stable, and not ranked by size.
    def order(key: tuple[str, str]) -> tuple[str, int]:
        return key[0], topics[key[0]].positions.index(key[1])

    for (topic, stance), members in sorted(groups.items(), key=lambda kv: order(kv[0])):
        parts.append(
            f"Papers holding the position '{position_label(stance)}' on: {topics[topic].question}"
        )
        tag = f" · {position_label(topic)}: {position_label(stance)}" if tags else ""
        parts += [_line(c, tag) for c in members]
        parts.append("")
    if rest:
        parts.append("Other evidence (papers taking no position on a contested question):")
        parts += [_line(c) for c in rest]
    return "\n".join(parts).strip()
