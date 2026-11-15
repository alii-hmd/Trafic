# Architecture

How the week 1 code is organized, from the intersection definition to the exported metrics. One reading of this note should be enough to change a component without reading the whole repository.

## Layers

| Layer | Location | Responsibility |
| --- | --- | --- |
| Intersection definition | `sumo/isolated/intersection.nod.xml`, `.edg.xml`, `.tll.xml` | nodes, lanes, connections and the signal program as declarative sources |
| Network build | `sumo/isolated/build_network.py` | runs netconvert, then removes the timestamped header so rebuilds are byte identical |
| Generated network | `sumo/isolated/intersection.net.xml` | the file SUMO loads, never edited by hand |
| Demand | `sumo/isolated/routes.rou.xml`, `intersection.sumocfg` | vehicle types, flows, episode length and step length |
| Contract | `configs/intersection.yaml` | network facts, phase groups, controller settings, phase indices, legal transitions, safety bounds, observed lanes |
| Runtime resolution | `src/sumo_env.py` | finds SUMO, prefers the `eclipse-sumo` wheel, exposes binaries and tools |
| Episode boundary | `src/evaluation/runner.py` | drives TraCI, samples one step, writes telemetry and provenance |
| Metric semantics | `src/evaluation/metrics.py` | increments, totals, counts and unit conversion, only here |
| Controller | `src/controllers/webster.py` | pure fixed-time plan computation |
| Signal integration | `src/env/tls.py` | maps a plan to phase durations, installs it through TraCI |
| Entry points | `scripts/` | command line wrappers that read configuration and call the layers above |
| Outputs | `results/` | per-step CSV, summary JSON, reports and traces |
| Reserved | `src/rewards/` | reward weighting, week 3 |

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
```

1. `build_network.py` compiles the three XML sources into `intersection.net.xml`.
2. `run_baseline.py` reads `configs/intersection.yaml`, collects the eight incoming lane identifiers and calls `run_episode`.
3. `run_webster.py` instead aggregates demand per arm, computes a Webster plan and installs it before the first step.
4. `run_episode` starts the resolved `sumo` binary, applies the optional `on_start` hook, then steps until the sumocfg end time.
5. Each step, `EpisodeMetrics` receives rates and counts, and converts them into per-step records.
6. After the loop, the runner writes `steps.csv` and `summary.json`, including file hashes and the SUMO version.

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

Run with `python -m pytest`. The suite covers pure logic only. The SUMO checks are the scripts above, because they need the simulator and the network.

## Extension points

| Change | Where |
| --- | --- |
| new controller | add a pure module in `src/controllers`, test it, then wire it in `src/env` |
| new observation or action | `src/env`, using lane and phase indices from the YAML |
| new reward term | `src/rewards`, then pass weights from a configuration file |
| new metric | `StepMetrics`, `add_step`, `summary`, `CSV_FIELDS`, the schema note and a test |
| new scenario | new routes and sumocfg, with lanes declared in a scenario configuration |
| aggregation and plots | `src/evaluation`, reading `summary.json` and `steps.csv` |

## Known gaps

- Webster is applied as a static plan. Adaptive control and the MDP arrive in weeks 2 and 3.
- `src/rewards` is empty until week 3.
- One seed and one demand level exist, so no uncertainty statement is possible yet.
- Queue is the halted vehicle count. A geometric queue measure arrives with the observation space.
- Travel time and time loss per trip are not collected until tripinfo is added.
