#!/usr/bin/env python3
"""Run the fixed-program baseline episode and save its metrics."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.evaluation.runner import run_episode  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "configs/intersection.yaml"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    lanes = [
        lane
        for arm in config["network"]["incoming_lanes"].values()
        for lane in arm
    ]
    sumocfg = ROOT / config["network"]["sumocfg"]
    out_dir = Path(args.out) if args.out else ROOT / "results/week-01" / f"seed-{args.seed}"

    payload = run_episode(
        sumocfg=sumocfg,
        out_dir=out_dir,
        incoming_lanes=lanes,
        seed=args.seed,
    )
    summary = payload["metrics"]
    print(json.dumps(summary, indent=2))
    print(f"written: {out_dir}/steps.csv")
    print(f"written: {out_dir}/summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
