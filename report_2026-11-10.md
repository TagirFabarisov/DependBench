# RiskCPS — Technical Audit and Implementation Readiness Assessment

**Date:** 10 November 2026
**Audited code:** repository `TagirFabarisov/RiskCPS`, branch `SEAMS2027`, commit `3089a32` (working copy `~/Documents/RiskCPS-SEAMS2027`, clean; **4 commits ahead of `origin/SEAMS2027`, not pushed**). Compared against branch `main`, commit `aa8a22d` (working copy `~/Documents/RiskCPS`, unchanged since 30 September).
**FIBlock-Python:** `~/Documents/FIBlock-Py`, commit `7a32825` (28 September), clean.
**Nature of this document:** an investigation. Nothing in the repository was changed except the addition of this file. Every statement marked *measured* or *verified* was obtained by reading the current source or by running it on 10 November; statements marked *assumption* or *recommendation* are mine.

**Environment of all measurements:** Apple M4 (10 cores: 4 performance + 6 efficiency), 16 GB, macOS 26.6, Python 3.9.6, NumPy 2.0.2, NetworkX 3.2.1. Simulation horizon 7,200 s, physics step 1 s, default design, `nominal` operating scenario unless stated. The measurement scripts are not part of the repository (they were run from a scratch folder); the procedure of each is described where its result is used.

---

## A. Executive assessment

**Which code is "RiskCPS" today.** There are two lines of development. Branch `main` holds the generic simulator, the original five properties and the two viewers (notebook and desktop). Branch `SEAMS2027` adds, on top of an unchanged core, everything the brief refers to as already discussed: architectural alternatives, the methane interlock, the separation of command / motor electrical state / hydraulic state, the requirements P1–P5, evaluation records and a generic evaluation adapter. All of that sits in one package, `riskcps.seams`, written for the SEAMS study. This audit treats the `SEAMS2027` branch as the current implementation.

**State in one paragraph.** RiskCPS is a small, readable, fast and exactly reproducible discrete-event simulator of one mine-pump CPS with FIBlock-Python genuinely delegated all fault mechanics. It is correct in what it does — water mass balance closes to 10⁻¹³ m, executions are bit-for-bit repeatable across separate processes, matched executions share the environmental realisation across designs and faults (all verified) — and all 89 tests pass. It is **not yet a standalone benchmark**: an outsider cannot install it as declared, there is no single public entry point, the benchmark-level features (architectures, interlock, pump states) are entangled with paper-specific ones (reward, qualification policy) inside `riskcps.seams`, and several physical assumptions that drive the dependability results are unvalidated. None of this calls for a rewrite; it calls for consolidation and for a handful of scientific decisions.

**Strongest features**

1. *Clean boundary to FIBlock.* The simulator core imports nothing from FIBlock; a component passes a value through a named connection point and gets back the value and the names of the faults that changed it (`core/hooks.py`). No fault behaviour is re-implemented in RiskCPS.
2. *Reproducibility by construction.* Every random process has its own named stream derived from the realisation identifier. Verified: identical trace in three separate processes with different hash randomisation, including a stochastic fault; identical inflow, methane and initial level across five designs and across nominal and fault-injection executions.
3. *Configured ≠ activated ≠ effective is already representable.* FIBlock's log records the actual activation and deactivation; RiskCPS's trace records which values a fault changed. The SEAMS layer uses the recorded activation, not the declared one.
4. *Speed.* One 2-hour execution takes 0.14 s (about 51,000 times faster than real time); a complete evaluation with requirement monitors 0.24 s; 32 evaluations per second on 10 processes. No memory growth over repeated executions.
5. *Requirement monitors with their own verification.* P1–P5 carry explicit statuses and were checked against 134 constructed scenarios and two independent brute-force evaluators.

**Major limitations**

1. *No single public interface.* Three entry points (`run_station`, `viewer.run_experiment`, `seams.evaluate`), two configuration objects (`StationConfig`, `Design` + `OperatingScenario`), two wiring functions, two fault-description classes besides FIBlock's own, and two requirement sets coexist (§B, §E).
2. *Physical assumptions that decide the dependability outcomes are unvalidated or implicit* (§C): the pump's residual flow at full capacity for 15–25 s without power; methane bursts of unbounded size; a controller and a pump that keep their last input for ever when communication is lost; an environment whose statistics change with the step size.
3. *A fault-free default design is not methane-safe with certainty.* Measured: the motor is energized at or above 1.0 % methane in 5 of 400 fault-free 2-hour executions (1.2 %); with the local interlock in 2 of 400. With one realisation the same design is reported "qualified". What the benchmark claims about nominal safety is therefore a scientific decision, not an implementation detail.
4. *FIBlock can be connected to only part of the system's signals, and some connections fail badly.* Seven or eight connection points exist; a value fault placed on a communication link crashes the simulation; a fault attached to a non-existent point is silently ignored; there is no recorded fault-flag signal (§D).
5. *Not installable as declared.* RiskCPS requires `fiblock>=0.2`; FIBlock's packaging file says version 0.1.0 (its module says 0.2.0) and it is not on PyPI. Neither package is installed on this machine; everything runs through a sibling-folder path (§D.4).
6. *The original monitors and the viewers were not updated* to the new pump states: on this branch they still judge methane safety on the received command, not on the motor's electrical state (§C.3, D1).
7. *No Gymnasium adapter, no runtime-control interface, no licence file, no automated test run on push; the README describes `main` only; one example crashes and two are documented as stale.*

**Readiness.** Usable today by someone prepared to read the source. For independent reuse the work is, in order: decide and correct the physical points of §C, make FIBlock connectable everywhere through one thin layer, introduce one configuration and one `simulate()` call returning one result object, move the study-specific parts out of the benchmark's way, then add the optional adapters and documentation (§I).

---

## B. Current implementation inventory

### B.1 Modules (branch `SEAMS2027`; lines of code in brackets)

| Module | Content |
|---|---|
| `core/scheduler.py` [73] | One clock. `at`, `after`, `every`, `cancel`, `run(until)`; events at equal times run in scheduling order; listeners are told each new time before its events. |
| `core/simulation.py` [61] | `Simulation(seed)`: scheduler, trace, connection hooks, component registry, named random streams `SeedSequence([seed, sha256(name)])`; `attach_injector`, `injection_points`, `run`. |
| `core/hooks.py` [68] | `InjectionHooks`: `declare(point)`, `points()`, `attach(injector)`, `advance(t)`, `apply(point, value) → Injected(value, missing, tags)`. Accepts any object with `advance(t)` and `inject(point, value)`. Own `MISSING` sentinel. |
| `core/trace.py` [83] | `Trace`: list of `TraceRecord(t, component, domain, variable, value, tags)`; `series`, `select`, `first_tagged`, `to_csv`, `to_json`. |
| `core/component.py`, `core/message.py` [85] | `ComponentType` (frozen parameter record) / `Component` (instance); `Message(kind, source, payload, t_sent, tags)`. |
| `physics/sump.py` [65], `physics/methane.py` [53] | Water level and methane concentration, stepped. |
| `sensing/sensors.py` [42] | `Sensor(period, noise_std)`; point `<name>.reading`. |
| `communication/link.py` [55] | `Link` (abstract) and `DirectLink(latency)`; point = link name. |
| `control/pump_controller.py` [113] | Five-state supervisory controller; point `controller.command`. |
| `control/interlock.py` [41] | **New on this branch.** Local methane interlock gating the pump. |
| `actuation/pump.py` [93] | **Changed on this branch.** Command (`on`), electrical state (`energized`), hydraulic state (`operating`); point `pump.capacity`. |
| `properties/monitors.py` [204] | The original five properties (unchanged since `main`). |
| `station.py` [80] | `StationConfig`, `build_station`, `run_station` (the `main` entry point). |
| `seams/design.py` [163] | `Design(variants, parameters)`, `VARIANTS`, `PARAMETERS`, `random_design`, identities. |
| `seams/build.py` [72] | `build_system(design, scenario, seed)`: a second wiring function. |
| `seams/architecture.py` [137] | Typed dependency graph (NetworkX), reach, ranking of fault locations. |
| `seams/scenarios.py` [141] | `OperatingScenario` (4 presets), `FaultScenario`, `FAULT_CATALOGUE` (9 named faults built from FIBlock classes). |
| `seams/stl.py` [188], `seams/properties.py` [739] | Robustness helpers; P1–P5, `Signals`, `signals_of`. |
| `seams/evaluate.py` [222] | `evaluate(design, scenario, fault, seed) → EvaluationRecord`; matched pairs. |
| `seams/campaign.py` [220], `seams/reward.py` [90], `seams/adapter.py` [162] | Qualification campaign and verdict; client-side reward; plain-data interface used by the Attention-DSE project (`attention_dse/casestudies/riskcps.py` imports `riskcps.seams.adapter`). |
| `viewer/` [≈2,100], `viewer_app/` [≈1,300] | Notebook and desktop viewers, built on `StationConfig`/`run_station`; not aware of designs, the interlock or the new pump states. |
| `verification/adversarial_requirements.py` [888] | Constructed-trace verification of P1–P5 (run by one test). |

### B.2 Execution architecture (verified by reading and by instrumented runs)

One discrete-event clock. Physics is stepped every `dt` (1 s). Sensors sample at their period (5 or 10 s), the controller decides every 5 s, a link delivers after its latency (0.5 or 2 s). On average the clock moves 1.20 times per simulated second. Each time it moves, the attached injector is advanced first, then that instant's events run.

At equal times the order is fixed by construction order: **controller decision, then sensor samples, then the physics step** (measured: a reading taken at t = 60 s carries the level recorded at t = 59 s). The convention is nowhere stated in the code or the documents and would change if components were constructed in another order.

### B.3 Dependencies

Declared (`pyproject.toml`): `numpy>=1.22`, `fiblock>=0.2`, `networkx>=3`; extras `test`, `viewer` (JupyterLab, ipywidgets, matplotlib, pandas), `desktop` (PySide6, matplotlib). `import riskcps` loads neither FIBlock nor NetworkX nor matplotlib (verified); NetworkX is needed only by `riskcps.seams`, FIBlock only by `riskcps.seams.scenarios` and the viewers. Tests find FIBlock through `pythonpath = ["src", "../FIBlock-Py/src"]`.

### B.4 Capabilities that exist

| Capability | Where |
|---|---|
| Nominal execution of the default system | `run_station(StationConfig(), seed, until)` |
| Architectural alternatives: sensor links independent / shared; methane interlock none / local; sensor, link, pump variants; five thresholds | `seams.Design`, `seams.build_system` |
| Operating conditions: four presets (inflow level, methane burst rate, horizon) | `seams.OPERATING_SCENARIOS` |
| Fault injection at 7 points (8 with the interlock sensor) through any FIBlock campaign | `Simulation.attach_injector` |
| Trace of every recorded value with the faults that influenced it | `core.Trace` |
| Matched nominal / fault-injection executions; matched inflow-level pairs; repeated executions | `seams.nominal_faulty_pair`, `workload_pair`, `stability_pair`; `viewer.run_experiment` |
| Requirement evaluation | original five (`properties`); P1–P5 (`seams.properties`) |
| Serialisable evaluation record | `seams.EvaluationRecord` (JSON, about 68 kB) |
| Plain-data interface for an external exploration method | `seams.adapter` |

Not present: any Gymnasium interface; any way for an external agent to act during a run; redundancy alternatives (duplicated sensors with voting, standby pump); more than one subsystem.

---

## C. Physical-model assessment

### C.1 What is implemented

**Water (`physics/sump.py`).** Level h of a sump of area 10 m². Inflow is a first-order autoregressive process around a mean (0.005 m³/s nominal, standard deviation 0.002, persistence 0.99 **per step**) plus surges (Bernoulli per step with rate 1/5400 s⁻¹, exponential volume, mean 3 m³). Outflow is whatever the attached pump delivers, limited to the water present. Initial level drawn per realisation, N(1.5, 0.3²) m. *Verified:* the level reconstructed from recorded inflow, surges and outflow equals the simulated level to 1.2·10⁻¹³ m after 7,200 steps.

**Methane (`physics/methane.py`).** Concentration m (% by volume): dm/dt = release − ventilation·m, with release 0.0015 %/s and ventilation 0.003 s⁻¹ (steady state 0.5 %, time constant 5.5 min), plus bursts (rate 1/2400 s⁻¹, exponential size with mean 0.5 %, released linearly over 120 s). Initial value N(0.5, 0.1²). The methane process depends on nothing else in the system: not on the pump, not on any component that could fail.

**Sensors (`sensing/sensors.py`).** True value + Gaussian noise, sampled every period, sent over a link. Variants: basic (10 s, σ = 0.05), precise (5 s, σ = 0.01).

**Links (`communication/link.py`).** Fixed latency (slow 2 s, fast 0.5 s); the message either arrives after the latency or not at all.

**Controller (`control/pump_controller.py`).** States Stopped, Ready, Running, WaterLowStopped, MethaneHighStopped. Decides every 5 s from the latest readings it holds: start at h ≥ water_high and m < methane_inhibit; stop at h ≤ water_low; inhibit at m ≥ methane_inhibit, release at m ≤ methane_release. A watchdog raises `stuck` after 3,600 s in one state (it only raises a flag). The `online` input exists but nothing ever changes it.

**Interlock (`control/interlock.py`, optional).** Own methane sensor wired directly (no link, no latency); inhibits the pump at reading ≥ `interlock_inhibit` (default 0.9 %), releases at `inhibit − 0.2` (hard-coded in `seams/build.py:41`).

**Pump (`actuation/pump.py`).** Three recorded states:
- `on` — the command word last received;
- `energized` — `on and enabled` (the interlock's gate), evaluated at each physics step;
- `operating` — follows `energized` after `spin_up_time` (start) or `spin_down_time` (stop).
Flow = capacity while `operating`, else 0. Energy = power × energized time. Variants: standard (0.02 m³/s, 5 kW, 5 s / 15 s), large (0.03 m³/s, 8 kW, 8 s / 25 s). Defaults of `PumpType` are 0 s / 0 s, so `run_station` behaves as on `main`.

*Measured timeline, standard pump:* command ON received at 585.5 s → `energized` from the step at 586 s → flow from 591 s; de-energized at 706 s → flow until 721 s.

**Methane-related safety.** Judged by P1a/P2a on `energized` against the true concentration (`seams/properties.py:257`), which resolves the ambiguity raised earlier: command, electrical state and hydraulic state are distinct signals, and residual flow is reported separately (`residual_flow_in_critical_time`) rather than as a safety violation. *This part is implemented as described in `docs/SEAMS_CASE_STUDY.md`.*

### C.2 Findings — clear implementation defects

| # | Finding | Evidence |
|---|---|---|
| D1 | The original monitors still read the received command `pump.on` as "pump running": `properties/monitors.py:66, 109, 152`. On this branch that is neither the electrical nor the hydraulic state. With the interlock or non-zero spin times, `run_station`'s verdicts and everything the two viewers show as "pump running" are wrong. | Source; unchanged file since `main`. |
| D2 | The inflow persistence is defined per step, not per unit time, so changing the step changes the environment: correlation of the inflow at a 60 s lag is 0.29 / 0.51 / 0.71 for dt = 0.5 / 1 / 2 s (measured, 8 realisations each; theory 0.99^(60/dt)). `StationConfig.dt` is configurable while `seams/build.py:24` fixes `DT = 1.0`. Methane and inflow volume showed no step dependence (200 and 100 realisations). | Measurement. |
| D3 | The recorded `inflow` signal excludes surge volumes (they are recorded as separate `surge` events). Anyone integrating `inflow` under-counts; in the checked execution by 0.17 m of level. `Signals.inflow`, used for the "realised inflow" check of P3, has the same omission. | `physics/sump.py:49–57`; measurement. |
| D4 | The interlock's release level is a hidden constant (`inhibit − 0.2`) in the wiring function, not a parameter of the design or of `MethaneInterlockType`'s use. | `seams/build.py:41`. |
| D5 | The order of simultaneous events (controller → sensors → physics) is an accident of construction order and undocumented; a sensor reading at time t carries the state of t − 1 s. | §B.2. |
| D6 | `actuation/pump.py` imports the constant `ON` from `control/pump_controller.py`: the actuator depends on the controller module. | `pump.py:33`. |

### C.3 Findings — missing functionality

| # | Finding |
|---|---|
| M1 | **No behaviour on loss of signal.** The controller keeps its last readings for ever; the pump keeps its last command for ever. Measured with the methane link lost from 300 s to the end: motor energized at ≥ 1.0 % in 4 of 10 realisations (1 of 10 with the interlock). With the command link lost: 1 of 10. |
| M2 | **The interlock is ideal apart from its sensor.** No latency, no failure mode of its own, no connection point on its gate; it uses the same sensor *model* as the main methane sensor (one design decision sets both) and reads the same point concentration. |
| M3 | **No hydraulics.** Flow is a constant capacity, independent of level or head; running against an empty sump has no consequence; exceeding the flood level has no physical consequence (it is only a property threshold). |
| M4 | **Ventilation is a constant of the methane process**, not a component: it cannot degrade or fail, and no connection point exists on any physical quantity. |
| M5 | **No redundancy alternatives.** The structural design space is 2 × 2 (sensor links; interlock). |
| M6 | **Operating conditions are constant within an execution** (apart from the stochastic bursts and surges). |
| M7 | The controller's `online` input and `stuck` flag have no effect on behaviour. |
| M8 | `seams.FaultScenario` describes one fault with a deterministic onset and a fixed duration; FIBlock supports several simultaneous, stochastic and chained faults, which `evaluate` cannot be given. |

### C.4 Findings — physical assumptions requiring validation

| # | Assumption | Why it matters |
|---|---|---|
| V1 | **Spin-down delivers full capacity for 15 s (25 s) after power is removed, then stops abruptly; spin-up delivers nothing for 5 s (8 s) at full power.** The values are marked "assumed, no reviewed source" in the code. | Per start/stop cycle the system pumps 10 s (17 s) at full capacity without paying energy: measured 2,195 s of flow against 2,155 s energized. A centrifugal pump working against a static head loses its flow within a few seconds of losing power; 15–25 s of undiminished flow needs a source. The reward counts this water as useful removal. |
| V2 | **Methane burst sizes are exponential, hence unbounded,** released over a fixed 120 s. | The rise rate has no upper bound, so no sensing chain can guarantee de-energization before 1.0 %. Measured over 400 fault-free executions: motor energized at ≥ 1.0 % in 1.2 % of executions (default design, mean 6.4 s each), 0.5 % (with interlock, 2.5 s), 0 of 400 with the precise methane sensor. In the interlock case examined, methane rose from 0.90 to 1.01 % in 8 s while the interlock sensor samples every 10 s. |
| V3 | **The environment is harsh by construction:** the concentration reaches 1.0 % in 61 % of 2-hour executions and stays there 3 % of the time. | Determines how often the safety function is exercised and how often dewatering is legitimately suspended (the level exceeded 3.0 m in 6–9 of 400 fault-free executions). |
| V4 | Sump area, inflow, pump capacity and power are illustrative numbers. | Stated as such in the handover; should be stated in the public documentation. |
| V5 | The regulatory references given for the 1.0 % level (`docs/SEAMS_CASE_STUDY.md`) were **not checked by this audit**. | To be confirmed before publication. |
| V6 | Sensor noise is white Gaussian; no response time of the methane sensor. | Affects the detection delay that the safety results depend on. |
| V7 | The motor's electrical state exists only on the 1 s grid (a command arriving at 585.5 s energizes "at" 586 s). | Stated as the sampling convention in the requirements specification; a limit of resolution, to be kept visible. |

### C.5 Does the simulation support the claims we would make?

- *"Command, electrical state and hydraulic state are distinguished and methane safety is judged on the electrical state"* — **yes**, in `riskcps.seams`; **no** in the original monitors and the viewers (D1).
- *"Faults propagate through explicit structure and the propagation is observable"* — **yes** (tags; reference executions in `viewer.experiment`).
- *"A design that qualifies is methane-safe"* — **not as it stands**: with fault-free violations at the 1 % level per 2-hour execution, the verdict depends on which and how many realisations are used (V2). `qualify(default_design(), [1])` returns `qualified`.
- *"The interlock provides independent protection"* — **partly**: it roughly halves fault-free violations and reduces them under a lost methane link from 4/10 to 1/10, but its own sampling period lets fast bursts through.
- *"Results do not depend on numerical settings"* — **not for the inflow** (D2); with dt fixed at 1 s the question does not arise, but then dt should not be a parameter.

---

## D. FIBlock-Python integration assessment

### D.1 Current integration (verified)

RiskCPS uses FIBlock-Python for **all** fault mechanics. The path is:

1. `Simulation.attach_injector(campaign)` stores the campaign in `InjectionHooks` (`core/simulation.py`, `core/hooks.py`).
2. Whenever the clock moves, `hooks.advance(t)` calls `Campaign.advance(t)`: expiries, fault events, chained triggers.
3. A component passes a value through its point: `hooks.apply(point, value)` calls `Campaign.inject(point, value)` and returns the value, whether it is missing, and `Outcome.caused_by` as the set of fault names (tags). Call sites: `sensing/sensors.py:36`, `communication/link.py:43`, `control/pump_controller.py:106`, `actuation/pump.py:79`.

Delegated to FIBlock: fault types (Bias, Drift, Noise, Gain, Freeze, StuckAt, BitFlip, Delay, PacketLoss), fault events (Deterministic, FailureProbability, FailureRate, MeanTimeToFailure, FailureTimeDistribution, Never), fault effects (Once, ConstantTime, InfiniteTime, MeanTimeToRepair, DurationDistribution), the trigger input for chained faults, per-injector random streams, the injection log, and the JSON specification of a campaign.

Implemented in RiskCPS, legitimately (host business): carrying fault names along with the data (tags) and reading where they arrived; the per-fault reference executions.

Implemented in RiskCPS as **duplication around FIBlock** (no fault behaviour is duplicated, but descriptions are):

| Duplicate | Where | FIBlock equivalent |
|---|---|---|
| `FaultSpec` + `build_campaign` | `viewer/campaign_builder.py` | `FaultInjector(...)`, `Campaign.spec()` / `from_spec()` |
| `FaultScenario` + `FAULT_CATALOGUE` | `seams/scenarios.py` | the same; restricted to one deterministic fault |
| activation windows recomputed from the log | `viewer/plots.py: fault_windows`, `seams/evaluate.py:_recorded_activation` | no ready-made helper in FIBlock (see L4) |
| a second `MISSING` sentinel | `core/hooks.py:18–25` | `fiblock.MISSING` |

Fault definitions and activation states are represented consistently inside each layer, but a fault is named and described in three different ways across the repository.

### D.2 Fault configuration (what a user can do today)

| Need | Supported how | Limits |
|---|---|---|
| Select a target | point name from `sim.injection_points()` | 7–8 points only; an unknown name is **silently ignored** (measured: FIBlock logs an activation, nothing is altered) |
| Fault type and magnitude | any FIBlock fault type and its `value` | on a link the value is a `Message` object: Bias → `TypeError`, StuckAt → `AttributeError` (measured). Only Delay and PacketLoss work there. Nothing in the core prevents the wrong combination; only the viewers' label table hides it. |
| Activation time, duration | any FIBlock event and effect | activation happens at the first clock movement at or after the scheduled time: scheduled 100.3 s → 100.5 s; scheduled 0 s → 1.0 s (no advance at the start time) |
| Triggering conditions | FIBlock `Trigger` (chaining) | not reachable through `seams.evaluate` or the SEAMS adapter |
| Per-step probability | `FailureProbability` | a "step" is a clock movement, whose number depends on the design: 7.8 activations per 7,200 s with the fast link, 6.8 with the slow one, against 6.6 for the step-independent `FailureRate` at the same nominal rate (20 realisations each) |
| Recording activation and termination | automatic, in `campaign.log` | — |

### D.3 Fault observability

| Question | Answer today |
|---|---|
| Configured scenario | `campaign.spec()`; *verified:* a campaign rebuilt from its JSON gives the identical trace |
| Targets and parameters | in the specification and in every `InjectionRecord` (`point`, `parameters`) |
| Scheduled versus actual activation | `InjectionRecord.sampled["scheduled_time"]` versus `InjectionRecord.time`; deactivation as a second record |
| Fault flag during the simulation | live only: `injector.error_flag`, `campaign.active()`. **Not recorded as a signal**; it must be reconstructed from the log |
| Affected signals | trace tags: `trace.select(tagged=name)`, `trace.first_tagged(name)` |
| Fault active but changing nothing | distinguishable: a zero bias produced 2 log records and 0 tagged values (measured) |
| Individual data errors | `Campaign(record_data_errors=True)`: 60 records in FIBlock's log matched the 60 tagged readings (measured) |
| Execution metadata | seed provenance in each record; SEAMS records add `fault_evidence` (activation, realised reach) |

The distinction between configured, activated and effective exists in the data. What is missing is a single place where a user reads it.

### D.4 Limitations and where each should be addressed

| # | Limitation | Address in |
|---|---|---|
| L1 | Version mismatch: `pyproject.toml` says 0.1.0, `fiblock.__version__` says 0.2.0; not published; RiskCPS's requirement `fiblock>=0.2` cannot be satisfied by an installer. | **FIBlock** (one-line fix + a release or a tagged Git dependency) |
| L2 | Value faults on links crash (the link hands FIBlock a `Message`). | **RiskCPS**: hand FIBlock the payload and keep the message envelope on the RiskCPS side |
| L3 | Unknown point silently ignored; a `Campaign` reused for a second execution raises "time must not go backwards" unless `reset()` is called (measured). | **RiskCPS**: validate `campaign.points()` against the declared points and reset on attach |
| L4 | No helper turning the log into activation intervals / a fault-flag series. | **FIBlock** (generic, small: `InjectionLog.intervals()`), used by RiskCPS |
| L5 | `FailureProbability` depends on the host's clock movements. | **RiskCPS** decision: advance FIBlock on the fixed physics grid; and a sentence in **FIBlock**'s documentation |
| L6 | A fault scheduled at the start time activates at the first clock movement. | **RiskCPS**: advance the injector once at the start |
| L7 | Both projects derive streams as `SeedSequence([seed, sha256(name)])`. *Verified:* an injector named `sump.inflow` receives exactly the simulator's inflow stream. | **RiskCPS**: prefix its stream names |
| L8 | Overhead of an attached campaign: +27 % run time with one injector that never activates, +50 % with four (FIBlock builds a context object for every poll and every value). | **FIBlock** (optional optimisation; see §F) |
| L9 | Connection points exist only where a component author placed one. True physical values entering sensors, readings arriving at the controller, the controller's state, the pump's command/electrical state and the interlock's gate cannot take a FIBlock. | **RiskCPS**: declare a point on every signal that passes between components |

### D.5 Recommended native integration

Keep the present mechanism: it is the Python counterpart of dropping a FIBlock block onto a signal line, and it keeps FIBlock independent of RiskCPS. Make three changes on the RiskCPS side, none of which re-implements FIBlock:

1. **Connection points come from the wiring, not from each component.** Every value handed from one component to another passes `hooks.apply`, under a systematic name (`<source>.<signal>` or `<source>-><target>`).
2. **One thin module** (`riskcps.faults`, about a hundred lines): list the points of a built system with what flows there (unit, type); validate a campaign against them; reset it; record each injector's flag as a signal in the trace; give the activation table (scheduled, activated, deactivated, first altered value). FIBlock objects are passed in and handed back as they are.
3. **FIBlock's own classes are the public fault vocabulary.** `FaultSpec` and `FaultScenario` become conveniences that produce `FaultInjector` objects, or disappear; a saved experiment stores `campaign.spec()`.

---

## E. API and external-integration assessment

### E.1 The ten operations today

| # | Operation | `main` path | SEAMS path | Assessment |
|---|---|---|---|---|
| 1 | Create a configuration | `StationConfig(...)` of component types | `default_design(**overrides)`, `Design(variants, parameters)` | two unrelated objects; `StationConfig` cannot express the alternatives, `Design` cannot express component parameters outside its variants |
| 2 | Select architectural alternatives | not possible | `default_design(methane_interlock="local", comm_topology="shared")` | good, but only inside `riskcps.seams` |
| 3 | Initialise / reset | `build_station(config, seed)`; no reset | `build_system(design, scenario, seed)`; no reset | rebuilding costs 0.06–0.6 ms, so a reset is unnecessary; this should be said |
| 4 | Operating conditions | edit `SumpType`/`MethaneZoneType` in the config | `OPERATING_SCENARIOS[name]` or `OperatingScenario(...)` | only inflow mean/sd, burst rate, horizon |
| 5 | Configure a fault experiment | build a `fiblock.Campaign` by hand with point names | `fault_scenario(point, type, onset, duration)` (one fault) or `viewer.FaultSpec` | three ways; the most general (FIBlock directly) needs knowledge of point names |
| 6 | Execute | `run_station(config, seed, until, injector)` → `(sim, trace, verdicts)` | `evaluate(design, scenario, fault, seed)` → `EvaluationRecord` | `evaluate` always computes P1/P2 and the SEAMS reward |
| 7 | Read selected signals | `trace.series(component, variable)` → list of (t, value) | `record.signals` (fixed set, every 10 s) or the private `record._signals` (1 s arrays) | no selection at recording time; everything is recorded (64,800 records per execution); arrays only through a private attribute |
| 8 | Fault flags and activation records | `campaign.log.faults()` | `record.fault_evidence` | no flag signal; the log is on the campaign object the user created, not in the result |
| 9 | Repeated experiments | loop over seeds; `viewer.multi_seed` | loop; `qualify(design, seeds)` | no general helper; process-level parallelism is left to the user |
| 10 | Matched nominal / fault | `viewer.run_experiment(specs, seed, until, config)` | `nominal_faulty_pair(...)` | exists twice, in a viewer package and in the study package |

A researcher doing an ordinary fault-injection experiment today must import from an internal-looking module (`riskcps.seams` or `riskcps.viewer`), know point names by heart, and accept either the old configuration without alternatives or the new one with the SEAMS requirements attached. No source modification is needed, but the path is not obvious and is not documented in the README.

### E.2 The three applications

**A. Standalone fault injection.** Minimum interface: configure → attach a FIBlock campaign → run → signals and fault indicators. *Supported in substance* (the `first_slice.py` example does it on `main`); *not supported* as one small documented API, and the signals come back as lists of tuples.

**B. Gymnasium.** *Nothing exists.* Two interaction models are possible and they are not interchangeable:

- *Design selection followed by a complete simulation.* One step = one design evaluated over one or several executions; the observation is static or the previous result; the reward is whatever the user computes from the result. This fits design-space exploration by reinforcement learning and needs nothing from the simulator beyond a function `evaluate(decisions, experiment) → result`.
- *Runtime control.* One step = one control period; the agent replaces the supervisory controller and sees what the controller sees (delivered readings, possibly faulty). The core can already be advanced piecewise — *verified:* running to 3,600 s and continuing to 7,200 s gives the identical trace — but there is no component that takes its command from outside, so this needs a small "external controller" component.

Both should be thin, optional adapters (`gymnasium` as an optional dependency); the core keeps its own clock and is not reshaped around `step()`.

**C. External DSE and optimisation.** `riskcps.seams.adapter` already gives a plain-data design space, graph export, contexts and a runner, and the Attention-DSE project uses it. It is, however, the SEAMS protocol (qualification / characterisation / exploration, P1–P5, the SEAMS reward as `objectives`). For a method-independent benchmark the minimum is smaller: `design_space()` and `evaluate(decisions, experiment) → dict of signals summaries, metrics and requirement outcomes`, with ranking and reward left to the caller.

---

## F. Performance and reproducibility

### F.1 Measured performance

Procedure: each figure is the mean of 10 runs in one process after a warm-up (200 for construction), timed with `time.perf_counter`; default design, nominal conditions, horizon 7,200 s, one fault where stated (methane-sensor bias from 1,800 s for 1,800 s).

| Quantity | Result |
|---|---|
| Constructing the system (one-time per execution) | 0.06 ms (minimum) – 0.6 ms (mean) |
| Simulation alone (construct + run) | **0.140 s** (sd 0.015) → about 51,000 × real time; 19 µs per simulated second, linear in the horizon (1,800 s: 0.036 s; 28,800 s: 0.547 s) |
| `evaluate()` nominal (run + signals + P1 + reward + record) | **0.237 s** → 4.2 executions/s |
| `evaluate()` with one fault | 0.260 s |
| `run_station()` (run + original five properties) | 0.187 s |
| Attached campaign that never activates | +27 % on the run |
| Four idle injectors on value points | +50 % |
| Simulation with trace recording switched off (measurement patch) | 0.056 s → **recording is 60 % of the run** |
| `signals_of(trace)` (trace → arrays) | 30 ms |
| Qualification of one design on one realisation | 13 executions, 2.9 s |
| Parallel throughput, 80 nominal evaluations | 1 process 5.3 /s; 4 processes 18.4 /s; 10 processes 31.7 /s |
| Peak memory of one evaluation | 19.7 MB (traced); record as JSON 68 kB |
| Process memory after 30 further evaluations | unchanged (155 MB) |
| Trace size | 64,794 records per execution (9 per simulated second) |
| Import time | `riskcps` 0.16 s; `riskcps.seams` 0.35 s; `fiblock` 0.13 s |

Where the time goes (profile of one evaluation with a fault): recording values into the trace (≈ 115 ms under the profiler, one Python object per value), the sump step, the pump, the trace-to-array conversion (12 full scans of the trace), and FIBlock's per-movement advance and per-value inject.

### F.2 Realistic improvements (no new numerical engine is warranted)

1. **Record selectively and in columns.** Fixed-rate signals into pre-allocated arrays; events (messages, state changes, tagged values) into the record list; a `record=` argument naming what to keep. Expected gain: about 2 × on the simulation, 3 × less memory, and the trace-to-array step disappears.
2. **Index the trace by (component, variable)** while recording, instead of scanning it for every `series()` call.
3. **Build the dependency graph once per design** (it is built three times per evaluation: twice in `evaluate`, once in the reward).
4. **A `simulate_many(...)` helper over a process pool**; executions are independent and results are small.
5. **In FIBlock (optional):** avoid creating a context object for dormant injectors with nothing to poll.

At 30 executions per second on this laptop, 100,000 executions take about an hour; with item 1, half that.

### F.3 Reproducibility (all verified on 10 November)

| Check | Result |
|---|---|
| Same realisation twice in one process | identical trace |
| Same realisation, stochastic link-loss fault, three separate processes with different hash randomisation | identical trace |
| `evaluate()` twice | identical record |
| Same realisation across five designs | identical inflow, methane, initial level |
| Same realisation, nominal versus four fault-injection executions | identical inflow and methane |
| Run to 3,600 s, then continue to 7,200 s | identical to one run |
| Stochastic fault process (rate + random repair), same seed twice | identical activation times |
| Campaign rebuilt from its JSON specification | identical trace |
| State isolation between executions | each execution builds a new `Simulation`; no module-level mutable state found in the core; a reused `Campaign` is the one carrier of state (L3) |

Random-number management: the simulator's streams are `SeedSequence([seed, sha256(name)])` per named process (`core/simulation.py`); FIBlock's are the same construction per injector name (`fiblock/core/rng.py`) — hence L7. The realisation identifier is recorded in every SEAMS record; `run_station` returns it only implicitly (`sim.seed`).

Recording of configuration: SEAMS records carry the design, the scenario name, the fault description, the requirement and reward parameter versions; they do **not** carry the component parameters behind a variant name, the code version (the package version is `0.1.0` on both branches), or FIBlock's version outside `campaign.spec()`.

---

## G. Test and verification results

### G.1 Executed

- **RiskCPS, branch `SEAMS2027`:** 89 tests, **all pass**, 35 s (`QT_QPA_PLATFORM=offscreen MPLBACKEND=Agg python3 -m pytest -q`).
- **FIBlock-Python:** 57 tests, all pass, 0.3 s.

| File | Tests | What is checked |
|---|---|---|
| `test_scheduler.py`, `test_core.py` | 6 | ordering of events; hooks pass-through and tagging; independent streams; trace queries |
| `test_physics.py` | 4 | linear rise with constant inflow; draining; no negative level; methane steady state |
| `test_link_and_controller.py` | 4 | latency and order; loss and delay with tags; state machine and hysteresis; watchdog |
| `test_station.py` | 8 | points in all domains; nominal execution reproducible; three fault propagations with their consequences; initial conditions per realisation; dropped-to-zero command versus lost message |
| `test_properties.py` | 5 | the original five monitors on constructed traces |
| `test_seams.py` | 15 | pump lag (exact step counts); designs and identities; graphs; a fault at a graph location reaches components; matched pairs share the realisation; safety judged on the electrical state; record completeness; campaigns; adapter; random designs |
| `test_seams_requirements.py` | 23 | P1–P5 semantics, statuses, matching checks, aggregation |
| `test_verification_harness.py` | 1 | runs the 134-scenario constructed-trace verification |
| `test_presentation.py`, `test_viewer.py`, `test_viewer_app.py` | 23 | labels, experiment summaries, plots render, notebook and desktop widgets |

The tests check behaviour, not merely absence of exceptions: they assert numerical values, orders of events and specific fault consequences.

### G.2 Coverage against the brief

| Area | Covered | Not covered |
|---|---|---|
| Physical dynamics | steady states, linear rise, emptiness, pump lag | water mass balance; step-size behaviour; surge and burst statistics; energy accounting during spin-up/down; simultaneous-event order |
| Fault scheduling and activation | deterministic onset and duration (indirectly) | stochastic events, repair, triggers inside the simulator; onset between clock movements or at the start; campaign reuse; unknown points; value faults on links |
| Fault effects on measured signals | stuck sensor, seized pump, lost and zeroed command, shared-link fault | faults at the interlock sensor; several simultaneous faults; every fault type at every point |
| Reproducibility | same realisation twice; matched pairs | separate processes; campaign rebuilt from its specification; continuation of a run |
| Configuration and alternatives | identities, graphs, costs, random sampling | behaviour of each alternative (the interlock is exercised by one comparison at `test_seams.py:125`); invalid combinations |
| Public API and adapters | `run_station`, `evaluate`, SEAMS adapter | none for Gymnasium (none exists); examples are not run by any test — `examples/seams_milestone.py` crashes with a `TypeError` in its formatting, and the two calibration scripts are documented as reading an older record layout |

### G.3 Tests needed before independent reuse

1. Water mass balance over a long execution with surges and pumping.
2. Environment statistics independent of the step size (after D2), or dt removed as a parameter.
3. Every FIBlock fault type at every connection point either works or is rejected with a clear message.
4. Activation table: scheduled versus recorded activation for onsets at the start, between and on clock movements.
5. Stochastic and chained campaigns inside the simulator, reproducible across processes.
6. Each architectural alternative changes behaviour in the stated direction (interlock, shared link, each variant).
7. Loss-of-signal behaviour, once decided.
8. Every example runs.
9. One timing check that fails only on a gross slowdown (for example, more than 3 × the recorded reference).

**Guarding physical behaviour during the consolidation.** While the API and the FIBlock layer are reorganised, the physics is meant to stay as it is. For that period only, I recommend a stored set of reference executions — for instance 3 realisations × 4 designs × (nominal + 4 faults), each summarised by final level, peak methane, energized time, removed volume, number of state changes and the activation table — compared with a small numerical tolerance. It carries an identifier and is regenerated under a new identifier whenever a physical decision of §J.2 is implemented on purpose. It is a working aid for the consolidation, not a permanent gate on a model that is still expected to change.

---

## H. Proposed target architecture and API

Everything in this section is **proposed**. Existing functions are named as such.

### H.1 Organisation

```
riskcps/
  core/            clock, component, message, connection hooks, recording        (exists; small changes)
  components/      sump, methane, sensor, link, controller, interlock, pump      (exist as physics/, sensing/, ... ; keep)
  minepump/        the mine-pump CPS
      architecture.py   Architecture: alternatives + component variants + parameters   (from seams/design.py)
      conditions.py     Conditions: inflow, methane, horizon                           (from seams/scenarios.py)
      build.py          the single wiring function                                     (merges station.py and seams/build.py)
      graph.py          typed dependency graph as plain data; NetworkX optional        (from seams/architecture.py)
  faults.py        thin FIBlock layer: points, validation, flags, activation table     (new, ~100 lines)
  run.py           simulate, simulate_pair, simulate_many                              (new; replaces three entry points)
  result.py        Result: signals as arrays, fault information, provenance, save/load (new)
  requirements/    monitors offered, none imposed: the original five; P1–P5 with stl   (from properties/ and seams/)
  adapters/        dse.py (plain-data evaluate), gym.py (optional dependency)          (new)
  studies/seams2027/   reward, qualification campaign, protocol contexts               (from seams/; depends on the rest,
                                                                                        nothing depends on it)
  viewer/, viewer_app/                                                                 (exist; optional)
```

This is mostly moving and merging, not new layers: one configuration object instead of two, one wiring function instead of two, one result object instead of trace / record / private arrays. FIBlock is integrated through the existing hooks plus the one thin module of §D.5, not inside the component models and not through a service of its own.

### H.2 Proposed public interface

```python
# riskcps/__init__.py  (proposed)
Architecture(**choices)                     # e.g. methane_interlock="local", pump="large", water_high=2.2
Conditions(inflow_mean=0.005, inflow_std=0.002, methane_burst_rate=1/2400, horizon=7200.0)
design_space() -> dict                      # decisions, options/ranges, applicability, constraints (plain data)
injection_points(architecture) -> list[Point]        # name, source component, what flows there, unit

simulate(architecture=None, conditions=None, faults=None, seed=0,
         record="all") -> Result
simulate_pair(architecture, faults, conditions=None, seed=0, record="all") -> tuple[Result, Result]   # nominal, fault-injected
simulate_many(architecture, seeds, conditions=None, faults=None, workers=1, record="all") -> list[Result]

class Result:
    signal(name) -> (t, values)             # NumPy arrays, e.g. "sump.level", "pump.energized"
    signals(names=None) -> dict
    events(component=None, variable=None, fault=None) -> list
    faults.configured -> dict               # FIBlock's campaign specification
    faults.activations -> list              # per fault: point, scheduled, activated, deactivated, first altered value
    faults.flag(name) -> (t, bool array)
    faults.affected(name) -> dict           # component -> first time a value influenced by the fault was recorded
    metrics -> dict                         # energy, energized time, removed volume, peak level, ...
    provenance -> dict                      # architecture, conditions, seed, package and FIBlock versions
    save(path); Result.load(path)
```

`faults` is whatever FIBlock accepts: a `fiblock.Campaign`, or a mapping `{point: FaultInjector | [FaultInjector, ...]}`.

### H.3 Usage examples (proposed)

**1. Nominal simulation**
```python
import riskcps as rc
res = rc.simulate(seed=1)
t, level = res.signal("sump.level")
```

**2. Fault-injected simulation**
```python
from fiblock import FaultInjector, Bias, Deterministic, ConstantTime
faults = {"methane_sensor.reading":
          FaultInjector(Bias(-0.3), Deterministic(1800.0), ConstantTime(600.0), name="methane_bias")}
res = rc.simulate(rc.Architecture(methane_interlock="local"), faults=faults, seed=1)
```

**3. Selected signals and fault flags**
```python
res = rc.simulate(faults=faults, seed=1,
                  record=["methane.concentration", "methane_sensor.reading", "pump.energized"])
t, flag = res.faults.flag("methane_bias")
res.faults.activations     # one entry per fault: point, scheduled, activated, deactivated, first altered value
res.faults.affected("methane_bias")   # {'methane_sensor': ..., 'controller': ..., 'pump': ..., 'sump': ...}  (first time each was reached)
```

**4. Repeated seeded experiments, and a matched pair**
```python
results = rc.simulate_many(rc.Architecture(), seeds=range(30), faults=faults, workers=8)
nominal, injected = rc.simulate_pair(rc.Architecture(), faults, seed=3)
```

**5. Minimal external DSE evaluation**
```python
from riskcps.adapters import dse
space = dse.design_space()                         # plain data
out = dse.evaluate({"methane_interlock": "local", "pump": "large", "water_high": 2.2},
                   seeds=[1, 2, 3], faults=None, requirements=("P1",))
# out: {'metrics': [...], 'requirements': [...], 'graph': {...}}   -- ranking and reward are the caller's
```

**6. Gymnasium adapters (optional dependency)**
```python
from riskcps.adapters.gym import DesignEnv, ControlEnv
env = DesignEnv(objective=my_objective, seeds=[1, 2])          # action = a design; one step = its evaluation
obs, info = env.reset(seed=0)
obs, reward, terminated, truncated, info = env.step(env.action_space.sample())

env = ControlEnv(rc.Architecture(), faults=faults, control_period=5.0)   # action = pump command; the agent sees delivered readings
```

**Existing counterparts:** `run_station`, `build_station` (`station.py`); `evaluate`, `nominal_faulty_pair`, `workload_pair`, `stability_pair` (`seams/evaluate.py`); `design_space`, `Runner` (`seams/adapter.py`); `run_experiment`, `multi_seed` (`viewer/`). Nothing named `simulate`, `Result`, `Architecture`, `Conditions`, `faults.py` or `adapters` exists today.

---

## I. Implementation plan

Ordered; each milestone can be tested on its own. Correctness and the FIBlock connection come before adapters and documentation.

**Milestone 0 — Ground.**
*Functionality:* push or otherwise secure the four local commits; decide how `SEAMS2027` and `main` are reconciled; fix FIBlock's version field and make it installable (release or tagged Git dependency); add a licence file to RiskCPS; store the reference executions of §G.3.
*Modules:* `pyproject.toml` (both projects), repository.
*Depends on:* nothing. *Tests:* `pip install` of both in a clean environment; all 89 + 57 tests pass from the installed packages.
*Done when:* a fresh machine can install and run the tests without the sibling-folder path.
*Decisions:* branch reconciliation (J.1); licence (J.2).

**Milestone 1 — Corrections that do not change the physics.**
*Functionality:* D1 (monitors and viewers read the electrical / hydraulic state), D3 (inflow signal including surges, or a documented separate total), D4, D5 (explicit priority for simultaneous events, with today's order), D6; L3, L6, L7.
*Modules:* `properties/monitors.py`, `viewer/signals.py`, `physics/sump.py`, `core/scheduler.py`, `core/hooks.py`, `core/simulation.py`, `actuation/pump.py`.
*Depends on:* 0. *Tests:* reference executions unchanged except where a recorded signal is renamed or added; new tests 1, 4 (start-time onset) and campaign reuse from §G.3.
*Done when:* the reference comparison passes and the listed defects have tests.
*Decisions:* none.

**Milestone 2 — FIBlock connectable everywhere.**
*Functionality:* a connection point on every signal passed between components (§D.5 item 1); payload-level faults on links (L2); `riskcps/faults.py` with point catalogue, validation, flag signals, activation table (item 2); FIBlock advanced on the physics grid if so decided (L5); upstream `InjectionLog.intervals()` (L4).
*Modules:* `core/hooks.py`, `communication/link.py`, component modules, new `faults.py`; FIBlock `logger/`.
*Depends on:* 1. *Tests:* §G.3 items 3, 4, 5; reference executions unchanged for campaigns on the existing points.
*Done when:* any FIBlock fault type can be placed on any listed point or is refused with a message, and the activation table distinguishes scheduled, activated and effective.
*Decisions:* L5 (advance on the physics grid); point naming.

**Milestone 3 — One configuration, one run, one result.**
*Functionality:* `Architecture`, `Conditions`, single wiring function, `simulate`, `simulate_pair`, `simulate_many`, `Result` with selective column recording (§F.2 items 1–4); `riskcps.seams` reduced to the study-specific parts and moved under `studies/`.
*Modules:* new `minepump/`, `run.py`, `result.py`; `station.py` and `seams/build.py` merged; `seams/*` and the viewers repointed.
*Depends on:* 2. *Tests:* reference executions reproduced through `simulate`; the Attention-DSE adapter still returns the same records for a fixed set of inputs; timing check.
*Done when:* §H.3 examples 1–4 run as written and the old entry points are thin wrappers or removed.
*Decisions:* what remains part of the benchmark and what is study-specific (J.2).

**Milestone 4 — Physical decisions, implemented as approved.**
*Functionality:* each of J.2's physical items, as an explicit, documented option with its default: pump spin-up/down model and energy; loss-of-signal behaviour of controller and pump; methane burst distribution; inflow persistence per unit time; interlock fidelity. Possibly new alternatives (redundant sensors, standby pump) if wanted.
*Modules:* `components/*`, `minepump/architecture.py`.
*Depends on:* 3 and your decisions. *Tests:* one behavioural test per decision; reference executions regenerated under a new identifier.
*Done when:* every assumption of §C.4 is either sourced, changed, or stated as an assumption in the public documentation.
*Decisions:* all of J.2 (physical).

**Milestone 5 — Requirements as an offer, not an obligation.**
*Functionality:* `simulate` computes no requirement; `requirements.evaluate(result, set)` offers the original five and P1–P5; metrics always available.
*Modules:* `requirements/`. *Depends on:* 3. *Tests:* existing monitor tests and the constructed-trace verification, unchanged.
*Done when:* a user can run without any requirement set and add one afterwards.
*Decisions:* which requirement sets ship with the benchmark.

**Milestone 6 — Adapters.**
*Functionality:* `adapters/dse.py`; `adapters/gym.py` with `DesignEnv` and `ControlEnv` (the latter needs a small externally commanded controller component); optional dependency `gymnasium`.
*Modules:* new `adapters/`, `components/control`. *Depends on:* 3, 5. *Tests:* Gymnasium's environment checker on both; a random-search and a random-policy example; the core imports neither Gymnasium nor any optimiser.
*Done when:* §H.3 examples 5–6 run; an IECON-style RL-DSE loop and a Bayesian-optimisation loop are each shown in under 40 lines.
*Decisions:* observation and action definitions of `ControlEnv`.

**Milestone 7 — Documentation, examples, release.**
*Functionality:* README for the benchmark (not for `main` of September), model description with every parameter and its status, FIBlock quick-start inside RiskCPS, examples run by the tests, a performance script reporting the table of §F.1, automated test run on push, version number, citation file.
*Depends on:* all. *Done when:* a person who has never seen the repository completes examples 1–3 from the README alone.

---

## J. Open decisions and risks

### J.1 Engineering decisions I can reasonably take

- Naming scheme of connection points; module layout of §H.1; column recording and trace indexing.
- Validation and reset of campaigns at attachment; advancing the injector at the start time; prefixing stream names.
- Explicit priority for simultaneous events, keeping today's order.
- Removing the actuator's import from the controller module; making the interlock release an explicit parameter with today's value.
- How `SEAMS2027` and `main` are reconciled technically (I would make `SEAMS2027` the new `main` after Milestone 1: `main` is an ancestor of `SEAMS2027`, so nothing on `main` would be lost).
- Process-pool helper; timing check; examples under test.

### J.2 Physical-model and scientific decisions requiring your approval

1. **Nominal methane safety.** Is it acceptable that a fault-free design violates the electrical-safety requirement in about 1 % of 2-hour executions? Options: bound the burst size or rise rate; keep it and define safety and qualification as statements over many realisations; change the default sensing (the precise sensor showed 0 of 400).
2. **Pump spin-up and spin-down.** Keep the delays as they are, shorten them, shape the residual flow as a decay, or remove them; and whether energy is consumed during spin-up at full power and none during spin-down.
3. **Loss of signal.** Should the controller and the pump fail safe after a timeout, keep the last value (today), or should this be an architectural alternative of the design space?
4. **The interlock's fidelity.** Ideal apart from its sensor (today), or with its own latency, failure modes and connection point; own sensor model or the shared one.
5. **Step size.** Fix dt at 1 s and remove the parameter, or make the environment independent of it.
6. **Per-step fault probability.** Whether FIBlock is advanced on the physics grid, which gives `FailureProbability` a defined meaning.
7. **Scope of the benchmark versus the SEAMS/DSN study.** Which of these ship as part of RiskCPS: the P1–P5 requirement set, the qualification verdict, the reward, the fault catalogue with its default magnitudes, the four operating scenarios.
8. **Further alternatives.** Whether redundancy (duplicated sensors with voting, standby pump), a ventilation component, or changing conditions within an execution are wanted before publication.
9. **The illustrative parameters and the 1.0 % reference** (V3–V5): validate against sources or state as illustrative.
10. **Licence** of RiskCPS (FIBlock-Python is Apache-2.0).

### J.3 External dependencies and FIBlock-Python limitations

- FIBlock's version field and distribution (L1) block a normal installation of RiskCPS.
- No interval / flag helper in FIBlock's log (L4).
- `FailureProbability` is host-step dependent by definition (L5).
- FIBlock's per-value overhead (L8) is the second-largest cost after recording once injectors are attached.
- Python: only 3.9.6 was exercised; PySide6 and the viewers are the parts most likely to need attention on newer versions.
- The Attention-DSE project imports `riskcps.seams.adapter`; any move of that module must keep a working import or be coordinated.

### J.4 Technical risks

- **Unpushed work:** four commits of 15–16 October exist only in the local working copy.
- **Moving the SEAMS layer** may silently change records the other project depends on; mitigated by comparing records for fixed inputs before and after (Milestone 3).
- **Selective recording** changes how tags are stored; the propagation evidence must be shown identical on the reference executions.
- **Payload-level faults on links** change what a delay fault delivers (payload versus whole message); a delayed message's original tags need care.
- **Advancing FIBlock on the physics grid** shifts activation times of faults scheduled between grid points by up to one step; activation tables will differ from today's.
- **Any physical decision of J.2** invalidates earlier evidence produced with the present model; the reference executions must be regenerated and the model given a version that results can cite.
- **Parallel execution** relies on each process importing the same code and FIBlock version; the result's provenance should record both.

---

## The four central questions, answered briefly

1. **What is implemented and how correct and complete is it?** A correct, fast, reproducible single-subsystem mine-pump CPS with two structural alternatives, an optional interlock and distinct command / electrical / hydraulic pump states; six defects (§C.2), eight missing functions (§C.3) and seven assumptions needing validation (§C.4), of which nominal methane safety, the pump's residual flow and loss-of-signal behaviour are the ones that change dependability conclusions.
2. **How to integrate FIBlock-Python properly?** Keep the present connection mechanism; generate connection points from the wiring; add one thin module for validation, flags and the activation table; use FIBlock's own objects and specification as the public fault vocabulary; fix FIBlock's version and distribution, and add one log helper upstream (§D.4–D.5).
3. **What is the simplest fast public API?** `Architecture`, `Conditions`, `simulate` / `simulate_pair` / `simulate_many` returning one `Result`; requirements and rewards computed afterwards by whoever wants them; two optional adapters (plain-data DSE, Gymnasium with separate design and control environments) (§H).
4. **What must be done?** Milestones 0–7 of §I, after the decisions of §J.2.
