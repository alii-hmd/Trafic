"""Run one SUMO episode and save its metrics.

The runner owns the simulation boundary: it starts SUMO through TraCI, samples
incoming lane emissions and vehicle speeds every step, and writes per step
telemetry plus an episode summary with provenance. With several junctions, one
metrics accumulator is kept per traffic light and an ``ALL`` row is written so
network wide totals can still be recomputed from the CSV.
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

from src.evaluation.metrics import EpisodeMetrics, halted_waiting_increment
from src.sumo_env import add_tools_to_path, binary_path, binary_version

CSV_FIELDS = [
    "time_s",
    "waiting_increment_s",
    "co2_mg",
    "fuel_mg",
    "co_mg",
    "nox_mg",
    "halting_vehicles",
    "vehicles_present",
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def _provenance(
    sumocfg: Path,
    seed: int,
    binary: str,
    extra_files: Sequence[str | Path] = (),
) -> dict[str, object]:
    provenance: dict[str, object] = {
        "sumocfg": str(sumocfg),
        "seed": seed,
        "sumo_version": binary_version(binary),
        "files_sha256": {},
    }
    hashes: dict[str, str] = {}
    candidates: list[Path] = [
        sumocfg,
        sumocfg.parent / "intersection.net.xml",
        sumocfg.parent / "routes.rou.xml",
    ]
    candidates.extend(Path(value) for value in extra_files)
    for candidate in candidates:
        if candidate.is_file():
            hashes[candidate.name] = _sha256(candidate)
    provenance["files_sha256"] = hashes
    return provenance


def run_episode(
    sumocfg: str | Path,
    out_dir: str | Path,
    incoming_lanes: Sequence[str],
    seed: int = 1,
    step_length_s: float = 1.0,
    sumo_binary: str | None = None,
    on_start: Callable[[Any], None] | None = None,
    metadata: Mapping[str, object] | None = None,
    sumo_options: Sequence[str] = (),
    close_wait: bool = True,
    junctions: Mapping[str, Sequence[str]] | None = None,
    on_step: Callable[[Any], None] | None = None,
    provenance_files: Sequence[str | Path] = (),
) -> dict[str, object]:
    """Run one episode headless and write steps.csv and summary.json.

    ``junctions`` maps each traffic light id to its incoming lanes. When it is
    supplied, metrics are kept per junction and the CSV gains a ``junction``
    column plus an ``ALL`` aggregate. Without it, the legacy single junction
    schema is written unchanged.
    """
    add_tools_to_path()
    import traci

    sumocfg = Path(sumocfg).resolve()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if junctions is None:
        junction_specs: dict[str, list[str]] = {"ALL": list(incoming_lanes)}
        multi = False
    else:
        junction_specs = {
            str(name): list(lanes) for name, lanes in junctions.items()
        }
        if not junction_specs:
            raise ValueError("junctions must not be empty")
        multi = True

    binary = sumo_binary or binary_path("sumo")
    command = [
        binary,
        "-c",
        str(sumocfg),
        "--seed",
        str(seed),
        "--no-step-log",
        "true",
    ]
    command.extend(sumo_options)

    metrics = EpisodeMetrics(step_length_s)
    junction_metrics = {
        name: EpisodeMetrics(step_length_s) for name in junction_specs
    }
    started = time.monotonic()

    traci.start(command)
    try:
        if on_start is not None:
            on_start(traci)
        end_time = traci.simulation.getEndTime()
        if end_time <= 0:
            end_time = float("inf")
        while traci.simulation.getTime() < end_time:
            traci.simulationStep()
            now = traci.simulation.getTime()
            if on_step is not None:
                on_step(traci)

            vehicle_ids = traci.vehicle.getIDList()
            lane_by_vehicle = {
                vehicle: str(traci.vehicle.getLaneID(vehicle))
                for vehicle in vehicle_ids
            }

            step_waiting = 0.0
            step_halting = 0
            step_present = 0
            step_rates = {"co2": 0.0, "fuel": 0.0, "co": 0.0, "nox": 0.0}
            for name, lanes in junction_specs.items():
                lane_set = set(lanes)
                observed_ids = [
                    vehicle
                    for vehicle in vehicle_ids
                    if lane_by_vehicle[vehicle] in lane_set
                ]
                speeds = {
                    vehicle: float(traci.vehicle.getSpeed(vehicle))
                    for vehicle in observed_ids
                }
                waiting_increment, halting = halted_waiting_increment(
                    speeds, step_length_s
                )
                rates = {
                    "co2": sum(
                        traci.lane.getCO2Emission(lane) for lane in lanes
                    ),
                    "fuel": sum(
                        traci.lane.getFuelConsumption(lane) for lane in lanes
                    ),
                    "co": sum(traci.lane.getCOEmission(lane) for lane in lanes),
                    "nox": sum(
                        traci.lane.getNOxEmission(lane) for lane in lanes
                    ),
                }
                junction_metrics[name].add_step(
                    time_s=now,
                    waiting_increment_s=waiting_increment,
                    co2_rate_mg_s=rates["co2"],
                    fuel_rate_mg_s=rates["fuel"],
                    co_rate_mg_s=rates["co"],
                    nox_rate_mg_s=rates["nox"],
                    halting_vehicles=halting,
                    vehicles_present=len(observed_ids),
                )
                junction_metrics[name].observe_vehicles(observed_ids)

                step_waiting += waiting_increment
                step_halting += halting
                step_present += len(observed_ids)
                for key in step_rates:
                    step_rates[key] += rates[key]

            metrics.add_step(
                time_s=now,
                waiting_increment_s=step_waiting,
                co2_rate_mg_s=step_rates["co2"],
                fuel_rate_mg_s=step_rates["fuel"],
                co_rate_mg_s=step_rates["co"],
                nox_rate_mg_s=step_rates["nox"],
                halting_vehicles=step_halting,
                vehicles_present=step_present,
            )
            metrics.observe_vehicles(vehicle_ids)
    finally:
        traci.close(wait=close_wait)

    wall_clock_s = time.monotonic() - started

    steps_path = out_dir / "steps.csv"
    fields = ["junction", *CSV_FIELDS] if multi else CSV_FIELDS
    if multi:
        rows: list[dict[str, float | int | str]] = []
        for index in range(len(metrics.steps)):
            for name, accumulator in junction_metrics.items():
                row: dict[str, float | int | str] = {"junction": name}
                row.update(asdict(accumulator.steps[index]))
                rows.append(row)
            all_row: dict[str, float | int | str] = {"junction": "ALL"}
            all_row.update(asdict(metrics.steps[index]))
            rows.append(all_row)
    else:
        rows = list(metrics.rows())

    with steps_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    payload: dict[str, object] = {
        "out_dir": str(out_dir),
        "wall_clock_s": wall_clock_s,
        "metrics": metrics.summary(),
        "provenance": _provenance(sumocfg, seed, binary, provenance_files),
        "incoming_lanes": list(incoming_lanes),
        "step_length_s": step_length_s,
    }
    if multi:
        payload["junction_ids"] = list(junction_specs)
        payload["junctions"] = {
            name: {
                "incoming_lanes": lanes,
                "metrics": accumulator.summary(),
            }
            for name, lanes, accumulator in zip(
                junction_specs, junction_specs.values(), junction_metrics.values()
            )
        }
    if metadata is not None:
        payload["controller"] = dict(metadata)
    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
