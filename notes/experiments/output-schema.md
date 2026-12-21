# Output schema

Two files are produced per run. Both are written by src/evaluation/runner.py.

## steps.csv

One row per simulation step. Row count equals the number of simulated seconds at the default step length.

| Column | Type | Unit | Meaning |
| --- | --- | --- | --- |
| time_s | float | s | simulation time at the end of the step |
| waiting_increment_s | float | s | halted incoming vehicles multiplied by the step length |
| co2_mg | float | mg | CO2 emitted during the step |
| fuel_mg | float | mg | fuel consumed during the step |
| co_mg | float | mg | CO emitted during the step |
| nox_mg | float | mg | NOx emitted during the step |
| halting_vehicles | int | veh | incoming vehicles at or below 0.1 m/s |
| vehicles_present | int | veh | vehicles on the incoming lanes at the end of the step |

Column values are per step, not cumulative. Cumulative values are recomputed by summation when needed.

For multi-junction runs a leading `junction` column is added. There is one row per junction per step plus one `ALL` row that aggregates the junctions, so network wide totals can be recomputed from the CSV. The single-junction scripts keep the schema above unchanged.

## summary.json

| Key | Type | Unit | Meaning |
| --- | --- | --- | --- |
| out_dir | str | path | directory holding the two files |
| wall_clock_s | float | s | compute time of the run |
| metrics.step_length_s | float | s | simulation step length |
| metrics.steps | int | steps | number of rows in steps.csv |
| metrics.simulated_s | float | s | steps multiplied by the step length |
| metrics.waiting_total_s | float | s | episode waiting time |
| metrics.co2_total_mg | float | mg | episode CO2 |
| metrics.fuel_total_mg | float | mg | episode fuel |
| metrics.co_total_mg | float | mg | episode CO |
| metrics.nox_total_mg | float | mg | episode NOx |
| metrics.mean_halting_vehicles | float | veh | mean queue proxy |
| metrics.mean_vehicles_present | float | veh | mean occupancy of incoming lanes |
| metrics.arrived_vehicles | int | veh | vehicles first seen in the network |
| metrics.departed_vehicles | int | veh | vehicles removed from the network |
| metrics.unfinished_vehicles | int | veh | arrived minus departed |
| metrics.mean_waiting_s_per_arrival | float | s/veh | waiting total divided by arrivals |
| provenance.sumocfg | str | path | configuration used for the run |
| provenance.seed | int | none | SUMO seed |
| provenance.sumo_version | str | none | first line of sumo version output |
| provenance.files_sha256 | object | hex | hashes of sumocfg, network and route files |
| incoming_lanes | list | none | lanes inside the observation boundary |
| step_length_s | float | s | step length passed to the runner |
| controller | object or absent | none | plan metadata written by a controller script |
| junction_ids | list or absent | none | traffic light ids in a multi-junction run |
| junctions | object or absent | none | per-junction `incoming_lanes` and `metrics`, same fields as above |
| controller.junction_stats | object or absent | none | gap-out, max-out and extension counts per traffic light |

## Missing and failed runs

A run without summary.json is treated as missing, not as zero. Aggregation skips it and reports its identifier. A run whose counts disagree with the manifest is invalidated rather than averaged.

## Naming

Run directory: results/<stage>/<controller>/<scenario>/seed-<seed>/

Stage is week-01 for the environment baseline, and evaluation for the experiment matrix from week 4.
