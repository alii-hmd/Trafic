"""Translate a Webster plan into a SUMO signal program.

A phase serves two opposing arms, so the critical flow of a group is the larger
of the two arm flows. The plan green of each group replaces the duration of the
matching green phase, and yellow and all-red keep their configured durations.

The lost time in the plan has two parts: startup lost time and the clearance
intervals. Only the clearance intervals are phases. SUMO models the startup part
per vehicle, so the program total is shorter than the plan cycle by that amount.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence


def critical_group_flows(
    arm_flows_veh_h: Mapping[str, float],
    phase_groups: Mapping[str, Sequence[str]],
) -> dict[str, float]:
    """Return the critical flow per phase group, in vehicles per hour."""
    missing = [
        arm
        for arms in phase_groups.values()
        for arm in arms
        if arm not in arm_flows_veh_h
    ]
    if missing:
        names = ", ".join(dict.fromkeys(missing))
        raise KeyError(f"missing flow for arms: {names}")
    return {
        group: max(arm_flows_veh_h[arm] for arm in arms)
        for group, arms in phase_groups.items()
    }


def build_program(
    phases: Sequence[Mapping[str, Any]],
    greens_s: Mapping[str, float],
) -> list[dict[str, Any]]:
    """Return the phase records with the plan greens applied to green phases."""
    program: list[dict[str, Any]] = []
    for phase in phases:
        name = str(phase["name"])
        duration = float(phase["duration_s"])
        if name.endswith("_GREEN"):
            group = name.removesuffix("_GREEN")
            if group not in greens_s:
                raise KeyError(f"no green for phase group {group}")
            duration = round(float(greens_s[group]), 3)
        program.append(
            {
                "index": int(phase["index"]),
                "name": name,
                "state": str(phase["state"]),
                "duration_s": duration,
            }
        )
    return program


def apply_program(
    traci: Any,
    tls_id: str,
    program_id: str,
    program: Sequence[Mapping[str, Any]],
) -> None:
    """Install a static program on a traffic light and switch to it."""
    from traci import constants as tc

    phases = [
        traci.trafficlight.Phase(
            float(phase["duration_s"]),
            str(phase["state"]),
            name=str(phase["name"]),
        )
        for phase in program
    ]
    logic = traci.trafficlight.Logic(
        program_id,
        tc.TRAFFICLIGHT_TYPE_STATIC,
        0,
        phases,
    )
    traci.trafficlight.setProgramLogic(tls_id, logic)
    traci.trafficlight.setProgram(tls_id, program_id)
