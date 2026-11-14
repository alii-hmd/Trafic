# Metric semantics

All metric code lives in src/evaluation/metrics.py. This note fixes the meaning of each quantity before any result is produced.

## Verified units

Checked against the docstrings of the installed SUMO 1.28.0 TraCI modules, not against an assumption.

| Call | Unit | Source |
| --- | --- | --- |
| lane.getCO2Emission | mg/s | traci/_lane.py, returns CO2 emission in mg/s for the last time step |
| lane.getCOEmission | mg/s | traci/_lane.py |
| lane.getNOxEmission | mg/s | traci/_lane.py |
| lane.getFuelConsumption | mg/s | traci/_lane.py |
| vehicle.getSpeed | m/s | traci/_vehicle.py |
| vehicle.getWaitingTime | s | cumulative only until the vehicle moves again |

The fuel call returns mg/s, not ml/s. The baseline run confirms the value against the emission model: total CO2 divided by total fuel is 3.085 mg per mg, in the range expected for diesel and petrol combustion. A value in ml/s would have produced a three orders of magnitude error.

## Waiting time

SUMO resets vehicle.getWaitingTime to zero every time a vehicle moves, so the difference between two steps is not the waiting time gained during the step. It cannot be integrated.

This project accumulates waiting directly:

    waiting_increment(t) = sum over vehicles with speed(t) <= 0.1 m/s of step_length

A vehicle contributes one step of waiting while its speed stays at or below the halt threshold. The observation boundary is the set of incoming lanes listed in configs/intersection.yaml, so waiting is counted from the moment a vehicle enters an incoming lane until it leaves the observed area.

Consequence: this quantity is close to, but not identical to, the waiting time that SUMO writes to tripinfo. Both are reported so the difference stays visible.

## Definitions

| Metric | Definition | Unit |
| --- | --- | --- |
| waiting_increment_s | halted incoming vehicles multiplied by the step length | s |
| waiting_total_s | sum of waiting_increment_s over the episode | s |
| mean_waiting_s_per_arrival | waiting_total_s divided by arrived vehicles | s/veh |
| co2_mg, co_mg, nox_mg, fuel_mg | lane rate summed over incoming lanes, multiplied by the step length | mg |
| mean_halting_vehicles | mean of halted incoming vehicles per step | veh |
| mean_vehicles_present | mean of vehicles on incoming lanes per step | veh |
| arrived_vehicles | vehicles first seen on an incoming lane | veh |
| departed_vehicles | vehicles that were seen and are no longer on an incoming lane | veh |
| unfinished_vehicles | arrived minus departed at the end of the episode | veh |
| throughput | departed vehicles per hour of simulated time | veh/h |
| queue | mean_halting_vehicles, used as the queue proxy | veh |

## Not yet collected

| Quantity | Reason |
| --- | --- |
| travel time and time loss per vehicle | requires tripinfo or per vehicle accumulation, planned with the evaluation runner in week 4 |
| queue length in metres | the halting count is the week 1 proxy, a geometric queue measure follows with the observation space in week 2 |
| CO2 and fuel per completed trip | safe to derive once unfinished trips are handled explicitly in aggregation |

## Reporting rules

- Unfinished vehicles are always reported. A controller may not appear better by failing to clear traffic.
- Observation boundaries are stated with every table.
- Raw rates are stored per step, so any aggregate can be recomputed from steps.csv.
- No reward value is compared across reward definitions.
