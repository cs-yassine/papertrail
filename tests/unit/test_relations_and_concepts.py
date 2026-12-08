"""Pair identity and concept names (pure).

Would fail to catch: whether the graph writes use these (the integration tests check rows).
"""

from __future__ import annotations

import pytest

from papertrail.domain.concepts import normalize_concept_name
from papertrail.domain.relations import DISAGREEMENTS, AdjudicationBatch, Relation, canonical_pair


def test_canonical_pair_is_order_invariant_and_lowest_hash_first() -> None:
    assert canonical_pair("b" * 64, "a" * 64) == ("a" * 64, "b" * 64)
    assert canonical_pair("a" * 64, "b" * 64) == canonical_pair("b" * 64, "a" * 64)


def test_a_claim_never_pairs_with_itself() -> None:
    with pytest.raises(ValueError):
        canonical_pair("a" * 64, "a" * 64)


def test_verdicts_parse_from_lowercase_labels() -> None:
    batch = AdjudicationBatch.model_validate(
        {"verdicts": [{"candidate": 1, "relation": "contradicts", "rationale": "x"}]}
    )
    assert batch.verdicts[0].relation is Relation.CONTRADICTS


def test_disputes_is_a_disagreement_and_neither_supports_nor_neither_are() -> None:
    assert Relation("disputes") is Relation.DISPUTES
    assert {Relation.CONTRADICTS, Relation.DISPUTES} == DISAGREEMENTS


def test_concept_variants_merge_but_synonyms_do_not() -> None:
    assert normalize_concept_name(" Emergent  Abilities. ") == "emergent abilities"
    assert normalize_concept_name('"Emergent abilities"') == "emergent abilities"
    assert normalize_concept_name("emergence") != normalize_concept_name("emergent abilities")
