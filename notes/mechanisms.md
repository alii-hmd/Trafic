# Mechanisms

Decision rules below are read from the code, not inferred from the literature. Sources are limited to [Webster 1958](https://www.sinaldetransito.com.br/artigos/traffic_signals_webster.pdf), [SUMO 1.28.0](https://sumo.dlr.de/docs/), [TraCI 1.28.0](https://sumo.dlr.de/docs/TraCI.html), [Mesbah et al. 2026](https://doi.org/10.1007/978-3-032-28094-7_44), [Sutton & Barto 2018](https://incompleteideas.net/book/the-book-2nd.html), [Mnih et al. 2016](https://proceedings.mlr.press/v48/mniha16.html), [Schulman et al. 2017](https://arxiv.org/abs/1707.06347), and [FHWA 2008 ch. 5](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm).

## Webster fixed-time

`src/controllers/webster.py` is pure: flow mapping in, `WebsterPlan` out. With `y_i = q_i / s_i` and `Y = sum(y_i)`:

```text
C0 = (1.5 L + 5) / (1 - Y)
g_i = (y_i / Y) (C - L)
```

`C` is the clipped cycle and `C - L` is the available green. The installed program is static; the network file is not modified.

| Condition | Fallback in code |
| --- | --- |
| `Y >= 1` (demand at or above capacity) | Use `fallback_cycle_s` and an equal green split; reason: demand is at or above capacity. |
| `Y = 0` (zero demand) | Equal green split; cycle is raised if needed to host minimum green on every approach. |
| Computed `C0` outside `[min_cycle_s, max_cycle_s]` | Clip to the configured bounds. |
| `C < L + n * min_green_s` | Raise to that floor, then clip again; reason: cycle raised to fit minimum green on every approach. |
| Any `g_i < min_green_s` | Raise it to minimum green, then remove the excess proportionally from slack above the minimum. |
| Bounds cannot host minimum green on every approach | Configuration error; not a runtime adaptation. |

The isolated contract uses `s = 1800 veh/h`, `L = 12 s`, bounds `40-120 s`, fallback `90 s`, and minimum green `7 s` (`configs/intersection.yaml`). Only the cycle and split rules are used; the delay formula is not.

## Gap-out actuated

`src/controllers/gapout.py` uses one state machine per traffic light. Let `e` be elapsed green and `r` the remaining passage-gap extension. The order in `gap_out_decision` is:

| Step | Condition | Decision |
| --- | --- | --- |
| 1 | `e < min_green` | Keep green (hard floor). |
| 2 | `e >= max_green` | Max out. |
| 3 | `r <= 0` | Gap out. |
| 4 | otherwise | Keep green. |

A served actuation resets `r` to `unit_extension_s`; otherwise `r -= step_length_s` each step. `crossed_arms` counts a vehicle only when its previous lane was an incoming lane and its current lane is no longer an incoming lane of that junction; a lane change inside the incoming edge is not an actuation. `install` puts a static program with green phases of `max_green_s` in place, so SUMO cannot end green early. The controller only calls `setPhase` on a gap out or max out, always to the successor in `legal_transitions`; yellow and all-red keep their configured timers.

## A2C / PPO learned scaffolds

Both scripts use the same four-feature state: clipped stopped-vehicle counts for NS and EW (`q/20`, capped at `2`), normalized elapsed green after minimum, and remaining extension divided by unit extension. Action `0` keeps green; action `1` ends green through the legal successor.

The active reward in both `scripts/run_a2c.py` and `scripts/run_ppo.py` is:

```text
r = -waiting_inc - 0.000001 * co2 - 0.0000001 * fuel
```

`waiting_inc` is the halted-vehicle waiting increment in seconds; `co2` and `fuel` are summed incoming-lane TraCI rates in mg/s. In `scripts/run_a2c.py` the **first** reward assignment is dead: it computes `-(waiting_inc + 0.001 * co2 * step_length_s * 0.0 + 0.00001 * fuel * step_length_s)` and is immediately overwritten. The **second** assignment above is the active reward. Do not quote the dead expression as the training objective.

| Branch | End-green rule |
| --- | --- |
| A2C learned (`agent is not None`) | Minimum green and maximum green still guard. Inside the guarded window, the final assignment makes `should_end` true whenever `action == 1 and elapsed >= min_green_s`. The extension term from the preceding line is overwritten, so the learned A2C branch can end green after minimum green **while the extension is still live**. |
| PPO learned (`agent is not None`) | Ends when `action == 1 and elapsed >= min_green_s`, with the same min/max guards. |
| Heuristic fallback (no loaded model) | Ends only when `ext_remaining <= 0`, i.e. the extension has expired, after minimum green and before maximum green. |

With no trained `.pt` file, both A2C and PPO load `model=null` and use the same expired-extension heuristic; their demo metrics are therefore numerically identical. These are scaffolds, not learned results. The actor-critic definitions are from [Sutton & Barto](https://incompleteideas.net/book/the-book-2nd.html) and [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44); the PPO clipped update is from [Schulman et al.](https://arxiv.org/abs/1707.06347).

## A3C and QCF-ESW

| Method | State |
| --- | --- |
| A3C | `scripts/run_a3c.py` is a stub: it prints why true parallel workers with shared-model updates are absent and exits with code 1. [Mnih et al.](https://proceedings.mlr.press/v48/mniha16.html) defines the absent algorithm. |
| QCF-ESW | Planned only. The registry and page describe a queue-focused critic with entropy-based adaptive weights, but there is no controller module, training script, model, or artifact. |

## Runtime table

| Setting | Value | Ground truth |
| --- | --- | --- |
| SUMO | 1.28.0 | `requirements.txt` pins `eclipse-sumo==1.28.0`; runner provenance records `sumo_version` |
| Python | 3.12.7 | Reported by `app_pages/sources.py` at render time |
| Streamlit | 1.68.0 | `requirements-dev.txt` pin |
| Headless matched protocol | seed 1, 900 s, step length 1 s | `sumo/*/*.sumocfg`, `src/evaluation/runner.py`, `app_core/results.py` provenance checks |
| Matched two-junction baseline | `results/evaluation/baseline/two-intersections/seed-1` | `app_core/paths.py::MATCHED_CORE` |
| GUI demos | 300 s, delay 50 ms per step | `app_core/commands.py::build_gui_command`, `app_core/method_ui.py` controls |
| GUI launch model | Detached OS process; dashboard shows PID and log path under `results/gui-logs/` | `app_core/process.py::launch_detached` and `log_path_for` |
| Scenario runs | `results/scenarios/single_lane/`, `results/scenarios/connected_corridor/` | `configs/single_lane.yaml`, `configs/connected_corridor.yaml`, `app_pages/scenarios.py` |

GUI runs are visualisation demos; their wall-clock time is not a controller metric. Scenario runs are wiring/progression checks and are isolated from matched comparisons.
