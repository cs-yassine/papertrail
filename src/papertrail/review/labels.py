"""Append-only label CSVs under docs/reviews/: one row per answer, the latest row per key wins.

Saving after every answer means a closed browser tab loses nothing, and re-opening resumes
from the file. Rows are never rewritten, so the CSV is also the labelling history.
"""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

REVIEWS_DIR = Path("docs/reviews")


class LabelPathError(ValueError):
    """A label file outside docs/reviews/, which the workbench must never write."""


@dataclass(frozen=True)
class LabelStore:
    path: Path
    key: str  # e.g. "arxiv_id" or "content_hash"
    value: str  # e.g. "stance" or "verdict"

    def __post_init__(self) -> None:
        if self.path.suffix != ".csv" or self.path.parent.name != REVIEWS_DIR.name:
            raise LabelPathError(f"{self.path}: labels are written only as docs/reviews/*.csv")

    @property
    def fields(self) -> tuple[str, str, str, str]:
        return (self.key, self.value, "note", "labelled_at")

    def latest(self) -> dict[str, dict[str, str]]:
        """Key → its most recent row. Empty if the file does not exist yet."""
        if not self.path.exists():
            return {}
        with self.path.open(encoding="utf-8", newline="") as f:
            return {row[self.key]: row for row in csv.DictReader(f)}

    def save(self, key: str, value: str, note: str = "", now: datetime | None = None) -> None:
        new = not self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.fields)
            if new:
                writer.writeheader()
            stamp = (now or datetime.now(UTC)).isoformat(timespec="seconds")
            writer.writerow(
                {self.key: key, self.value: value, "note": note.strip(), "labelled_at": stamp}
            )

    def next_unlabelled(self, keys: Sequence[str], skip: frozenset[str] = frozenset()) -> int:
        """Index of the first key with no row (or only a ``skip`` value), else len(keys)."""
        done = {k for k, row in self.latest().items() if row[self.value] not in skip}
        return next((i for i, k in enumerate(keys) if k not in done), len(keys))
