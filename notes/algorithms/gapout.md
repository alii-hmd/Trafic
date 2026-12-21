# Gap-out actuated control

## Principle

A green phase is held while vehicles keep crossing the stop line of its served
approaches. Each crossing restarts a passage-gap countdown (unit extension).
When the countdown expires, the green ends: this is a **gap out**. Two bounds
protect the control: a **minimum green** that cannot be cut short, and a
**maximum green** that forces the switch even under continuous arrivals (a
**max out**). Yellow and all-red are not decided by the controller; they keep
their configured durations and advance through the legal phase order.

## Definitions

| Quantity | Meaning | Value used |
| --- | --- | --- |
| `min_green_s` | hard floor for every green | 7 s |
| `unit_extension_s` | passage gap restarted by an actuation | 3 s |
| `max_green_s` | hard ceiling for every green | 60 s |
| `step_length_s` | SUMO step, also the countdown tick | 1 s |

Decision at a step, with `e` the elapsed green and `r` the extension remaining:

```
if e < min_green                 -> keep green
else if e >= max_green           -> max out
else if r <= 0                   -> gap out
else                             -> keep green
```

## Actuation observation

No detector file is used. The runner reads the lane of every vehicle each step.
A vehicle whose previous lane was an incoming lane of a junction and whose
current lane is no longer an incoming lane of that junction has crossed the
stop line. A lane change inside the incoming edge is not an actuation, because
the vehicle is still on an incoming lane. Actuations are grouped by arm using
the `incoming_lanes` map in the configuration, then compared with the arms
served by the active green phase from `phase_groups`.

## SUMO integration

`GapOutController.install` builds a static program whose green durations equal
`max_green_s`. SUMO therefore cannot end a green earlier on its own, while
yellow and all-red still advance by their own timers. The controller only calls
`setPhase` at a gap out or max out, and always uses the successor in
`legal_transitions`, so every green change still passes through yellow and
all-red. No network file is modified at runtime.

## Multi-junction scope

The two junctions in `sumo/multi/` are independent: no edge connects them,
each has its own demand and its own controller instance. The runner keeps
per-junction metrics and writes an `ALL` aggregate. This makes it possible to
compare controllers per junction without coupling between signals.

## Limits

- SUMO's native `type="actuated"` is deliberately not used; the decision logic
  lives in Python so it can be compared with an A2C agent under the same hooks.
- The queue view used here is a stop-line crossing count, not a geometric queue
  length. Queue-actuated control remains a separate extension.
- One seed and one demand level are implemented, so no uncertainty statement
  is attached to the gap-out numbers.
