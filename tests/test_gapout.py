from __future__ import annotations

import pytest

from src.controllers.gapout import (
    GapOutConfig,
    GapOutController,
    crossed_arms,
    gap_out_decision,
)


@pytest.fixture
def timing() -> GapOutConfig:
    return GapOutConfig(
        min_green_s=7.0,
        unit_extension_s=3.0,
        max_green_s=60.0,
        step_length_s=1.0,
    )


def test_minimum_green_is_a_hard_floor(timing: GapOutConfig) -> None:
    assert gap_out_decision(6.9, -2.0, timing) is None


def test_gap_out_when_extension_expires_after_minimum(timing: GapOutConfig) -> None:
    assert gap_out_decision(7.0, 0.0, timing) == "gap_out"
    assert gap_out_decision(12.0, -1.0, timing) == "gap_out"


def test_live_actuation_keeps_the_green(timing: GapOutConfig) -> None:
    assert gap_out_decision(20.0, 2.5, timing) is None


def test_maximum_green_wins_over_a_live_actuation(timing: GapOutConfig) -> None:
    assert gap_out_decision(60.0, 3.0, timing) == "max_out"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_green_s": 0.0},
        {"unit_extension_s": 0.0},
        {"max_green_s": 7.0},
        {"unit_extension_s": 61.0},
        {"step_length_s": 0.0},
    ],
)
def test_invalid_timing_is_rejected(kwargs: dict[str, float]) -> None:
    values = {
        "min_green_s": 7.0,
        "unit_extension_s": 3.0,
        "max_green_s": 60.0,
        "step_length_s": 1.0,
    }
    values.update(kwargs)
    with pytest.raises(ValueError):
        GapOutConfig(**values)


def test_crossed_arms_ignores_lane_changes_and_unknown_lanes() -> None:
    incoming = {"north": ["north_in_0", "north_in_1"], "south": ["south_in_0"]}
    previous = {"a": "north_in_0", "b": "north_in_1", "c": "north_in_0", "d": "unknown"}
    current = {
        "a": "north_in_1",  # lane change inside the incoming edge
        "b": ":center_0_0",  # crossed the stop line
        "c": "north_in_0",  # still waiting
        "d": "north_in_0",  # unknown previous lane
    }

    assert crossed_arms(previous, current, incoming) == {"north": 1}


def test_controller_maps_green_phases_and_legal_transitions(
    timing: GapOutConfig,
) -> None:
    phases = [
        {"index": 0, "name": "NS_GREEN", "state": "GGGG", "duration_s": 42},
        {"index": 1, "name": "NS_YELLOW", "state": "yyyy", "duration_s": 3},
        {"index": 2, "name": "EW_GREEN", "state": "GGGG", "duration_s": 42},
    ]
    controller = GapOutController(
        tls_id="center",
        phases=phases,
        phase_groups={"NS": ["north", "south"], "EW": ["east", "west"]},
        legal_transitions=[(0, 1), (1, 2), (2, 0)],
        incoming_by_arm={"north": ["north_in_0"], "south": ["south_in_0"]},
        config=timing,
    )

    assert controller.served_arms(0) == {"north", "south"}
    assert controller.served_arms(1) == set()
    assert controller.next_phase(0) == 1
    assert controller.next_phase(2) == 0
