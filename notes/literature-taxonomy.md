# Literature taxonomy

This note separates **surveyed methods** from **methods actually implemented in this repository**. The taxonomy labels come from the cited literature; implementation status comes only from repository code and saved artifacts. No GitHub repositories, invented titles, or unverified DOIs are used.

Cited sources: [Webster 1958](https://www.sinaldetransito.com.br/artigos/traffic_signals_webster.pdf) · [SUMO 1.28.0](https://sumo.dlr.de/docs/) · [TraCI 1.28.0](https://sumo.dlr.de/docs/TraCI.html) · [Mesbah et al. 2026](https://doi.org/10.1007/978-3-032-28094-7_44) · [Sutton & Barto 2018](https://incompleteideas.net/book/the-book-2nd.html) · [Mnih et al. 2016](https://proceedings.mlr.press/v48/mniha16.html) · [Schulman et al. 2017](https://arxiv.org/abs/1707.06347) · [FHWA 2008, ch. 5](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm)

## Surveyed method families

| Family / method | What the cited source supports | Local status | Source |
| --- | --- | --- | --- |
| Fixed-time plans | Webster cycle length `C0=(1.5L+5)/(1-Y)` and proportional green split `g_i=(y_i/Y)(C-L)`; FHWA describes the practical role of fixed plans. | Implemented as a static plan, not as a learned policy. | [Webster](https://www.sinaldetransito.com.br/artigos/traffic_signals_webster.pdf); [FHWA](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm) |
| Actuated control | FHWA distinguishes fixed and actuated operational strategies; TraCI provides the control loop used here. | Implemented as a Python passage-gap state machine, not SUMO's native `actuated` type. | [FHWA](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm); [TraCI](https://sumo.dlr.de/docs/TraCI.html) |
| Advantage actor-critic (A2C) | Actor-critic, advantage and policy-gradient definitions; Mesbah et al. survey A2C as an actor-critic traffic-signal family. | Synchronous scaffold exists; no trained `.pt` model, so runs use the gap-out heuristic. | [Sutton & Barto](https://incompleteideas.net/book/the-book-2nd.html); [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44) |
| Asynchronous advantage actor-critic (A3C) | Parallel workers update a shared model asynchronously. | Stub only: no worker manager, shared updates, or result. | [Mnih et al.](https://proceedings.mlr.press/v48/mniha16.html); [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44) |
| Proximal policy optimization (PPO) | Clipped surrogate objective distinguishes PPO from a plain actor-critic update. | Synchronous scaffold exists; heuristic fallback until a model is loaded. | [Schulman et al.](https://arxiv.org/abs/1707.06347); [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44) |
| Multi-agent coordination and fairness | Mesbah et al. survey actor-critic traffic-signal control across 2015-2025 and discuss multi-agent scalability and fairness caveats. | The connected corridor is a wiring/progression scenario, not a reproduced multi-agent result. | [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44) |

## Implemented methods in this repository

| Method | Status | Repository evidence | Evidence boundary | Source |
| --- | --- | --- | --- | --- |
| Fixed six-phase baseline | Clean core | `scripts/run_baseline.py`; static program from `sumo/isolated/` | Matched 900 s, seed 1 isolated run, plus the matched two-junction baseline at `results/evaluation/baseline/two-intersections/seed-1` | [SUMO](https://sumo.dlr.de/docs/); [FHWA](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm) |
| Webster fixed-time | Clean core | `src/controllers/webster.py`, `scripts/run_webster.py` | Demand-derived plan installed once; matched isolated comparison | [Webster](https://www.sinaldetransito.com.br/artigos/traffic_signals_webster.pdf) |
| Gap-out actuated | Clean core, two junctions | `src/controllers/gapout.py`, `scripts/run_gapout.py`, `configs/two_intersections.yaml` | Per-junction comparison against its own two-junction baseline; min/extension/max timing from config | [FHWA](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm); [TraCI](https://sumo.dlr.de/docs/TraCI.html) |
| A2C scaffold | Heuristic demo; learned path available | `src/controllers/a2c_agent.py`, `scripts/run_a2c.py` | No trained `.pt` file in the repo; with `model=null` it uses the expired-extension heuristic | [Sutton & Barto](https://incompleteideas.net/book/the-book-2nd.html); [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44) |
| PPO scaffold | Heuristic demo; learned path available | `src/controllers/ppo_agent.py`, `scripts/run_ppo.py` | No trained `.pt` file in the repo; heuristic fallback matches A2C numerically | [Schulman et al.](https://arxiv.org/abs/1707.06347); [Sutton & Barto](https://incompleteideas.net/book/the-book-2nd.html) |
| A3C | Stub, not implemented | `scripts/run_a3c.py` | Script prints the explanation and exits with code 1 | [Mnih et al.](https://proceedings.mlr.press/v48/mniha16.html) |
| QCF-ESW with adaptive weights | Planned, not runnable | Registry and page entry only | No controller module, training script, model, or result artifact exists | [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44); [Sutton & Barto](https://incompleteideas.net/book/the-book-2nd.html) |
| Single-lane and connected-corridor scenarios | Wiring / progression checks | `configs/single_lane.yaml`, `configs/connected_corridor.yaml`, `sumo/single_lane/`, `sumo/connected_corridor/`, `scripts/run_scenario.py`, `app_pages/scenarios.py` | Artifacts under `results/scenarios/{single_lane,connected_corridor}/`; never used as matched controller evidence | [SUMO](https://sumo.dlr.de/docs/) |

## Boundary rule

A surveyed method is not promoted to an implemented result by a dashboard label. It is promoted only when a controller module, a runnable script, and a saved artifact exist. A2C/PPO currently have the first two but no trained model artifact, so they remain heuristic demos. QCF-ESW has none of the three and remains planned.
