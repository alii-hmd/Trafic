#!/usr/bin/env python3
"""Run the intersection under a Webster fixed-time plan.

Demand is read from the route file and aggregated per arm. Each phase serves two
opposing arms, so the critical flow of a group is the larger of its two arm
flows. The plan is computed once, installed as a static program before the first
step, and the episode is measured exactly like the baseline.
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.controllers.webster import WebsterConfig, compute_plan  # noqa: E402
from src.env.tls import apply_program, build_program, critical_group_flows  # noqa: E402
from src.evaluation.runner import run_episode  # noqa: E402


def arm_flows_from_routes(path: Path, arms: list[str]) -> dict[str, float]:
    """Sum the route file flow rates per arm."""
    root = ET.parse(path).getroot()
    flows = {arm: 0.0 for arm in arms}
    seen = {arm: False for arm in arms}
    for flow in root.iter("flow"):
        flow_id = flow.get("id", "")
        rate = flow.get("vehsPerHour")
        if rate is None:
            continue
        for arm in arms:
            if flow_id.startswith(f"flow_{arm}_"):
                flows[arm] += float(rate)
                seen[arm] = True
    missing = [arm for arm, found in seen.items() if not found]
    if missing:
        raise ValueError(f"no flows found for arms: {', '.join(missing)}")
    return flows


def parse_flow_overrides(values: list[str]) -> dict[str, float]:
    """Parse repeated ARM=VEH_H arguments."""
    overrides: dict[str, float] = {}
    for value in values:
        arm, separator, rate = value.partition("=")
        if not separator or not arm:
            raise ValueError(f"flow must be ARM=VEH_H, got {value!r}")
        overrides[arm] = float(rate)
    return overrides


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "configs/intersection.yaml"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default=None)
    parser.add_argument(
        "--flow",
        action="append",
        default=[],
        metavar="ARM=VEH_H",
        help="override the demand of one arm, repeatable",
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan only")
    args = parser.parse_args()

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
    plan = compute_plan(critical_flows, WebsterConfig(**config["controller"]["webster"]))
    greens = {group: round(value, 3) for group, value in plan.green_s.items()}
    program = build_program(signal["phases"], greens)

    print(f"arm flows (veh/h): {json.dumps(arm_flows)}")
    print(f"critical flows (veh/h): {json.dumps(critical_flows)}")
    print(f"cycle: {plan.cycle_s} s")
    print(f"greens: {json.dumps(greens)}")
    if plan.fallback_reason is not None:
        print(f"fallback: {plan.fallback_reason}")
    for phase in program:
        print(f"  {phase['index']} {phase['name']:<16} {phase['duration_s']:>6} s")

    if args.dry_run:
        return 0

    lanes = [lane for arm in network["incoming_lanes"].values() for lane in arm]
    sumocfg = ROOT / network["sumocfg"]
    out_dir = (
        Path(args.out)
        if args.out
        else ROOT / "results/evaluation/webster/nominal" / f"seed-{args.seed}"
    )
    program_id = "webster"
    tls_id = signal["tls_id"]

    def install(traci: object) -> None:
        apply_program(traci, tls_id, program_id, program)

    payload = run_episode(
        sumocfg=sumocfg,
        out_dir=out_dir,
        incoming_lanes=lanes,
        seed=args.seed,
        on_start=install,
        metadata={
            "name": "webster",
            "program_id": program_id,
            "arm_flows_veh_h": arm_flows,
            "critical_flows_veh_h": critical_flows,
            "cycle_s": plan.cycle_s,
            "green_s": greens,
            "saturated": plan.saturated,
            "fallback_reason": plan.fallback_reason,
            "program": program,
        },
    )

    print(json.dumps(payload["metrics"], indent=2))
    print(f"written: {out_dir}/steps.csv")
    print(f"written: {out_dir}/summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
