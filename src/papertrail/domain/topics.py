"""Contested topics, their two named positions, and the stance rule for manifest papers.

Stances are paper-level and labelled by the owner (ADR-0017): a paper takes one of its topic's
two positions, or ``neutral``. ``unsure`` exists only while labelling and is never written.
Pure: the YAML loader lives in ``papertrail.catalog``.
"""

from __future__ import annotations

from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict, Field

NEUTRAL = "neutral"
OWNER = "owner"


class TopicDef(BaseModel):
    """One contested topic as written in ``data/topics.yaml``."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    question: str = Field(min_length=1)
    positions: tuple[str, str]
    rules: str = Field(min_length=1)

    def allowed(self) -> tuple[str, ...]:
        """The values a paper of this topic may carry: both positions, then neutral."""
        return (*self.positions, NEUTRAL)


def stance_error(
    topics: Mapping[str, TopicDef], topic: str, stance: str | None, source: str | None
) -> str | None:
    """Why a manifest entry's (topic, stance, stance_source) is invalid, or None if it is fine.

    A stance may be absent (not yet labelled); if present it must be allowed for the topic and
    come from the owner.
    """
    if topic not in topics:
        return f"unknown topic {topic!r} (known: {sorted(topics)})"
    if stance is None:
        return None if source is None else "stance_source given without a stance"
    if stance not in topics[topic].allowed():
        return f"stance {stance!r} not allowed for {topic} (allowed: {topics[topic].allowed()})"
    if source != OWNER:
        return f"stance {stance!r} needs stance_source {OWNER!r}, got {source!r}"
    return None
