"""The kinds of LLM call the system makes. Routing, budgets and audits are keyed by these."""

from __future__ import annotations

from enum import StrEnum


class Task(StrEnum):
    """One value per distinct LLM call site. Model choice per task lives in config."""

    REWRITE = "rewrite"
    PLAN = "plan"
    GRADE = "grade"
    ADJUDICATE = "adjudicate"
    EXTRACTION = "extraction"
    SYNTHESIZE = "synthesize"
    CRITIQUE = "critique"
    EVAL_JUDGE = "eval_judge"
    GOLD_DRAFT = "gold_draft"  # drafts direct/multi_hop gold items for owner review
