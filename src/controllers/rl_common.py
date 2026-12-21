"""Shared helpers for RL traffic-signal scaffolds.

These helpers keep the MDP boundary explicit: state is built from incoming-lane
halting counts and green-phase timing, actions are keep/end-green, and reward
terms are computed from runner-compatible metrics (waiting increment and
emission/fuel rates in mg/s from TraCI).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Sequence

import numpy as np


@dataclass(frozen=True)
class RLConfig:
    min_green_s: float = 7.0
    unit_extension_s: float = 3.0
    max_green_s: float = 60.0
    step_length_s: float = 1.0
    objective: str = "multi"  # "mono" (waiting only) or "multi" (waiting + emissions)


def queue_counts(traci: Any, incoming_by_arm: Mapping[str, Sequence[str]]) -> Dict[str, int]:
    counts: Dict[str, int] = {arm: 0 for arm in incoming_by_arm}
    lane_to_arm = {lane: arm for arm, lanes in incoming_by_arm.items() for lane in lanes}
    for vid in traci.vehicle.getIDList():
        lane = str(traci.vehicle.getLaneID(vid))
        arm = lane_to_arm.get(lane)
        if arm is None:
            continue
        if float(traci.vehicle.getSpeed(vid)) <= 0.1:
            counts[arm] += 1
    return counts


def build_state(
    q_ns: int,
    q_ew: int,
    elapsed_s: float,
    ext_remaining_s: float,
    min_green_s: float,
    max_green_s: float,
    unit_extension_s: float,
) -> np.ndarray:
    return np.array(
        [
            min(q_ns / 20.0, 2.0),
            min(q_ew / 20.0, 2.0),
            max(0.0, (elapsed_s - min_green_s) / max(max_green_s - min_green_s, 1e-6)),
            ext_remaining_s / max(unit_extension_s, 1e-6),
        ],
        dtype=np.float32,
    )


def reward_from_step(waiting_inc: float, co2_rate_mg_s: float, fuel_rate_mg_s: float, objective: str) -> float:
    """Return step reward.

    mono: waiting only (-waiting_inc seconds). multi: waiting plus small emission/fuel
    penalties from TraCI lane rates (mg/s), matching existing scaffold weighting.
    """
    if objective == "mono":
        return -float(waiting_inc)
    return -float(waiting_inc) - 0.000001 * float(co2_rate_mg_s) - 0.0000001 * float(fuel_rate_mg_s)
