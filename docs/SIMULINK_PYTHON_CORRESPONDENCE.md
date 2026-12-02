# Correspondence between the Simulink and the Python implementation of DependBench

DependBench, the mine-pump CPS (a mine drainage pump station with a methane hazard), exists as two executable
implementations of the same exemplar:

- the **Python** implementation (`src/dependbench`, package 0.5.0, with FIBlock-Python 0.3), which defines the system and
  its meaning: model profile `minepump_v2_illustrative`, version 2.0;
- the **Simulink** implementation (`simulink/`, MATLAB R2024b, Simulink, Stateflow, the MATLAB FIBlock toolbox), built
  from the description of the Python one.

This document states what the two have in common and where they legitimately differ. **It makes no claim of numerical
equivalence.** The two share the modelled system: processes, quantities and units, components, controller, architecture
decisions, injection points and observables, under the same names. They differ in how time advances, in their random
number generators, in the semantics of their fault-injection libraries and in what evidence they return. The Python
implementation is the reference wherever the two could be read differently.

Every numerical value of the model is an illustrative benchmark parameter; nothing has been validated against
measurements. Neither implementation contains requirements, objectives or verdicts.

Status of this document: first version, written with the first version of the Simulink implementation. Items marked
**provisional** are choices of that first version that the owner of the exemplar has not yet confirmed. All measured
values were obtained on 26 November 2026; the logs in `simulink/verification/logs/` are those of the repetition of
2 December 2026 with package 0.5.0 under its present name, in which every script passed again.

---

## 1. What the two implementations have in common

### 1.1 Physical processes, quantities and units

| Process | Law (both sides) | Quantities and units | Python | Simulink |
|---|---|---|---|---|
| Water in the sump | `A dh/dt = inflow - discharge`; the pump cannot remove more water than there is | level `h` [m], area `A` [m2], flows [m3/s] | `components.plant.Sump` | `Physical processes/sump` |
| Water inflow | slowly varying background (first-order autoregressive around the scenario mean, correlation time 99.5 s, truncated at zero) plus surges (Poisson arrivals, exponential volume) | [m3/s], surge volume [m3] | `conditions.generate_exogenous` | `dependbench_generate_exogenous.m`, fed through `Environment/water_environment` |
| Methane in the station | one well-mixed volume, clean incoming air: `V dc/dt = q - (Q + q) c` | fraction `c` inside, percentage by volume [%] at every boundary; `V` [m3]; `q`, `Q` [m3/s] | `components.plant.MethaneZone` | `Physical processes/methane_zone` |
| Methane source | background emission plus release events (onset, duration, total volume, constant rate; overlapping events add); stochastic events: Poisson onsets, 120 s, volume `min(Exp(1.5 m3), 4.5 m3)` | [m3/s], [m3] | `generate_exogenous`, `MethaneZone` | `dependbench_generate_exogenous.m`, `Environment/methane_source` |
| Ventilation | asked for an air flow (rated flow or an external schedule); delivers `min(request, rated)` when available, the passive flow otherwise; optional first-order response time; a faulted flow is confined to `[0, rated]` | [m3/s] | `components.plant.Ventilation` | `Actuators/ventilation`, `Environment/ventilation_schedule` |
| Pump motor | energized = command ON, not expired (fail-safe policy), supply available, interlock gate letting power through; rotor speed `dr/dt = (target - r)/tau`, `tau_up` / `tau_down` | speed fraction [1], power [kW] | `components.plant.Pump` | `Actuators/pump_motor` |
| Pump hydraulics | `Q(r) = Q_rated sqrt(max(H0 r^2 - Hs, 0) / (H0 - Hs))`: no discharge below the cut-off speed `sqrt(Hs/H0)` | [m3/s], heads [m] | `components.plant.pump_flow` | `Actuators/pump_hydraulics` |

The parameter names and values are the same on both sides. The Python key `pump.rated_flow_m3_s` is the MATLAB field
`pump.rated_flow_m3_s` of the structure returned by `dependbench_parameters.m` (and of `P` in the model). The four
scenarios (`nominal`, `low_demand`, `high_demand`, `high_methane`) have the same names and values.

### 1.2 Components and their connections

| Component (Python node) | Role | Simulink block |
|---|---|---|
| `water_environment`, `methane_source` | exogenous inputs | `Environment/water_environment`, `Environment/methane_source` |
| `sump`, `methane_zone` | physical processes | `Physical processes/sump`, `Physical processes/methane_zone` |
| `water_sensor`, `methane_sensor` | sample at their period, add white Gaussian noise, send the reading | `Sensors/water_sensor`, `Sensors/methane_sensor` |
| `water_link`, `methane_link` or `sensor_link` | sensor readings to the controller, fixed latency | `Network/sensor communication` (variant `independent` or `shared`) |
| `command_link` | commands to the pump, fixed latency | `Network/command_link` |
| `supervisory_controller` | five-state logic on the readings last delivered | `Control/supervisory_controller` with the Stateflow chart `Logic` |
| `methane_interlock_sensor`, `methane_interlock_gate` | optional independent protection: own sensor, wired directly, and a gate in the motor's supply | `Protection/methane interlock` (variant `none` or `local`) |
| `pump_motor`, `pump_hydraulics`, `ventilation` | actuators | `Actuators/pump_motor`, `Actuators/pump_hydraulics`, `Actuators/ventilation` |

On both sides a reading or a command travels as a **message that carries the time at which it was sampled** (Python: a
`Message` object; Simulink: a signal vector `[value, sampling time, valid]`). A receiver keeps the last valid message and
knows its age, `now - sampling time`; a message that is lost is *absent*, the receiver keeps what it had and its age
grows. A value fault on a payload keeps the sampling time, so old content cannot look fresh.

The causal order is the same: physical state, sensing, transport, decision, command transport, motor, hydraulics, sump.

### 1.3 Controller

| Aspect | Both sides |
|---|---|
| States | `Stopped`, `Ready`, `Running`, `WaterLowStopped`, `MethaneHighStopped` (Simulink records them as 0 to 4) |
| Transitions | `Stopped -> Ready`; `Ready -> Running` when water `>= water_high_m` and methane `< methane_inhibit_pct`; `Running -> MethaneHighStopped` when methane `>= inhibit` (checked first), `Running -> WaterLowStopped` when water `<= water_low_m`; `WaterLowStopped -> MethaneHighStopped` when methane `>= inhibit` (first), `-> Running` when water `>= high`; `MethaneHighStopped -> Ready` when methane `<= methane_release_pct` |
| Decisions | every `controller.period_s` (5 s), the first one period after the start, on the readings delivered so far; until both readings have arrived once the controller waits in `Ready` and sends no command |
| Command | ON exactly in `Running`, sent as a message at every decision |
| Expired reading | age `>=` timeout. `hold_last`: used and reported stale. `fail_safe_on_timeout`: methane treated as at the inhibition level, water treated as low |
| `stuck` | status flag, time in one state `> controller.stuck_after_s`; it triggers nothing |
| Pump | an expired command de-energizes the motor under `fail_safe_on_timeout`, is kept under `hold_last` |
| Interlock | inhibits at or above `interlock_inhibit_pct`, releases at or below inhibit minus hysteresis; under `fail_safe_on_timeout` it also inhibits while it has no reading or an expired one |

In Simulink the expiry policy is computed by blocks in front of the chart (`water expiry policy`, `methane expiry
policy`: age, expiry flag, and the value used, which is `-Inf` / `Inf` when the reading is not trusted); the chart
holds the five states and their transitions only.

**Replacing the controller.** Python lets a researcher supply their own decision logic (`dbench.simulate(controller=...)`,
`src/dependbench/control.py`): everything around the decision stays. The corresponding place in Simulink is the chart
`Control/supervisory_controller/Logic`. Its inputs are the two values on which the decision is taken, whether both
readings have arrived, the time and the four thresholds; its outputs are the state, the command and the time at which
the state was entered. A researcher replaces the content of that chart (or the function `build_logic_chart` in
`build_dependbench_model.m`, since the model is generated) and keeps its ports; reception, ages and expiry, the command's
injection point and the command link stay as they are. Logic that should see the raw readings with their sampling
times and ages, as Python's `ControllerObservation` offers them, can take them from the outputs of the two reception
blocks beside the chart. Nothing has been built for this beyond the chart itself; a logic that issues *no* command at
a decision (Python: return `None`) would need one more output of the chart.

### 1.4 Architecture decisions

`dependbench_architecture.m` has the same 22 decisions, options, defaults and constraints as `dependbench.Architecture`:

| Kind | Decisions (same names on both sides) | Selected in Simulink by |
|---|---|---|
| structure | `comm_topology` (independent, shared), `methane_interlock` (none, local) | variant subsystems chosen by name |
| component variants | `water_sensor`, `methane_sensor`, `interlock_sensor` (basic, precise), `link` (fast, slow), `pump` (standard, large), `ventilation` (baseline) | parameter values |
| treatment of old information | `methane_stale_policy`, `water_stale_policy`, `command_stale_policy`, `interlock_stale_policy` (`fail_safe_on_timeout`, `hold_last`) | parameter values |
| thresholds and time-outs | `water_high_m`, `water_low_m`, `methane_inhibit_pct`, `methane_release_pct`, `interlock_inhibit_pct`, `interlock_hysteresis_pct`, `methane_timeout_s`, `water_timeout_s`, `command_timeout_s`, `interlock_timeout_s` | parameter values |
| component parameters | `overrides`, e.g. `{'pump.rated_flow_m3_s', 0.025}` | parameter values |

Constraints, checked before anything runs: `water_low_m < water_high_m`; `methane_release_pct < methane_inhibit_pct`;
`0 <= interlock_hysteresis_pct <= interlock_inhibit_pct`. No alternative requires editing the diagram.
Conditions (`dependbench_conditions.m`) have the fields of `dependbench.Conditions`: scenario, horizon, explicit release events,
ventilation schedule, initial state, reported methane levels, environmental overrides.

### 1.5 Injection points

The 27 points of `dependbench.injection_points()` exist under the same names (`dependbench_injection_points.m`); 19, 18, 24 or
23 of them are present depending on topology and interlock, as in Python. At each point sits one block of the MATLAB
FIBlock toolbox, named after the point.

| Point | Kind | Present when | The Simulink injector is executed once per |
|---|---|---|---|
| `ventilation.request_m3_s`, `ventilation.actual_m3_s` | number | always | solver step |
| `ventilation.available` | 0/1 | always | solver step |
| `pump.power_available` | 0/1 | always | solver step |
| `pump.capacity_m3_s` | number | always | solver step |
| `pump.command_received` | 0/1, may be absent | always | command arriving at the pump |
| `controller.water_input_m`, `controller.methane_input_pct` | number, may be absent | always | reading arriving at the controller |
| `controller.command` | 0/1, may be absent | always | controller decision |
| `command_link.payload` | 0/1 | always | command sent |
| `command_link.message` | message | always | command sent |
| `water_link.payload_m`, `methane_link.payload_pct` | number | independent links | reading sent |
| `water_link.message`, `methane_link.message` | message | independent links | reading sent |
| `sensor_link.water_payload_m`, `sensor_link.methane_payload_pct` | number | shared link | reading sent |
| `sensor_link.message` | message | shared link | reading sent by either sensor |
| `water_sensor.input_m`, `methane_sensor.input_pct` | number | always | sensor sample |
| `water_sensor.reading_m`, `methane_sensor.reading_pct` | number, may be absent | always | sensor sample |
| `interlock_sensor.input_pct` | number | interlock | interlock sensor sample |
| `interlock_sensor.reading_pct`, `interlock.sensor_input_pct` | number, may be absent | interlock | interlock sensor sample |
| `interlock.enable`, `interlock.gate` | 0/1 | interlock | solver step |

### 1.6 Observable quantities

All 33 signals of `dependbench.signal_registry()` are recorded in Simulink under the same names. In the model, in the
recorded data and in `result.signals` the dot is written as two underscores (`sump.level_m` is
`sump__level_m`), because a MATLAB field name cannot contain a dot; `dependbench_signal(result, 'sump.level_m')` takes the
Python name. True physical values and measured ones are distinct signals on both sides
(`methane.concentration_pct` is the true concentration, `methane_sensor.reading_pct` a reading).

| Group | Signals (same names) |
|---|---|
| water | `sump.level_m`, `sump.inflow_background_m3_s`, `sump.inflow_total_m3_s`, `sump.surge_m3` |
| methane and ventilation | `methane.concentration_pct`, `methane.emission_m3_s`, `ventilation.request_m3_s`, `ventilation.available`, `ventilation.raw_actual_m3_s`, `ventilation.actual_m3_s` |
| pump | `pump.command`, `pump.command_age_s`, `pump.energized`, `pump.power_kw`, `pump.speed_fraction`, `pump.hydraulic_active`, `pump.discharge_m3_s` |
| controller | `controller.water_input_m`, `controller.methane_input_pct`, `controller.state`, `controller.command`, `controller.methane_stale`, `controller.water_stale`, `controller.methane_age_s`, `controller.water_age_s`, `controller.stuck` |
| sensors | `water_sensor.reading_m`, `methane_sensor.reading_pct`, `interlock_sensor.reading_pct` |
| interlock | `interlock.sensor_reading_pct`, `interlock.inhibit`, `interlock.gate_open`, `interlock.input_age_s` |
| Simulink only | `sump.water_incoming_m3`, `sump.water_removed_m3`, `methane.emitted_m3`, `methane.exhausted_m3`, `ventilation.air_volume_m3` (running totals), `controller.water_effective_m`, `controller.methane_effective_pct`, `controller.readings_available` (what the decision was taken on) |

How samples are to be read differs (section 2.1). Two signals of the same name differ slightly in meaning:
`pump.discharge_m3_s` and `pump.hydraulic_active` are the values at the sample's instant in Simulink and the mean over
the physics step in Python; `controller.state` is a number in Simulink and a name in Python.

`result.metrics` has the names and definitions of Python's `Result.metrics`: `water_incoming_m3`, `water_removed_m3`,
`water_balance_residual_m3`, `peak_water_level_m`, `final_water_level_m`, `time_above_flood_level_s`,
`pump_electrical_energy_kwh`, `motor_energized_s`, `pump_discharging_s`, `motor_energization_changes`,
`peak_methane_pct`, `final_methane_pct`, `methane_time_above_<level>pct_s`, `motor_energized_above_<level>pct_s`,
`methane_emitted_m3`, `methane_exhausted_m3`, `methane_mass_balance_residual_m3`, `ventilation_air_volume_m3`,
`controller_transitions`, `messages_sent`, `messages_delivered`, `messages_dropped`, `faults_configured`,
`faults_activated`. Python's `faults_effective` has no Simulink counterpart (section 2.5).

---

## 2. Legitimate differences

### 2.1 Time base and order of actions

| | Python | Simulink |
|---|---|---|
| Advance of time | one scheduler of discrete events; the physics advances in steps of `physics_dt_s` (1 s) | fixed-step solver, step 0.5 s (a setting); sensors, controller and links are sampled blocks at their own periods |
| Physical states | closed-form update over each step (methane and rotor speed exact; discharge of a step = mean of the head curve at its two ends) | continuous states integrated by a fourth-order fixed-step method (`ode4`) |
| Order at one instant | fixed priorities: fault clock, deliveries, decision, sensing, physics, bookkeeping | data flow: physical state, sensing, links, decision, command link, motor; then the states are integrated to the next step |
| Electrical state of the motor | changes on the physics grid (whole seconds by default) | changes on the solver grid (0.5 s by default) |
| Time stamps | a state at the end of a step and a quantity that held during a step are both stamped with the END of the step; samples at `dt, 2 dt, ...` | a quantity is stamped with the instant at which it holds, or from which it holds; samples at `0, h, 2h, ...` |
| A methane release that starts or ends inside a step | the step is split at the edge | the edge is spread over the solver step that contains it (the emitted volume is exact) |
| A sump running dry | the water removed in a step is limited exactly | the level is held at zero and the discharge is limited to the inflow; the step in which the sump runs dry is not split |

Consequences that a reader of results should know:

- With the fast link (latency 0.5 s) a command decided at `T` reaches the pump at `T + 0.5 s`. In Python the motor
  reacts at the next physics step, `T + 1 s`; in Simulink at `T + 0.5 s`. The motor therefore switches **0.5 s
  earlier in Simulink**. With the slow link (2 s) the instants coincide. Setting Python's `physics_dt_s` to 0.5 s
  removes the difference (section 3, case 1b).
- To compare a quantity that holds during a step, shift by one step: Python's value at `t` corresponds to Simulink's
  value at `t - dt`.
- Counts of time (`methane_time_above_1pct_s`, `motor_energized_s`, ...) are multiples of 1 s in Python and of 0.5 s
  in Simulink; peaks are taken over samples 1 s apart in Python and 0.5 s apart in Simulink.
- Not reproduced, and of consequence only for a link latency of 0 (not a documented variant): in Python a controller
  decision precedes the sensor samples of the same instant; in Simulink a reading sent with zero latency would be seen
  by a decision at the same instant. **Not verified.**
- The Simulink implementation needs every period and latency to be a whole number of solver steps, and
  `pump.tau_up_s`, `pump.tau_down_s > 0` (Python also accepts 0 = immediate). With a ventilation response time above 0
  Python uses the exact mean flow of the step, Simulink the flow at the start of the solver step.

### 2.2 Random number generators

| Random input | Python | Simulink |
|---|---|---|
| Environment (initial state, inflow, surges, releases) | NumPy generators, one named stream per process, derived from the seed | MATLAB generators (`mrg32k3a`), one independent stream per process, from the seed |
| Sensor noise | NumPy stream per sensor, drawn at every sample | Simulink `Random Number` block per sensor, seeded from the seed |
| Fault events and effects | FIBlock-Python streams from a fault seed derived from the seed (or given) | MATLAB's global generator, seeded with `fault_seed` (default: the seed) at the start of each execution; all injectors draw from it in the order of their execution |

**For the same seed the two implementations do not produce the same realisation.** The laws are the same: over 400
seeds the sample statistics of the MATLAB generator lie within four standard errors of the laws and agree with the
same statistics of the Python generator (log V09). On both sides the environment depends on conditions and seed only,
not on the architecture or the faults, and a fault never shifts the noise of later samples.

### 2.3 How the environment is supplied

Python draws the environment inside `simulate` (`generate_exogenous`) and identifies it by a digest. In Simulink the
MATLAB function `dependbench_generate_exogenous(cond, seed)` returns it as data, `dependbench_resolve` turns it into time
series, and the model reads them; `run_dependbench_pair` gives one environment to the fault-free and the faulty execution.
An environment exported from Python (`simulink/python/export_exogenous.py`) can be loaded
(`dependbench_load_exogenous.m`) and run, so that **one identical environment can be run in both implementations**; the
sensors' noise is not part of it. Simulink has no digests or identifiers of executions.

### 2.4 Fault library semantics, per fault kind

The Python side uses FIBlock-Python, the Simulink side the MATLAB FIBlock toolbox, unmodified. They are two libraries
with related but not identical semantics. Correspondence is stated only where it exists.

| Intended fault | FIBlock-Python | MATLAB FIBlock (as used here) | Correspondence |
|---|---|---|---|
| constant error added | `Bias(b)` | `'Sensor: Offset'`, value `b` | corresponds |
| value forced to a constant (stuck at a value; command forced ON/OFF; supply lost) | `StuckAt(v)` | `'Network: Package drop'`, value `v`: the value is REPLACED by the constant | corresponds in effect; the names differ |
| value held at what it was | `Freeze()` | `'Sensor: Stuck-at fault'`: holds the value at activation | corresponds |
| message lost | `PacketLoss(1.0)` at a `*.message` point: the message is absent | any fault at a `*.message` point: while the injector's flag is 1, messages sent on the link are not delivered (`'Network: Package drop'` is required as the type; its value is not used) | corresponds (measured: same messages lost, same decisions affected; section 3, case 4) |
| reading or command absent at a value point | `PacketLoss(1.0)` at a point that may be absent | `'Network: Package drop'` with the value `NaN` at a point that may be absent: the model reads NaN as "nothing passed" | corresponds; the reading of NaN is a convention of this model, not of the toolbox (**provisional**) |
| a fraction of the messages lost | `PacketLoss(p)`: each message independently | `'Failure probability'` with a short `'Constant time'` at a `*.message` point | approximately: after a loss the next message cannot be lost |
| random error at every value | `Noise(sigma)`: additive, normal by default | `'Sensor: Noise'`: uniform within plus or minus a percentage of the value | approximately (`Noise(value, relative=True, distribution=Uniform(-1, 1))` is the same law) |
| values arrive late | `Delay(d)`: each value delivered `d` later | `'Network: Time delay'`: the value at activation is held while the fault is active and a lag of the fault's length (less one sample) REMAINS afterwards | does not correspond |
| multiplicative loss | `Gain(g)` | none; where the correct value is a constant (`pump.capacity_m3_s`), `'Network: Package drop'` with `g` times that constant | Python only, except as noted |
| error growing with time | `Drift(s)` | none | Python only |
| old message repeated | `Freeze()` at a `*.message` point | none | Python only |
| bits inverted | `BitFlip` (refused at every point of DependBench) | `'Hardware: Bit flips'`; for 64-bit values only bits among the lowest 32 are inverted, so a number changes by less than 1e-6 of its value | Simulink only, with negligible effect |

| When a fault starts and how long it lasts | FIBlock-Python | MATLAB FIBlock |
|---|---|---|
| at a given time | `Deterministic(t)`: active from the first tick of the fault clock at or after `t` | `'Deterministic'`: starts when the time EQUALS `t` at an execution of the injector; `run_dependbench` refuses a time that is not such an instant |
| at random | `FailureProbability(p)` per tick of one clock (the physics step); `FailureRate` per second | `'Failure probability'` per execution of that injector, whose period depends on the point (section 1.5) |
| mean time to failure / to repair | distributions as configured | normal law with a standard deviation of 1 s around the mean, so nearly fixed times for means far above 1 s |
| duration | `Once`, `ConstantTime`, `InfiniteTime`, `MeanTimeToRepair`, `DurationDistribution` | `'Once'`, `'Constant time'`, `'Infinite time'`, `'Mean Time To Repair'` |
| chaining | `Trigger(by=name, delay=...)` | through the block's second input, not wired in this model (held at 0) |

One injector sits at each point on both sides. `'Failure rate distribution'` and `'Manual'` events of the toolbox are
not offered by `dependbench_fault`. **Provisional:** each Simulink injector is executed at the rate of the value it sits
on (per sample, per message, per decision, per solver step), which keeps a disabled injector without any effect on the
signal and gives "once" and "per execution" the meaning "one sample" or "one message"; it makes a failure probability
per execution correspond to different rates per second at different points.

**One scenario for both sides.** For the part in which a fault means the same in both libraries there is a common
description: a small JSON file listing faults of four kinds (`offset`, `forced_value`, `held_value`, `absent`), each
with a point, a start time and a duration. `dependbench.adapters.common_faults.faults_from_common(file)` turns it into
FIBlock-Python injectors and `simulink/dependbench_common_faults.m` into a fault scenario for `run_dependbench`. The example
`simulink/examples/common_fault_scenario.json` gives the same activation windows and the same 30 lost messages on both
sides (`tests/test_adapters.py`; `simulink/verification/v10_common_faults.m`). Noise, delay, gain, drift, bit flips,
repeated messages and every randomly timed fault are left out of the common description on purpose, because the two
libraries differ there.

**Start times.** In the common description a start time means "from the first execution of the injector at or after
this time", which is how the Python side reads it; `run_dependbench(..., 'align_fault_starts', true)` (used by
`run_dependbench_transfer`) applies the same reading on the Simulink side and shortens a constant duration by the shift.
Without that option a start time that is not an execution instant of the injector is refused.

### 2.5 Evidence of fault activation

| | Python | Simulink |
|---|---|---|
| Activation | per injector: configured, activated, scheduled / activated / deactivated times, intervals | per injector: the toolbox's flag at every execution (`result.fault_flags`), and from it activated, first and last active instant, number of active executions (`result.faults`) |
| Effect | `effective`: whether a value was changed, suppressed or delayed, with the instants | none: the flag says that the fault was active, not that it changed anything |
| Propagation | fault tags carried with values; components reached (`affected`), events | none |
| Flag of every injector | on the fault clock | recorded for all injectors of the architecture; all zero in a fault-free execution (verified) |

With the effect `'Once'` the toolbox keeps its flag raised after the single faulty execution; for that effect the flag
is not evidence of how long the fault acted, and a `'Once'` fault at a `*.message` point loses every later message.

### 2.6 What each side offers that the other does not

| Python only | Simulink only |
|---|---|
| fault types `Drift`, `Gain`, true `Delay`, repetition of messages; triggers by name; rates per second | the system as a block diagram and a Stateflow chart that can be opened, read and animated |
| evidence of effect and of propagation; events of an execution; digests and identifiers | the fault type with a lasting lag (`'Network: Time delay'`); bit flips |
| controller logic supplied as a Python object | a solver step below the sampling periods; other fixed-step integration methods as a setting |
| sweeps, comparison of executions, exports, adapters to other libraries, dependency graph | running totals and the values on which each decision was taken, as recorded signals |
| identical results across processes (verified there) | access to the rest of the MATLAB / Simulink environment (not used here) |

### 2.7 Computing time

Measured on the same computer (Apple silicon, macOS), one execution of 7,200 s with all signals recorded: Python
0.08 to 0.13 s; Simulink 0.7 to 1.2 s inside the simulation and 1.3 to 1.6 s per call of `run_dependbench`, after a first
execution of 6 to 17 s in which Simulink prepares the model; starting MATLAB takes about a minute. The Simulink
implementation is for inspection, teaching and cross-checking, not for large campaigns.

---

## 2.8 Taking architectures from Python to Simulink

An architecture found in Python is instantiated in Simulink without editing the diagram and without manual steps:

```python
from dependbench.adapters.simulink import export_transfer
export_transfer("selected.json", {"A": architecture_a, "B": architecture_b},
                conditions={"scenario": "high_methane"}, seeds=[1, 2, 3], faults=None, reference=True)
```

```matlab
results = run_dependbench_transfer('selected.json', 'out', 'simulink_results.json');   % every architecture in every exported environment
t = dependbench_transfer('selected.json');                                             % or only read them, to open and study the model
```

The file carries the decisions and component overrides of each architecture, the conditions, the complete environment
of each seed, optionally a common fault scenario, and optionally what Python obtained. `dependbench_transfer` returns
architectures ready for `run_dependbench`; `load_simulink_results` reads the Simulink results back in Python.

What the transfer preserves and what it does not (`simulink/verification/logs/v11_transfer.log`): with noise-free
sensors (an override) four transferred architectures agree with Python to within 0.0004 m³ of water removed and take
the same controller transitions. With sensor noise each implementation draws its own, and near a threshold that can
decide whether the pump starts at all in a given execution. A transferred architecture is therefore studied in
Simulink over several realisations or with noise-free sensors, not by matching one trace. On an imported environment
the Simulink sensor noise is fixed by the exported seed.

## 3. Measured comparison in identical environments

Script `simulink/verification/v08_python_comparison.m`, log `simulink/verification/logs/v08_python_comparison.log`.
No random input differs between the two sides: the environment is free of random inputs or exported from Python, and
the sensors are noise-free on both sides. **Nothing was tuned to make the numbers agree.**

- Case 1: constant inflow 0.01 m3/s, no surges, releases of 3 m3 (900 s, 120 s long) and 6 m3 (2,200 s, 300 s long),
  initial level 1.8 m, initial methane 0.4 %, 3,600 s, default architecture.
- Case 1b: case 1 with Python's `physics_dt_s = 0.5 s`.
- Case 2: case 1 with the slow link (2 s) and the interlock.
- Case 3: nominal scenario, seed 1, 7,200 s, environment exported from Python (1 surge, 4 release events).
- Case 4: case 3 with every message on the methane link lost from 1,800 s to 2,400 s.

| Quantity (Simulink minus Python) | Case 1 | Case 1b | Case 2 | Case 3 | Case 4 |
|---|---|---|---|---|---|
| controller decisions with a different state | 0 of 720 | 0 of 720 | 0 of 720 | 0 of 1,440 | 0 of 1,440 |
| times of the changes of state | identical | identical | identical | identical | identical |
| motor switching instants | all 0.5 s earlier | identical | identical | all 0.5 s earlier | all 0.5 s earlier |
| water level, largest difference | 1.0 mm | 0.26 mm | 0.12 mm | 1.0 mm | 1.0 mm |
| rotor speed, largest difference | 0.095 | 3e-7 | 3e-7 | 0.095 | 0.095 |
| methane concentration, largest difference | 3e-14 % | 2e-14 % | 3e-14 % | 7e-7 % | 7e-7 % |
| water removed | +0.0092 m3 of 29.5 | -0.0024 m3 | -0.0008 m3 | +0.0092 m3 of 53.0 | +0.0092 m3 |
| motor energized | +0.5 s of 1,494 | 0 | 0 | +0.5 s of 2,669 | +0.5 s |
| peak methane | 0 | 0 | 0 | +0.002 % | +0.002 % |
| time with methane at or above 1 % | -1 s of 753 | 0 | -1 s | -1 s of 606 | -1 s |
| messages sent / delivered / dropped | identical | identical | identical | identical | identical (60 dropped) |
| reading reported expired (case 4) | | | | | same 118 decisions, 1,815 to 2,400 s |
| interlock gate (case 2) | | | 0 of 3,600 steps differ | | |

Explanation of the differences that remain, all by timing and integration:

1. **Motor 0.5 s earlier** with the fast link (section 2.1). It accounts for the rotor speed difference
   (`1 - exp(-0.5/5) = 0.095` during run-up and coast-down), for a level difference of up to
   `0.5 s x 0.02 m3/s / 10 m2 = 1 mm`, and for `+0.5 s` of energized time and `+0.0092 m3` of water removed when the
   execution ends with the motor running. In cases 1b and 2 the instants coincide and these differences vanish.
2. **Discharge during run-up and coast-down**: Python takes the mean of the head curve at the two ends of a step,
   Simulink integrates it with a fourth-order method. This leaves 0.1 to 0.3 mm of level and about 0.001 m3 of water
   per run.
3. **Sampling**: time above a methane level is counted in whole steps (1 s against 0.5 s); the peak of case 3 lies
   between two whole seconds, where only Simulink has a sample.
4. **Release edges inside a step** (case 3): at most 7e-7 % of methane.

In all five cases the controller takes the same decision at every instant, and the same messages are lost in case 4.
This is an observation on these five executions with noise-free sensors. With sensor noise, or when a reading lies
within a millimetre of a threshold, the two implementations can decide differently at single instants.

---

## 4. Verification of the Simulink implementation

Scripts in `simulink/verification/` (`run_all_verification`, about two minutes); the logs supplied with the repository
are in `simulink/verification/logs/` (all eleven scripts, 2 December 2026, all passed), and a run of your own writes to
`simulink/verification/logs_of_my_run/`.

| Log | What was checked | Key numbers |
|---|---|---|
| V01 | methane against the closed form | 0.41601 % at 600 s; equilibrium 0.49751 %; largest difference 8e-15 % without releases, 7e-7 % with release edges off the solver grid; ventilation off for 600 s reproduced within 1e-9 % |
| V02 | water and methane balances | residuals at most 1.3e-12 m3 (water) and 1.5e-11 m3 (methane) in four executions of 7,200 s; dry sump: level never negative, residual 0.0017 m3 in that case |
| V03 | pump | speed within 3.3e-7 of the first-order law (both variants); discharge equal to the head curve at every sample; none below the cut-off speed 0.5774 |
| V04 | controller | 5,760 decisions replayed against the transition table: 0 differences; each of the 7 transitions observed, no other; both expiry policies for methane, water, command and interlock at the expected instants; `stuck` changes nothing |
| V05 | architecture alternatives | 17 architectures run (both topologies, interlock, each variant, each policy, thresholds, overrides); 16 invalid inputs refused |
| V06 | fault injection | all 27 points: flag raised exactly from the scheduled instant for the scheduled time, no other injector active; fault-free model: every flag 0 and every value passes unchanged; six fault types; random events repeatable with the fault seed |
| V07 | matched pair | external inputs, initial state and sensor noise identical in both executions |
| V08 | comparison with Python | section 3 |
| V09 | environment generator | sample statistics over 400 seeds within four standard errors of the laws and consistent with Python's generator |
| V10 | fault scenario written once for both implementations | three faults of `examples/common_fault_scenario.json`: each active from its scheduled instant for its duration, no other injector active; the 30 methane messages of the 300 s window lost, as in Python; a kind that does not mean the same in both libraries (noise) is refused |
| V11 | architectures taken from Python (section 2.8) | every architecture and environment of the exported file is run; the noise-free architectures agree with Python (largest difference in water removed 0.0004 m3); the architecture with sensor noise is run and need not agree |

### Not verified

- Agreement with Python under sensor noise or over many seeds (the realisations differ; no statistical comparison of
  outcomes was made).
- Interactive use: every execution was run without the graphical interface; the diagrams were inspected as images.
- MATLAB releases other than R2024b Update 6; other computers.
- A link latency of 0; solver steps other than 0.5 s and 0.1 s; integration methods other than `ode4`.
- Combinations of fault event and effect other than those in V06 (deterministic with once, constant and infinite
  time; failure probability with mean time to repair; mean time to failure with constant time); chaining of
  injectors.
- Many executions in sequence or in parallel.

### Provisional choices, for the owner of the exemplar

1. NaN read as "nothing passed" at points that may be absent (section 2.4).
2. Each injector executed at the rate of the value it sits on (section 2.4).
3. Observations on the MATLAB FIBlock toolbox, recorded and left as they are (the toolbox was not modified): the flag
   stays raised after `'Once'`; `'Network: Time delay'` leaves a lasting lag; mean times to failure and to repair have
   a standard deviation of 1 s; bit flips reach only the lowest 32 bits of a 64-bit value.
