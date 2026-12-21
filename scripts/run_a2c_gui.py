#!/usr/bin/env python3
"""Watch the A2C-style controller in sumo-gui (isolated intersection).

Runs the same actuated decision loop as scripts/run_a2c.py (heuristic by
default, or loads a trained model from results/a2c_model.pt if present).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_a2c import run_episode_train  # noqa: E402
from src.controllers.gapout import GapOutConfig  # noqa: E402
from src.sumo_env import add_tools_to_path, binary_path  # noqa: E402


def has_display() -> bool:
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
    parser.add_argument("--model", default=None, help="path to trained model .pt")
    parser.add_argument("--out", default=None)
    parser.add_argument("--objective", choices=["mono", "multi"], default="multi")
    args = parser.parse_args()

    if not has_display():
        print("no graphical display found, use scripts/run_a2c.py for headless", file=sys.stderr)
        return 1
    if args.steps <= 0 or args.delay_ms < 0:
        parser.error("steps must be positive and delay-ms must be non negative")

    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    network = config["network"]
    signal = config["signal"]
    timing = GapOutConfig(
        min_green_s=float(signal["safety"]["min_green_s"]),
        unit_extension_s=3.0,
        max_green_s=60.0,
        step_length_s=float(network.get("step_length_s", 1.0)),
    )

    agent = None
    model_path = None
    if args.model:
        model_path = Path(args.model)
    else:
        default_model = ROOT / "results" / "a2c_model.pt"
        if default_model.is_file():
            model_path = default_model
    if model_path is not None:
        try:
            from src.controllers.a2c_agent import A2CConfig, ActorCritic
            agent = ActorCritic(A2CConfig(state_dim=4, seed=args.seed))
            ckpt = agent.torch.load(model_path, map_location="cpu")
            agent.actor.load_state_dict(ckpt["actor"])
            agent.critic.load_state_dict(ckpt["critic"])
            agent.actor.eval()
            agent.critic.eval()
            print(f"loaded model: {model_path}")
        except Exception as exc:
            print(f"could not load model ({exc}), using heuristic", file=sys.stderr)
            agent = None

    add_tools_to_path()
    import traci

    sumocfg = ROOT / network["sumocfg"]
    out_dir = Path(args.out) if args.out else ROOT / "results/evaluation/a2c-gui/nominal" / f"seed-{args.seed}"
    out_dir.mkdir(parents=True, exist_ok=True)

    sumo_bin = binary_path("sumo-gui")
    cmd = [
        sumo_bin,
        "-c", str(sumocfg),
        "--seed", str(args.seed),
        "--no-step-log", "true",
        "--start", "true",
        "--delay", str(args.delay_ms),
        "--end", str(args.steps),
        "--quit-on-end", "true",
    ]
    gui_settings = (ROOT / network["sumocfg"]).parent / "gui-settings.xml"
    if gui_settings.is_file():
        cmd.extend(["--gui-settings-file", str(gui_settings)])

    traci.start(cmd)
    try:
        # run_episode_train uses sim time; set end by steps via sumo option --end
        metrics, _ = run_episode_train(traci, config, agent, timing, train=False)
    finally:
        traci.close(wait=False)

    steps_path = out_dir / "steps.csv"
    with steps_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["time_s","waiting_increment_s","co2_mg","fuel_mg","co_mg","nox_mg","halting_vehicles","vehicles_present"])
        w.writeheader()
        w.writerows(metrics.rows())
    ctrl_name = "a2c-gui-learned" if agent is not None else "a2c-gui-heuristic"
    payload = {
        "out_dir": str(out_dir),
        "metrics": metrics.summary(),
        "controller": {"name": ctrl_name, "objective": args.objective, "model": str(model_path) if model_path and agent is not None else None, "steps_requested": args.steps, "delay_ms": args.delay_ms},
    }
    (out_dir / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["metrics"], indent=2))
    print(f"written: {out_dir}/steps.csv")
    print(f"written: {out_dir}/summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
