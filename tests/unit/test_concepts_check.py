"""The concepts check's pure parts: the no-concepts prompt and the pre-registered rule.

Would fail to catch: a live-model difference between the arms; that is what the run measures.
"""

from __future__ import annotations

import pytest
from scripts.concepts_check import judge, without_concepts_rules

from papertrail.ingestion.claim_extractor import EXTRACTION_RULES


def test_no_concepts_rules_differ_from_shipped_only_by_the_concepts_line() -> None:
    plain = without_concepts_rules(EXTRACTION_RULES)
    assert "concepts" not in plain
    assert plain.splitlines() == [
        line for line in EXTRACTION_RULES.splitlines() if "concepts" not in line
    ]


def test_missing_concepts_rule_is_an_error_not_a_silent_copy() -> None:
    with pytest.raises(ValueError, match="exactly once"):
        without_concepts_rules("no such rule here")


def test_rule_fires_strictly_below_the_ratio() -> None:
    assert judge([8, 8], [10, 10], 0.85).suppresses  # 0.80 < 0.85
    at_line = judge([17, 17], [20, 20], 0.85)  # exactly 0.85: not below
    assert not at_line.suppresses
    assert at_line.ratio == pytest.approx(0.85)
    assert not judge([12, 10], [10, 10], 0.85).suppresses  # more claims with concepts


def test_arms_must_cover_the_same_papers() -> None:
    with pytest.raises(ValueError):
        judge([1, 2], [1], 0.85)
    with pytest.raises(ValueError):
        judge([], [], 0.85)
