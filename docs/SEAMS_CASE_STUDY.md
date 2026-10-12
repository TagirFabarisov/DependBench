# The mine-pump CPS as a SEAMS 2027 case study (`riskcps.seams`)

Branch `SEAMS2027`. This layer turns the single pump station into a controlled
evaluation environment for attention-guided design space exploration. It reuses
the simulator as it is (physics, sensing, links, controller, pump, FIBlock
injection points, trace with fault tags) and adds what the study needs: candidate
designs with structural alternatives, a typed dependency graph per design,
controlled campaigns, five properties with quantitative margins, and evidence
records. The search and the attention model are not here.

## What was reused and what was added

| reused unchanged | added |
|---|---|
| `Sump`, `MethaneZone`, `Sensor`, `DirectLink`, `PumpController`, `Pump` (one gate added), `Simulation`, `Trace`, FIBlock hooks and tags | `control/interlock.py`: a local methane interlock with its own sensor that cuts the pump independently of controller and links |
| the five original properties (`properties/monitors.py`) and `station.py`, untouched | `seams/design.py` (x = (G, v, p)), `seams/architecture.py` (G_x, reach, ranking), `seams/build.py`, `seams/scenarios.py`, `seams/properties.py` (P1–P5), `seams/evaluate.py` (records, pairs), `seams/campaign.py` |

Pump change: `Pump.enabled` (default `True`) gates the commanded state; the pump
records `energized` every physics step. Without an interlock behaviour is
identical to before (the existing tests pass unchanged).

## A candidate design

`Design(variants, parameters)`; `default_design()` is the existing station.

| decision | values | effect |
|---|---|---|
| `comm_topology` (structural) | `independent`, `shared` | one link per sensor, or one link carrying both readings (a common dependency; a fault on it affects both) |
| `methane_interlock` (structural) | `none`, `local` | adds `interlock_sensor` → `interlock` → pump gate |
| `water_sensor_model`, `methane_sensor_model` | `basic` (10 s, noise 0.05), `precise` (5 s, 0.01) | `SensorType` |
| `link_model` | `slow` (2 s), `fast` (0.5 s) | `DirectLinkType.latency` |
| `pump_model` | `standard` (0.02 m³/s, 5 kW), `large` (0.03, 8) | `PumpType` |
| `water_high`, `water_low`, `methane_inhibit`, `methane_release` | ranges in `PARAMETERS` | controller thresholds (defaults = existing values) |
| `interlock_inhibit` | 0.7–0.95 % | active only with `methane_interlock=local` |

`design_id` hashes the decisions; `subspace_id` is the pair of structural choices
(placeholder for an established partitioning method). `design_cost` is a
provisional sum of variant costs.

**Every structural difference changes executable behaviour.** The interlock
shows in P2: with the controller command stuck ON under frequent methane bursts,
the baseline runs the pump in critical methane for hundreds of seconds on 7 of 12
seeds; the interlock design never does. The shared link shows under link faults:
one loss or delay fault removes both readings at once.

## G_x and architecture-informed fault selection

`build_graph(design)` returns a NetworkX `DiGraph`: nodes = physical processes,
sensors, links, controller, interlock, pump, and two function nodes
(`fn:drainage`, `fn:methane_protection`); edges typed `sensing`, `information`,
`control`, `actuation`, `function`; injectable nodes carry their injection point.
`reach(graph, point)` = critical functions structurally reachable from a
location; `rank_fault_locations` orders locations by reach and shared dependency.
A path means propagation is possible, not that it happens; locations with empty
reach are deprioritised, not declared safe. `exploration_fault_plan` uses the
ranking with reserved random slots; `qualification_campaign` is fixed and
independent of it.

## Campaign interface

`evaluate(design, operating_scenario, fault_scenario, seed) -> EvaluationRecord`.

Operating scenarios (`OPERATING_SCENARIOS`): `nominal` (existing parameters),
`low_demand` (inflow 0.003 m³/s), `high_demand` (0.010), `high_methane` (bursts
every 15 min on average). Horizon 7,200 s.

Fault scenarios (`fault_scenario(point, type, onset, duration, severity)`), all
through existing FIBlock types on existing injection points:
`sensor_bias`, `sensor_dropout`, `sensor_delay`, `link_loss`, `link_delay`,
`pump_capacity_loss`, `pump_seized`, `command_stuck_off`, `command_stuck_on`.
Each carries `service_expected` (continued pumping expected, or a fail-safe
shutdown acceptable while the fault is active) and a recovery window.

**Pairing.** Every stochastic process draws from its own named stream, and the
physical processes keep their names across designs, so the same seed gives the
same inflow and methane realisation to the nominal and the faulty execution, and
to every design. The fault is the only difference in a nominal–faulty pair; the
demand level is the only difference in a workload pair. Verified by test.

## The five properties (margins, non-negative = satisfied; `None` = undefined)

Thresholds are the existing requirements: methane critical 1.0 %, flood 3.0 m,
reactivity deadline 60 s. P1/P2 combine three components divided by their own
thresholds (dimensionless), the raw components are in `detail`.

- **P1 operational viability** (nominal execution): never energized above
  critical methane; never above the flood level; demand (water ≥ `water_high`
  while methane ≤ `methane_release`) served within the deadline. Uses actual
  methane and actual energization.
- **P2 fault tolerance** (faulty execution): the same bounds throughout; service
  within the deadline except during the fault when `service_expected` is false;
  availability after the fault reported.
- **P3 performance scalability** (pair low/high demand, same seed): backlog time
  (fraction of the run at or above `water_high`) under high demand may exceed that
  under low demand by at most 0.10 (provisional tolerance).
- **P4 fault sensitivity** (pair nominal/faulty): in the fault and recovery
  window the water level stays within 0.5 m of the matched nominal execution
  (provisional); also recovery time, extra unserved demand time, unsafe samples.
  Per fault margin; `qualify()` reports the minimum over the campaign per fault and
  over faults.
- **P5 behavioural stability** (pair of seeds): backlog-time spread ≤ 0.10
  (provisional). Interface only.

## Records

`EvaluationRecord` (JSON): design identities and decisions, graph nodes, scenario,
seed, fault (identity, location, type, onset, duration, severity), `pair_key`,
signals every 10 s (true level and methane, energized, commanded, controller
state, readings), metrics (availability, backlog, peaks, energized time, unsafe
time, flooded time, energy), communication counts per link, fault evidence
(components the fault tag reached and when: the realised reach), property
outcomes with margins, provisional reward, design cost.

## Qualification

`qualify(design, seeds)`: q1 = min P1 over the nominal campaign, q2 = min P2 over
the fault campaign (every injection point × representative fault types, onset
1,800 s, duration 1,800 s); qualified iff both ≥ 0; the claim is scoped to the
campaign.

## Provisional and still open

Tolerances of P3/P4/P5; the reward; the design costs; the aggregation of P4 at
design level; the qualification campaign's fault list and seed count; the
partitioning rule behind `subspace_id`.
