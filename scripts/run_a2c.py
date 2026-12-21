#!/usr/bin/env python3
"""A2C training/eval for SUMO signal control (single or multi-junction configs).

Objective:
- mono: reward = -waiting_increment_s
- multi: reward = -waiting_increment_s - 0.000001*CO2_rate_mg_s - 0.0000001*fuel_rate_mg_s

With no trained model loaded, evaluation falls back to the gap-out heuristic.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_gapout import flatten_lanes  # noqa: E402
from src.controllers.gapout import GapOutConfig, crossed_arms  # noqa: E402
from src.controllers.rl_common import build_state, queue_counts, reward_from_step  # noqa: E402
from src.env.tls import apply_program, build_program  # noqa: E402
from src.evaluation.metrics import EpisodeMetrics, halted_waiting_increment  # noqa: E402
from src.sumo_env import add_tools_to_path, binary_path  # noqa: E402


def run_episode_train(traci: Any, config_yaml: dict, agent: Any | None, timing: GapOutConfig, train: bool, objective: str):
    signal = config_yaml["signal"]
    network = config_yaml["network"]
    tls_ids = list(network.get("tls_ids") or [network.get("junction", "center")])
    # single-intersection config shape
    if "incoming_lanes" in network and tls_ids and isinstance(network["incoming_lanes"].get(tls_ids[0] if tls_ids else "", None), list) is False and "tls_ids" not in network:
        # handled below
        pass
    if "tls_ids" not in network:
        # normalize single config
        tls_id = signal.get("tls_id", network.get("junction", "center"))
        tls_ids = [tls_id]
        network = {**network, "tls_ids": tls_ids, "incoming_lanes": {tls_id: network["incoming_lanes"]}}
    incoming_by_tls = network["incoming_lanes"]
    step_length_s = float(network.get("step_length_s", 1.0))

    phases = list(signal["phases"])
    next_phase_map = {int(p[0]): int(p[1]) for p in signal["legal_transitions"]}
    green_arms: Dict[int, set] = {}
    for ph in phases:
        name = str(ph["name"])
        if name.endswith("_GREEN"):
            green_arms[int(ph["index"])] = set(signal["phase_groups"][name[:-6]])

    per_junction_lanes = flatten_lanes(incoming_by_tls)
    metrics = EpisodeMetrics(step_length_s)
    junction_metrics = {tls: EpisodeMetrics(step_length_s) for tls in tls_ids}

    state = {tls: {} for tls in tls_ids}
    for tls_id in tls_ids:
        greens = {g: timing.max_green_s for g in ["NS", "EW"]}
        program = build_program(phases, greens)
        apply_program(traci, tls_id, f"a2c_{tls_id}", program)
        state[tls_id] = {
            "current_phase": int(traci.trafficlight.getPhase(tls_id)),
            "phase_start": float(traci.simulation.getTime()),
            "ext_remaining": timing.unit_extension_s,
            "prev_lanes": {},
        }

    log_probs: list = []
    values: list = []
    rewards: list = []
    dones: list = []

    def lane_snapshot(incoming_lane_set: set[str]) -> Dict[str, str]:
        snap = {}
        for vid in traci.vehicle.getIDList():
            lane = str(traci.vehicle.getLaneID(vid))
            if lane in incoming_lane_set:
                snap[vid] = lane
        return snap

    for tls_id in tls_ids:
        incoming_lane_set = {lane for lanes in incoming_by_tls[tls_id].values() for lane in lanes}
        state[tls_id]["prev_lanes"] = lane_snapshot(incoming_lane_set)
        state[tls_id]["incoming_lane_set"] = incoming_lane_set

    end_time = traci.simulation.getEndTime()
    if end_time <= 0:
        end_time = 900.0

    while traci.simulation.getTime() < end_time:
        traci.simulationStep()
        now = float(traci.simulation.getTime())
        vehicle_ids = list(traci.vehicle.getIDList())
        lane_by_vehicle = {vid: str(traci.vehicle.getLaneID(vid)) for vid in vehicle_ids}

        step_waiting = 0.0
        step_halting = 0
        step_present = 0
        step_rates = {"co2": 0.0, "fuel": 0.0, "co": 0.0, "nox": 0.0}

        for tls_id in tls_ids:
            lanes = per_junction_lanes[tls_id]
            lane_set = set(lanes)
            observed_ids = [v for v in vehicle_ids if lane_by_vehicle.get(v) in lane_set]
            speeds = {v: float(traci.vehicle.getSpeed(v)) for v in observed_ids}
            waiting_inc, halting = halted_waiting_increment(speeds, step_length_s)
            rates = {
                "co2": sum(traci.lane.getCO2Emission(l) for l in lanes),
                "fuel": sum(traci.lane.getFuelConsumption(l) for l in lanes),
                "co": sum(traci.lane.getCOEmission(l) for l in lanes),
                "nox": sum(traci.lane.getNOxEmission(l) for l in lanes),
            }
            junction_metrics[tls_id].add_step(now, waiting_inc, rates["co2"], rates["fuel"], rates["co"], rates["nox"], halting, len(observed_ids))
            junction_metrics[tls_id].observe_vehicles(observed_ids)
            step_waiting += waiting_inc
            step_halting += halting
            step_present += len(observed_ids)
            for k in step_rates:
                step_rates[k] += rates[k]

        metrics.add_step(now, step_waiting, step_rates["co2"], step_rates["fuel"], step_rates["co"], step_rates["nox"], step_halting, step_present)
        metrics.observe_vehicles(vehicle_ids)
        reward = reward_from_step(step_waiting, step_rates["co2"], step_rates["fuel"], objective)

        for tls_id in tls_ids:
            st = state[tls_id]
            phase = int(traci.trafficlight.getPhase(tls_id))
            lanes_now = lane_snapshot(st["incoming_lane_set"])
            if phase != st["current_phase"]:
                st["current_phase"] = phase
                st["phase_start"] = now
                st["ext_remaining"] = timing.unit_extension_s
                st["prev_lanes"] = lanes_now
                continue

            served = green_arms.get(phase, set())
            if not served:
                st["prev_lanes"] = lanes_now
                continue
            act = crossed_arms(st["prev_lanes"], lanes_now, incoming_by_tls[tls_id])
            actuations = sum(c for arm, c in act.items() if arm in served)
            st["prev_lanes"] = lanes_now
            if actuations > 0:
                st["ext_remaining"] = timing.unit_extension_s
            else:
                st["ext_remaining"] -= step_length_s
            elapsed = now - st["phase_start"]
            q = queue_counts(traci, incoming_by_tls[tls_id])
            q_ns = q.get("north", 0) + q.get("south", 0)
            q_ew = q.get("east", 0) + q.get("west", 0)
            obs = build_state(q_ns, q_ew, elapsed, st["ext_remaining"], timing.min_green_s, timing.max_green_s, timing.unit_extension_s)

            should_end = False
            if elapsed < timing.min_green_s:
                should_end = False
            elif elapsed >= timing.max_green_s:
                should_end = True
            elif agent is not None:
                action, logp, val = agent.select_action(obs)
                if train:
                    log_probs.append(logp)
                    values.append(val)
                    rewards.append(reward)
                    dones.append(0.0)
                # learned decision: end after min green when actor chooses end
                should_end = action == 1 and elapsed >= timing.min_green_s
            else:
                should_end = st["ext_remaining"] <= 0

            if should_end and phase in next_phase_map:
                traci.trafficlight.setPhase(tls_id, next_phase_map[phase])
                st["current_phase"] = next_phase_map[phase]
                st["phase_start"] = now
                st["ext_remaining"] = timing.unit_extension_s

    if train and agent is not None and rewards:
        dones[-1] = 1.0
    return metrics, junction_metrics, {"log_probs": log_probs, "values": values, "rewards": rewards, "dones": dones}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT / "configs/intersection.yaml"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default=None)
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--episodes", type=int, default=5)
    parser.add_argument("--model", default=None)
    parser.add_argument("--objective", choices=["mono", "multi"], default="multi")
    args = parser.parse_args()

    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    if "tls_ids" not in config["network"]:
        tls = config["signal"].get("tls_id", config["network"].get("junction","center"))
        config["network"] = {**config["network"], "tls_ids": [tls], "incoming_lanes": {tls: config["network"]["incoming_lanes"]}}
    signal = config["signal"]
    network = config["network"]
    timing = GapOutConfig(
        min_green_s=float(signal["safety"]["min_green_s"]),
        unit_extension_s=3.0,
        max_green_s=60.0,
        step_length_s=float(network.get("step_length_s", 1.0)),
    )

    if args.train:
        try:
            from src.controllers.a2c_agent import A2CConfig, ActorCritic
            agent = ActorCritic(A2CConfig(state_dim=4, seed=args.seed))
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        add_tools_to_path()
        import traci
        sumocfg = ROOT / network["sumocfg"]
        for ep in range(args.episodes):
            traci.start([binary_path("sumo"), "-c", str(sumocfg), "--seed", str(args.seed + ep), "--no-step-log", "true"])
            try:
                metrics, _, info = run_episode_train(traci, config, agent, timing, train=True, objective=args.objective)
            finally:
                traci.close()
            if info["rewards"]:
                loss = agent.compute_loss(info["log_probs"], info["values"], info["rewards"], info["dones"])
                agent.optimizer.zero_grad()
                loss.backward()
                agent.optimizer.step()
                print(f"episode {ep+1}/{args.episodes}: reward_sum={sum(info['rewards']):.2f} loss={float(loss.detach()):.4f} waiting={metrics.summary()['waiting_total_s']:.1f}")
            else:
                print(f"episode {ep+1}/{args.episodes}: no transitions collected")
        out_model = ROOT / "results" / f"a2c_{args.objective}_model.pt"
        out_model.parent.mkdir(parents=True, exist_ok=True)
        agent.torch.save({"actor": agent.actor.state_dict(), "critic": agent.critic.state_dict()}, out_model)
        print(f"saved model: {out_model}")
        return 0

    agent = None
    model_path = Path(args.model) if args.model else (ROOT / "results" / f"a2c_{args.objective}_model.pt")
    if model_path.is_file():
        try:
            from src.controllers.a2c_agent import A2CConfig, ActorCritic
            agent = ActorCritic(A2CConfig(state_dim=4, seed=args.seed))
            ckpt = agent.torch.load(model_path, map_location="cpu")
            agent.actor.load_state_dict(ckpt["actor"])
            agent.critic.load_state_dict(ckpt["critic"])
            agent.actor.eval(); agent.critic.eval()
            print(f"loaded model: {model_path}")
        except Exception as exc:
            print(f"could not load model ({exc}), using heuristic", file=sys.stderr)
            agent = None
    else:
        print("no trained model found, using heuristic fallback")

    add_tools_to_path()
    import traci
    sumocfg = ROOT / network["sumocfg"]
    out_dir = Path(args.out) if args.out else ROOT / f"results/evaluation/a2c-{args.objective}/seed-{args.seed}"
    out_dir.mkdir(parents=True, exist_ok=True)
    traci.start([binary_path("sumo"), "-c", str(sumocfg), "--seed", str(args.seed), "--no-step-log", "true"])
    try:
        metrics, junction_metrics, _ = run_episode_train(traci, config, agent, timing, train=False, objective=args.objective)
    finally:
        traci.close()

    steps_path = out_dir / "steps.csv"
    with steps_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["time_s","waiting_increment_s","co2_mg","fuel_mg","co_mg","nox_mg","halting_vehicles","vehicles_present"])
        w.writeheader(); w.writerows(metrics.rows())
    ctrl_name = "a2c-learned" if agent is not None else "a2c-demo-heuristic"
    payload = {"out_dir": str(out_dir), "metrics": metrics.summary(), "controller": {"name": ctrl_name, "objective": args.objective, "model": str(model_path) if agent is not None else None, "scenario": Path(args.config).stem}}
    if len(junction_metrics) > 1:
        payload["junctions"] = {k: {"metrics": v.summary()} for k, v in junction_metrics.items()}
    (out_dir / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["metrics"], indent=2))
    print(f"written: {out_dir}/steps.csv")
    print(f"written: {out_dir}/summary.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
