# Architecture

How the code is organized, from the intersection definition and scenario layer to the exported metrics and dashboard. One reading of this note should be enough to change a component without reading the whole repository.

## Layers

| Layer | Location | Responsibility |
| --- | --- | --- |
| Intersection definition | `sumo/isolated/intersection.nod.xml`, `.edg.xml`, `.tll.xml` | nodes, lanes, connections and the signal program as declarative sources |
| Network build | `sumo/isolated/build_network.py` | runs netconvert, then removes the timestamped header so rebuilds are byte identical |
| Generated network | `sumo/isolated/intersection.net.xml` | the file SUMO loads, never edited by hand |
| Demand | `sumo/isolated/routes.rou.xml`, `intersection.sumocfg` | vehicle types, flows, episode length and step length |
| Contract | `configs/intersection.yaml` | network facts, phase groups, controller settings, phase indices, legal transitions, safety bounds, observed lanes |
| Multi-intersection sources | `sumo/multi/two_intersections.nod.xml`, `.edg.xml`, `.tll.xml` | two independent junctions, each with its own signal program |
| Multi-intersection network | `sumo/multi/two_intersections.net.xml`, `routes.rou.xml`, `two_intersections.sumocfg` | generated network and identical demand per junction |
| Multi-intersection contract | `configs/two_intersections.yaml` | per-junction lanes and tls ids, shared signal facts, gap-out timing |
| Matched two-junction baseline | `results/evaluation/baseline/two-intersections/seed-1` | fixed-program reference for the two-junction gap-out comparison |
| Sanity-check scenario | `sumo/single_lane/`, `configs/single_lane.yaml` | one-lane junction used to verify runner/controller wiring, not matched evidence |
| Connected-corridor scenario | `sumo/connected_corridor/` (`.nod.xml`, `.edg.xml`, `.tll.xml`, `routes.rou.xml`, `sumocfg`, `build_network.py`), `configs/connected_corridor.yaml` | two signalised junctions joined by a shared arterial node; `j2_center` has a 47 s offset for progression checks |
| Scenario entry points | `scripts/run_scenario.py`, `scripts/run_scenario_gui.py`, `app_pages/scenarios.py` | run and display single-lane and corridor wiring/progression checks |
| Runtime resolution | `src/sumo_env.py` | finds SUMO, prefers the `eclipse-sumo` wheel, exposes binaries and tools |
| Episode boundary | `src/evaluation/runner.py` | drives TraCI, samples one step, writes telemetry and provenance |
| Metric semantics | `src/evaluation/metrics.py` | increments, totals, counts and unit conversion, only here |
| Controller | `src/controllers/webster.py` | pure fixed-time plan computation |
| Actuated controller | `src/controllers/gapout.py` | passage-gap state machine over TraCI, per traffic light |
| Learned scaffolds | `src/controllers/a2c_agent.py`, `src/controllers/ppo_agent.py`, `scripts/run_a2c.py`, `scripts/run_ppo.py` | synchronous actor-critic and clipped-PPO models with TraCI loops; heuristic fallback without a trained model |
| Signal integration | `src/env/tls.py` | maps a plan to phase durations, installs it through TraCI |
| Dashboard | `dashboard_web.py`, `app_pages/`, `app_core/`, `.streamlit/config.toml` | routed evidence UI, source map, provenance checks and detached GUI launches |
| Entry points | `scripts/` | command line wrappers that read configuration and call the layers above |
| Outputs | `results/` | per-step CSV, summary JSON, reports, scenario artifacts and traces |
| Reserved | `src/rewards/` | no module yet; reward weights currently live inside the A2C/PPO scripts, and QCF-ESW is planned |

## Data flow

```text
*.nod.xml ─┐
*.edg.xml ─┼─ netconvert ─> intersection.net.xml ─┐
*.tll.xml ─┘                                       │
                                                   ├─ TraCI ─> runner.py ─> metrics.py
routes.rou.xml ────────────────────────────────────┤              │
intersection.sumocfg ──────────────────────────────┘              ├─> steps.csv
                                                                  └─> summary.json
configs/intersection.yaml ─> run_baseline.py ─> incoming lanes ─┘
                          └> run_webster.py ─> webster.py ─> tls.py ─> on_start hook

configs/two_intersections.yaml ─> run_gapout.py ─> gapout.py ─> runner.py (junctions + on_step)
                               └> baseline/two-intersections/seed-1 ─> comparison.py / statistics.py
                                  (matched fixed-program reference)

configs/single_lane.yaml ───────┐
sumo/single_lane/* ─────────────┼─> run_scenario.py ─> results/scenarios/single_lane/
configs/connected_corridor.yaml ┤                     (steps.csv + summary.json)
sumo/connected_corridor/* ──────┴─> run_scenario_gui.py / app_pages/scenarios.py
                                   └> results/scenarios/connected_corridor/
                                      (wiring / progression check only)
```

1. `build_network.py` compiles the three XML sources into `intersection.net.xml`.
2. `run_baseline.py` reads `configs/intersection.yaml`, collects the eight incoming lane identifiers and calls `run_episode`.
3. `run_webster.py` instead aggregates demand per arm, computes a Webster plan and installs it before the first step.
4. `run_episode` starts the resolved `sumo` binary, applies the optional `on_start` hook, then steps until the sumocfg end time.
5. Each step, `EpisodeMetrics` receives rates and counts, and converts them into per-step records.
6. After the loop, the runner writes `steps.csv` and `summary.json`, including file hashes and the SUMO version.
7. With `junctions` supplied, the runner keeps one `EpisodeMetrics` per traffic light, writes a `junction` column plus an `ALL` row per step, and adds a per-junction block to the summary. `on_step` hooks run after each `simulationStep`, which is how the gap-out controller drives the signal.

## Scenario layer and artifact flow

| Scenario | Contract and SUMO sources | Entry point | Artifacts | Evidence tier |
| --- | --- | --- | --- | --- |
| Single lane | `configs/single_lane.yaml`, `sumo/single_lane/` | `scripts/run_scenario.py`, `scripts/run_scenario_gui.py` | `results/scenarios/single_lane/steps.csv`, `summary.json` | Wiring check only |
| Connected corridor | `configs/connected_corridor.yaml`, `sumo/connected_corridor/` (`nod/edg/tll` XML, `routes.rou.xml`, `sumocfg`, `build_network.py`) | `scripts/run_scenario.py`, `scripts/run_scenario_gui.py`, `app_pages/scenarios.py` | `results/scenarios/connected_corridor/steps.csv`, `summary.json` | Progression check only |

The corridor shares one arterial node: `j1_east_out` joins `j2_west_in`, and `j2_west_out` joins `j1_east_in`, so through trips cross both signals. The static baseline program gives `j2_center` a 47 s offset; controllers that reinstall a program override that offset and must say so in their metadata. These artifacts verify that scenario wiring and progression run end to end. They are **not** matched controller comparisons and do not prove performance.

The matched two-junction fixed baseline at `results/evaluation/baseline/two-intersections/seed-1` is the reference for the two-junction gap-out run. The dashboard reads it through `app_core/paths.py::MATCHED_CORE` in `app_pages/comparison.py` and `app_pages/statistics.py`.

## Intersection

| Property | Value |
| --- | --- |
| Junction | `center`, type `traffic_light` |
| Boundary nodes | `north`, `east`, `south`, `west`, 150 m from the center |
| Lanes per arm | 2 |
| Incoming lanes | 8, `north_in_0` to `west_in_1` |
| Outgoing edges | 4, two lanes each |
| Incoming lane length | 139.60 m |
| Lane speed | 13.89 m/s |
| Vehicle type | passenger, 4.5 m, 2.5 m gap |
| Turnarounds | disabled |

netconvert generates internal lanes and connections. The connection layout fixes the link index order used by every phase state string.

## Signal

Program `thesis` on traffic light `center`, fixed cycle of 94 s.

| Index | Name | Duration | Min | Max |
| --- | --- | --- | --- | --- |
| 0 | NS_GREEN | 42 | 7 | 60 |
| 1 | NS_YELLOW | 3 | 3 | 3 |
| 2 | ALL_RED_NS_EW | 2 | 2 | 2 |
| 3 | EW_GREEN | 42 | 7 | 60 |
| 4 | EW_YELLOW | 3 | 3 | 3 |
| 5 | ALL_RED_EW_NS | 2 | 2 | 2 |

Each state string has 16 characters, one per link index. Indices are grouped by arm: north 0 to 3, east 4 to 7, south 8 to 11, west 12 to 15. Legal transitions follow the cycle 0 to 1 to 2 to 3 to 4 to 5 to 0. Every green change therefore passes through yellow and all red. Permissive left turns are links 3, 11 and 15. The safety bounds in `configs/intersection.yaml` are the source for the phase safety wrapper added in week 2.

## Demand

Twelve flows, one through, one left and one right per arm. Each arm carries 300 veh/h: 150 through, 75 left and 75 right. The episode runs from 0 to 900 s with a 1 s step, seed 1, and teleporting disabled so congestion is visible instead of removed.

## Contract file

`configs/intersection.yaml` is the only place where network and signal facts are written twice. It records:

- file paths and junction name
- lanes per arm, lane length, lane speed, vehicle dimensions
- incoming lanes per arm and outgoing edges per arm
- traffic light id, program id and cycle
- phase indices, names, states and duration bounds
- phase groups, mapping each pair of opposing arms to a green phase
- Webster settings: lost time, saturation flow, cycle bounds, fallback cycle, minimum green
- legal transitions, safety bounds, link index order and permissive links

Code reads this file instead of repeating those values. The generated network and the YAML are checked against each other whenever either changes.

## Runtime components

### `src/sumo_env.py`

- imports the `eclipse-sumo` wheel and uses its `SUMO_HOME`
- falls back to `SUMO_HOME` or the system path when the wheel is absent
- exports `SUMO_HOME` for child processes
- prepends the wheel `tools` directory to `sys.path`
- resolves binaries and adds `.exe` on Windows
- returns the first line of `--version` for provenance

### `src/evaluation/runner.py`

- starts headless SUMO with the resolved binary, the sumocfg and the seed
- loops while simulation time is below the configured end time
- selects vehicles whose current lane is one of the incoming lanes
- samples speed per observed vehicle and emission rates per incoming lane
- passes increments to `EpisodeMetrics`, never cumulative values
- closes TraCI in a `finally` block
- writes a fixed CSV schema and a summary with seed, version and SHA-256 hashes

Arrival and departure accounting uses the full vehicle list. Emissions, waiting and presence use the incoming lanes.

### `src/evaluation/metrics.py`

- `StepMetrics` is a frozen record of one step
- `halted_waiting_increment` counts vehicles at or below 0.1 m/s and returns count times step length
- `EpisodeMetrics.add_step` integrates rates into masses and stores the record
- `observe_vehicles` updates arrived, departed and unfinished sets
- `summary` returns the episode totals and means
- `rows` returns records ready for CSV writing

Waiting is accumulated from the halt condition because `getWaitingTime` resets whenever a vehicle moves. Units are taken from the installed SUMO docstrings: emissions and fuel in mg/s, speed in m/s. This module is the only place where a rate becomes a mass or an increment becomes a total.

### `src/controllers/webster.py`

- `WebsterConfig` is frozen and validates its bounds on construction
- `WebsterPlan` carries cycle, green split, flow ratios and fallback reason
- `compute_plan` is pure: flow mapping in, plan out, no TraCI
- cycle uses `C0 = (1.5 L + 5) / (1 - Y)`, clipped to the configured bounds
- green is split by flow ratio, then raised to minimum green and rebalanced from slack
- saturation, zero demand and bound conflicts produce explicit fallbacks

### `src/env/tls.py`

- `critical_group_flows` takes the larger arm flow of each phase group
- `build_program` replaces the green phase durations with the plan greens
- `apply_program` builds a static TraCI program and switches to it before the first step

`scripts/run_webster.py` joins the three layers: it reads demand from the route file, computes the plan, and passes `apply_program` to the runner through an `on_start` hook. The fixed program in the network file remains the baseline. The plan is installed at runtime, so the network file is not modified.

### `src/controllers/gapout.py`

- `GapOutConfig` holds minimum green, passage-gap extension, maximum green and step length, validated at construction
- `gap_out_decision` is pure: minimum green is a floor, maximum green is a max out, an expired extension is a gap out
- `crossed_arms` counts vehicles leaving an incoming lane, ignoring lane changes inside the edge
- `GapOutController.install` installs a static program whose green phases last for the maximum green, so SUMO does not end a green before the controller decides
- `GapOutController.on_step` resets the extension countdown on each actuation on a served arm, then calls `setPhase` to enter the legal successor (yellow), leaving yellow and all-red to SUMO timers
- one controller instance per traffic light, so two independent junctions keep independent timers and counters

`scripts/run_gapout.py` reads `configs/two_intersections.yaml`, builds one controller per tls id, installs them in `on_start`, updates them in `on_step`, and passes the per-junction lane map to the runner. Summary metadata includes gap-out, max-out and extension counts per junction.

### Learned scaffolds

`src/controllers/a2c_agent.py` and `src/controllers/ppo_agent.py` hold small actor and critic MLPs; `scripts/run_a2c.py` and `scripts/run_ppo.py` own the TraCI loop, the four-feature state, the keep/end-green action and the reward. The scripts can train and save a model, but no trained `.pt` file exists in the repository. With `model=null` both fall back to the expired-extension gap-out heuristic and are shown as heuristic demos, not learned results. A3C remains a stub and QCF-ESW remains planned; see `notes/mechanisms.md` for the exact decision rules.

## Scripts

| Script | Purpose | Output |
| --- | --- | --- |
| `check_sumo.py` | verify wheel, binaries, modules and required files | JSON report and exit status |
| `build_network.py` | compile the network sources | `intersection.net.xml` |
| `demo_traci.py` | 100 step headless TraCI session | JSON report in the log |
| `demo_traci_gui.py` | GUI session with configurable size and delay | JSON report in the log |
| `demo_traci_gui_slow.py` | slow session in a 720 by 480 window | JSON report in the log |
| `demo_traci_gui_large.py` | 600 step session in a 1600 by 900 window | JSON report in the log |
| `trace_signal_program.py` | compare observed phase order and durations with the YAML | trace CSV and match flags |
| `run_baseline.py` | one fixed-program episode | `steps.csv`, `summary.json` |
| `run_webster.py` | compute the Webster plan, install it, run the episode | `steps.csv`, `summary.json` |
| `run_webster_gui.py` | install the Webster plan and run a visible GUI episode | `steps.csv`, `summary.json` |
| `sumo/multi/build_network.py` | compile the two-intersection network sources | `two_intersections.net.xml` |
| `run_gapout.py` | run two junctions under Python gap-out control | per-junction `steps.csv`, `summary.json` |
| `run_gapout_gui.py` | watch the same controller in `sumo-gui` | per-junction `steps.csv`, `summary.json` |
| `run_a2c.py` | A2C scaffold: train or evaluate with an optional `.pt` model | isolated `steps.csv`, `summary.json` |
| `run_a2c_gui.py` | watch the A2C scaffold in `sumo-gui` | isolated `steps.csv`, `summary.json` |
| `run_ppo.py` | PPO scaffold with clipped update and optional `.pt` model | isolated `steps.csv`, `summary.json` |
| `run_ppo_gui.py` | watch the PPO scaffold in `sumo-gui` | isolated `steps.csv`, `summary.json` |
| `run_scenario.py` | run a single-lane or connected-corridor wiring check | `results/scenarios/<scenario>/steps.csv`, `summary.json` |
| `run_scenario_gui.py` | watch a scenario progression in `sumo-gui` | scenario artifacts and GUI log |

## Coding rules

- Type hints on every public function, with `from __future__ import annotations`.
- Frozen dataclasses for configuration and step records.
- Validation at construction time, with the invalid field named in the error.
- Units in identifiers: `_s`, `_m`, `_m_s`, `_mg`, `_mg_s`, `_veh_h`.
- One owner per concept: units in metrics, network facts in YAML, provenance in runner.
- Parsing happens at entry points. Library modules take plain arguments.
- Paths derive from `__file__`, never from the current directory.
- Generated files must be reproducible. The netconvert header is removed for this reason.
- TraCI sessions close in `finally`.
- A result is reported only when its artifact exists on disk.

## Tests

| File | Tests | Scope |
| --- | --- | --- |
| `tests/test_webster.py` | 8 | numeric example, saturation, zero demand, skewed demand, exact fill, invalid input, invalid bounds |
| `tests/test_metrics.py` | 7 | rate integration, negative costs, halt threshold, step scaling, arrivals and departures, means |
| `tests/test_tls.py` | 4 | critical group flow, missing arm, green substitution, missing group |
| `tests/test_gapout.py` | 11 | timing bounds, gap-out decision, actuation counting, phase mapping |
| `tests/test_app_core.py` | dashboard helpers | command building, detached launch model, result loading and source-map support |

Run with `python -m pytest`. The original suite covers pure logic; `tests/test_app_core.py` covers dashboard helpers. SUMO checks are the scripts above, because they need the simulator and the network.

## Extension points

| Change | Where |
| --- | --- |
| new controller | add a pure module in `src/controllers`, test it, then wire it in `src/env` |
| new observation or action | `src/env`, using lane and phase indices from the YAML |
| new reward term | `src/rewards`, then pass weights from a configuration file |
| new metric | `StepMetrics`, `add_step`, `summary`, `CSV_FIELDS`, the schema note and a test |
| new scenario | new routes and sumocfg, with lanes declared in a scenario configuration; follow `sumo/connected_corridor/` and keep artifacts under `results/scenarios/` |
| aggregation and plots | `src/evaluation`, reading `summary.json` and `steps.csv` |

## Known gaps and current status

| Item | Status |
| --- | --- |
| Webster / gap-out | Webster is a static plan; gap-out reacts to actuations but does not learn. Both are clean-core methods with matched artifacts. |
| A2C / PPO / MDP | Synchronous scaffolds now exist (`src/controllers/a2c_agent.py`, `ppo_agent.py`, `scripts/run_a2c.py`, `run_ppo.py`) with a four-feature state, keep/end-green action and shared reward. With no trained `.pt` file they run the gap-out heuristic; they are not learned results. |
| A3C | Stub only: no parallel SUMO workers or shared-model updates. |
| QCF-ESW | Planned only: no controller module, training script, model or artifact. |
| Connected corridor | Implemented as a scenario layer (`sumo/connected_corridor/`, `configs/connected_corridor.yaml`, `scripts/run_scenario.py`, `app_pages/scenarios.py`) with a shared arterial and a 47 s offset. Artifacts under `results/scenarios/connected_corridor/` are wiring/progression checks, not matched performance evidence. |
| Matched two-junction baseline | `results/evaluation/baseline/two-intersections/seed-1` is the matched fixed reference for per-junction gap-out comparison; the two core junctions remain independent. |
| Rewards | `src/rewards/` is still empty. Reward weights live inside the A2C/PPO scripts, and raw rewards are never used to rank controllers. |
| Uncertainty | One seed and one demand level exist, so no confidence interval or significance statement is made. |
| Queue | Queue is the halted-vehicle count proxy; no geometric queue length is collected. |
| Trip metrics | Travel time and time loss per trip are not collected until tripinfo is added. |
