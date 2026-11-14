"""Run one SUMO episode under a fixed signal program and save its metrics.

The runner owns the simulation boundary: it starts SUMO through TraCI, samples
incoming lane emissions and vehicle waiting time every step, and writes per step
telemetry plus an episode summary with provenance.
"""

from __future__ import annotations

import csv
import hashlib
import json
import time
from pathlib import Path
from typing import Sequence

from src.evaluation.metrics import EpisodeMetrics, incremental_waiting
from src.sumo_env import add_tools_to_path, binary_version

CSV_FIELDS = [
    "time_s",
    "waiting_increment_s",
    "co2_mg",
    "fuel_ml",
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
    files = [sumocfg]
    provenance: dict[str, object] = {
        "sumocfg": str(sumocfg),
        "seed": seed,
        "sumo_version": binary_version(binary),
        "files_sha256": {},
    }
    hashes = provenance["files_sha256"]
    assert isinstance(hashes, dict)
    for path in files:
        hashes[str(path)] = _sha256(path)
    for name in ("intersection.net.xml", "routes.rou.xml"):
        candidate = sumocfg.parent / name
        if candidate.is_file():
            hashes[str(candidate)] = _sha256(candidate)
    return provenance


def run_episode(
    sumocfg: str | Path,
    out_dir: str | Path,
    incoming_lanes: Sequence[str],
    seed: int = 1,
    step_length_s: float = 1.0,
    sumo_binary: str = "sumo",
) -> dict[str, object]:
    """Run one episode headless and write steps.csv and summary.json."""
    add_tools_to_path()
    import traci

    sumocfg = Path(sumocfg).resolve()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    command = [
        sumo_binary,
        "-c", str(sumocfg),
        "--seed", str(seed),
        "--no-step-log", "true",
    ]

    metrics = EpisodeMetrics(step_length_s)
    previous_waiting: dict[str, float] = {}
    started = time.monotonic()

    traci.start(command)
    try:
        end_time = traci.simulation.getEndTime()
        if end_time <= 0:
            end_time = float("inf")
        while traci.simulation.getTime() < end_time:
            traci.simulationStep()
            now = traci.simulation.getTime()
            vehicle_ids = traci.vehicle.getIDList()
            waiting = {
                vehicle: traci.vehicle.getWaitingTime(vehicle)
                for vehicle in vehicle_ids
            }
            halting = sum(
                1 for vehicle in vehicle_ids if traci.vehicle.getSpeed(vehicle) <= 0.1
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
                waiting_increment_s=incremental_waiting(previous_waiting, waiting),
                co2_rate_mg_s=rates["co2"],
                fuel_rate_ml_s=rates["fuel"],
                co_rate_mg_s=rates["co"],
                nox_rate_mg_s=rates["nox"],
                halting_vehicles=halting,
                vehicles_present=len(vehicle_ids),
            )
            metrics.observe_vehicles(vehicle_ids)
            previous_waiting = waiting
    finally:
        traci.close()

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
        "provenance": _provenance(sumocfg, seed, sumo_binary),
        "incoming_lanes": list(incoming_lanes),
        "step_length_s": step_length_s,
    }
    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
