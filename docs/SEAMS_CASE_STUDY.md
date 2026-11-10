> **Historical document.** It describes the repository before the consolidation of 10 November 2026 (module paths, signal
> names and physics of that time). For the current code see `docs/README.md`.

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
| | `seams/design.py` (x = (G, v, p)), `seams/architecture.py` (G_x, reach, ranking), `seams/build.py`, `seams/scenarios.py` (operating and fault scenarios, service expectations), `seams/stl.py` (the monitor), `seams/properties.py` (P1–P5, revised 15 Oct), `seams/reward.py`, `seams/evaluate.py` (records, matched pairs), `seams/campaign.py` |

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
`command_stuck_off`, `command_stuck_on`. The catalogue's `service` entries are the
first edition's per-fault expectations, kept as inert metadata: since 16 October P2b
holds every fault-injection execution to the P1b obligations.

**Repeated and matched executions.** Every stochastic process draws from its own
named stream and the physical processes keep their names across designs. The
same realisation identifier therefore gives the identical inflow and methane
realisation to a nominal and a fault-injection execution, to a low- and a
high-inflow execution, and to every design. A matched pair differs only in the
fault, or only in the inflow level; repeated executions differ only in the
realisation. The identifier is kept in the records solely so a pair can be
verified as matched. Verified by test.

## The requirements (revised 15 October 2026)

The full specification — engineering interpretation, formula, parameters with their
status, implementation and verification evidence per requirement, and the open
decisions — is `docs/SEAMS_REQUIREMENTS_SPECIFICATION.md`. In brief:

All signals are the actual physical state (true methane, true level, actual removal,
the motor's electrical state, the hydraulic state, the inflow). Every outcome carries an
explicit status: satisfied / violated / not_exercised / pending / undefined; a missing
margin never stands in for a number and never reads as satisfied. Parameters:
`RequirementParameters` (version `seams-requirements-2026-10-15`; provisional ones and
those needing a decision are listed in it).

- **P1a / P2a** `G (m ≥ m_critical ⇒ ¬E_motor)`: the hard Boolean (equality included) is
  the verdict's authority; graded margin `m_critical − m` over the energized instants; a
  never-energized motor is vacuously satisfied with no graded margin.
- **P1b / P2b** three measurements kept apart: *accumulation* `G (h ≤ h_max)`; *response*
  — for every demanded, permissible, expected instant, actual removal ≥ q_req within τ
  seconds of permissible, expected time (the deadline clock pauses while methane
  prohibits pumping or no service is expected); *coverage* — triggers, demand instances,
  pending (censored) instances at the horizon, served fraction, delays. Components in
  the record: `P1a`, `P1b_response`, `P1b_accumulation` (P2 likewise). P2 uses the
  recorded fault activation (FIBlock log and tag reach) to decide whether the experiment
  happened; a fault that never activated is not exercised. **P2b evaluates exactly the
  P1b obligations** (16 Oct, D17/D18): the catalogue's `service` entries are inert
  metadata; no fault-specific relaxation, no recovery allowance.
- **P2c** recovery observation with explicit states (never interrupted; recovered before /
  after the fault end; not recovered within the horizon; fault active at the horizon;
  not applicable); `resumed_at` (absolute) and `recovery_time` (elapsed) are distinct.
- **P3** `∀(π_L, π_H): G (d_H − d_L ≤ ε3)` on verified matched pairs only (same design,
  initial level, methane realisation, grid; the higher inflow second; realised inflow
  against the prescription); signed extra deficit kept.
- **P4** `∀(π_0, π_f): G_I (L_f − L_0 ≤ ε4)` on verified matched pairs (plus the inflow
  realisation); I by `p4_interval_rule` (default: recorded onset to horizon; the
  recovery-window and re-convergence rules are reported beside it); not exercised when
  no service was eligible; signed raw loss and the loss relative to the fault's declared
  expectation kept; truncation flags.
- **P5** prefix-closed: `G (CloseOut(0) ∧ G_[0,t] CloseIn ⇒ CloseOut(t))`; margin = the
  consequent's robustness over the eligible prefix (metres); not exercised on an empty
  prefix. Not a qualification requirement.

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

`qualify(design, seeds)`: P1 over the repeated nominal executions and P2 over the fault
campaign (every injection point × representative fault types, onset 1,800 s, duration
1,800 s) are aggregated by status over every execution (precedence: violated > undefined >
pending > not exercised as a whole > satisfied; nothing dropped). `status` is `qualified`, `not_qualified` (a
violation or the hard veto) or `incomplete` (undefined outcome, a fault not activated,
or the response-coverage policy not met), with `reasons`. q1/q2 are the minimal graded
margins, kept as summaries. The response-coverage policy is `none` (D21, agreed 16 Oct):
preventing demand never disqualifies; the unexercised response is reported. Campaign
version `seams-qualification-2026-10-16`.

## Provisional and still open

Requirement levels (methane permit, water demand level, q_min); tolerances ε3,
ε4, δ's; the pump's mechanical spin-up / spin-down times; service expectations
per fault type; reward coefficients, architecture costs and their time basis
(service and energy accrue over the horizon, the architecture cost is one-time);
number of repeated executions; campaign membership; the P4 design-level
aggregation; the partitioning rule behind `subspace_id`. The eight open
requirement decisions (accumulation bound, sustained service, per-fault
expectations and bounds, P4 interval, P5 form and protocol, coverage policy,
recovery allowance) are D15–D22 in the decision register and §9 of
`docs/SEAMS_REQUIREMENTS_SPECIFICATION.md`. The scripts in `examples/` read the
13 October record layout (`p1_components["P1b"]`, `qualified` without `status`)
and need adapting before use.
