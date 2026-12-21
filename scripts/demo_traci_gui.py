#!/usr/bin/env python3
"""Run a short TraCI session in sumo-gui against the isolated network.

Opens the simulation window, advances a fixed number of steps at a visible
rate, reports the main counters and closes when the window ends.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.sumo_env import add_tools_to_path, binary_path  # noqa: E402


def has_display() -> bool:
    if os.name == "nt":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def run_demo(
    sumocfg: str,
    seed: int = 1,
    steps: int = 300,
    delay_ms: int = 50,
    window_size: str | None = None,
) -> int:
    """Run one GUI episode and print the resulting counters."""
    if not has_display():
        print(
            "no graphical display found, set DISPLAY or WAYLAND_DISPLAY, "
            "or use scripts/demo_traci.py for the headless session",
            file=sys.stderr,
        )
        return 1

    add_tools_to_path()
    import traci

    command = [
        binary_path("sumo-gui"),
        "-c", sumocfg,
        "--seed", str(seed),
        "--no-step-log", "true",
        "--start", "true",
        "--delay", str(delay_ms),
        "--end", str(steps),
        "--quit-on-end", "true",
    ]
    gui_settings = Path(sumocfg).parent / "gui-settings.xml"
    if gui_settings.is_file():
        command.extend(["--gui-settings-file", str(gui_settings)])
    if window_size:
        command.extend(["--window-size", window_size])

    report: dict[str, object] = {"command": command}
    traci.start(command)
    try:
        report["start_time"] = traci.simulation.getTime()
        for _ in range(steps):
            traci.simulationStep()
        report["end_time"] = traci.simulation.getTime()
        report["steps_advanced"] = steps
        report["vehicles"] = len(traci.vehicle.getIDList())
        report["loaded_vehicles"] = traci.simulation.getLoadedNumber()
        report["tls_phase"] = traci.trafficlight.getPhase("center")
    finally:
        traci.close(wait=False)
    report["closed_cleanly"] = True
    print(json.dumps(report, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sumocfg",
        default=str(ROOT / "sumo/isolated/intersection.sumocfg"),
    )
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument(
        "--delay-ms",
        type=int,
        default=50,
        help="pause between simulation steps in milliseconds",
    )
    parser.add_argument(
        "--window-size",
        default=None,
        help="window size as width,height in pixels",
    )
    args = parser.parse_args()
    return run_demo(
        sumocfg=args.sumocfg,
        seed=args.seed,
        steps=args.steps,
        delay_ms=args.delay_ms,
        window_size=args.window_size,
    )


if __name__ == "__main__":
    raise SystemExit(main())
