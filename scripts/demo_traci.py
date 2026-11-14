#!/usr/bin/env python3
"""Run a short TraCI session against the isolated network.

Starts SUMO, advances a fixed number of simulation steps, reports the main
counters and closes the connection cleanly.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.sumo_env import add_tools_to_path, binary_path  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sumocfg",
        default=str(ROOT / "sumo/isolated/intersection.sumocfg"),
    )
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    add_tools_to_path()
    import traci

    command = [
        binary_path("sumo"),
        "-c", args.sumocfg,
        "--seed", str(args.seed),
        "--no-step-log", "true",
    ]
    report: dict[str, object] = {"command": command}
    traci.start(command)
    try:
        report["start_time"] = traci.simulation.getTime()
        for _ in range(args.steps):
            traci.simulationStep()
        report["end_time"] = traci.simulation.getTime()
        report["steps_advanced"] = args.steps
        report["vehicles"] = len(traci.vehicle.getIDList())
        report["loaded_vehicles"] = traci.simulation.getLoadedNumber()
        report["tls_phase"] = traci.trafficlight.getPhase("center")
    finally:
        traci.close()
    report["closed_cleanly"] = True
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
