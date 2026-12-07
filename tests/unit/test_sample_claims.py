"""The hand-review sampler's rendering: reproducible, and safe for any claim text.

Would fail to catch: a wrong Cypher query; the sampler's output is read by its owner.
"""

from __future__ import annotations

from scripts.sample_claims import render

ROWS = [
    {"arxiv_id": f"2001.0000{i}v1", "section": "abstract", "kind": "finding", "text": f"c{i}"}
    for i in range(20)
]


def test_same_seed_same_sample_and_verdicts_left_empty() -> None:
    table = render(ROWS, 5, seed=3)
    assert table == render(ROWS, 5, seed=3)
    assert table != render(ROWS, 5, seed=4)
    body = [line for line in table.splitlines() if line.startswith("| ") and "paper" not in line]
    assert len(body) == 5
    assert all(line.endswith("| |") for line in body)


def test_pipes_are_escaped_and_non_ascii_survives() -> None:
    hyphen = "\N{NON-BREAKING HYPHEN}"
    row = {"arxiv_id": "x", "section": "abstract", "kind": "finding", "text": f"a | b {hyphen} c"}
    table = render([row], 1, seed=0)
    assert f"a \\| b {hyphen} c" in table
