# Metric selection

The **Metric choice** page (`app_pages/metrics.py`) mirrors this note. Metric semantics are owned once by `src/evaluation/metrics.py`; display conversions live in `app_core/results.py`. Units follow the installed SUMO 1.28.0 TraCI docstrings: [SUMO documentation](https://sumo.dlr.de/docs/), [TraCI documentation](https://sumo.dlr.de/docs/TraCI.html), and [FHWA chapter 5](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm).

## Observation boundary

| Scope | Fields | Code path | Consequence |
| --- | --- | --- | --- |
| Incoming lanes of each junction | Waiting increment, halt count, vehicles present, and CO2/fuel/CO/NOx rates and masses | `incoming_lanes` from the YAML; one `EpisodeMetrics` per junction | Congestion and emissions describe the approach to the stop line, not the whole network. |
| Whole network | Arrived, departed and unfinished vehicles in the `ALL` summary | `observe_vehicles(vehicle_ids)` in `src/evaluation/runner.py` | A trip is counted from first appearance until removal, including travel outside the junction. |
| Multi-junction `ALL` CSV row | Per-step waiting, emissions, halt count and present count | Sums of the per-junction rows | These fields are additive across junctions. |
| Multi-junction junction summaries | Arrived / departed | `observe_vehicles(observed_ids)` on incoming-lane IDs | Junction counts are not additive to the `ALL` network counts. |

**Important caveat:** every per-step `ALL` field is a junction sum, but the `ALL` arrival/departure counts use whole-network vehicle IDs and do not reconcile with the sum of junction arrival/departure rows. Do not "check" `ALL` by adding junction counts. Use `ALL` for network-wide waiting/emissions totals and the `junctions` block for per-junction comparison.

## Kept metrics

| Metric | Unit | Role | Why kept |
| --- | --- | --- | --- |
| `waiting_total_s` | s | Primary congestion measure | Sum of `waiting_increment_s`; halted incoming vehicles multiplied by step length. |
| `mean_waiting_s_per_arrival` | s/veh | Demand-normalized companion | Prevents a lower total caused by fewer arrivals from looking like an improvement. |
| `co2_total_mg` | mg (shown as kg in comparison charts) | Environmental primary | Integrated from lane CO2 rate over the step; one headline environmental measure. |
| `fuel_total_mg` | mg (shown as kg in comparison charts) | Environmental support | Same integration path as CO2; kept as a cross-check, not a second headline. |
| `mean_halting_vehicles` | veh | Queue proxy | Shows stop-and-go state without claiming a geometric queue length. |
| `arrived_vehicles`, `departed_vehicles`, `unfinished_vehicles` | veh | Throughput context | Needed to interpret waiting per arrival and to expose traffic left at episode end. |

## Dropped, demoted or grouped metrics

| Metric / group | Decision | Reason |
| --- | --- | --- |
| Agent reward | Dropped from comparison | The training objective is internal to A2C/PPO and its scale is not comparable across controllers. **Compare matched configurations, not raw rewards.** |
| `vehicle.getWaitingTime` | Not used | SUMO resets it whenever a vehicle moves, so its step difference is not the waiting gained in that step. |
| Mean speed / travel time / time loss | Not recorded | No artifact exports them; adding them would change the evaluation boundary. |
| CO and NOx | Supporting only | Correlated with the CO2/fuel group; retained in artifacts but omitted from headline charts. |
| Per-step emission rates | Demoted | TraCI returns mg/s; `steps.csv` stores integrated per-step masses in mg after multiplication by step length. |
| GUI wall-clock time | Dropped | Visualisation delay is a demo setting, not controller performance. |
| Geometric queue length | Not collected | `mean_halting_vehicles` is a proxy, not a length in metres. |
| Scenario run metrics | Excluded from core comparison | Single-lane and connected-corridor artifacts under `results/scenarios/` are wiring/progression checks, not controller-performance evidence. |

Grouping rule: keep one congestion pair (total plus per-arrival waiting), one environmental pair (CO2 plus fuel), one queue proxy, and throughput context. Overlapping quantities stay in raw artifacts where useful but do not multiply the headline comparison.

## Units and conversions

| Quantity | Raw source | Conversion | Stored / displayed |
| --- | --- | --- | --- |
| Waiting | `speed <= 0.1 m/s` count × `step_length_s` | Already in seconds | `waiting_increment_s` per step; summed as `waiting_total_s` |
| Emissions / fuel | Lane rate in mg/s | Rate × `step_length_s` | `co2_mg`, `fuel_mg`, `co_mg`, `nox_mg` per step; summed as `*_total_mg` |
| Kilogram display | `*_total_mg` | `app_core/results.py::_kilograms` divides by `1_000_000` | `CO2 (kg)` and `Fuel (kg)` in comparison tables and charts |
| Per-arrival waiting | `waiting_total_s / arrived_vehicles` | None | `mean_waiting_s_per_arrival`; zero when there are no arrivals |

## Comparison rules

Only headless 900 s seed-1 runs with current input hashes, complete provenance and the same observation boundary are compared. Isolated runs form one comparison group; two-junction runs form another and are read per junction against the matched two-junction baseline at `results/evaluation/baseline/two-intersections/seed-1`. GUI demos, A2C/PPO heuristic demos, and scenario runs are shown separately. With one seed and one demand profile there is no confidence interval or significance claim.

Peak-period language is a scenario descriptor, not a universal definition: the matched run is a fixed 900 s demand window. Call it a peak period only when the demand profile says so.
