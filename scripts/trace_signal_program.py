#!/usr/bin/env python3
"""Record the signal phase sequence of one episode and compare it to the program.

The program is fixed-time, so every cycle must repeat the same phase order with
the same durations. The check fails if the observed order or durations differ
from configs/intersection.yaml.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.sumo_env import add_tools_to_path  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "configs/intersection.yaml"))
    parser.add_argument("--duration", type=float, default=300.0)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument(
        "--out", default=str(ROOT / "results/week-01/signal_trace.csv")
    )
    args = parser.parse_args()

    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    signal = config["signal"]
    tls_id = signal["tls_id"]
    sumocfg = ROOT / config["network"]["sumocfg"]

    add_tools_to_path()
    import traci

    command = [
        "sumo",
        "-c", str(sumocfg),
        "--seed", str(args.seed),
        "--no-step-log", "true",
    ]
    runs: list[dict[str, float | int]] = []
    traci.start(command)
    try:
        current_phase = None
        phase_start = 0.0
        while traci.simulation.getTime() < args.duration:
            traci.simulationStep()
            now = traci.simulation.getTime()
            phase = traci.trafficlight.getPhase(tls_id)
            if current_phase is None:
                current_phase = phase
                phase_start = now
            elif phase != current_phase:
                runs.append(
                    {
                        "phase": current_phase,
                        "start_s": phase_start,
                        "end_s": now,
                        "duration_s": now - phase_start,
                    }
                )
                current_phase = phase
                phase_start = now
        runs.append(
            {
                "phase": current_phase,
                "start_s": phase_start,
                "end_s": traci.simulation.getTime(),
                "duration_s": traci.simulation.getTime() - phase_start,
            }
        )
    finally:
        traci.close()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(runs[0].keys()))
        writer.writeheader()
        writer.writerows(runs)

    expected = [phase["index"] for phase in signal["phases"]]
    expected_durations = [phase["duration_s"] for phase in signal["phases"]]
    complete = runs[:-1] if len(runs) > 1 else runs
    observed = [run["phase"] for run in complete]
    observed_durations = [run["duration_s"] for run in complete]
    order_ok = observed == expected * (len(observed) // len(expected))
    durations_ok = observed_durations == expected_durations * (
        len(observed_durations) // len(expected_durations)
    )
    report = {
        "command": command,
        "tls_id": tls_id,
        "cycles_observed": len(observed) // len(expected),
        "expected_phases": expected,
        "expected_durations_s": expected_durations,
        "observed_phases": observed,
        "observed_durations_s": observed_durations,
        "order_matches": order_ok,
        "durations_match": durations_ok,
        "trace": str(out_path),
    }
    print(json.dumps(report, indent=2))
    return 0 if order_ok and durations_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
