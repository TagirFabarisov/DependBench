# 02 — CPS boundary, component graph and execution semantics

## 2.1 Purpose / system boundary

A single methane-sensitive mine dewatering station contains a water sump, methane-bearing ventilated atmosphere, water and methane sensors, communications, supervisory pump controller, optional independent local methane interlock, electrical motor/pump with physically distinct electrical and hydraulic behavior, and an explicit ventilation subsystem. RiskCPS is an executable **design-time** benchmark, not a real safety controller, training simulator for mine personnel, or regulatory compliance instrument.

Functional responsibility: deliver water removal when demanded; electrical methane safety: motor must not remain energized in conditions defined by the chosen *benchmark* requirement; robustness: behavior depends on architecture and faults. There is no built-in optimization policy.

## 2.2 One graph, explicit signal ownership

Use a typed directed dependency graph with nodes at least:

`water_environment`, `methane_source`, `ventilation`, `methane_zone`, `water_sensor`, `methane_sensor`, `water_link`, `methane_link`, `supervisory_controller`, `command_link`, `methane_interlock_sensor` (if installed), `methane_interlock_gate` (if installed), `pump_motor`, `pump_hydraulics`, `sump`.

Edges have `source_id`, `target_id`, `signal`, `units`, `data_type`, `latency_semantics`, `fault_point_id`, `architecture_presence_condition`. Export graph as stable plain data; NetworkX is optional convenience, not the canonical public format. No graph-only edge may claim a physically absent connection, and no actual cross-component data path may be omitted from graph export.

**Ownership:** plant physics owns true methane concentration and true water level. Sensors own noisy sampled readings and timestamps; links own delivery and possible loss; controller owns state and pump command; interlock owns independent gate; pump motor owns energized state and speed proxy; pump hydraulics owns actual discharge; ventilation owns effective airflow. Never use `controller.command`, `pump.energized`, `pump.speed_fraction` and `pump.discharge_m3_s` interchangeably.

## 2.3 Configuration domain

Core public `Architecture` is immutable/validated, with explicit:

- topology: `comm_topology={independent,shared}`; interlock `{none,local}`;
- component variants: existing water/methane sensors, link latency, pump size/type; selectable ventilation flow variant or parameter; independent interlock sensor variant;
- controller and actuator message-expiration policies and timeouts; thresholds (water high/low, methane inhibit/release, interlock inhibit/release);
- numeric overrides for component physical parameters only where exposed as physically meaningful, bounded choices.

Core `Conditions` controls environment (inflow, methane source profile, burst process/event schedule, horizon, initial-condition distributions, simulation dt); **environmental conditions must not be relabeled as architectural choices merely to optimize them**. `Experiment` selects faults, seeds and recording. Objects serialize into JSON-safe data with exact units and model-profile identifiers.

Provide a validated `design_space()` manifest (domain/type/unit/default/options/conditional applicability/constraints/graph implications); `random_architecture(seed)` uses it, but no optimizer policy is built in. Invalid settings raise deterministic informative exceptions before simulation.

## 2.4 Structural semantics that must hold

- `independent`: water/methane reading deliveries may be faulted independently at their named links; `shared`: a specified common link/channel failure can affect both and graph explicitly shows shared exposure. Each topology's message routing is executable and tested.
- Local methane interlock: a distinct protective path acts on actual motor electrical energization, not simply controller command or hydraulic flow. The sensor/controller may share the physical methane environment but do not share an unmodeled software/communications path.
- Ventilation: real component (not a formula-only constant), with a requested airflow, availability/fault path and observed actual airflow. Faulting its available airflow changes methane evolution in otherwise matched runs.
- A fault only has a modeled consequence if it is connected to the actual data path or physical quantity. Do not replace physics with topology-derived predicted faults.
- No topology change may bypass logging, monitoring or FIBlock point validation.

## 2.5 Scheduler and observation timing

Maintain one deterministic scheduler. **Define explicit event ordering**, not incidental object construction order. Proposed legacy-preserving priority at each common timestamp:

1. advance predefined external/fault events and update fault activation records;
2. deliver already scheduled link/messages due at that time;
3. controller/interlock decisions due at that time using the latest *delivered* readings;
4. sensor observations due at that time using the last committed physical state;
5. advance/commit physical state for interval `(t,t+dt]` using specified within-step physical inputs;
6. commit timestamped traces and metrics.

This ordering is a target contract, **not a claim that the current code already does it**. Existing implementation order is controller, then sensor, then physics at equal times; the implementer must build explicit priority rules and regression tests that preserve intended sample age. If the new prescribed ordering changes externally visible behavior relative to reference executions, raise it as a change in scientific/timing semantics for approval; never silently accept a different model.

All timestamps in seconds, monotone and finite. Specify whether a physical sample carries `t`, `t-dt` or interval-end semantics. Document no zero-delay algebraic loops. Any off-grid link arrival must be distinguishable from physics-step time. Use event-driven delivery with physics grid for integration and faults as in `05`.

## 2.6 Cross-run matching and causal comparison

`simulate_pair` and batch comparison use a shared **exogenous scenario identity**: same initial environment, same realized water inflow/surge times, same methane-release event schedule, same seed streams for unchanged component identities (as applicable). A fault may change an endogenous state; a design with different ventilation *should* yield different methane concentration even under the same methane release schedule. Report `exogenous_scenario_id`, `source_event_digest` and `run_id` separately. Do not implement a shortcut that reuses concentration traces across designs with different Q.

When matching nominal/faulty runs of the **same architecture**, only the controlled fault intervention differs. Sensor random streams must not drift due to fault-specific extra draws; use distinct named generator streams. For workloads, explicitly record what was varied and what stayed matched; do not call unmatched traces paired.

## 2.7 Public metrics and graph integrity

On every run, compute raw, non-normative metrics with units: water removed m³, power input energy kWh, motor energized s, motor speed fraction history if recorded, full safety-relevant methane level percent, methane excursions duration at user-specified thresholds, peak water level m, ventilation airflow m³/s, cumulative methane emitted/removed m³, count of actual control transitions, faults configured/activated/effective. Do not call any metric `reward` unless a separately chosen study computes one.

Architectural identity must be canonical: same choices -> same stable JSON/canonical hash irrespective of dictionary ordering; an altered scenario/seed does not alter architecture identity. Validate that graph edge identities are unique, fault point names stable and no stale nodes remain after disabling a component.
