# Baseline report, week 1

Fixed signal program, nominal demand, one seed. The purpose is to prove that the environment, the metrics and the export work, not to compare controllers.

## Run

| Item | Value |
| --- | --- |
| Command | `.venv/bin/python scripts/run_baseline.py --seed 1` |
| Network | sumo/isolated/intersection.net.xml |
| Demand | sumo/isolated/routes.rou.xml, 300 veh/h per arm, 900 s |
| Controller | fixed program thesis, 94 s cycle, phases 42, 3, 2, 42, 3, 2 |
| Seed | 1 |
| SUMO | 1.28.0, eclipse-sumo wheel |
| Artificial time to teleport | disabled |
| Output | results/week-01/seed-1/ |

The system build v1_28_0+0483 produced identical metrics and file hashes, so moving to the wheel changed only the recorded version string, not the result.

## Counts

| Quantity | Value |
| --- | --- |
| Vehicles inserted | 304 |
| Arrived in the network | 304 |
| Departed | 292 |
| Unfinished at 900 s | 12 |

Arrivals and departures cover the whole network. Emissions, waiting and presence cover the eight incoming lanes.

The 12 unfinished vehicles match the running count reported by SUMO at the end of the episode, so the accounting is consistent.

## Metrics

| Metric | Value | Unit |
| --- | --- | --- |
| Waiting time, episode total | 3692.0 | s |
| Mean waiting per arrival | 12.14 | s/veh |
| Mean halted incoming vehicles | 4.10 | veh |
| Mean incoming vehicles present | 8.90 | veh |
| Throughput | 1168 | veh/h |
| CO2 | 14.305 | kg |
| CO | 41.172 | g |
| NOx | 5.241 | g |
| Fuel | 4.637 | kg |
| CO2 per arrival | 47.06 | g/veh |
| Fuel per arrival | 15.25 | g/veh |
| CO2 to fuel mass ratio | 3.085 | mg/mg |

## Provenance

| File | SHA-256 |
| --- | --- |
| intersection.sumocfg | 241c21a2b12541da34eb0131629b7688ea42cd449101752518b5038b996d97d5 |
| intersection.net.xml | 3b6e75fde1bec27eea45b28dc574aef503187145c8f2d81c89f0e0163998519b |
| routes.rou.xml | 16297d4a690f1625fd3e939c1af5ddeb64b7238d43001855eb185ed7fee4b375 |

## Fixed program check

`scripts/trace_signal_program.py --duration 300` observed three complete cycles. Phase order and durations matched the declared program exactly, so the signal stayed fixed during the episode.

## Limits

- One seed and one demand level. No uncertainty statement is possible from this run.
- The saturation flow and lost time used by the Webster module are placeholders until the calibration run exists.
- Waiting is halt based, so it is close to but not identical to SUMO tripinfo waiting time.
- The 12 unfinished vehicles are excluded from nothing in this report; they are stated explicitly.
