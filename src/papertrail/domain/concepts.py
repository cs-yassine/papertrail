"""Concept names: one ``(:Concept)`` node per normalised name.

Extraction returns 1-3 short noun phrases per claim. Normalising the same way as claim text
(Unicode form, case, whitespace, trailing punctuation) merges trivial variants such as
"Emergent abilities." and "emergent  abilities"; it deliberately does not merge synonyms.
"""

from __future__ import annotations

from papertrail.domain.hashing import normalize_claim_text

_QUOTES = "\"'`" + "".join(
    (
        "\N{LEFT SINGLE QUOTATION MARK}",
        "\N{RIGHT SINGLE QUOTATION MARK}",
        "\N{LEFT DOUBLE QUOTATION MARK}",
        "\N{RIGHT DOUBLE QUOTATION MARK}",
    )
)


def normalize_concept_name(name: str) -> str:
    return normalize_claim_text(name.strip(_QUOTES)).strip(_QUOTES).strip()
