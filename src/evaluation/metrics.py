"""Metric accumulation for one evaluation episode.

Units are taken from the TraCI docstrings of the installed SUMO 1.28.0:

    getCO2Emission, getCOEmission, getNOxEmission  mg/s
    getFuelConsumption                            mg/s
    getSpeed                                      m/s

Rates are integrated over the step length. Waiting time is accumulated here as
an increment per step: a vehicle waiting on an incoming lane adds one step of
waiting time while its speed stays below 0.1 m/s. TraCI getWaitingTime is not
used because SUMO resets it whenever a vehicle moves, so its increment is not
the waiting time gained during a step.

Observation boundary: emissions, waiting and presence cover the incoming lanes
of the intersection. Arrival and departure accounting covers the whole network,
so a trip is counted from insertion until the vehicle is removed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable

HALT_SPEED_M_S = 0.1


@dataclass(frozen=True)
class StepMetrics:
    time_s: float
    waiting_increment_s: float
    co2_mg: float
    fuel_mg: float
    co_mg: float
    nox_mg: float
    halting_vehicles: int
    vehicles_present: int


def halted_waiting_increment(
    speeds: dict[str, float], step_length_s: float, threshold_m_s: float = HALT_SPEED_M_S
) -> tuple[float, int]:
    """Return waiting time added this step and the number of halted vehicles.

    A vehicle contributes only while its speed is below the threshold, which is
    the same condition SUMO uses for its own waiting time definition.
    """
    if step_length_s <= 0:
        raise ValueError("step_length_s must be positive")
    halted = 0
    for vehicle, speed in speeds.items():
        if speed < 0:
            raise ValueError(f"speed for {vehicle} is negative")
        if speed <= threshold_m_s:
            halted += 1
    return halted * step_length_s, halted


class EpisodeMetrics:
    """Accumulates step metrics and vehicle counts for a single episode."""

    def __init__(self, step_length_s: float) -> None:
        if step_length_s <= 0:
            raise ValueError("step_length_s must be positive")
        self.step_length_s = step_length_s
        self.steps: list[StepMetrics] = []
        self._arrived: set[str] = set()
        self._present: set[str] = set()
        self._departed: set[str] = set()

    def add_step(
        self,
        time_s: float,
        waiting_increment_s: float,
        co2_rate_mg_s: float,
        fuel_rate_mg_s: float,
        co_rate_mg_s: float = 0.0,
        nox_rate_mg_s: float = 0.0,
        halting_vehicles: int = 0,
        vehicles_present: int = 0,
    ) -> StepMetrics:
        for name, value in (
            ("waiting_increment_s", waiting_increment_s),
            ("co2_rate_mg_s", co2_rate_mg_s),
            ("fuel_rate_mg_s", fuel_rate_mg_s),
            ("co_rate_mg_s", co_rate_mg_s),
            ("nox_rate_mg_s", nox_rate_mg_s),
        ):
            if value < 0:
                raise ValueError(f"{name} must be non negative")
        if halting_vehicles < 0 or vehicles_present < 0:
            raise ValueError("vehicle counts must be non negative")

        record = StepMetrics(
            time_s=time_s,
            waiting_increment_s=waiting_increment_s,
            co2_mg=co2_rate_mg_s * self.step_length_s,
            fuel_mg=fuel_rate_mg_s * self.step_length_s,
            co_mg=co_rate_mg_s * self.step_length_s,
            nox_mg=nox_rate_mg_s * self.step_length_s,
            halting_vehicles=halting_vehicles,
            vehicles_present=vehicles_present,
        )
        self.steps.append(record)
        return record

    def observe_vehicles(self, vehicle_ids: Iterable[str]) -> None:
        """Update arrival and departure accounting from the vehicles seen now."""
        current = set(vehicle_ids)
        self._arrived |= current - self._present
        self._departed |= self._present - current
        self._present = current

    @property
    def arrived_vehicles(self) -> int:
        return len(self._arrived)

    @property
    def departed_vehicles(self) -> int:
        return len(self._departed)

    @property
    def unfinished_vehicles(self) -> int:
        return len(self._arrived) - len(self._departed)

    def summary(self) -> dict[str, float | int]:
        steps = len(self.steps)
        waiting_total = sum(record.waiting_increment_s for record in self.steps)
        co2_total = sum(record.co2_mg for record in self.steps)
        fuel_total = sum(record.fuel_mg for record in self.steps)
        co_total = sum(record.co_mg for record in self.steps)
        nox_total = sum(record.nox_mg for record in self.steps)
        arrived = self.arrived_vehicles
        return {
            "step_length_s": self.step_length_s,
            "steps": steps,
            "simulated_s": steps * self.step_length_s,
            "waiting_total_s": waiting_total,
            "co2_total_mg": co2_total,
            "fuel_total_mg": fuel_total,
            "co_total_mg": co_total,
            "nox_total_mg": nox_total,
            "mean_halting_vehicles": (
                sum(record.halting_vehicles for record in self.steps) / steps
                if steps
                else 0.0
            ),
            "mean_vehicles_present": (
                sum(record.vehicles_present for record in self.steps) / steps
                if steps
                else 0.0
            ),
            "arrived_vehicles": arrived,
            "departed_vehicles": self.departed_vehicles,
            "unfinished_vehicles": self.unfinished_vehicles,
            "mean_waiting_s_per_arrival": (
                waiting_total / arrived if arrived else 0.0
            ),
        }

    def rows(self) -> list[dict[str, float | int]]:
        return [asdict(record) for record in self.steps]
