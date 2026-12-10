"""Read cached arXiv metadata (``var/raw/atom/``) without any network call."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

_ATOM = {"a": "http://www.w3.org/2005/Atom"}


@dataclass(frozen=True)
class Abstract:
    title: str
    abstract: str
    year: str


def _text(node: ET.Element | None) -> str:
    return " ".join((node.text or "").split()) if node is not None else ""


def read_abstract(raw_dir: Path, arxiv_id: str) -> Abstract | None:
    """The cached Atom entry's title, abstract and year, or None if the paper is not fetched."""
    path = raw_dir / "atom" / arxiv_id.replace("/", "_")
    if not path.exists():
        return None
    entry = ET.fromstring(path.read_text(encoding="utf-8")).find("a:entry", _ATOM)
    if entry is None:
        return None
    return Abstract(
        title=_text(entry.find("a:title", _ATOM)),
        abstract=_text(entry.find("a:summary", _ATOM)),
        year=_text(entry.find("a:published", _ATOM))[:4],
    )
