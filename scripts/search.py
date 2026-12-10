"""Debug view of hybrid retrieval: `make search Q="..."`. No LLM call; prints score, leg, via."""

from __future__ import annotations

import argparse
import asyncio
import io
import sys

from neo4j import AsyncGraphDatabase

from papertrail import catalog
from papertrail.config import get_settings
from papertrail.retrieval.embedder import local_embedder
from papertrail.retrieval.hybrid import HybridGraphRetriever, format_hits
from papertrail.retrieval.store import RetrievalStore


async def main(query: str) -> None:
    s = get_settings()
    embedder = local_embedder(s.embedding_model, s.ingest_embed_cache_dir)
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        retriever = HybridGraphRetriever(
            store=RetrievalStore(driver, s.neo4j_database, s.retrieval_overfetch),
            embed=lambda q: embedder.embed([q])[0],
            topics=catalog.load_topics(s.topics_path),
            k=s.retrieval_k,
            rrf_k=s.rrf_k,
            concept_max=s.retrieval_concept_max,
            stance_max=s.retrieval_stance_max,
            max_docs=s.retrieval_max_docs,
        )
        print(format_hits(await retriever.ainvoke(query)))
    finally:
        await driver.close()


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):  # claim text has Unicode; Windows consoles
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    asyncio.run(main(parser.parse_args().query))
