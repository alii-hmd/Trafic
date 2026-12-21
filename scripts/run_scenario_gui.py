#!/usr/bin/env python3
"""Watch a configured SUMO scenario in native sumo-gui (all controllers).

This script is launched as a detached process by the dashboard. It opens the
external SUMO GUI through TraCI and writes diagnostic artifacts under
results/scenarios/. GUI runs are never used as matched comparison evidence.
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

from scripts.run_gapout import flatten_lanes  # noqa: E402
from scripts.run_scenario import build_gapout_controllers  # noqa: E402
from src.controllers.gapout import GapOutConfig  # noqa: E402
from src.evaluation.runner import run_episode  # noqa: E402
from src.sumo_env import add_tools_to_path, binary_path  # noqa: E402


def has_display() -> bool:
    if os.name == "nt":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "configs/single_lane.yaml"))
    parser.add_argument("--controller", choices=("baseline", "gapout", "a2c", "ppo", "a3c", "sac"), default="baseline")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--delay-ms", type=int, default=50)
    parser.add_argument("--window-size", default=None, metavar="WIDTH,HEIGHT")
    parser.add_argument("--out", default=None)
    parser.add_argument("--objective", choices=("mono", "multi"), default="multi")
    parser.add_argument("--model", default=None)
    args = parser.parse_args()

    if not has_display():
        print("no graphical display found; use scripts/run_scenario.py for headless", file=sys.stderr)
        return 1
    if args.steps <= 0 or args.delay_ms < 0:
        parser.error("steps must be positive and delay-ms must be non negative")

    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = ROOT / config_path
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    scenario = config_path.stem
    network = config["network"]
    signal = config["signal"]
    if "tls_ids" not in network:
        tls = signal.get("tls_id", network.get("junction", "center"))
        network = {**network, "tls_ids": [tls], "incoming_lanes": {tls: network["incoming_lanes"]}}
        config = {**config, "network": network}
    incoming_lanes = network["incoming_lanes"]
    per_junction_lanes = flatten_lanes(incoming_lanes)
    tls_ids = list(network["tls_ids"])

    controllers = {}
    timing_values = {}
    if args.controller == "gapout":
        controllers, timing_values = build_gapout_controllers(config)

    sumocfg = ROOT / network["sumocfg"]
    sumo_options = [
        "--start", "true",
        "--delay", str(args.delay_ms),
        "--end", str(args.steps),
        "--quit-on-end", "true",
    ]
    gui_settings = sumocfg.parent / "gui-settings.xml"
    if gui_settings.is_file():
        sumo_options.extend(["--gui-settings-file", str(gui_settings)])
    if args.window_size:
        sumo_options.extend(["--window-size", args.window_size])

    out_dir = Path(args.out) if args.out else ROOT / "results/scenarios" / scenario / f"{args.controller}-gui" / f"seed-{args.seed}"
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    metadata = {
        "name": f"{args.controller}-gui",
        "type": "static-network" if args.controller == "baseline" else ("python-actuated" if args.controller == "gapout" else "rl-scaffold"),
        "scenario": scenario,
        "program_id": signal.get("program_id"),
        "junctions": tls_ids,
        "steps_requested": args.steps,
        "delay_ms": args.delay_ms,
        "objective": args.objective if args.controller in {"a2c", "ppo", "a3c", "sac"} else None,
    }
    if args.controller == "gapout":
        metadata["timing"] = timing_values

    def install(traci):
        for c in controllers.values():
            c.install(traci)

    def step(traci):
        for c in controllers.values():
            c.on_step(traci)

    lanes = [lane for group in per_junction_lanes.values() for lane in group]

    # RL controllers: start GUI ourselves and call the episode function.
    if args.controller in {"a2c", "ppo", "a3c", "sac"}:
        add_tools_to_path()
        import traci
        timing = GapOutConfig(
            min_green_s=float(signal["safety"]["min_green_s"]),
            unit_extension_s=float(config.get("controller", {}).get("gapout", {}).get("unit_extension_s", 3.0)),
            max_green_s=float(config.get("controller", {}).get("gapout", {}).get("max_green_s", 60.0)),
            step_length_s=float(network.get("step_length_s", 1.0)),
        )
        agent = None
        model_path = Path(args.model) if args.model else (ROOT / "results" / f"{args.controller}_{args.objective}_model.pt")
        try:
            if model_path.is_file():
                if args.controller in {"a2c", "a3c"}:
                    from src.controllers.a2c_agent import A2CConfig, ActorCritic
                    agent = ActorCritic(A2CConfig(state_dim=4, seed=args.seed))
                    ckpt = agent.torch.load(model_path, map_location="cpu")
                    agent.actor.load_state_dict(ckpt["actor"]); agent.critic.load_state_dict(ckpt["critic"])
                    agent.actor.eval(); agent.critic.eval()
                elif args.controller == "ppo":
                    from src.controllers.ppo_agent import PPOAgent, PPOConfig
                    agent = PPOAgent(PPOConfig(state_dim=4, seed=args.seed))
                    ckpt = agent.torch.load(model_path, map_location="cpu")
                    agent.actor.load_state_dict(ckpt["actor"]); agent.critic.load_state_dict(ckpt["critic"])
                    agent.actor.eval(); agent.critic.eval()
                elif args.controller == "sac":
                    from src.controllers.sac_agent import SACAgent, SACConfig
                    agent = SACAgent(SACConfig(state_dim=4, seed=args.seed)); agent.load(model_path)
                print(f"loaded model: {model_path}")
            else:
                print("no trained model found, using heuristic fallback")
        except Exception as exc:
            print(f"could not load model ({exc}), using heuristic", file=sys.stderr)
            agent = None

        cmd = [binary_path("sumo-gui"), "-c", str(sumocfg), "--seed", str(args.seed), "--no-step-log", "true", *sumo_options]
        traci.start(cmd)
        try:
            if args.controller in {"a2c", "a3c"}:
                from scripts.run_a2c import run_episode_train
                metrics, junction_metrics, _ = run_episode_train(traci, config, agent, timing, train=False, objective=args.objective)
            elif args.controller == "ppo":
                from scripts.run_ppo import run_episode_ppo
                metrics, junction_metrics, _ = run_episode_ppo(traci, config, agent, timing, train=False, objective=args.objective)
            else:
                from scripts.run_sac import run_episode_sac
                metrics, junction_metrics, _ = run_episode_sac(traci, config, agent, timing, train=False, objective=args.objective)
        finally:
            traci.close(wait=False)

        steps_path = out_dir / "steps.csv"
        with steps_path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["time_s", "waiting_increment_s", "co2_mg", "fuel_mg", "co_mg", "nox_mg", "halting_vehicles", "vehicles_present"])
            w.writeheader(); w.writerows(metrics.rows())
        payload = {"out_dir": str(out_dir), "metrics": metrics.summary(), "controller": {**metadata, "model": str(model_path) if agent is not None and model_path.is_file() else None}}
        if len(junction_metrics) > 1:
            payload["junctions"] = {k: {"metrics": v.summary()} for k, v in junction_metrics.items()}
        (out_dir / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(payload["metrics"], indent=2))
        print(f"written: {out_dir / 'steps.csv'}")
        print(f"written: {out_dir / 'summary.json'}")
        return 0

    payload = run_episode(
        sumocfg=sumocfg,
        out_dir=out_dir,
        incoming_lanes=lanes,
        seed=args.seed,
        step_length_s=float(network["step_length_s"]),
        sumo_binary=binary_path("sumo-gui"),
        sumo_options=sumo_options,
        on_start=install if controllers else None,
        on_step=step if controllers else None,
        junctions=per_junction_lanes,
        close_wait=False,
        provenance_files=sorted(sumocfg.parent.glob("*.xml")),
        metadata=metadata,
    )
    if controllers:
        payload["controller"]["junction_stats"] = {tls_id: c.summary() for tls_id, c in controllers.items()}
        (out_dir / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["metrics"], indent=2))
    print(f"written: {out_dir / 'steps.csv'}")
    print(f"written: {out_dir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
