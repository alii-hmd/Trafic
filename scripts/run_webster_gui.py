#!/usr/bin/env python3
"""Run the Webster fixed-time controller in the SUMO GUI."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_webster import (  # noqa: E402
    arm_flows_from_routes,
    parse_flow_overrides,
)
from src.controllers.webster import WebsterConfig, compute_plan  # noqa: E402
from src.env.tls import apply_program, build_program, critical_group_flows  # noqa: E402
from src.evaluation.runner import run_episode  # noqa: E402
from src.sumo_env import add_tools_to_path, binary_path  # noqa: E402


def has_display() -> bool:
    """Return whether a graphical display is available."""
    if os.name == "nt":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "configs/intersection.yaml"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--delay-ms", type=int, default=50)
    parser.add_argument("--window-size", default=None, metavar="WIDTH,HEIGHT")
    parser.add_argument("--out", default=None)
    parser.add_argument(
        "--flow",
        action="append",
        default=[],
        metavar="ARM=VEH_H",
        help="override one arm demand, repeatable",
    )
    args = parser.parse_args()

    if not has_display():
        print(
            "no graphical display found, set DISPLAY or WAYLAND_DISPLAY",
            file=sys.stderr,
        )
        return 1
    if args.steps <= 0 or args.delay_ms < 0:
        parser.error("steps must be positive and delay-ms must be non negative")

    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    network = config["network"]
    signal = config["signal"]
    arms = list(network["incoming_lanes"])
    route_file = ROOT / network["route_file"]
    arm_flows = arm_flows_from_routes(route_file, arms)
    overrides = parse_flow_overrides(args.flow)
    unknown = [arm for arm in overrides if arm not in arms]
    if unknown:
        raise ValueError(f"unknown arms: {', '.join(unknown)}")
    arm_flows.update(overrides)

    critical_flows = critical_group_flows(arm_flows, signal["phase_groups"])
    plan = compute_plan(
        critical_flows,
        WebsterConfig(**config["controller"]["webster"]),
    )
    greens = {group: round(value, 3) for group, value in plan.green_s.items()}
    program = build_program(signal["phases"], greens)

    add_tools_to_path()
    sumo_options = [
        "--start", "true",
        "--delay", str(args.delay_ms),
        "--end", str(args.steps),
        "--quit-on-end", "true",
    ]
    gui_settings = ROOT / network["route_file"]
    gui_settings = (ROOT / network["sumocfg"]).parent / "gui-settings.xml"
    if gui_settings.is_file():
        sumo_options.extend(["--gui-settings-file", str(gui_settings)])
    if args.window_size:
        sumo_options.extend(["--window-size", args.window_size])

    lanes = [lane for arm in network["incoming_lanes"].values() for lane in arm]
    out_dir = (
        Path(args.out)
        if args.out
        else ROOT / "results/evaluation/webster-gui/nominal" / f"seed-{args.seed}"
    )
    program_id = "webster-gui"

    def install(traci: object) -> None:
        apply_program(traci, signal["tls_id"], program_id, program)

    payload = run_episode(
        sumocfg=ROOT / network["sumocfg"],
        out_dir=out_dir,
        incoming_lanes=lanes,
        seed=args.seed,
        sumo_binary=binary_path("sumo-gui"),
        on_start=install,
        close_wait=False,
        sumo_options=sumo_options,
        metadata={
            "name": "webster-gui",
            "program_id": program_id,
            "arm_flows_veh_h": arm_flows,
            "critical_flows_veh_h": critical_flows,
            "cycle_s": plan.cycle_s,
            "green_s": greens,
            "saturated": plan.saturated,
            "fallback_reason": plan.fallback_reason,
            "program": program,
            "steps_requested": args.steps,
            "delay_ms": args.delay_ms,
        },
    )

    print(json.dumps(payload["metrics"], indent=2))
    print(f"written: {out_dir}/steps.csv")
    print(f"written: {out_dir}/summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
