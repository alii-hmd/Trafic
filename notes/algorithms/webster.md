# Webster fixed-time control

## Source

Webster, F. V. (1958). Traffic Signal Settings. Road Research Technical Paper 39. London: HMSO.

Only the cycle length and the green split rules are used. The delay formula from the same source is not used in this project.

## Symbols

| Symbol | Meaning | Unit |
| --- | --- | --- |
| C | cycle length | s |
| L | total lost time per cycle | s |
| q_i | critical flow of approach i | veh/h |
| s_i | saturation flow of approach i | veh/h |
| y_i | flow ratio, q_i / s_i | dimensionless |
| Y | sum of flow ratios, sum y_i | dimensionless |
| g_i | effective green of approach i | s |

## Equations

Cycle length:

    C0 = (1.5 L + 5) / (1 - Y)

Effective green, allocated in proportion to the flow ratios:

    g_i = (y_i / Y) (C - L)

The cycle length is clipped to the declared bounds, and every green is clipped to the declared minimum green. If the greens then exceed the available green, the excess is removed from the green above the minimum, in proportion to the slack of each approach.

## Assumptions

- One saturation flow is used for all approaches: s = 1800 veh/h, a round value left to be checked against the calibration run before final experiments.
- L includes startup lost time, yellow and all-red. For the isolated network the phase program gives 3 s yellow and 2 s all-red per change, and two changes per cycle, so the interval part of L is 10 s. The example below uses L = 12 s, which adds 2 s of startup lost time.
- Demand is the design flow taken from the designated calibration run. The plan is computed once and then frozen for all evaluation scenarios.
- The controller is not adaptive. It does not respond to measured queues or arrivals.

## Numeric example

Inputs: q = (450, 350, 350, 190) veh/h for north, east, south and west; s = 1800 veh/h; L = 12 s.

| Approach | q (veh/h) | y = q / 1800 |
| --- | --- | --- |
| north | 450 | 0.2500 |
| east | 350 | 0.1944 |
| south | 350 | 0.1944 |
| west | 190 | 0.1056 |

Y = 0.7444, so:

    C0 = (1.5 * 12 + 5) / (1 - 0.7444) = 23 / 0.2556 = 90.0 s

Available green: 90.0 - 12 = 78.0 s.

| Approach | Share y_i / Y | Green (s) |
| --- | --- | --- |
| north | 0.3358 | 26.19 |
| east | 0.2612 | 20.37 |
| south | 0.2612 | 20.37 |
| west | 0.1418 | 11.06 |

The greens sum to 78.00 s. These values are the fixtures in tests/test_webster.py.

## Fallbacks and bounds

| Condition | Behaviour |
| --- | --- |
| Y >= 1, demand at or above capacity | fallback cycle of 90 s, equal green split |
| Y = 0, zero demand | equal green split, cycle raised if needed to host minimum green |
| computed cycle below 40 s or above 120 s | clipped to the bound |
| cycle cannot host minimum green on every approach | raised to L + n * min_green, then clipped |
| a green falls below 7 s | raised to 7 s, excess removed from the slack above 7 s |

The implementation raises an error when the configured cycle bounds cannot host minimum green on every approach. That case is a configuration error, not a runtime adaptation.

## Implementation

Code: src/controllers/webster.py, with WebsterConfig, WebsterPlan and compute_plan.

Tests: tests/test_webster.py covers the numeric example, saturated demand, zero demand, skewed demand, negative and empty input, and invalid bounds.

`scripts/run_webster.py` applies the plan to the live signal. It aggregates demand per arm, groups the opposing arms, computes the plan and installs the green durations as a static program before the first step. The program in `sumo/isolated/intersection.tll.xml` stays unchanged and remains the baseline.
