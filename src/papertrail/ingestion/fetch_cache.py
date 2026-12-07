"""On-disk cache of everything fetched from arXiv, so nothing is fetched twice.

A miss that was *checked* (no HTML for this paper) is cached too, as a marker file: a re-run
must not retry it. Files live under ``var/raw/`` (gitignored): fetched pages are other people's
papers and are never committed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

_ABSENT_SUFFIX = ".absent"


@dataclass(frozen=True)
class CachedFetch:
    body: str | None  # None: fetched before, and nothing usable was there


class FetchCache:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, kind: str, key: str) -> Path:
        safe = key.replace("/", "_")  # old-style IDs like "cs/0101001"
        return self.root / kind / safe

    def get(self, kind: str, key: str) -> CachedFetch | None:
        path = self._path(kind, key)
        if path.exists():
            return CachedFetch(path.read_text(encoding="utf-8"))
        if path.with_name(path.name + _ABSENT_SUFFIX).exists():
            return CachedFetch(None)
        return None

    def put(self, kind: str, key: str, body: str | None) -> None:
        path = self._path(kind, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        if body is None:
            path.with_name(path.name + _ABSENT_SUFFIX).touch()
        else:
            path.write_text(body, encoding="utf-8")
