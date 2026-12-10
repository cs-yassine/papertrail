"""Topics and manifest stances are validated before anything is ingested (ADR-0017)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from papertrail.catalog import CatalogError, load_manifest, load_topics, position_counts

REPO = Path(__file__).resolve().parents[2]
TOPICS = """
widgets:
  question: "Are widgets real?"
  positions: [real, fake]
  rules: "real if it says so"
"""


def _write(tmp: Path, rows: list[dict[str, object]], topics: str = TOPICS) -> tuple[Path, Path]:
    (tmp / "t.yaml").write_text(topics, encoding="utf-8")
    (tmp / "m.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return tmp / "t.yaml", tmp / "m.jsonl"


def _row(
    i: int, stance: str | None = None, source: str | None = None, topic: str = "widgets"
) -> dict[str, object]:
    return {
        "arxiv_id": f"x{i}",
        "title": "T",
        "topic": topic,
        "anchor": False,
        "stance": stance,
        "stance_source": source,
    }


def test_the_committed_topics_and_manifest_are_valid() -> None:
    topics = load_topics(REPO / "data/topics.yaml")
    assert len(topics) == 3
    assert all(len(t.positions) == 2 for t in topics.values())
    assert load_manifest(REPO / "data/corpus_manifest.jsonl", topics)


def test_an_unknown_stance_fails(tmp_path: Path) -> None:
    t, m = _write(tmp_path, [_row(1, "maybe", "owner")])
    with pytest.raises(CatalogError, match="not allowed"):
        load_manifest(m, load_topics(t))


def test_a_stance_not_from_the_owner_fails(tmp_path: Path) -> None:
    t, m = _write(tmp_path, [_row(1, "real", "model")])
    with pytest.raises(CatalogError, match="stance_source"):
        load_manifest(m, load_topics(t))


def test_an_unknown_topic_fails(tmp_path: Path) -> None:
    t, m = _write(tmp_path, [_row(1, topic="gadgets")])
    with pytest.raises(CatalogError, match="unknown topic"):
        load_manifest(m, load_topics(t))


def test_neutral_is_allowed_and_not_counted_as_a_side(tmp_path: Path) -> None:
    rows = [
        _row(1, "real", "owner"),
        _row(2, "neutral", "owner"),
        _row(3),
        _row(4, "fake", "owner"),
    ]
    t, m = _write(tmp_path, rows)
    topics = load_topics(t)
    assert position_counts(load_manifest(m, topics), topics) == {"widgets": {"real": 1, "fake": 1}}


def test_a_topic_needs_two_positions_besides_neutral(tmp_path: Path) -> None:
    bad = TOPICS.replace("[real, fake]", "[real, neutral]")
    t, _ = _write(tmp_path, [], topics=bad)
    with pytest.raises(CatalogError, match="two distinct positions"):
        load_topics(t)
