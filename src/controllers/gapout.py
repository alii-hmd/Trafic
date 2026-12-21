"""Gap-out actuated signal control implemented in Python over TraCI.

A green phase is extended while vehicles keep crossing the stop line of its
served approaches. When the passage gap exceeds the unit extension, the green
ends (gap out), unless the minimum green has not elapsed or the maximum green
has been reached (max out). Yellow and all-red keep their configured durations
and advance through the legal phase order from the configuration file.

The controller is deliberately independent of SUMO's native ``actuated``
program type, so the same decision logic can later be compared with an
actor-critic agent under the same observation boundary.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from src.env.tls import apply_program, build_program

_GREEN_SUFFIX = "_GREEN"


@dataclass(frozen=True)
class GapOutConfig:
    """Timing bounds of the gap-out controller.

    ``unit_extension_s`` is the passage gap: every actuation on a served
    approach restarts this countdown. ``step_length_s`` must match the SUMO
    configuration so the countdown advances at the same rate as the episode.
    """

    min_green_s: float
    unit_extension_s: float
    max_green_s: float
    step_length_s: float

    def __post_init__(self) -> None:
        if self.min_green_s <= 0:
            raise ValueError("min_green_s must be positive")
        if self.unit_extension_s <= 0:
            raise ValueError("unit_extension_s must be positive")
        if self.max_green_s <= self.min_green_s:
            raise ValueError("max_green_s must be greater than min_green_s")
        if self.unit_extension_s > self.max_green_s:
            raise ValueError("unit_extension_s must not exceed max_green_s")
        if self.step_length_s <= 0:
            raise ValueError("step_length_s must be positive")


def gap_out_decision(
    elapsed_green_s: float,
    extension_remaining_s: float,
    config: GapOutConfig,
) -> str | None:
    """Return the reason to end a green phase, or ``None`` to keep it.

    The minimum green is a hard floor. The maximum green is a hard ceiling,
    reported as a max out. Between them, a non positive extension countdown
    is a gap out.
    """
    if elapsed_green_s < config.min_green_s:
        return None
    if elapsed_green_s >= config.max_green_s:
        return "max_out"
    if extension_remaining_s <= 0:
        return "gap_out"
    return None


def crossed_arms(
    previous_lanes: Mapping[str, str],
    current_lanes: Mapping[str, str],
    incoming_by_arm: Mapping[str, Sequence[str]],
) -> dict[str, int]:
    """Count vehicles that left an incoming lane, grouped by arm.

    A lane change inside the incoming edge is not an actuation: the vehicle is
    still on an incoming lane. Only vehicles whose current lane is no longer
    an incoming lane of this junction have crossed the stop line.
    """
    lane_to_arm = {
        lane: arm for arm, lanes in incoming_by_arm.items() for lane in lanes
    }
    incoming_lane_set = set(lane_to_arm)
    counts: dict[str, int] = {}
    for vehicle, previous_lane in previous_lanes.items():
        arm = lane_to_arm.get(previous_lane)
        if arm is None:
            continue
        if current_lanes.get(vehicle) in incoming_lane_set:
            continue
        counts[arm] = counts.get(arm, 0) + 1
    return counts


class GapOutController:
    """One gap-out state machine for one traffic light.

    ``install`` puts a static program in place whose green phases last for the
    configured maximum green, so SUMO never ends a green on its own before the
    controller can make the decision. ``on_step`` is called once per simulation
    step by the runner after ``simulationStep``.
    """

    def __init__(
        self,
        tls_id: str,
        phases: Sequence[Mapping[str, Any]],
        phase_groups: Mapping[str, Sequence[str]],
        legal_transitions: Sequence[Sequence[int]],
        incoming_by_arm: Mapping[str, Sequence[str]],
        config: GapOutConfig,
    ) -> None:
        if not phases:
            raise ValueError("phases must not be empty")
        if not phase_groups:
            raise ValueError("phase_groups must not be empty")
        if not incoming_by_arm:
            raise ValueError("incoming_by_arm must not be empty")

        self.tls_id = tls_id
        self.config = config
        self.incoming_by_arm = {arm: list(lanes) for arm, lanes in incoming_by_arm.items()}
        self._incoming_lane_set = {
            lane for lanes in self.incoming_by_arm.values() for lane in lanes
        }
        self._phases = [dict(phase) for phase in phases]
        self._next_phase = {
            int(pair[0]): int(pair[1]) for pair in legal_transitions
        }
        self._green_arms: dict[int, set[str]] = {}
        for phase in self._phases:
            name = str(phase["name"])
            if not name.endswith(_GREEN_SUFFIX):
                continue
            group = name.removesuffix(_GREEN_SUFFIX)
            if group not in phase_groups:
                raise KeyError(f"no phase group for green phase {name}")
            self._green_arms[int(phase["index"])] = set(phase_groups[group])

        self._current_phase: int | None = None
        self._phase_start_s = 0.0
        self._extension_remaining_s = config.unit_extension_s
        self._previous_lanes: dict[str, str] = {}
        self.gap_outs = 0
        self.max_outs = 0
        self.extensions = 0
        self.green_durations: list[dict[str, float | int | str]] = []

    def served_arms(self, phase: int) -> set[str]:
        """Return the arms served by a phase, empty for clearance phases."""
        return set(self._green_arms.get(phase, set()))

    def next_phase(self, phase: int) -> int:
        """Return the legal successor of a phase."""
        if phase not in self._next_phase:
            raise KeyError(f"no legal transition from phase {phase}")
        return self._next_phase[phase]

    def install(self, traci: Any, program_id: str = "gapout") -> None:
        """Install a long-green static program and switch to it."""
        greens = {group: self.config.max_green_s for group in self._green_group_names()}
        program = build_program(self._phases, greens)
        apply_program(traci, self.tls_id, program_id, program)
        self._current_phase = int(traci.trafficlight.getPhase(self.tls_id))
        self._phase_start_s = float(traci.simulation.getTime())
        self._extension_remaining_s = self.config.unit_extension_s
        self._previous_lanes = self._incoming_lanes(traci)

    def on_step(self, traci: Any) -> None:
        """Update the state machine once per simulation step."""
        now = float(traci.simulation.getTime())
        phase = int(traci.trafficlight.getPhase(self.tls_id))
        current_lanes = self._incoming_lanes(traci)

        if self._current_phase is None:
            self._current_phase = phase
            self._phase_start_s = now
            self._previous_lanes = current_lanes
            return

        if phase != self._current_phase:
            # Yellow and all-red are driven by SUMO timers; record the green
            # that just ended and reset the countdown for the new phase.
            self._record_green(now, reason=None)
            self._current_phase = phase
            self._phase_start_s = now
            self._extension_remaining_s = self.config.unit_extension_s
            self._previous_lanes = current_lanes
            return

        served_arms = self._green_arms.get(phase)
        if served_arms is None:
            self._previous_lanes = current_lanes
            return

        actuations = sum(
            count
            for arm, count in crossed_arms(
                self._previous_lanes, current_lanes, self.incoming_by_arm
            ).items()
            if arm in served_arms
        )
        self._previous_lanes = current_lanes
        if actuations:
            self.extensions += actuations
            self._extension_remaining_s = self.config.unit_extension_s
        else:
            self._extension_remaining_s -= self.config.step_length_s

        elapsed_s = now - self._phase_start_s
        reason = gap_out_decision(
            elapsed_s, self._extension_remaining_s, self.config
        )
        if reason is None:
            return
        if phase not in self._next_phase:
            raise KeyError(f"no legal transition from phase {phase}")

        self._record_green(now, reason=reason)
        traci.trafficlight.setPhase(self.tls_id, self._next_phase[phase])
        self._current_phase = self._next_phase[phase]
        self._phase_start_s = now
        self._extension_remaining_s = self.config.unit_extension_s

    def summary(self) -> dict[str, float | int]:
        """Return controller counters for the episode summary."""
        durations = [record["duration_s"] for record in self.green_durations]
        return {
            "gap_outs": self.gap_outs,
            "max_outs": self.max_outs,
            "extensions": self.extensions,
            "greens_recorded": len(durations),
            "mean_green_s": sum(durations) / len(durations) if durations else 0.0,
        }

    def _green_group_names(self) -> list[str]:
        return [
            str(phase["name"]).removesuffix(_GREEN_SUFFIX)
            for phase in self._phases
            if str(phase["name"]).endswith(_GREEN_SUFFIX)
        ]

    def _incoming_lanes(self, traci: Any) -> dict[str, str]:
        lanes: dict[str, str] = {}
        for vehicle in traci.vehicle.getIDList():
            lane = str(traci.vehicle.getLaneID(vehicle))
            if lane in self._incoming_lane_set:
                lanes[vehicle] = lane
        return lanes

    def _record_green(self, now: float, reason: str | None) -> None:
        phase = self._current_phase
        if phase is None or phase not in self._green_arms:
            return
        duration = now - self._phase_start_s
        self.green_durations.append(
            {
                "phase": phase,
                "start_s": self._phase_start_s,
                "end_s": now,
                "duration_s": duration,
                "reason": reason or "timer",
            }
        )
        if reason == "gap_out":
            self.gap_outs += 1
        elif reason == "max_out":
            self.max_outs += 1
