"""Claim identity: the paper is part of the hash; trivial text variants are not.

Would fail to catch: semantically identical claims worded differently get different hashes.
That is intended (ADR-0003); re-keying handles it.
"""

from __future__ import annotations

import pytest

from papertrail.domain.hashing import claim_content_hash, normalize_claim_text

CLAIM = "Chain-of-thought prompting improves GSM8K accuracy."


def test_same_text_in_two_papers_gives_two_hashes() -> None:
    assert claim_content_hash("2201.11903v6", CLAIM) != claim_content_hash("2205.11916v4", CLAIM)


@pytest.mark.parametrize(
    "variant",
    [
        "chain-of-thought prompting improves gsm8k accuracy",
        "  Chain-of-thought   prompting\nimproves GSM8K accuracy.  ",
        "Chain-of-thought prompting improves GSM8K accuracy;",
        "\N{FULLWIDTH LATIN CAPITAL LETTER C}hain-of-thought prompting improves GSM8K accuracy.",
    ],
)
def test_trivial_variants_give_the_same_hash(variant: str) -> None:
    assert claim_content_hash("2201.11903v6", variant) == claim_content_hash("2201.11903v6", CLAIM)


def test_a_real_wording_change_gives_a_new_hash() -> None:
    reworded = "Chain-of-thought prompting raises GSM8K accuracy."
    assert claim_content_hash("2201.11903v6", reworded) != claim_content_hash("2201.11903v6", CLAIM)


def test_id_and_text_cannot_be_shifted_into_each_other() -> None:
    assert claim_content_hash("2201.1", "1903 claim") != claim_content_hash("2201.11903", " claim")


def test_normalization_keeps_inner_punctuation() -> None:
    assert normalize_claim_text("Accuracy: 57.1%, up from 17.9%.") == (
        "accuracy: 57.1%, up from 17.9%"
    )
