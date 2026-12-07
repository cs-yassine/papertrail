"""Print a random sample of active claims for the hand review (`docs/reviews/p2_claims.md`).

    uv run python scripts/sample_claims.py            # 10 claims, seed 0
    uv run python scripts/sample_claims.py --n 10 --seed 7

Output is a Markdown table with an empty verdict column. The **owner** fills in the verdicts;
this script only samples. The seed makes the sample reproducible, so it can be named in the PR.
"""

from __future__ import annotations

import argparse
import asyncio
import random

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings

_ACTIVE = """
MATCH (p:Paper)-[:HAS_CLAIM]->(c:Claim {status: 'active'})
RETURN c.content_hash AS hash, p.arxiv_id AS arxiv_id, c.section AS section,
       c.kind AS kind, c.text AS text
ORDER BY c.content_hash
"""


async def main(n: int, seed: int) -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        async with driver.session(database=s.neo4j_database) as session:
            result = await session.run(_ACTIVE)
            rows = [r.data() async for r in result]
    finally:
        await driver.close()
    if len(rows) < n:
        raise SystemExit(f"only {len(rows)} active claims in the graph, asked for {n}")
    sample = random.Random(seed).sample(rows, n)
    print(f"Sample of {n} active claims (seed {seed}, of {len(rows)} total)\n")
    print("| # | paper | section | kind | claim | verdict (owner) |")
    print("|---|---|---|---|---|---|")
    for i, r in enumerate(sample, 1):
        text = r["text"].replace("|", "\\|")
        print(f"| {i} | {r['arxiv_id']} | {r['section']} | {r['kind']} | {text} | |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    asyncio.run(main(args.n, args.seed))
