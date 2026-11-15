from __future__ import annotations

import pytest

from src.controllers.webster import WebsterConfig, compute_plan


@pytest.fixture
def config() -> WebsterConfig:
    return WebsterConfig(
        lost_time_s=12.0,
        saturation_flow_veh_h=1800.0,
        min_cycle_s=40.0,
        max_cycle_s=120.0,
        fallback_cycle_s=90.0,
        min_green_s=7.0,
    )


def test_numeric_example(config: WebsterConfig) -> None:
    flows = {"north": 450.0, "east": 350.0, "south": 350.0, "west": 190.0}
    plan = compute_plan(flows, config)

    assert plan.flow_ratio_sum == pytest.approx(1340.0 / 1800.0)
    assert plan.cycle_s == pytest.approx(90.0)
    assert plan.total_green_s == pytest.approx(plan.cycle_s - config.lost_time_s)
    assert plan.green_s["north"] == pytest.approx(26.194, abs=1e-3)
    assert plan.green_s["east"] == pytest.approx(20.373, abs=1e-3)
    assert plan.green_s["west"] == pytest.approx(11.060, abs=1e-3)
    assert plan.saturated is False
    assert plan.fallback_reason is None


def test_saturated_demand_uses_fallback(config: WebsterConfig) -> None:
    flows = {"north": 600.0, "east": 600.0, "south": 600.0, "west": 600.0}
    plan = compute_plan(flows, config)

    assert plan.saturated is True
    assert plan.cycle_s == config.fallback_cycle_s
    assert plan.fallback_reason is not None
    for green in plan.green_s.values():
        assert green == pytest.approx((config.fallback_cycle_s - config.lost_time_s) / 4)


def test_zero_demand_respects_minimum_green(config: WebsterConfig) -> None:
    flows = {"north": 0.0, "east": 0.0, "south": 0.0, "west": 0.0}
    plan = compute_plan(flows, config)

    assert plan.saturated is False
    assert plan.cycle_s == pytest.approx(40.0)
    for green in plan.green_s.values():
        assert green == pytest.approx(config.min_green_s)


def test_green_bounds_hold_on_skewed_demand(config: WebsterConfig) -> None:
    flows = {"north": 1700.0, "east": 10.0, "south": 10.0, "west": 10.0}
    plan = compute_plan(flows, config)

    assert plan.cycle_s <= config.max_cycle_s
    assert plan.total_green_s == pytest.approx(plan.cycle_s - config.lost_time_s)
    for green in plan.green_s.values():
        assert green >= config.min_green_s
        assert green <= plan.cycle_s


def test_exact_fill_does_not_report_a_fallback(config: WebsterConfig) -> None:
    plan = compute_plan({"NS": 450.0, "EW": 300.0}, config)

    assert plan.green_s == pytest.approx({"NS": 16.8, "EW": 11.2})
    assert sum(plan.green_s.values()) == pytest.approx(plan.cycle_s - config.lost_time_s)
    assert plan.fallback_reason is None


def test_negative_flow_rejected(config: WebsterConfig) -> None:
    with pytest.raises(ValueError):
        compute_plan({"north": -1.0}, config)


def test_empty_flows_rejected(config: WebsterConfig) -> None:
    with pytest.raises(ValueError):
        compute_plan({}, config)


def test_invalid_cycle_bounds_rejected() -> None:
    with pytest.raises(ValueError):
        WebsterConfig(
            lost_time_s=12.0,
            saturation_flow_veh_h=1800.0,
            min_cycle_s=120.0,
            max_cycle_s=40.0,
            fallback_cycle_s=60.0,
            min_green_s=7.0,
        )
