# Adaptive Multi-Objective Actor-Critic Traffic Signal Control

Master's thesis project. SUMO/TraCI intersections under a matched protocol. Implemented so far: a fixed-program baseline, Webster calibrated fixed-time, Python gap-out actuated control (two independent intersections), and an A2C demo scaffold (`scripts/run_a2c.py`). Planned next: full A2C training (fixed weights) and QCF-ESW adaptive weighting.

Schedule and task tracking live in GitHub issues. Weekly milestones carry the deadlines.

## Setup

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/check_sumo.py
```

SUMO 1.28.0 comes from the `eclipse-sumo` wheel pinned in `requirements.txt`, so no system SUMO is needed. The wheel ships the binaries and the Python tools for Linux, macOS and Windows, and `src/sumo_env.py` uses them by default. Prebuilt wheels cover Linux x86_64, Linux arm64, macOS arm64 and Windows x86_64. An existing SUMO installation is used through `SUMO_HOME` only when the wheel is absent.

## Commands

```sh
python scripts/check_sumo.py                  # environment report
python sumo/isolated/build_network.py         # rebuild sumo/isolated/intersection.net.xml
python sumo/multi/build_network.py            # rebuild sumo/multi/two_intersections.net.xml
python scripts/demo_traci.py                  # 100 step headless session
python scripts/demo_traci_gui.py              # 300 step session in sumo-gui
python scripts/demo_traci_gui_slow.py         # 150 step slow session in a small window
python scripts/demo_traci_gui_large.py        # 600 step session in a large window
python scripts/trace_signal_program.py        # verify the fixed phase program
python scripts/run_baseline.py                # fixed-program baseline episode
python scripts/run_webster.py                 # Webster fixed-time episode
python scripts/run_webster.py --dry-run       # print the plan without running
python scripts/run_webster_gui.py             # Webster episode in sumo-gui
python scripts/run_gapout.py --dry-run        # print gap-out timing without running
python scripts/run_gapout.py --seed 1         # two intersections, gap-out control
python scripts/run_gapout_gui.py              # watch it in sumo-gui (300 steps)
python scripts/run_a2c.py                     # A2C demo (heuristic actuated policy)
python scripts/run_a2c_gui.py                 # watch A2C demo in sumo-gui
python scripts/run_a2c.py --train --episodes 5  # tiny A2C training (needs torch)
python scripts/run_ppo.py                     # PPO demo/eval (heuristic if no model)
python scripts/run_ppo_gui.py                 # watch PPO in sumo-gui
python scripts/run_a3c.py                     # A3C info/stub (not fully implemented)
python scripts/dashboard.py                   # CLI menu
pip install streamlit && streamlit run dashboard_web.py  # browser dashboard
python -m pytest                              # unit tests
```

## Layout

```text
configs/              network, controller, training and experiment configuration
sumo/isolated/        single-intersection network sources, generated network, routes, sumocfg
sumo/multi/           two-intersection network sources, generated network, routes, sumocfg
src/env/              TraCI lifecycle, observations, actions, phase safety
src/controllers/      Webster fixed-time, gap-out actuated, fixed-weight A2C, adaptive-weight A2C
src/rewards/          metric normalization and weighting rules
src/evaluation/       runners, aggregation, uncertainty, plots
scripts/              setup checks, demand generation, train and evaluate commands
tests/                unit and integration checks
notes/                literature, algorithm specifications, experiment records
writing/              thesis chapters and article manuscript
results/              small tables and figures
```

## Data flow

`sumo/isolated` and `sumo/multi` define the networks and demand. `src/evaluation/runner.py` drives a SUMO episode and writes per-step telemetry plus an episode summary under `results/`. For multi-junction runs the CSV has a `junction` column with one `ALL` aggregate row per step, and the summary has a `junctions` block next to the network-wide totals. `src/evaluation/metrics.py` owns metric semantics and is the only place where units are converted.

The full layer map, component contracts and coding conventions are in [`notes/architecture.md`](notes/architecture.md).

## Reproducibility rules

- Every run writes a configuration hash, SUMO version and seed into its manifest entry.
- Normalization scales are fitted on calibration demand only and frozen before evaluation.
- Large raw outputs stay outside Git under `results/raw/`.
- No result is reported unless its artifact exists on disk.
