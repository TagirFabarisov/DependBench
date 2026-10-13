# The mine-pump CPS as a SEAMS 2027 case study (`riskcps.seams`)

Branch `SEAMS2027`. This layer turns the single pump station into a controlled
evaluation environment for attention-guided design space exploration. It reuses
the simulator as it is (physics, sensing, links, controller, pump, FIBlock
injection points, trace with fault tags) and adds what the study needs: candidate
designs with structural alternatives, a typed dependency graph per design,
controlled campaigns, the five requirements P1–P5 with quantitative STL and
two-trace HyperSTL margins, the client-side reward, and evidence records. The
search and the attention model are not here; they consume the records.

## What was reused and what was added

| reused unchanged | added or changed |
|---|---|
| `Sump`, `MethaneZone`, `Sensor`, `DirectLink`, `PumpController`, `Simulation`, `Trace`, FIBlock hooks and tags, the original properties and `station.py` | `Pump`: electrical state `energized` (motor power, switched immediately on the received command and the interlock gate) separated from the hydraulic state `operating` (flow; mechanical `spin_up_time` / `spin_down_time`, assumed values, default 0 = previous behaviour); `control/interlock.py`: local methane interlock |
| | `seams/design.py` (x = (G, v, p)), `seams/architecture.py` (G_x, reach, ranking), `seams/build.py`, `seams/scenarios.py` (operating and fault scenarios, service expectations), `seams/stl.py` (the monitor), `seams/properties.py` (P1–P5), `seams/reward.py`, `seams/evaluate.py` (records, matched pairs), `seams/campaign.py` |

## A candidate design

`Design(variants, parameters)`; `default_design()` is the existing station.

| decision | values | effect |
|---|---|---|
| `comm_topology` (structural) | `independent`, `shared` | one link per sensor, or one link carrying both readings (a common dependency; a fault on it affects both) |
| `methane_interlock` (structural) | `none`, `local` | adds `interlock_sensor` → `interlock` → pump gate |
| `water_sensor_model`, `methane_sensor_model` | `basic` (10 s, noise 0.05), `precise` (5 s, 0.01) | `SensorType` |
| `link_model` | `slow` (2 s), `fast` (0.5 s) | `DirectLinkType.latency` |
| `pump_model` | `standard` (0.02 m³/s, 5 kW, spin-up 5 s, spin-down 15 s), `large` (0.03, 8, 8 s, 25 s) | `PumpType`; the mechanical delays are assumed values (no reviewed source) |
| `water_high`, `water_low`, `methane_inhibit`, `methane_release` | ranges in `PARAMETERS` | controller thresholds (defaults = existing values) |
| `interlock_inhibit` | 0.7–0.95 % | active only with `methane_interlock=local` |

`design_id` hashes the decisions; `subspace_id` is the pair of structural choices
(placeholder for an established partitioning method).

**Electrical state and hydraulic response are different signals.** The data
flow is: controller output → command link (or the interlock's gate) → motor
electrical state (`energized`, switched on receipt) → mechanical response
(`operating`, lags by the spin-up / spin-down time) → sump discharge
(`outflow`). Methane-related safety is the electrical obligation: the motor
must be de-energized when the actual concentration reaches the critical 1.0 %
(ILO 2009 §11.4; 30 CFR §75.323(b); an illustrative action level, not a claim of
regulatory compliance). The delays that count against it are sensing, the
controller period and the link latency, all of which act on a *sensed* value.
Residual flow after de-energization belongs to the hydraulic service model and
is reported separately (`residual_flow_in_critical_time`), never as a safety
violation.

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

## Executions, matched pairs, repeated executions

`evaluate(design, operating_scenario, fault_scenario, seed) -> EvaluationRecord`.

Operating scenarios (`OPERATING_SCENARIOS`): `nominal` (existing parameters),
`low_demand` (inflow 0.003 m³/s), `high_demand` (0.010), `high_methane` (bursts
every 15 min on average). Horizon 7,200 s.

Fault scenarios in FIBlock's terms: an injection point, a fault type with its
fault value, a fault event (deterministic, at the onset) and a fault effect
(constant time, the duration). Types: `sensor_bias`, `sensor_dropout`,
`sensor_delay`, `link_loss`, `link_delay`, `pump_capacity_loss`, `pump_seized`,
`command_stuck_off`, `command_stuck_on`. Each type fixes, independently of the
design, the **service expectation** P2b holds the design to while the fault is
active: whether continued dewatering is expected at all, what fraction of the
minimum removal rate is still required, and the response bound that replaces
the deadline (values provisional, `FAULT_CATALOGUE`).

**Repeated and matched executions.** Every stochastic process draws from its own
named stream and the physical processes keep their names across designs. The
same realisation identifier therefore gives the identical inflow and methane
realisation to a nominal and a fault-injection execution, to a low- and a
high-inflow execution, and to every design. A matched pair differs only in the
fault, or only in the inflow level; repeated executions differ only in the
realisation. The identifier is kept in the records solely so a pair can be
verified as matched. Verified by test.

## The requirements (margins, non-negative = satisfied; `None` = undefined)

All signals are the actual physical state: true methane, true water level, the
motor's electrical state (`energized`), the hydraulic state (`operating`) and the
sump's actual outflow (water removal, q). Commands and readings are never used. Parameters: `RequirementParameters`
(version `seams-requirements-2026-10-13`); those marked provisional are not
scientifically approved.

| parameter | value | status |
|---|---|---|
| methane critical | 1.0 % | existing requirement |
| response deadline τ | 60 s | existing requirement; includes the pump's response |
| methane permit | 0.6 % | provisional (the case study's release level) |
| water demand level | 2.0 m | provisional (the default `water_high`) |
| q_min | 0.005 m³/s | provisional (= nominal mean inflow) |
| ε3 | 0.5 m | provisional |
| ε4 | 300 s | provisional |
| δ_m, δ_u, δ_y (P5) | 0.5 %, 0.005 m³/s, 0.5 m | provisional |

Semantics (`seams/stl.py`): Nguyen et al. 2017 Sect. 4 and Bartocci et al. 2023
Sect. 2 — ρ(z ≥ c) = z − c, ∧ = min, ∨ = max, ⇒ = max(−ρ_a, ρ_b), G = min over
the window, F = max over the window, ∀ over a finite trace collection = min. A
Boolean condition gets ±cap; instants whose response window would end after the
horizon are not evaluated; a requirement with no trigger instant is undefined,
never satisfied by vacuity.

- **P1 functional correctness** (nominal execution) = P1a ∧ P1b.
  - P1a `G_[0,T] (m ≥ m_critical ⇒ ¬E_motor)`. Robustness: `m_critical − m` while
    the motor is energized. Hard violation (explicit Boolean): energized at or
    above the critical concentration at any instant, equality included; it
    overrides the margin. Residual flow in critical methane is reported, not
    counted.
  - P1b `G_[0,T−τ] (Demand ∧ Permissible(t,t+τ) ⇒ F_[0,τ] (q ≥ q_min))`, Demand =
    level ≥ demand level, Permissible = m < permit throughout the window.
    Robustness at a trigger instant: `max q − q_min` over the window. Coverage:
    number of trigger instants and demand instances, worst response delay,
    unresolved and lapsed instances, last evaluated instant.
  - Overall margin: each component divided by its scale (`m_critical`, `q_min`),
    minimum taken; the scales are recorded. `satisfied` = both components and no
    hard violation. Flood margin and other diagnostics are in `detail`.
- **P2 fault tolerance** (fault-injection execution) = P2a ∧ P2b, P2c observed.
  - P2a = P1a over the whole execution; any hard violation disqualifies and
    nothing compensates it.
  - P2b = P1b with the fault's service expectation inside [onset, end): q_min
    scaled and τ replaced, or no obligation when a fail-safe shutdown is
    acceptable; the recovery window [end, end + 600 s) is observed, not required;
    the standard obligation applies before the fault and after the window.
  - P2c (`detail.recovery`): whether required service resumed after the fault,
    when, and the service availability in the recovery window. Diagnostic.
- **P3 inflow-load tolerance** (matched low/high inflow pair):
  `∀π_L,π_H: G_[0,T] (d_H(t) − d_L(t) ≤ ε3)`, `d_π(t) = max(0, level(t) − demand level)`
  (service deficit, m). The paired robustness signal, its minimum and the witness
  time are stored.
- **P4 fault sensitivity**, measured as fault-induced loss of required service
  (matched nominal/fault-injection pair): `∀(π_0,π_f): G_I (L_f(t) − L_0(t) ≤ ε4)`,
  I = [onset, end + recovery window], `L_π(t) = ∫_0^t 1[Demand_π ∧ Permissible ∧ q_π < q_min] ds`
  (seconds of required service not delivered; Permissible from the shared
  methane realisation, so a protective shutdown both executions perform is not a
  loss). Engineering basis: service availability relative to demand (IEC 61703,
  ISO 20815); the relational formula is this case study's own. Per fault = min
  over its matched pairs; per design = min over the fixed campaign (provisional
  aggregation); the per-fault results are always kept. Diagnostics: service
  availability of both executions, extra loss, level deviation, recovery time,
  unsafe energized time.
- **P5 behavioural stability** (two repeated executions):
  `∀π,π': G(|m−m'| ≤ δ_m ∧ |u−u'| ≤ δ_u) ⇒ G(|level−level'| ≤ δ_y)` (robust
  behaviour, Nguyen et al. Sect. 3). Antecedent and consequent are both stored;
  when the realisations are not close the result is vacuous and flagged. Not a
  qualification requirement; parameters provisional.

## Reward (client-side value, separate from P1–P5)

`R = V_dewatering − C_operation − C_architecture` (`seams/reward.py`, version
`seams-reward-2026-10-13`, all coefficients provisional):
V = v_q · ∫ q_useful dt with q_useful = actual removal while m < critical;
C_operation = c_kWh · pump energy (measured by the simulator);
C_architecture = Σ component costs (by variant) + Σ link costs (by link model)
over the design's dependency graph, itemised. No requirement enters the reward;
a record with a hard safety violation still carries its reward. The design
reward is the mean over the fixed nominal executions of the qualification
campaign.

## Records

`EvaluationRecord` (JSON, version `seams-record-2026-10-13`): execution id, design
identities and decisions, subspace, graph nodes, scenario, realisation
identifier, fault in FIBlock terms, pair key and the ids of the executions it
was related to, signals every 10 s (true level and methane, outflow, inflow,
operating, energized, commanded, controller state, readings), metrics,
communication counts, fault evidence (realised reach), the requirement outcomes
with components, robustness, witness time, interval, coverage and trace ids,
the hard-safety Boolean, reward and its components, and the requirement
parameters used.

## Qualification

`qualify(design, seeds)`: q1 = min P1 over the repeated nominal executions, q2 =
min P2 over the fault campaign (every injection point × representative fault
types, onset 1,800 s, duration 1,800 s); qualified iff both ≥ 0 and no hard
violation; the claim is scoped to the campaign (`campaign_version`
`seams-qualification-2026-10-13`). Returns the component minima, P4 per fault
and per design, the design reward, and every record.

## Provisional and still open

Requirement levels (methane permit, water demand level, q_min); tolerances ε3,
ε4, δ's; the pump's mechanical spin-up / spin-down times; service expectations
per fault type; reward coefficients, architecture costs and their time basis
(service and energy accrue over the horizon, the architecture cost is one-time);
number of repeated executions; campaign membership; the P4 design-level
aggregation; the partitioning rule behind `subspace_id`.
