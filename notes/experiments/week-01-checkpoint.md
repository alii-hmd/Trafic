# Week 1 checkpoint

Period: 14 to 20 November 2026
Weekly deadline: 20 November 2026
Gate: a reproducible SUMO run and a safe Webster baseline

## Gate status

Passed on the declared scope of week 1. The environment runs, the fixed program stays fixed, metrics are exported with provenance, and the Webster plan is specified, implemented and unit tested. The Webster plan is not yet connected to the live signal program; that integration belongs to week 2.

## Evidence

| Check | Command | Result |
| --- | --- | --- |
| Environment report | `.venv/bin/python scripts/check_sumo.py` | exit 0, all binaries and modules present, log in notes/experiments/logs/check_sumo.log |
| TraCI session | `.venv/bin/python scripts/demo_traci.py --steps 100 --seed 1` | 100 steps from 0 to 100 s, closed cleanly, log in notes/experiments/logs/demo_traci.log |
| GUI session | `.venv/bin/python scripts/demo_traci_gui.py --steps 300 --seed 1` | 300 steps from 0 to 300 s in sumo-gui, window closed at the end, log in notes/experiments/logs/demo_traci_gui.log |
| GUI session, slow and small | `.venv/bin/python scripts/demo_traci_gui_slow.py` | 150 steps at 200 ms per step in a 720 by 480 window, log in notes/experiments/logs/demo_traci_gui_slow.log |
| GUI session, large | `.venv/bin/python scripts/demo_traci_gui_large.py` | 600 steps at 50 ms per step in a 1600 by 900 window, log in notes/experiments/logs/demo_traci_gui_large.log |
| Signal program | `.venv/bin/python scripts/trace_signal_program.py --duration 300` | 3 cycles, order and durations match, log in notes/experiments/logs/signal_trace.log |
| Baseline run | `.venv/bin/python scripts/run_baseline.py --seed 1` | 900 steps, 304 arrived, 292 departed, 12 unfinished, log in notes/experiments/logs/baseline_seed-1.log |
| Unit tests | `.venv/bin/python -m pytest` | 14 passed |

## Artifacts

| Artifact | Path |
| --- | --- |
| Pinned dependencies | requirements.txt, requirements-dev.txt, requirements-train.txt |
| Environment check | scripts/check_sumo.py |
| TraCI demo | scripts/demo_traci.py |
| GUI demo | scripts/demo_traci_gui.py |
| GUI demo, slow and small | scripts/demo_traci_gui_slow.py |
| GUI demo, large | scripts/demo_traci_gui_large.py |
| Network sources | sumo/isolated/intersection.nod.xml, intersection.edg.xml, intersection.tll.xml |
| Network build | sumo/isolated/build_network.py, intersection.net.xml |
| Demand | sumo/isolated/routes.rou.xml, intersection.sumocfg |
| Intersection and program record | configs/intersection.yaml |
| Webster specification | notes/algorithms/webster.md |
| Webster implementation | src/controllers/webster.py |
| Metric semantics | notes/algorithms/metrics.md |
| Output schema | notes/experiments/output-schema.md |
| Baseline report | results/week-01/baseline-report.md |
| Baseline telemetry | results/week-01/seed-1/steps.csv, summary.json |
| Reproducibility record | notes/workflow.md |
| Thesis environment section | writing/thesis/chapters/04-implementation.md |

## Verified environment

| Item | Value |
| --- | --- |
| Python | 3.14.9 |
| SUMO package | eclipse-sumo 1.28.0, sumo-data 1.28.0 |
| SUMO, netconvert, duarouter | 1.28.0 from the wheel |
| TraCI and sumolib | bundled with the wheel, sumolib 1.28.0 |
| NumPy, pandas, PyYAML, matplotlib | 2.5.4, 2.3.3, 6.0.3, 3.11.2 |
| pytest | 9.2.0 |
| torch | pinned to 2.15.0, installed in week 2 |

The environment comes from the pinned wheel, so the same commands run on Linux, macOS and Windows without a system SUMO installation.

## Open items

| Item | Severity | Action |
| --- | --- | --- |
| SUMO prints one retry message while the TraCI connection closes | non blocking | exit code is 0 and summary.json is written; keep the message in the log and recheck during the week 7 reproducibility audit |
| The wheel sumo-gui prints fontconfig diagnostics on this workstation | non blocking | the window opens, runs and closes with exit 0; recheck during the week 7 reproducibility audit |
| Saturation flow 1800 veh/h and lost time 12 s are placeholders | blocking for final results, not for week 1 | calibrate on the designated calibration run before the main experiment |
| Waiting metric differs from SUMO tripinfo waiting time | non blocking | both are reported, the definition is fixed in notes/algorithms/metrics.md |
| Webster plan is applied as a static program, not adaptively | expected | static application exists in scripts/run_webster.py; the MDP and phase safety state machine start on 21 November |
| Vehicle composition is a single passenger type | expected | scenario generation in week 4 fixes the composition |

## Next dependency

Week 2 starts on 21 November with the MDP specification and the phase safety state machine. It needs the phase indices, legal transitions and the safety bounds already recorded in configs/intersection.yaml, and the runner in src/evaluation/runner.py as the environment starting point.
