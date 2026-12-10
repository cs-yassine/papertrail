"""Write the manifest's owner-labelled stances onto existing (:Paper) nodes (`make apply-stances`).

Ingest skips papers it has already written, so stances labelled after a paper was ingested
reach the graph through this script. No LLM call, no claim touched; a re-run sets the same
values and changes nothing. Prints papers per position from the manifest and flags any topic
position below STANCE_MIN_PER_POSITION.
"""

from __future__ import annotations

import asyncio

from neo4j import AsyncGraphDatabase

from papertrail import catalog
from papertrail.config import get_settings
from papertrail.ingestion.stances import apply_stances


async def run() -> None:
    s = get_settings()
    topics = catalog.load_topics(s.topics_path)
    entries = catalog.load_manifest(s.ingest_manifest_path, topics)
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        result = await apply_stances(driver, s.neo4j_database, entries)
    finally:
        await driver.close()
    print(f"Papers in the graph given a stance: {result.matched} (changed: {result.changed})")
    print(f"Manifest entries without a stance yet: {sum(e.stance is None for e in entries)}")
    for topic, counts in catalog.position_counts(entries, topics).items():
        low = [p for p, n in counts.items() if n < s.stance_min_per_position]
        flag = f"  BELOW {s.stance_min_per_position}: {low}" if low else ""
        print(f"  {topic}: {counts}{flag}")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
