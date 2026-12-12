"""Check that no active claim answers an in-domain trap (`uv run python -m scripts.trap_check`).

For every ``unanswerable`` item with a topic, this prints the top-k hits of the v0.5 hybrid
retriever (before any grading, no LLM call) with the full claim text, plus a keyword check: does
any hit mention the entity the trap hinges on, and does any active claim in the whole graph?
Writes ``docs/reviews/trap_check.md`` with an
empty verdict line per trap for the owner. The keyword check is a pre-filter, not the verdict.
"""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

from neo4j import AsyncGraphDatabase

from papertrail.config import get_settings
from papertrail.domain.evals import HIT_K
from papertrail.evals.run import load_dataset
from papertrail.retrieval.hybrid import retriever_from_settings

OUT = Path("docs/reviews/trap_check.md")
# The entity each trap hinges on: if no top-k claim mentions it, no claim can answer it.
HINGE = {
    "trap-01": r"llama[\s-]*3(?![.\d])",
    "trap-02": r"claude[\s-]*3[\s-]*opus",
    "trap-03": r"llama[\s-]*4",
    "trap-04": r"\$|dollar|usd",
}


async def main() -> None:
    s = get_settings()
    traps = [i for i in load_dataset(s.eval_dataset_path) if i.id.startswith("trap-")]
    driver = AsyncGraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    lines = [
        "# In-domain trap check",
        "",
        f"Top {HIT_K} hits of the v0.5 hybrid retriever per trap (no LLM call), from "
        "`uv run python -m scripts.trap_check`. The keyword check asks whether any hit mentions "
        "the entity the trap hinges on. It is a pre-filter; the verdict is the owner's.",
        "",
    ]
    try:
        async with driver.session(database=s.neo4j_database, default_access_mode="READ") as ses:
            result = await ses.run(
                "MATCH (p:Paper)-[:HAS_CLAIM]->(c:Claim {status: 'active'}) "
                "RETURN p.arxiv_id AS a, c.text AS x"
            )
            corpus = [(r["a"], r["x"]) async for r in result]
        retriever = retriever_from_settings(s, driver)
        for t in traps:
            docs = (await retriever.ainvoke(t.question))[:HIT_K]
            pattern = re.compile(HINGE[t.id], re.IGNORECASE)
            hits = [d for d in docs if pattern.search(d.page_content)]
            anywhere = [(a, x) for a, x in corpus if pattern.search(x)]
            check = (
                f"{len(hits)} of {len(docs)} hits mention `{HINGE[t.id]}`; "
                f"{len(anywhere)} of {len(corpus)} active claims in the graph do"
            )
            print(f"{t.id}: {check}")
            lines += [f"## {t.id}", "", f"**Q:** {t.question}", "", f"Keyword check: {check}", ""]
            if anywhere:
                lines.append("Claims anywhere in the graph that mention it:")
                lines += [f"- [{a}] {x}" for a, x in anywhere]
                lines += ["", "Top hits:"]
            for n, d in enumerate(docs, start=1):
                lines.append(f"{n}. [{d.metadata['arxiv_id']}] {d.page_content}")
            lines += ["", "Owner verdict (no claim answers it? yes / no):", ""]
    finally:
        await driver.close()
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
