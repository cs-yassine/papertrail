"""Export the local graph to a versioned JSONL snapshot (`make snapshot-graph`).

    uv run python -m scripts.snapshot_graph                     # whole graph
    uv run python -m scripts.snapshot_graph --papers 2206.07682v2 2304.15004v2

Writes ``var/snapshots/graph-<UTC timestamp>.jsonl`` (gitignored: it holds claim text and
embeddings derived from papers). The format and the importer are in
``papertrail.ingestion.snapshot``. The import into a fresh database is covered by an
integration test. Pushing to Aura is a deployment step (Phase 11), not done here.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import UTC, datetime
from pathlib import Path

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.ingestion.snapshot import export_records, write_jsonl

OUT_DIR = Path("var/snapshots")


async def main(papers: list[str] | None) -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        records = await export_records(driver, s.neo4j_database, papers)
    finally:
        await driver.close()
    path = OUT_DIR / f"graph-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.jsonl"
    write_jsonl(records, path)
    print(f"wrote {path}: {records[0]['counts']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--papers", nargs="*", default=None, help="arXiv IDs (default: all)")
    args = parser.parse_args()
    asyncio.run(main(args.papers))
