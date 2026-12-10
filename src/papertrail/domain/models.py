"""Ingestion's data shapes: manifest entries, parsed papers, and claims.

Pure pydantic, no infra (CLAUDE.md rule 5). The LLM fills ``ClaimDraftList``; everything a
draft does not know (its paper, hash, provenance, status) is added when it becomes a ``Claim``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["finding", "method", "limitation", "definition"]
SectionName = Literal["abstract", "introduction", "conclusion", "discussion"]
SectionSource = Literal["arxiv_html", "ar5iv", "abstract_only"]


class ClaimStatus(StrEnum):
    """Claims are never deleted (ADR-0004); re-extraction supersedes them instead."""

    ACTIVE = "active"
    SUPERSEDED = "superseded"


class ManifestEntry(BaseModel):
    """One line of ``data/corpus_manifest.jsonl``. Anchors (the contested pairs) come first."""

    model_config = ConfigDict(frozen=True)

    arxiv_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    topic: str = Field(min_length=1)
    anchor: bool
    pair_key: str | None = None
    # Owner-labelled paper stance (ADR-0017); absent until labelled. Checked against
    # data/topics.yaml by papertrail.catalog.load_manifest.
    stance: str | None = None
    stance_source: str | None = None


class PaperMeta(BaseModel):
    """What the arXiv API says about a paper, plus its manifest tags."""

    model_config = ConfigDict(frozen=True)

    arxiv_id: str
    title: str
    abstract: str
    published: str
    authors: tuple[str, ...]
    topic: str
    anchor: bool
    pair_key: str | None = None
    stance: str | None = None
    stance_source: str | None = None


class Section(BaseModel):
    """One extraction unit: a section, or one chunk of a long section."""

    model_config = ConfigDict(frozen=True)

    name: SectionName
    chunk: int = Field(ge=0)
    text: str = Field(min_length=1)


class ParsedPaper(BaseModel):
    """A paper ready for extraction. ``dropped_chunks`` counts text cut by the per-section cap."""

    model_config = ConfigDict(frozen=True)

    meta: PaperMeta
    source: SectionSource
    sections: tuple[Section, ...]
    dropped_chunks: dict[str, int] = Field(default_factory=dict)


class ClaimDraft(BaseModel):
    """One claim as the extraction model returns it."""

    text: str = Field(min_length=1)
    kind: Kind
    concepts: list[str] = Field(min_length=1, max_length=3)


class ClaimDraftList(BaseModel):
    """The extraction call's schema. An empty list is a valid answer."""

    claims: list[ClaimDraft]


class Claim(BaseModel):
    """A claim with its provenance, ready to write. ``content_hash`` is its identity."""

    model_config = ConfigDict(frozen=True)

    content_hash: str
    arxiv_id: str
    text: str
    kind: Kind
    concepts: tuple[str, ...]
    section: SectionName
    status: ClaimStatus = ClaimStatus.ACTIVE
    extracted_by: str
    extraction_prompt_version: str
