# Chapter 4. Implementation and Experimentation

Draft of the sections that can be written from measured artifacts. Later sections of this chapter are added as the implementation grows.

## 4.1 Software environment

All experiments run in a pinned Python environment with Python 3.14.9 and Eclipse SUMO 1.28.0. SUMO is installed from the `eclipse-sumo` wheel, which ships the simulation binaries and the Python tools for Linux, macOS and Windows. Traffic control code uses NumPy 2.5.4, pandas 2.3.3, PyYAML 6.0.3 and matplotlib 3.11.2. The actor-critic implementation uses PyTorch 2.15.0.

Python dependencies are pinned in three files. requirements.txt holds the analysis stack and the `eclipse-sumo` and `sumo-data` wheels, requirements-dev.txt adds pytest 9.2.0, and requirements-train.txt adds PyTorch. `src/sumo_env.py` resolves the wheel at runtime and adds its tools directory to the module path, so neither `SUMO_HOME` nor `PYTHONPATH` has to be set by hand. When the wheel is absent, an existing SUMO installation is used through `SUMO_HOME` or the system path.

The environment is checked by a script rather than by inspection. `scripts/check_sumo.py` verifies the installed wheel version, the SUMO home, the four SUMO binaries, the import of traci and sumolib, and the presence of the network, route and configuration files, and exits with a non zero status if any check fails. The same command runs on Linux, macOS and Windows.

## 4.2 Intersection and signal program

The network is one isolated four arm intersection. Each arm carries two lanes of 139.60 m at 13.89 m/s, giving eight incoming lanes and eight outgoing lanes. The network is generated from declarative sources with netconvert, so the geometry, the connections and the signal program are reproducible from the repository rather than edited by hand.

The signal program is fixed time with a 94 s cycle and six phases.

| Index | Phase | Duration (s) | Minimum (s) | Maximum (s) |
| --- | --- | --- | --- | --- |
| 0 | North-south green | 42 | 7 | 60 |
| 1 | North-south yellow | 3 | 3 | 3 |
| 2 | All red | 2 | 2 | 2 |
| 3 | East-west green | 42 | 7 | 60 |
| 4 | East-west yellow | 3 | 3 | 3 |
| 5 | All red | 2 | 2 | 2 |

Every change between green phases passes through yellow and all red. The legal transitions, the sixteen link indices, the permissive left turns and the safety bounds are recorded in configs/intersection.yaml. That file is the single source of truth for the controller and for the phase safety wrapper added in the next chapter.

The program was verified by observation, not only by reading the configuration. A 300 s trace recorded the active phase at every step and reconstructed three complete cycles. The observed phase order and the observed durations matched the declared program exactly, so the signal did not vary during the run.

## 4.3 Demand for the baseline

The baseline uses a nominal demand with four equal arms at 300 veh/h. Each arm splits into 150 veh/h through, 75 veh/h left and 75 veh/h right, with a single passenger vehicle type. The episode length is 900 s and the simulation step is 1 s. Teleporting is disabled so that congestion is measured rather than hidden.

This demand is a fixture for the environment check. The four evaluation scenarios, the calibration demand and the seed sets are specified separately before the main experiment.

## 4.4 Baseline measurement

The baseline run uses seed 1 and the fixed program above. Emissions, waiting and vehicle presence are sampled through TraCI on the eight incoming lanes. Arrivals and departures are counted over the whole network, so a trip is recorded until the vehicle leaves the simulation.

| Quantity | Value |
| --- | --- |
| Vehicles inserted | 304 |
| Arrived in the network | 304 |
| Departed | 292 |
| Unfinished at the end of the episode | 12 |
| Throughput | 1168 veh/h |
| Waiting time, episode total | 3692.0 s |
| Mean waiting per arrival | 12.14 s |
| Mean halted incoming vehicles | 4.10 |
| Mean incoming vehicles present | 8.90 |
| CO2 | 14.305 kg |
| Fuel | 4.637 kg |
| CO | 41.172 g |
| NOx | 5.241 g |

Two properties of these numbers matter for the rest of the thesis. First, the count of unfinished vehicles is reported rather than dropped, so a controller cannot appear better by failing to clear traffic. Second, waiting time is accumulated from the halt condition, because the TraCI waiting time of a vehicle is reset whenever the vehicle moves and therefore cannot be integrated over the episode. The difference against SUMO tripinfo waiting time stays visible in the run records.

The ratio of total CO2 mass to total fuel mass is 3.085. The value is consistent with hydrocarbon combustion and was used to confirm that the fuel call returns mg/s rather than a volumetric unit. Unit checking against the installed SUMO docstrings preceded the run and is recorded in notes/algorithms/metrics.md.

## 4.5 Reproducibility

Each run writes per step telemetry and an episode summary. The summary records the seed, the SUMO version and the SHA-256 hash of the configuration, the network and the route file. Every table in this chapter can be regenerated from the repository with three commands: one to check the environment, one to rebuild the network and one to rerun the baseline.

Raw per step files are small at this network size and are kept in the repository. Larger raw outputs from the main experiment are excluded from Git and referenced through the run manifest. Because SUMO comes from the wheel, the same three commands run unchanged on Linux, macOS and Windows.
