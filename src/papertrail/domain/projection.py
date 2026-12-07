"""Linking-cost projection and the pre-agreed lever policy (docs/plan-p0-p3.md, ADR-0011).

Pure arithmetic. Every input is measured by ``scripts/project_linking.py``; nothing here
guesses. The levers run in a fixed order, re-projecting after each, and stop as soon as the
projection is under the trigger:

- **L1:** fewer candidates per call (cuts tokens). Skipped when the projection is
  request-bound, because it does not change the call count.
- **L2:** raise the similarity threshold in steps (cuts calls), never above the ceiling.
- **L3:** a smaller corpus.

Still over after L3 → ``"ask"``. There is no invented fourth lever.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ProviderQuota(BaseModel):
    """One daily bucket ADJUDICATE may draw on (primary or fallback model)."""

    model_config = ConfigDict(frozen=True)

    name: str
    tpd: int = Field(gt=0)
    rpd: int = Field(gt=0)


class LinkingInputs(BaseModel):
    model_config = ConfigDict(frozen=True)

    claims_per_paper: float = Field(ge=0)
    target_papers: int = Field(ge=0)
    frac_with_candidates: float = Field(ge=0, le=1)  # measured: anchors with >= 1 candidate
    frac_floor: float = Field(ge=0, le=1)  # pessimistic floor: the fraction grows with N
    tokens_per_call: float = Field(ge=0)
    quotas: tuple[ProviderQuota, ...] = Field(min_length=1)
    utilisation: float = Field(gt=0, le=1)


class LinkingProjection(BaseModel):
    model_config = ConfigDict(frozen=True)

    calls: int
    tokens: int
    days_token_bound: float
    days_request_bound: float

    @property
    def days(self) -> float:
        return max(self.days_token_bound, self.days_request_bound)

    @property
    def binding(self) -> Literal["tokens", "requests"]:
        return "tokens" if self.days_token_bound >= self.days_request_bound else "requests"


def project_linking(inputs: LinkingInputs) -> LinkingProjection:
    frac = max(inputs.frac_with_candidates, inputs.frac_floor)
    calls = math.ceil(inputs.claims_per_paper * inputs.target_papers * frac)
    tokens = math.ceil(calls * inputs.tokens_per_call)
    daily_tokens = sum(q.tpd for q in inputs.quotas) * inputs.utilisation
    daily_requests = sum(q.rpd for q in inputs.quotas) * inputs.utilisation
    return LinkingProjection(
        calls=calls,
        tokens=tokens,
        days_token_bound=tokens / daily_tokens,
        days_request_bound=calls / daily_requests,
    )


class LeverState(BaseModel):
    """The three knobs the levers move."""

    model_config = ConfigDict(frozen=True)

    candidates_k: int = Field(ge=1)
    min_sim: float
    target_papers: int = Field(ge=1)


class LeverPolicy(BaseModel):
    """The limits, all from config (D4 and the spike-derived guards)."""

    model_config = ConfigDict(frozen=True)

    max_days: float = Field(gt=0)
    l1_candidates_k: int = Field(ge=1)
    min_sim_step: float = Field(gt=0)
    min_sim_ceiling: float
    l3_target_papers: int = Field(ge=1)


class LeverStep(BaseModel):
    lever: Literal["L1", "L2", "L3"]
    state: LeverState
    projection: LinkingProjection


class LeverDecision(BaseModel):
    initial: LinkingProjection
    steps: list[LeverStep]
    final_state: LeverState
    outcome: Literal["under", "ask"]

    @property
    def fired(self) -> list[str]:
        return sorted({s.lever for s in self.steps})


Projector = Callable[[LeverState], LinkingProjection]


def apply_levers(start: LeverState, policy: LeverPolicy, project: Projector) -> LeverDecision:
    """``project`` re-measures the inputs for a state (e.g. candidate counts at a new
    threshold) and projects them. Every loop here is bounded by an explicit step count."""
    initial = project(start)
    steps: list[LeverStep] = []
    state, current = start, initial

    def under(p: LinkingProjection) -> bool:
        return p.days <= policy.max_days

    def done(outcome: Literal["under", "ask"]) -> LeverDecision:
        return LeverDecision(initial=initial, steps=steps, final_state=state, outcome=outcome)

    if under(current):
        return done("under")

    # L1: tokens only. Pointless when requests bind.
    if current.binding == "tokens" and state.candidates_k > policy.l1_candidates_k:
        state = state.model_copy(update={"candidates_k": policy.l1_candidates_k})
        current = project(state)
        steps.append(LeverStep(lever="L1", state=state, projection=current))
        if under(current):
            return done("under")

    # L2: raise the threshold in steps, never past the ceiling.
    base = state.min_sim
    # round() absorbs float noise, so a ceiling exactly n steps away allows n raises.
    max_raises = max(math.floor(round((policy.min_sim_ceiling - base) / policy.min_sim_step, 9)), 0)
    for i in range(1, max_raises + 1):
        state = state.model_copy(update={"min_sim": round(base + i * policy.min_sim_step, 6)})
        current = project(state)
        steps.append(LeverStep(lever="L2", state=state, projection=current))
        if under(current):
            return done("under")

    # L3: a smaller corpus (anchors are first in the manifest, so they survive the cut).
    if state.target_papers > policy.l3_target_papers:
        state = state.model_copy(update={"target_papers": policy.l3_target_papers})
        current = project(state)
        steps.append(LeverStep(lever="L3", state=state, projection=current))
        if under(current):
            return done("under")

    return done("ask")
