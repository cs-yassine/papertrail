"""Linking-cost projection and the lever policy (pure).

Would fail to catch: wrong *inputs*. They are measured by scripts/project_linking.py, and the
measured values are committed in docs/costs.md.
"""

from __future__ import annotations

import pytest

from papertrail.domain.projection import (
    LeverPolicy,
    LeverState,
    LinkingInputs,
    LinkingProjection,
    ProviderQuota,
    apply_levers,
    project_linking,
)

Q = (ProviderQuota(name="a", tpd=200_000, rpd=1_000),)


def _inputs(**kw: object) -> LinkingInputs:
    base: dict[str, object] = {
        "claims_per_paper": 10,
        "target_papers": 100,
        "frac_with_candidates": 0.5,
        "frac_floor": 0.8,
        "tokens_per_call": 100,
        "quotas": Q,
        "utilisation": 0.8,
    }
    return LinkingInputs.model_validate(base | kw)


def test_floor_applies_and_both_bounds_are_computed() -> None:
    p = project_linking(_inputs())
    assert p.calls == 800  # 10 x 100 x max(0.5, 0.8)
    assert p.tokens == 80_000
    assert p.days_token_bound == pytest.approx(80_000 / 160_000)
    assert p.days_request_bound == pytest.approx(800 / 800)
    assert p.binding == "requests"
    assert p.days == pytest.approx(1.0)


def test_token_bound_when_calls_are_heavy_and_buckets_add_up() -> None:
    two = (*Q, ProviderQuota(name="b", tpd=200_000, rpd=1_000))
    p = project_linking(_inputs(tokens_per_call=1_000, quotas=two))
    assert p.binding == "tokens"
    assert p.days == pytest.approx(800_000 / 320_000)


POLICY = LeverPolicy(
    max_days=3, l1_candidates_k=3, min_sim_step=0.02, min_sim_ceiling=0.78, l3_target_papers=60
)
START = LeverState(candidates_k=5, min_sim=0.70, target_papers=100)


def _proj(days: float, binding: str = "tokens") -> LinkingProjection:
    tok, req = (days, days / 2) if binding == "tokens" else (days / 2, days)
    return LinkingProjection(calls=1, tokens=1, days_token_bound=tok, days_request_bound=req)


def test_no_lever_when_already_under() -> None:
    d = apply_levers(START, POLICY, lambda s: _proj(1))
    assert d.outcome == "under" and d.steps == [] and d.final_state == START


def test_l1_alone_can_be_enough() -> None:
    d = apply_levers(START, POLICY, lambda s: _proj(2 if s.candidates_k == 3 else 5))
    assert d.outcome == "under" and d.fired == ["L1"]
    assert d.final_state.candidates_k == 3


def test_l1_is_skipped_when_requests_bind() -> None:
    def proj(s: LeverState) -> LinkingProjection:
        return _proj(2 if s.min_sim >= 0.74 else 5, binding="requests")

    d = apply_levers(START, POLICY, proj)
    assert "L1" not in d.fired and d.final_state.candidates_k == 5
    assert d.final_state.min_sim == pytest.approx(0.74)
    assert d.outcome == "under"


def test_l2_stops_at_the_ceiling_then_l3_then_ask() -> None:
    d = apply_levers(START, POLICY, lambda s: _proj(9))
    l2 = [s.state.min_sim for s in d.steps if s.lever == "L2"]
    assert l2 == pytest.approx([0.72, 0.74, 0.76, 0.78])  # exactly up to the ceiling
    assert max(l2) <= POLICY.min_sim_ceiling
    assert d.fired == ["L1", "L2", "L3"]
    assert d.final_state.target_papers == 60
    assert d.outcome == "ask"  # no invented fourth lever


def test_l3_can_rescue() -> None:
    d = apply_levers(START, POLICY, lambda s: _proj(2 if s.target_papers == 60 else 9))
    assert d.outcome == "under" and d.steps[-1].lever == "L3"


def test_already_at_the_ceiling_means_no_l2_step() -> None:
    at_ceiling = START.model_copy(update={"min_sim": 0.78})
    d = apply_levers(at_ceiling, POLICY, lambda s: _proj(9))
    assert "L2" not in d.fired
