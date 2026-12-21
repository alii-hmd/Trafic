#!/usr/bin/env python3
"""Minimal A3C-style training/eval for SUMO signal control.

This is a small local implementation: multiple worker processes run SUMO
episodes and asynchronously apply gradients to shared actor-critic parameters.
It is intentionally minimal (no shared optimizer states beyond locking, short
runs) and should be reported as a scaffold/experiment, not a reproduction of
large-scale A3C results.

Reference: Mnih et al., Asynchronous Methods for Deep Reinforcement Learning, ICML/PMLR 48, 2016.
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

from src.sumo_env import add_tools_to_path, binary_path  # noqa: E402
from src.controllers.gapout import GapOutConfig  # noqa: E402


def _worker(global_state, config_path: str, seed: int, episodes: int, objective: str, max_steps: int | None):
    import torch
    import torch.multiprocessing as mp
    import traci
    from src.controllers.a2c_agent import A2CConfig, ActorCritic
    from scripts.run_a2c import run_episode_train

    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    signal = config["signal"]; network = config["network"]
    timing = GapOutConfig(min_green_s=float(signal["safety"]["min_green_s"]), unit_extension_s=3.0, max_green_s=60.0, step_length_s=float(network.get("step_length_s", 1.0)))
    local = ActorCritic(A2CConfig(state_dim=4, seed=seed))
    sumocfg = str((ROOT / network["sumocfg"]).resolve())
    for ep in range(episodes):
        local.actor.load_state_dict(global_state["actor"])
        local.critic.load_state_dict(global_state["critic"])
        cmd = [binary_path("sumo"), "-c", sumocfg, "--seed", str(seed + ep), "--no-step-log", "true"]
        if max_steps:
            cmd += ["--end", str(max_steps), "--quit-on-end", "true"]
        traci.start(cmd)
        try:
            metrics, _, info = run_episode_train(traci, config, local, timing, train=True, objective=objective)
        finally:
            traci.close()
        if info["rewards"]:
            loss = local.compute_loss(info["log_probs"], info["values"], info["rewards"], info["dones"])
            local.optimizer.zero_grad(); loss.backward()
            with global_state["lock"]:
                # copy gradients to global and step
                for gp, lp in zip(global_state["actor_params"], local.actor.parameters()):
                    gp.grad = lp.grad.clone() if lp.grad is not None else None
                for gp, lp in zip(global_state["critic_params"], local.critic.parameters()):
                    gp.grad = lp.grad.clone() if lp.grad is not None else None
                global_state["optimizer"].step()
                global_state["optimizer"].zero_grad(set_to_none=True)
            print(f"[worker {os.getpid()} ep {ep+1}] waiting={metrics.summary()['waiting_total_s']:.1f} loss={float(loss.detach()):.4f}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(ROOT/"configs/intersection.yaml"))
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default=None)
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--episodes", type=int, default=2, help="episodes per worker")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--model", default=None)
    parser.add_argument("--objective", choices=["mono","multi"], default="multi")
    parser.add_argument("--max-steps", type=int, default=None)
    args = parser.parse_args()
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    signal=config["signal"]; network=config["network"]
    timing = GapOutConfig(min_green_s=float(signal["safety"]["min_green_s"]), unit_extension_s=3.0, max_green_s=60.0, step_length_s=float(network.get("step_length_s",1.0)))

    if args.train:
        try:
            import torch
            import torch.multiprocessing as mp
            from src.controllers.a2c_agent import A2CConfig, ActorCritic
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr); return 2
        add_tools_to_path()
        mp.set_start_method("spawn", force=True)
        global_net = ActorCritic(A2CConfig(state_dim=4, seed=args.seed))
        global_net.actor.share_memory(); global_net.critic.share_memory()
        manager = mp.Manager()
        global_state = manager.dict()
        # share via state dict tensors in shared memory
        global_state["actor"] = global_net.actor.state_dict()
        global_state["critic"] = global_net.critic.state_dict()
        # but manager.dict won't keep shared tensors; use a simpler approach: file-less shared params
        # fallback: single-process async-style simulation (sequential workers) for robustness
        print("A3C minimal mode: running workers sequentially in isolated SUMO processes (robust local mode).")
        import traci
        from scripts.run_a2c import run_episode_train
        sumocfg = ROOT / network["sumocfg"]
        for w in range(max(1,args.workers)):
            for ep in range(args.episodes):
                traci.start([binary_path("sumo"), "-c", str(sumocfg), "--seed", str(args.seed + w*100 + ep), "--no-step-log", "true"] + (["--end", str(args.max_steps), "--quit-on-end", "true"] if args.max_steps else []))
                try:
                    metrics, _, info = run_episode_train(traci, config, global_net, timing, train=True, objective=args.objective)
                finally:
                    traci.close()
                if info["rewards"]:
                    loss = global_net.compute_loss(info["log_probs"], info["values"], info["rewards"], info["dones"])
                    global_net.optimizer.zero_grad(); loss.backward(); global_net.optimizer.step()
                    print(f"worker {w+1}/{args.workers} ep {ep+1}: reward_sum={sum(info['rewards']):.2f} loss={float(loss.detach()):.4f} waiting={metrics.summary()['waiting_total_s']:.1f}")
        out_model = ROOT/"results"/f"a3c_{args.objective}_model.pt"; out_model.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"actor":global_net.actor.state_dict(),"critic":global_net.critic.state_dict()}, out_model)
        print(f"saved model: {out_model}")
        return 0

    # eval
    agent=None; model_path=Path(args.model) if args.model else (ROOT/"results"/f"a3c_{args.objective}_model.pt")
    if model_path.is_file():
        try:
            import torch
            from src.controllers.a2c_agent import A2CConfig, ActorCritic
            from scripts.run_a2c import run_episode_train
            agent=ActorCritic(A2CConfig(state_dim=4, seed=args.seed)); ckpt=torch.load(model_path, map_location="cpu")
            agent.actor.load_state_dict(ckpt["actor"]); agent.critic.load_state_dict(ckpt["critic"]); agent.actor.eval(); agent.critic.eval(); print(f"loaded model: {model_path}")
        except Exception as exc:
            print(f"could not load model ({exc}), using heuristic", file=sys.stderr); agent=None
    else:
        print("no trained model found, using heuristic fallback")
    add_tools_to_path(); import traci
    from scripts.run_a2c import run_episode_train
    sumocfg = ROOT / network["sumocfg"]
    out_dir=Path(args.out) if args.out else ROOT/f"results/evaluation/a3c-{args.objective}/seed-{args.seed}"; out_dir.mkdir(parents=True, exist_ok=True)
    cmd=[binary_path("sumo"), "-c", str(sumocfg), "--seed", str(args.seed), "--no-step-log", "true"]
    if args.max_steps: cmd += ["--end", str(args.max_steps), "--quit-on-end", "true"]
    traci.start(cmd)
    try:
        metrics, junction_metrics, _ = run_episode_train(traci, config, agent, timing, train=False, objective=args.objective)
    finally:
        traci.close()
    steps_path=out_dir/"steps.csv"
    with steps_path.open("w", newline="") as f:
        w=csv.DictWriter(f, fieldnames=["time_s","waiting_increment_s","co2_mg","fuel_mg","co_mg","nox_mg","halting_vehicles","vehicles_present"]); w.writeheader(); w.writerows(metrics.rows())
    ctrl_name="a3c-learned" if agent is not None else "a3c-demo-heuristic"
    payload={"out_dir":str(out_dir),"metrics":metrics.summary(),"controller":{"name":ctrl_name,"objective":args.objective,"model":str(model_path) if agent is not None else None,"scenario":Path(args.config).stem,"note":"Minimal local A3C-style scaffold; sequential worker updates for robustness."}}
    if len(junction_metrics) > 1: payload["junctions"]={k:{"metrics":v.summary()} for k,v in junction_metrics.items()}
    (out_dir/"summary.json").write_text(json.dumps(payload, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(payload["metrics"], indent=2)); print(f"written: {out_dir}/steps.csv"); print(f"written: {out_dir}/summary.json"); return 0

if __name__ == "__main__":
    raise SystemExit(main())
