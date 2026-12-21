#!/usr/bin/env python3
"""Run a configured SUMO scenario headlessly with a baseline or gap-out plan.

This is the generic scenario runner used by the single-lane sanity check, the
connected corridor, and the matched two-junction baseline. It reads the same
YAML contracts as the controller-specific scripts and adds a ``scenario`` tag
to the artifact metadata so scenario runs cannot be mistaken for matched core
comparisons.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.run_gapout import flatten_lanes  # noqa: E402
from src.controllers.gapout import GapOutConfig, GapOutController  # noqa: E402
from src.evaluation.runner import run_episode  # noqa: E402


def resolve_out(args: argparse.Namespace, scenario: str) -> Path:
    """Resolve the artifact directory, defaulting to results/scenarios/."""
    if args.out:
        path = Path(args.out)
        return path if path.is_absolute() else ROOT / path
    return ROOT / "results/scenarios" / scenario / args.controller / f"seed-{args.seed}"


def build_gapout_controllers(config: dict[str, Any]) -> tuple[dict[str, GapOutController], dict[str, Any]]:
    """Create one gap-out state machine per configured traffic light."""
    network = config["network"]
    signal = config["signal"]
    timing_values = dict(config["controller"]["gapout"])
    timing_values["step_length_s"] = float(network["step_length_s"])
    timing = GapOutConfig(**timing_values)

    incoming_lanes = network["incoming_lanes"]
    controllers = {
        tls_id: GapOutController(
            tls_id=tls_id,
            phases=signal["phases"],
            phase_groups=signal["phase_groups"],
            legal_transitions=signal["legal_transitions"],
            incoming_by_arm=incoming_lanes[tls_id],
            config=timing,
        )
        for tls_id in network["tls_ids"]
    }
    return controllers, timing_values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        default=str(ROOT / "configs/single_lane.yaml"),
        help="Scenario contract under configs/",
    )
    parser.add_argument(
        "--controller",
        choices=("baseline", "gapout", "a2c", "ppo", "a3c", "sac"),
        default="baseline",
        help="Controller to run (classical or RL scaffold; RL uses heuristic when no model is loaded)",
    )
    parser.add_argument("--objective", choices=("mono", "multi"), default="multi", help="RL reward objective: mono=waiting only, multi=waiting+emissions")
    parser.add_argument("--model", default=None, help="Optional RL model path (.pt)")
    parser.add_argument("--train", action="store_true", help="Train RL scaffold (A2C/PPO/SAC/A3C)")
    parser.add_argument("--episodes", type=int, default=3, help="Training episodes")
    parser.add_argument("--workers", type=int, default=2, help="A3C worker count (minimal local mode)")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default=None)
    parser.add_argument("--steps", type=int, default=None, help="Optional episode override")
    parser.add_argument("--min-green", type=float, default=None)
    parser.add_argument("--unit-extension", type=float, default=None)
    parser.add_argument("--max-green", type=float, default=None)
    parser.add_argument("--dry-run", action="store_true", help="print settings only")
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = ROOT / config_path
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    scenario = config_path.stem
    network = config["network"]
    signal = config["signal"]

    overrides = {
        "min_green_s": args.min_green,
        "unit_extension_s": args.unit_extension,
        "max_green_s": args.max_green,
    }
    if any(value is not None for value in overrides.values()):
        if args.controller != "gapout":
            parser.error("gap-out timing overrides require --controller gapout")
        for key, value in overrides.items():
            if value is not None:
                config["controller"]["gapout"][key] = value

    incoming_lanes = network["incoming_lanes"]
    per_junction_lanes = flatten_lanes(incoming_lanes)
    tls_ids = list(network["tls_ids"])
    missing = [tls_id for tls_id in tls_ids if tls_id not in per_junction_lanes]
    if missing:
        raise ValueError(f"no incoming lanes for traffic lights: {', '.join(missing)}")

    controllers: dict[str, GapOutController] = {}
    timing_values: dict[str, Any] = {}
    if args.controller == "gapout":
        controllers, timing_values = build_gapout_controllers(config)

    if args.controller in {"a2c","ppo","a3c","sac"}:
        # Delegate to the dedicated RL script which already supports multi-junction configs.
        import subprocess
        script = ROOT / "scripts" / f"run_{args.controller}.py"
        out_dir = resolve_out(args, scenario)
        cmd = [sys.executable, str(script), "--config", str(config_path), "--seed", str(args.seed), "--out", str(out_dir), "--objective", args.objective]
        if args.model: cmd += ["--model", str(args.model)]
        if args.train:
            cmd += ["--train", "--episodes", str(args.episodes)]
            if args.controller == "a3c": cmd += ["--workers", str(args.workers)]
        print(json.dumps({"delegated_to": str(script), "cmd": cmd}, indent=2))
        if args.dry_run:
            return 0
        res = subprocess.run(cmd, cwd=ROOT)
        return int(res.returncode)

    out_dir = resolve_out(args, scenario)
    sumocfg = ROOT / network["sumocfg"]
    sumo_options: list[str] = []
    if args.steps is not None:
        if args.steps <= 0:
            parser.error("--steps must be positive")
        sumo_options += ["--end", str(args.steps), "--quit-on-end", "true"]

    metadata: dict[str, object] = {
        "name": args.controller,
        "type": "static-network" if args.controller == "baseline" else "python-actuated",
        "scenario": scenario,
        "program_id": signal.get("program_id"),
        "junctions": tls_ids,
        "steps_requested": args.steps,
    }
    if args.controller == "gapout":
        metadata["timing"] = timing_values

    print(
        json.dumps(
            {
                "scenario": scenario,
                "controller": args.controller,
                "config": str(config_path),
                "sumocfg": str(sumocfg),
                "out": str(out_dir),
                "seed": args.seed,
                "steps": args.steps,
            },
            indent=2,
        )
    )
    if args.dry_run:
        return 0

    def install(traci: object) -> None:
        for controller in controllers.values():
            controller.install(traci)  # type: ignore[arg-type]

    def step(traci: object) -> None:
        for controller in controllers.values():
            controller.on_step(traci)  # type: ignore[arg-type]

    lanes = [lane for group in per_junction_lanes.values() for lane in group]
    payload = run_episode(
        sumocfg=sumocfg,
        out_dir=out_dir,
        incoming_lanes=lanes,
        seed=args.seed,
        step_length_s=float(network["step_length_s"]),
        sumo_options=sumo_options,
        on_start=install if controllers else None,
        on_step=step if controllers else None,
        junctions=per_junction_lanes,
        provenance_files=sorted(sumocfg.parent.glob("*.xml")),
        metadata=metadata,
    )
    if controllers:
        payload["controller"]["junction_stats"] = {
            tls_id: controller.summary() for tls_id, controller in controllers.items()
        }
        (out_dir / "summary.json").write_text(
            json.dumps(payload, indent=2) + "\n", encoding="utf-8"
        )

    print(json.dumps(payload["metrics"], indent=2))
    print(f"written: {out_dir / 'steps.csv'}")
    print(f"written: {out_dir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
