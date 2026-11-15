"""Run one SUMO episode under a fixed signal program and save its metrics.

The runner owns the simulation boundary: it starts SUMO through TraCI, samples
incoming lane emissions and vehicle speeds every step, and writes per step
telemetry plus an episode summary with provenance.
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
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


def _provenance(sumocfg: Path, seed: int, binary: str) -> dict[str, object]:
    provenance: dict[str, object] = {
        "sumocfg": str(sumocfg),
        "seed": seed,
        "sumo_version": binary_version(binary),
        "files_sha256": {},
    }
    hashes: dict[str, str] = {}
    for candidate in (
        sumocfg,
        sumocfg.parent / "intersection.net.xml",
        sumocfg.parent / "routes.rou.xml",
    ):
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
) -> dict[str, object]:
    """Run one episode headless and write steps.csv and summary.json."""
    add_tools_to_path()
    import traci

    sumocfg = Path(sumocfg).resolve()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    binary = sumo_binary or binary_path("sumo")
    command = [
        binary,
        "-c", str(sumocfg),
        "--seed", str(seed),
        "--no-step-log", "true",
    ]
    command.extend(sumo_options)

    metrics = EpisodeMetrics(step_length_s)
    incoming_lane_set = set(incoming_lanes)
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
            vehicle_ids = traci.vehicle.getIDList()
            observed_ids = [
                vehicle
                for vehicle in vehicle_ids
                if traci.vehicle.getLaneID(vehicle) in incoming_lane_set
            ]
            speeds = {
                vehicle: traci.vehicle.getSpeed(vehicle) for vehicle in observed_ids
            }
            waiting_increment, halting = halted_waiting_increment(
                speeds, step_length_s
            )
            rates = {
                "co2": sum(traci.lane.getCO2Emission(lane) for lane in incoming_lanes),
                "fuel": sum(
                    traci.lane.getFuelConsumption(lane) for lane in incoming_lanes
                ),
                "co": sum(traci.lane.getCOEmission(lane) for lane in incoming_lanes),
                "nox": sum(traci.lane.getNOxEmission(lane) for lane in incoming_lanes),
            }
            metrics.add_step(
                time_s=now,
                waiting_increment_s=waiting_increment,
                co2_rate_mg_s=rates["co2"],
                fuel_rate_mg_s=rates["fuel"],
                co_rate_mg_s=rates["co"],
                nox_rate_mg_s=rates["nox"],
                halting_vehicles=halting,
                vehicles_present=len(observed_ids),
            )
            metrics.observe_vehicles(vehicle_ids)
    finally:
        traci.close(wait=close_wait)

    wall_clock_s = time.monotonic() - started

    steps_path = out_dir / "steps.csv"
    with steps_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(metrics.rows())

    payload = {
        "out_dir": str(out_dir),
        "wall_clock_s": wall_clock_s,
        "metrics": metrics.summary(),
        "provenance": _provenance(sumocfg, seed, binary),
        "incoming_lanes": list(incoming_lanes),
        "step_length_s": step_length_s,
    }
    if metadata is not None:
        payload["controller"] = dict(metadata)
    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
