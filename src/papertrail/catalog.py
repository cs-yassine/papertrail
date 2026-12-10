"""Load the curated corpus files: ``data/topics.yaml`` and ``data/corpus_manifest.jsonl``.

Read-only and free of infra imports, so ingestion, scripts and the review workbench share one
validated view of topics, positions and paper stances (ADR-0017).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

import yaml

from papertrail.domain.models import ManifestEntry
from papertrail.domain.topics import NEUTRAL, TopicDef, stance_error


class CatalogError(ValueError):
    """A topics or manifest file that breaks the stance rules."""


def load_topics(path: Path) -> dict[str, TopicDef]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not raw:
        raise CatalogError(f"{path}: expected a mapping of topic id -> definition")
    topics = {str(k): TopicDef.model_validate({"id": k, **v}) for k, v in raw.items()}
    for t in topics.values():
        if len(set(t.positions)) != 2 or NEUTRAL in t.positions:
            raise CatalogError(f"{path}: {t.id} needs two distinct positions besides {NEUTRAL!r}")
    return topics


def load_manifest(path: Path, topics: Mapping[str, TopicDef]) -> list[ManifestEntry]:
    lines = path.read_text(encoding="utf-8").splitlines()
    entries = [ManifestEntry.model_validate(json.loads(line)) for line in lines if line.strip()]
    ids = [e.arxiv_id for e in entries]
    if len(ids) != len(set(ids)):
        raise CatalogError(f"{path}: duplicate arxiv_id in the manifest")
    errors = [
        f"{e.arxiv_id}: {err}"
        for e in entries
        if (err := stance_error(topics, e.topic, e.stance, e.stance_source))
    ]
    if errors:
        raise CatalogError(f"{path}: " + "; ".join(errors))
    return entries


def position_counts(
    entries: Sequence[ManifestEntry], topics: Mapping[str, TopicDef]
) -> dict[str, dict[str, int]]:
    """Papers per position, per topic (neutral and unlabelled papers are not counted)."""
    counts = Counter((e.topic, e.stance) for e in entries if e.stance and e.stance != NEUTRAL)
    return {t.id: {p: counts[(t.id, p)] for p in t.positions} for t in topics.values()}
