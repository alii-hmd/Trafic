#!/usr/bin/env python3
"""Slow GUI demo in a small window.

Runs 150 steps at 200 ms per step, about 30 s of wall clock time.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from demo_traci_gui import run_demo  # noqa: E402

STEPS = 150
DELAY_MS = 200
WINDOW_SIZE = "720,480"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sumocfg",
        default=str(ROOT / "sumo/isolated/intersection.sumocfg"),
    )
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    return run_demo(
        sumocfg=args.sumocfg,
        seed=args.seed,
        steps=STEPS,
        delay_ms=DELAY_MS,
        window_size=WINDOW_SIZE,
    )


if __name__ == "__main__":
    raise SystemExit(main())
