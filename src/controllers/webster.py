"""Webster calibrated fixed-time signal plan.

Cycle length follows C0 = (1.5 L + 5) / (1 - Y), where L is total lost time in
seconds and Y is the sum of critical flow ratios q_i / s_i. Effective green is
allocated in proportion to the critical flow ratios. The plan is computed once
from calibration demand and then held fixed, so the controller is not adaptive.

Reference: Webster, F. V. (1958). Traffic Signal Settings. Road Research
Technical Paper 39, HMSO, London.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class WebsterConfig:
    """Configuration of the fixed-time plan.

    lost_time_s counts every interval in the cycle that carries no useful green:
    startup lost time, yellow and all-red. saturation_flow_veh_h is the assumed
    saturation flow of one approach, in vehicles per hour of green.
    """

    lost_time_s: float
    saturation_flow_veh_h: float
    min_cycle_s: float
    max_cycle_s: float
    fallback_cycle_s: float
    min_green_s: float

    def __post_init__(self) -> None:
        if self.lost_time_s < 0:
            raise ValueError("lost_time_s must be non negative")
        if self.saturation_flow_veh_h <= 0:
            raise ValueError("saturation_flow_veh_h must be positive")
        if self.min_cycle_s <= 0:
            raise ValueError("min_cycle_s must be positive")
        if self.max_cycle_s < self.min_cycle_s:
            raise ValueError("max_cycle_s must be at least min_cycle_s")
        if not self.min_cycle_s <= self.fallback_cycle_s <= self.max_cycle_s:
            raise ValueError("fallback_cycle_s must lie inside the cycle bounds")
        if self.min_green_s <= 0:
            raise ValueError("min_green_s must be positive")


@dataclass(frozen=True)
class WebsterPlan:
    cycle_s: float
    green_s: dict[str, float]
    critical_flow_ratios: dict[str, float]
    flow_ratio_sum: float
    saturated: bool
    fallback_reason: str | None

    @property
    def total_green_s(self) -> float:
        return sum(self.green_s.values())


def _clip(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def compute_plan(flows_veh_h: Mapping[str, float], config: WebsterConfig) -> WebsterPlan:
    """Compute a Webster plan from critical approach flows in vehicles per hour."""
    if not flows_veh_h:
        raise ValueError("at least one approach is required")

    ratios: dict[str, float] = {}
    for approach, flow in flows_veh_h.items():
        if flow < 0:
            raise ValueError(f"flow for {approach} must be non negative")
        ratios[approach] = flow / config.saturation_flow_veh_h

    ratio_sum = sum(ratios.values())
    approach_count = len(ratios)
    min_total_green = approach_count * config.min_green_s
    fallback_reason: str | None = None
    equal_split = ratio_sum >= 1 or ratio_sum == 0

    if ratio_sum >= 1:
        cycle = config.fallback_cycle_s
        fallback_reason = "demand is at or above capacity, fallback cycle applied"
    else:
        cycle = (1.5 * config.lost_time_s + 5.0) / (1.0 - ratio_sum)
        cycle = _clip(cycle, config.min_cycle_s, config.max_cycle_s)

    floor_cycle = config.lost_time_s + min_total_green
    if cycle < floor_cycle:
        cycle = _clip(floor_cycle, config.min_cycle_s, config.max_cycle_s)
        if fallback_reason is None:
            fallback_reason = "cycle raised to fit minimum green on every approach"

    available = cycle - config.lost_time_s
    if available < min_total_green:
        raise ValueError(
            "cycle bounds cannot satisfy minimum green on every approach"
        )

    if not equal_split:
        green = {
            approach: ratio / ratio_sum * available for approach, ratio in ratios.items()
        }
    else:
        green = {approach: available / approach_count for approach in ratios}

    green = {
        approach: max(value, config.min_green_s) for approach, value in green.items()
    }

    excess = sum(green.values()) - available
    if excess > 1e-9:
        slack = {
            approach: value - config.min_green_s for approach, value in green.items()
        }
        slack_total = sum(slack.values())
        if slack_total <= 0:
            raise ValueError("green times exceed the cycle with no slack to reduce")
        green = {
            approach: value - excess * slack[approach] / slack_total
            for approach, value in green.items()
        }
        fallback_reason = fallback_reason or "green times reduced to fit the cycle"

    return WebsterPlan(
        cycle_s=cycle,
        green_s=green,
        critical_flow_ratios=ratios,
        flow_ratio_sum=ratio_sum,
        saturated=ratio_sum >= 1,
        fallback_reason=fallback_reason,
    )
