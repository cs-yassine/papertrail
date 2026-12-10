"""The adjudicator's definitions are the labelling guide's, word for word (ADR-0016).

Humans label and review with docs/labelling-guide.md; the model judges with the prompt. If the
two drift apart, model and human verdicts stop being comparable, so this fails first.
What it cannot catch: whether either side applies the definitions well (the relabel and G5).
"""

from __future__ import annotations

import re
from pathlib import Path

from papertrail.domain.relations import Relation
from papertrail.ingestion.relation_linker import (
    ADJUDICATION_PROMPT,
    ADJUDICATION_PROMPT_VERSION,
    ADJUDICATION_RULES,
    GUIDE_DEFINITIONS,
    WORKED_EXAMPLES,
    render_examples,
)

GUIDE = Path(__file__).resolve().parents[3] / "docs" / "labelling-guide.md"
BLOCK = re.compile(r"<!-- definitions:start -->\s*(.*?)\s*<!-- definitions:end -->", re.S)


def _words(text: str) -> str:
    return " ".join(text.split())


def test_prompt_definitions_equal_the_guide_block() -> None:
    match = BLOCK.search(GUIDE.read_text(encoding="utf-8"))
    assert match, "the guide lost its definitions markers"
    assert _words(GUIDE_DEFINITIONS) == _words(match.group(1))


def test_the_prompt_carries_the_definitions_and_every_label() -> None:
    assert GUIDE_DEFINITIONS in ADJUDICATION_RULES
    for relation in Relation:
        assert f"{relation.value}:" in GUIDE_DEFINITIONS
    assert ADJUDICATION_PROMPT_VERSION == "adjudicate-v4"


def test_prompt_examples_equal_the_guide_table() -> None:
    from scripts.relabel_pairs import guide_examples

    table = guide_examples(GUIDE.read_text(encoding="utf-8"))
    assert len(table) == 9
    assert list(WORKED_EXAMPLES) == table
    rendered = ADJUDICATION_PROMPT.format_messages(
        examples=render_examples(), anchor="x", candidates="1. y"
    )
    assert table[0]["a"] in rendered[1].content  # the human message
    assert table[0]["a"] not in rendered[0].content  # never the system role
