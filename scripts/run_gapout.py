#!/usr/bin/env python3
"""Run two independent intersections under Python gap-out actuated control.

Each traffic light gets its own gap-out state machine. Green phases are
installed with a long static duration and ended by the controller when the
passage gap on the served arms exceeds the unit extension, subject to minimum
and maximum green. Yellow and all-red keep the configured durations and the
legal phase order from the YAML.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.controllers.gapout import GapOutConfig, GapOutController  # noqa: E402
from src.evaluation.runner import run_episode  # noqa: E402


def flatten_lanes(incoming_lanes: dict[str, dict[str, list[str]]]) -> dict[str, list[str]]:
    """Map each traffic light id to its incoming lane identifiers."""
    return {
        tls_id: [lane for arms in per_arm.values() for lane in arms]
        for tls_id, per_arm in incoming_lanes.items()
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", default=str(ROOT / "configs/two_intersections.yaml")
    )
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default=None)
    parser.add_argument("--min-green", type=float, default=None)
    parser.add_argument("--unit-extension", type=float, default=None)
    parser.add_argument("--max-green", type=float, default=None)
    parser.add_argument("--dry-run", action="store_true", help="print settings only")
    args = parser.parse_args()

    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    network = config["network"]
    signal = config["signal"]
    gapout_config = dict(config["controller"]["gapout"])

    overrides = {
        "min_green_s": args.min_green,
        "unit_extension_s": args.unit_extension,
        "max_green_s": args.max_green,
    }
    for key, value in overrides.items():
        if value is not None:
            gapout_config[key] = value
    gapout_config["step_length_s"] = float(network["step_length_s"])

    per_junction_lanes = flatten_lanes(network["incoming_lanes"])
    tls_ids = list(network["tls_ids"])
    missing = [tls_id for tls_id in tls_ids if tls_id not in per_junction_lanes]
    if missing:
        raise ValueError(f"no incoming lanes for traffic lights: {', '.join(missing)}")

    timing = GapOutConfig(**gapout_config)
    controllers = {
        tls_id: GapOutController(
            tls_id=tls_id,
            phases=signal["phases"],
            phase_groups=signal["phase_groups"],
            legal_transitions=signal["legal_transitions"],
            incoming_by_arm=network["incoming_lanes"][tls_id],
            config=timing,
        )
        for tls_id in tls_ids
    }

    print(f"junctions: {json.dumps(tls_ids)}")
    print(f"gapout timing: {json.dumps(gapout_config)}")
    if args.dry_run:
        return 0

    def install(traci: object) -> None:
        for controller in controllers.values():
            controller.install(traci)  # type: ignore[arg-type]

    def step(traci: object) -> None:
        for controller in controllers.values():
            controller.on_step(traci)  # type: ignore[arg-type]

    lanes = [lane for group in per_junction_lanes.values() for lane in group]
    sumocfg = ROOT / network["sumocfg"]
    out_dir = (
        Path(args.out)
        if args.out
        else ROOT / "results/evaluation/gapout/two-intersections" / f"seed-{args.seed}"
    )
    provenance_files = sorted((ROOT / "sumo/multi").glob("*.xml"))

    payload = run_episode(
        sumocfg=sumocfg,
        out_dir=out_dir,
        incoming_lanes=lanes,
        seed=args.seed,
        step_length_s=timing.step_length_s,
        on_start=install,
        on_step=step,
        junctions=per_junction_lanes,
        provenance_files=provenance_files,
        metadata={
            "name": "gapout",
            "type": "python-actuated",
            "timing": gapout_config,
            "junctions": tls_ids,
        },
    )

    payload["controller"]["junction_stats"] = {
        tls_id: controller.summary() for tls_id, controller in controllers.items()
    }
    (out_dir / "summary.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )

    print(json.dumps(payload["metrics"], indent=2))
    print(json.dumps(payload["junctions"], indent=2))
    print(f"written: {out_dir}/steps.csv")
    print(f"written: {out_dir}/summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
