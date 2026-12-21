#!/usr/bin/env python3
"""Watch the gap-out controller drive both intersections in sumo-gui.

Same state machine as scripts/run_gapout.py, but with the graphical binary and
a short visible episode. The controller still makes every green decision in
Python; the GUI only displays the simulation.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_gapout import flatten_lanes  # noqa: E402
from src.controllers.gapout import GapOutConfig, GapOutController  # noqa: E402
from src.evaluation.runner import run_episode  # noqa: E402
from src.sumo_env import binary_path  # noqa: E402


def has_display() -> bool:
    """Return whether a graphical display is available."""
    if os.name == "nt":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config", default=str(ROOT / "configs/two_intersections.yaml")
    )
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--delay-ms", type=int, default=50)
    parser.add_argument("--window-size", default=None, metavar="WIDTH,HEIGHT")
    parser.add_argument("--min-green", type=float, default=None)
    parser.add_argument("--unit-extension", type=float, default=None)
    parser.add_argument("--max-green", type=float, default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    if not has_display():
        print(
            "no graphical display found, set DISPLAY or WAYLAND_DISPLAY, "
            "or use scripts/run_gapout.py for the headless session",
            file=sys.stderr,
        )
        return 1
    if args.steps <= 0 or args.delay_ms < 0:
        parser.error("steps must be positive and delay-ms must be non negative")

    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    network = config["network"]
    signal = config["signal"]
    timing_values = dict(config["controller"]["gapout"])
    for key, value in (
        ("min_green_s", args.min_green),
        ("unit_extension_s", args.unit_extension),
        ("max_green_s", args.max_green),
    ):
        if value is not None:
            timing_values[key] = value
    timing_values["step_length_s"] = float(network["step_length_s"])
    timing = GapOutConfig(**timing_values)

    per_junction_lanes = flatten_lanes(network["incoming_lanes"])
    tls_ids = list(network["tls_ids"])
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

    sumo_options = [
        "--start", "true",
        "--delay", str(args.delay_ms),
        "--end", str(args.steps),
        "--quit-on-end", "true",
    ]
    gui_settings = (ROOT / network["sumocfg"]).parent / "gui-settings.xml"
    if gui_settings.is_file():
        sumo_options.extend(["--gui-settings-file", str(gui_settings)])
    if args.window_size:
        sumo_options.extend(["--window-size", args.window_size])

    lanes = [lane for group in per_junction_lanes.values() for lane in group]
    out_dir = (
        Path(args.out)
        if args.out
        else ROOT / "results/evaluation/gapout-gui/two-intersections" / f"seed-{args.seed}"
    )

    def install(traci: object) -> None:
        for controller in controllers.values():
            controller.install(traci)  # type: ignore[arg-type]

    def step(traci: object) -> None:
        for controller in controllers.values():
            controller.on_step(traci)  # type: ignore[arg-type]

    payload = run_episode(
        sumocfg=ROOT / network["sumocfg"],
        out_dir=out_dir,
        incoming_lanes=lanes,
        seed=args.seed,
        step_length_s=timing.step_length_s,
        sumo_binary=binary_path("sumo-gui"),
        sumo_options=sumo_options,
        on_start=install,
        on_step=step,
        junctions=per_junction_lanes,
        close_wait=False,
        metadata={
            "name": "gapout-gui",
            "type": "python-actuated",
            "timing": timing_values,
            "junctions": tls_ids,
            "steps_requested": args.steps,
            "delay_ms": args.delay_ms,
        },
    )

    payload["controller"]["junction_stats"] = {
        tls_id: controller.summary() for tls_id, controller in controllers.items()
    }
    (out_dir / "summary.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )

    print(json.dumps(payload["metrics"], indent=2))
    print(f"written: {out_dir}/steps.csv")
    print(f"written: {out_dir}/summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
