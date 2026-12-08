"""Sample CONTRADICTS/DISPUTES/SUPPORTS pairs for the owner's review.

Output: `docs/reviews/p3_relations.md`.

    uv run python -m scripts.review_relations --contradicts 5 --disputes 5 --supports 3 --seed 0 \
        --out docs/reviews/p3_relations.md

Only live edges are sampled: both claims active, via ``retrieval.relations``. Each row shows
both claims, their papers, the cosine, the adjudicator's rationale and the model that
answered. The verdict column is empty: the **owner** fills it in, against the bar committed
in docs/costs.md before the link ran. The seed makes the sample reproducible.
"""

from __future__ import annotations

import argparse
import asyncio
import random
from pathlib import Path

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.retrieval.relations import active_relations


def _cell(value: object) -> str:
    return str(value).replace("|", "\|").replace("\n", " ")


def render(rows: list[dict[str, object]], counts: dict[str, int], seed: int) -> str:
    rng = random.Random(seed)
    out = [
        f"Sample (seed {seed}) of live typed edges; the verdicts are the owner's, "
        "judged by docs/labelling-guide.md.",
        "",
    ]
    for relation, n in counts.items():
        pool = [r for r in rows if r["relation"] == relation]
        picked = rng.sample(pool, min(n, len(pool)))
        out += [
            f"## {relation}: {len(picked)} of {len(pool)}",
            "",
            "| # | claim A (paper) | claim B (paper) | cosine | rationale (model) "
            "| verdict (owner) |",
            "|---|---|---|---|---|---|",
        ]
        for i, r in enumerate(picked, 1):
            out.append(
                f"| {i} | {_cell(r['lo_text'])} ({r['lo_paper']}) | "
                f"{_cell(r['hi_text'])} ({r['hi_paper']}) | {float(str(r['cosine'])):.3f} | "
                f"{_cell(r['rationale'])} ({r['adjudicated_by']}) | |"
            )
        out.append("")
    return "\n".join(out)


async def main(counts: dict[str, int], seed: int, out: Path | None) -> None:
    s = get_settings()
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    try:
        rows = await active_relations(driver, s.neo4j_database)
    finally:
        await driver.close()
    text = render(rows, counts, seed)
    if out is None:
        print(text)
    else:
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--contradicts", type=int, default=5)
    parser.add_argument("--disputes", type=int, default=5)
    parser.add_argument("--supports", type=int, default=3)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    counts = {"CONTRADICTS": args.contradicts, "DISPUTES": args.disputes, "SUPPORTS": args.supports}
    asyncio.run(main(counts, args.seed, args.out))
