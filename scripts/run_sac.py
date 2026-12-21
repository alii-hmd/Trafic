#!/usr/bin/env python3
"""SAC training/eval for SUMO signal control (single or multi-junction configs)."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_gapout import flatten_lanes  # noqa: E402
from src.controllers.gapout import GapOutConfig, crossed_arms  # noqa: E402
from src.controllers.rl_common import build_state, queue_counts, reward_from_step  # noqa: E402
from src.env.tls import apply_program, build_program  # noqa: E402
from src.evaluation.metrics import EpisodeMetrics, halted_waiting_increment  # noqa: E402
from src.sumo_env import add_tools_to_path, binary_path  # noqa: E402


def run_episode_sac(traci: Any, config_yaml: dict, agent: Any | None, timing: GapOutConfig, train: bool, objective: str):
    signal = config_yaml["signal"]; network = config_yaml["network"]
    tls_ids = list(network.get("tls_ids") or [signal.get("tls_id", network.get("junction", "center"))])
    if "tls_ids" not in network:
        tls_id = tls_ids[0]; network = {**network, "tls_ids": tls_ids, "incoming_lanes": {tls_id: network["incoming_lanes"]}}
    incoming_by_tls = network["incoming_lanes"]; step_length_s = float(network.get("step_length_s", 1.0))
    phases = list(signal["phases"]); next_phase_map = {int(p[0]): int(p[1]) for p in signal["legal_transitions"]}
    green_arms = {int(ph["index"]): set(signal["phase_groups"][str(ph["name"])[:-6]]) for ph in phases if str(ph["name"]).endswith("_GREEN")}
    per_junction_lanes = flatten_lanes(incoming_by_tls)
    metrics = EpisodeMetrics(step_length_s); junction_metrics = {tls: EpisodeMetrics(step_length_s) for tls in tls_ids}
    state = {}
    for tls_id in tls_ids:
        apply_program(traci, tls_id, f"sac_{tls_id}", build_program(phases, {g: timing.max_green_s for g in ["NS", "EW"]}))
        inc = {lane for lanes in incoming_by_tls[tls_id].values() for lane in lanes}
        state[tls_id] = {"current_phase": int(traci.trafficlight.getPhase(tls_id)), "phase_start": float(traci.simulation.getTime()), "ext_remaining": timing.unit_extension_s, "prev_lanes": {v: str(traci.vehicle.getLaneID(v)) for v in traci.vehicle.getIDList() if str(traci.vehicle.getLaneID(v)) in inc}, "incoming_lane_set": inc, "pending": None}
    end_time = traci.simulation.getEndTime() or 900.0
    losses = []
    while traci.simulation.getTime() < end_time:
        traci.simulationStep(); now=float(traci.simulation.getTime())
        vehicle_ids=list(traci.vehicle.getIDList()); lane_by_vehicle={vid:str(traci.vehicle.getLaneID(vid)) for vid in vehicle_ids}
        step_waiting=0.0; step_halting=0; step_present=0; step_rates={"co2":0.0,"fuel":0.0,"co":0.0,"nox":0.0}
        for tls_id in tls_ids:
            lanes=per_junction_lanes[tls_id]; lane_set=set(lanes); observed=[v for v in vehicle_ids if lane_by_vehicle.get(v) in lane_set]
            speeds={v: float(traci.vehicle.getSpeed(v)) for v in observed}; waiting_inc, halting=halted_waiting_increment(speeds, step_length_s)
            rates={"co2":sum(traci.lane.getCO2Emission(l) for l in lanes),"fuel":sum(traci.lane.getFuelConsumption(l) for l in lanes),"co":sum(traci.lane.getCOEmission(l) for l in lanes),"nox":sum(traci.lane.getNOxEmission(l) for l in lanes)}
            junction_metrics[tls_id].add_step(now,waiting_inc,rates["co2"],rates["fuel"],rates["co"],rates["nox"],halting,len(observed)); junction_metrics[tls_id].observe_vehicles(observed)
            step_waiting+=waiting_inc; step_halting+=halting; step_present+=len(observed)
            for k in step_rates: step_rates[k]+=rates[k]
        metrics.add_step(now,step_waiting,step_rates["co2"],step_rates["fuel"],step_rates["co"],step_rates["nox"],step_halting,step_present); metrics.observe_vehicles(vehicle_ids)
        reward = reward_from_step(step_waiting, step_rates["co2"], step_rates["fuel"], objective)
        for tls_id in tls_ids:
            st=state[tls_id]; phase=int(traci.trafficlight.getPhase(tls_id)); lanes_now={v: str(traci.vehicle.getLaneID(v)) for v in traci.vehicle.getIDList() if str(traci.vehicle.getLaneID(v)) in st["incoming_lane_set"]}
            if phase != st["current_phase"]:
                st["current_phase"]=phase; st["phase_start"]=now; st["ext_remaining"]=timing.unit_extension_s; st["prev_lanes"]=lanes_now; st["pending"]=None; continue
            served=green_arms.get(phase,set())
            if not served: st["prev_lanes"]=lanes_now; continue
            act=crossed_arms(st["prev_lanes"], lanes_now, incoming_by_tls[tls_id]); actuations=sum(c for arm,c in act.items() if arm in served); st["prev_lanes"]=lanes_now
            st["ext_remaining"]=timing.unit_extension_s if actuations>0 else st["ext_remaining"]-step_length_s
            elapsed=now-st["phase_start"]; q=queue_counts(traci,incoming_by_tls[tls_id]); obs=build_state(q.get("north",0)+q.get("south",0), q.get("east",0)+q.get("west",0), elapsed, st["ext_remaining"], timing.min_green_s, timing.max_green_s, timing.unit_extension_s)
            # complete previous transition
            if train and agent is not None and st["pending"] is not None:
                s0,a0 = st["pending"]; agent.push(s0,a0,reward,obs,0.0); loss=agent.update();
                if loss is not None: losses.append(loss)
                st["pending"]=None
            should_end=False
            if elapsed < timing.min_green_s: should_end=False
            elif elapsed >= timing.max_green_s: should_end=True
            elif agent is not None:
                action = agent.select_action(obs, deterministic=not train)
                if train: st["pending"]=(obs,action)
                should_end = action==1
            else:
                should_end = st["ext_remaining"] <= 0
            if should_end and phase in next_phase_map:
                traci.trafficlight.setPhase(tls_id,next_phase_map[phase]); st["current_phase"]=next_phase_map[phase]; st["phase_start"]=now; st["ext_remaining"]=timing.unit_extension_s
    # terminal for pending
    if train and agent is not None:
        for tls_id in tls_ids:
            p=state[tls_id]["pending"]
            if p is not None:
                s0,a0=p; agent.push(s0,a0,0.0,s0,1.0); loss=agent.update();
                if loss is not None: losses.append(loss)
    return metrics, junction_metrics, {"losses": losses}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT/"configs/intersection.yaml"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default=None)
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--episodes", type=int, default=5)
    parser.add_argument("--model", default=None)
    parser.add_argument("--objective", choices=["mono","multi"], default="multi")
    args = parser.parse_args()
    config=yaml.safe_load(Path(args.config).read_text(encoding="utf-8")); signal=config["signal"]; network=config["network"]
    if "tls_ids" not in config["network"]:
        tls = config["signal"].get("tls_id", config["network"].get("junction","center"))
        config["network"] = {**config["network"], "tls_ids": [tls], "incoming_lanes": {tls: config["network"]["incoming_lanes"]}}; network=config["network"]
    timing=GapOutConfig(min_green_s=float(signal["safety"]["min_green_s"]), unit_extension_s=3.0, max_green_s=60.0, step_length_s=float(network.get("step_length_s",1.0)))
    add_tools_to_path(); import traci
    sumocfg=ROOT/network["sumocfg"]
    if args.train:
        try:
            from src.controllers.sac_agent import SACAgent, SACConfig
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr); return 2
        agent=SACAgent(SACConfig(state_dim=4, seed=args.seed))
        for ep in range(args.episodes):
            traci.start([binary_path("sumo"), "-c", str(sumocfg), "--seed", str(args.seed+ep), "--no-step-log", "true"])
            try:
                metrics, _, info = run_episode_sac(traci, config, agent, timing, train=True, objective=args.objective)
            finally:
                traci.close()
            mean_loss = (sum(info["losses"])/len(info["losses"])) if info["losses"] else 0.0
            print(f"episode {ep+1}/{args.episodes}: loss={mean_loss:.4f} waiting={metrics.summary()['waiting_total_s']:.1f}")
        out_model=ROOT/"results"/f"sac_{args.objective}_model.pt"; out_model.parent.mkdir(parents=True, exist_ok=True); agent.save(out_model); print(f"saved model: {out_model}"); return 0

    agent=None; model_path=Path(args.model) if args.model else (ROOT/"results"/f"sac_{args.objective}_model.pt")
    if model_path.is_file():
        try:
            from src.controllers.sac_agent import SACAgent, SACConfig
            agent=SACAgent(SACConfig(state_dim=4, seed=args.seed)); agent.load(model_path); print(f"loaded model: {model_path}")
        except Exception as exc:
            print(f"could not load model ({exc}), using heuristic", file=sys.stderr); agent=None
    else:
        print("no trained model found, using heuristic fallback")
    out_dir=Path(args.out) if args.out else ROOT/f"results/evaluation/sac-{args.objective}/seed-{args.seed}"; out_dir.mkdir(parents=True, exist_ok=True)
    traci.start([binary_path("sumo"), "-c", str(sumocfg), "--seed", str(args.seed), "--no-step-log", "true"])
    try:
        metrics, junction_metrics, _ = run_episode_sac(traci, config, agent, timing, train=False, objective=args.objective)
    finally:
        traci.close()
    steps_path=out_dir/"steps.csv"
    with steps_path.open("w", newline="") as f:
        w=csv.DictWriter(f, fieldnames=["time_s","waiting_increment_s","co2_mg","fuel_mg","co_mg","nox_mg","halting_vehicles","vehicles_present"]); w.writeheader(); w.writerows(metrics.rows())
    ctrl_name="sac-learned" if agent is not None else "sac-demo-heuristic"
    payload={"out_dir":str(out_dir),"metrics":metrics.summary(),"controller":{"name":ctrl_name,"objective":args.objective,"model":str(model_path) if agent is not None else None,"scenario":Path(args.config).stem}}
    if len(junction_metrics) > 1: payload["junctions"]={k:{"metrics":v.summary()} for k,v in junction_metrics.items()}
    (out_dir/"summary.json").write_text(json.dumps(payload, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(payload["metrics"], indent=2)); print(f"written: {out_dir}/steps.csv"); print(f"written: {out_dir}/summary.json"); return 0

if __name__ == "__main__":
    raise SystemExit(main())
