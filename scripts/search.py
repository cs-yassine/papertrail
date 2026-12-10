"""Debug view of hybrid retrieval: `make search Q="..."`. No LLM call; prints score, leg, via."""

from __future__ import annotations

import argparse
import asyncio
import io
import sys

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.retrieval.hybrid import format_hits, retriever_from_settings


async def main(query: str) -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        print(format_hits(await retriever_from_settings(s, driver).ainvoke(query)))
    finally:
        await driver.close()


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):  # claim text has Unicode; Windows consoles
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query")
    asyncio.run(main(parser.parse_args().query))
