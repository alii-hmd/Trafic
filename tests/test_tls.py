from __future__ import annotations

import pytest

from src.env.tls import build_program, critical_group_flows


def test_critical_flow_is_the_larger_arm() -> None:
    flows = {"north": 300.0, "south": 120.0, "east": 90.0, "west": 240.0}
    critical = critical_group_flows(flows, {"NS": ["north", "south"], "EW": ["east", "west"]})

    assert critical == {"NS": 300.0, "EW": 240.0}


def test_missing_arm_is_rejected() -> None:
    with pytest.raises(KeyError, match="west"):
        critical_group_flows(
            {"north": 300.0, "south": 300.0, "east": 300.0},
            {"NS": ["north", "south"], "EW": ["east", "west"]},
        )


def test_green_phases_take_the_plan_durations() -> None:
    phases = [
        {"index": 0, "name": "NS_GREEN", "state": "GGGG", "duration_s": 42},
        {"index": 1, "name": "NS_YELLOW", "state": "yyyy", "duration_s": 3},
        {"index": 2, "name": "ALL_RED_NS_EW", "state": "rrrr", "duration_s": 2},
        {"index": 3, "name": "EW_GREEN", "state": "GGGG", "duration_s": 42},
    ]
    program = build_program(phases, {"NS": 18.0, "EW": 17.5})

    assert [phase["duration_s"] for phase in program] == [18.0, 3.0, 2.0, 17.5]
    assert program[0]["state"] == "GGGG"
    assert program[1]["name"] == "NS_YELLOW"


def test_green_phase_without_a_plan_is_rejected() -> None:
    phases = [{"index": 0, "name": "NS_GREEN", "state": "GGGG", "duration_s": 42}]

    with pytest.raises(KeyError, match="NS"):
        build_program(phases, {"EW": 20.0})
