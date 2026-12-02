# How to use DependBench from your own method

A guide for a developer who connects an independent research method (architecture optimisation, design-space
exploration, reinforcement learning, dependability analysis, testing) to DependBench **without changing DependBench**.

It describes package version 0.5.0 with the physical model `minepump_v2_illustrative` 2.0. Every code block in this
file is executed by `tests/test_how_to_use.py`, in the order in which it appears, so what you read here runs.

This guide is self-contained. The other documents of this folder go deeper: [`API.md`](API.md) (the interface in
compact form), [`REFERENCE_TABLES.md`](REFERENCE_TABLES.md) (every parameter, decision, injection point, signal and
metric, generated from the code), [`PHYSICAL_MODEL.md`](PHYSICAL_MODEL.md) (equations and timing),
[`FIBLOCK_QUICKSTART.md`](FIBLOCK_QUICKSTART.md), [`SCENARIOS_AND_FAULTS.md`](SCENARIOS_AND_FAULTS.md) (sample fault
configurations to copy), [`LIMITATIONS.md`](LIMITATIONS.md). Sweeps, the comparison of two executions, tables and
files, the structure graph in detail and a controller of your own are described in
[`RESEARCH_WORKFLOWS.md`](RESEARCH_WORKFLOWS.md); plotting and the notebook panel in
[`VISUALISATION.md`](VISUALISATION.md); other libraries in [`INTEGRATIONS.md`](INTEGRATIONS.md).

## Contents

0. [What DependBench gives you, and what it leaves to you](#0-what-dependbench-gives-you-and-what-it-leaves-to-you)
1. [Installation and a first check](#1-installation-and-a-first-check)
2. [Architecture](#2-architecture)
3. [Operating conditions](#3-operating-conditions)
4. [Running simulations](#4-running-simulations)
5. [Fault injection](#5-fault-injection)
6. [Results and signals](#6-results-and-signals)
7. [Your own evaluation](#7-your-own-evaluation)
8. [Connecting a search method](#8-connecting-a-search-method)
9. [Reproducibility](#9-reproducibility)
10. [Errors, limitations, common mistakes](#10-errors-limitations-common-mistakes)
11. [Complete example](#11-complete-example)
12. [Quick reference](#12-quick-reference)

---

## 0. What DependBench gives you, and what it leaves to you

DependBench is an executable model of one mine dewatering station: a water sump with stochastic inflow, a ventilated
atmosphere into which methane is released, sensors, communication links, a supervisory controller, an optional
independent methane interlock, a pump, and a ventilation component. You give it three things and get one back:

| You give | Class | What it is |
|---|---|---|
| an **architecture** | `dependbench.Architecture` | which components and connections exist, which component variants, thresholds, timeouts and policies. This is the thing a design method varies. |
| **operating conditions** and a **seed** | `dependbench.Conditions`, an integer | the environment: scenario, duration, time step, and the random realisation of water inflow, surges and methane releases |
| optionally **faults** | FIBlock-Python objects | what goes wrong, where and when |

| You get | Class | What it contains |
|---|---|---|
| a **result** | `dependbench.Result` | signals (true physical state, sensor readings, controller and motor state), events, fault evidence, physical metrics with units, provenance |

**DependBench evaluates nothing.** A result contains no requirement outcome, no robustness value, no reward and no verdict.
Requirements, objectives, statistics and decisions are written by you on the returned data (section 7).

Keep three kinds of cause apart; DependBench does, and records which is which:

- **Environmental inputs (exogenous).** Initial water level and methane concentration, the water inflow of every
  step, surges, and the methane release events. They depend only on `Conditions` and the seed: never on the
  architecture, never on faults. Two executions with the same conditions and seed have identical environmental
  inputs, and say so (`provenance["exogenous_scenario_id"]`).
- **Architecture-dependent behaviour (endogenous).** Water level, methane concentration, readings, controller state,
  motor state, discharge. They result from the environment *and* the architecture. For example the methane
  concentration differs between two architectures with different ventilation flows although the methane released is
  the same.
- **Injected faults.** Changes you impose at named injection points through FIBlock. They act on endogenous
  quantities only; a fault never changes the environmental inputs.

All physical parameters are illustrative benchmark values. Nothing has been validated against measurements and no
regulatory claim is made (section 10).

## 1. Installation and a first check

Requirements: Python 3.9 or later, NumPy, FIBlock-Python ≥ 0.3 (the versions that were tested are listed in
[INSTALLATION.md](INSTALLATION.md)). FIBlock-Python is not on the Python Package Index, so it is installed first from
its repository, then DependBench from the folder of this repository:

```bash
python -m venv .venv
source .venv/bin/activate                                                   # Windows: .venv\Scripts\activate
python -m pip install "fiblock @ git+https://github.com/TagirFabarisov/FIBlock-Py"
python -m pip install .                                                     # ".[gym]" adds the Gymnasium adapter, ".[test]" pytest
```

[INSTALLATION.md](INSTALLATION.md) has the details: optional packages, a check script, common problems.

Check the installation:

```python
import fiblock
import dependbench as dbench

print(dbench.__version__, fiblock.__version__)                  # 0.5.0 and the FIBlock-Python version (0.3 or later)
result = dbench.simulate(seed=1)                                # default architecture, nominal conditions, 7,200 s
print(result)                                               # Result(run_..., minepump_v2_illustrative, seed=1, ...)
print(result.metrics["water_removed_m3"], result.metric_units["water_removed_m3"])      # 48.57465536330982 m3
assert abs(result.metrics["water_removed_m3"] - 48.57465536330982) < 1e-6
```

The last line is a real check: with model version 2.0 the execution of seed 1 gives that number on every platform and
Python version tested ([INSTALLATION.md](INSTALLATION.md) lists them). To run the
project's own tests against your installation: `python -m pytest` in a checkout of the repository.

The code blocks of this guide build on one another: a later block uses the names (`arch`, `cond`, `faults`, ...)
defined in earlier ones, so run them in order from the top. Everything below assumes these imports; `dbench` is the
short name under which the package is imported in all documents and examples (a convention only):

```python
import numpy as np
import dependbench as dbench
from fiblock import (Bias, Gain, Noise, Drift, StuckAt, Freeze, Delay, PacketLoss,           # fault types
                     Deterministic, FailureRate, FailureProbability, Never,                  # fault events (when)
                     ConstantTime, InfiniteTime, MeanTimeToRepair, Once,                     # fault effects (how long)
                     FaultInjector, Campaign, Trigger)
```

## 2. Architecture

### 2.1 What can be chosen

`dbench.design_space()` returns the decisions as plain JSON-compatible data: a `dict` with the keys `schema`,
`model_profile`, `decisions`, `constraints`, `overrides`, `note`.

```python
space = dbench.design_space()
for d in space["decisions"]:
    if d["kind"] == "categorical":
        print(f'{d["name"]:26s} options {d["options"]}  default {d["default"]!r}  structural={d["structural"]}  applies when {d["applicable_when"]}')
    else:
        print(f'{d["name"]:26s} range {d["range"]} {d["unit"]}  default {d["default"]}  applies when {d["applicable_when"]}')
print(space["constraints"])
print([o["name"] for o in space["overrides"]])
```

Each decision is a `dict` with `name`, `kind` (`"categorical"` or `"numerical"`), `options` (categorical) or `range`
(numerical; `[low, high]`, or `None` when the value can be set but no search range has been agreed), `default`,
`structural` (changes which components and connections exist), `unit`, `applicable_when` (`None`, or for example
`{"methane_interlock": "local"}`), `description`.

| Decision | Values (default first) | Meaning |
|---|---|---|
| `comm_topology` | `independent`, `shared` | one link per sensor, or both sensors on one shared link. Structural. |
| `methane_interlock` | `none`, `local` | optional independent protection with its own methane sensor and a gate in the motor supply. Structural. |
| `water_sensor`, `methane_sensor`, `interlock_sensor` | `basic`, `precise` | sampling period 10 s / 5 s, noise 0.05 / 0.01 (m or %) |
| `link` | `fast`, `slow` | latency of every link, 0.5 s / 2 s |
| `pump` | `standard`, `large` | 0.02 m³/s, 5 kW, time constants 5 s / 0.03 m³/s, 8 kW, 8 s |
| `ventilation` | `baseline` | 0.9 m³/s fresh air (the only variant with a value) |
| `methane_stale_policy`, `command_stale_policy`, `interlock_stale_policy` | `fail_safe_on_timeout`, `hold_last` | what happens when information is older than its timeout |
| `water_stale_policy` | `hold_last`, `fail_safe_on_timeout` | the same for the water reading |
| `water_high_m`, `water_low_m` | 2.0, 1.0 m (ranges 1.5–2.6, 0.5–1.4) | controller starts / stops pumping |
| `methane_inhibit_pct`, `methane_release_pct` | 0.8, 0.6 % (ranges 0.6–0.95, 0.3–0.75) | controller inhibits / allows the pump |
| `interlock_inhibit_pct` | 0.9 % (range 0.7–0.95) | interlock cuts the motor supply |
| `interlock_hysteresis_pct` | 0.2 (no range) | interlock releases at inhibit minus this |
| `methane_timeout_s`, `water_timeout_s`, `command_timeout_s`, `interlock_timeout_s` | 25, 30, 25, 25 s (no range) | age at which information counts as expired |

Constraints: `water_low_m < water_high_m`, `methane_release_pct < methane_inhibit_pct`,
`0 <= interlock_hysteresis_pct <= interlock_inhibit_pct`.

Besides the decisions, component parameters can be overridden (`space["overrides"]`, for example
`ventilation.nominal_flow_m3_s`, `pump.tau_down_s`, `link.latency_s`, `water_sensor.noise_std_m`). The full list with
units is in [`REFERENCE_TABLES.md`](REFERENCE_TABLES.md).

### 2.2 Creating an architecture

`dbench.Architecture` is an immutable dataclass; every field has a default, so `dbench.Architecture()` is valid. It is
validated when it is created.

```python
default = dbench.Architecture()
arch = dbench.Architecture(methane_interlock="local", comm_topology="shared", pump="large", water_high_m=2.2,
                       overrides={"ventilation.nominal_flow_m3_s": 1.2, "pump.tau_down_s": 3.0})
same = dbench.Architecture.from_dict({"methane_interlock": "local", "comm_topology": "shared", "pump": "large", "water_high_m": 2.2,
                                  "overrides": {"pump.tau_down_s": 3.0, "ventilation.nominal_flow_m3_s": 1.2}})
assert arch == same and arch.architecture_id == same.architecture_id       # identity does not depend on the order of keys
variant = arch.replace(pump="standard")                                    # a changed copy; arch itself never changes

print(arch.architecture_id)          # 'a_...' : digest of all choices
print(arch.structure_id)             # 'comm_topology=shared|methane_interlock=local' : the structural choices only
print(arch.choices())                # dict of every field (overrides as a dict)
print(arch.to_dict().keys())         # dict_keys(['schema', 'architecture_id', 'structure_id', 'choices'])
print(arch.interlock_release_pct)    # 0.7 = inhibit - hysteresis
```

A random valid architecture, deterministic in its seed (categorical options uniform, numerical decisions uniform over
their range, decisions without a range at their default, constraint violations redrawn):

```python
candidates = [dbench.random_architecture(seed=i) for i in range(5)]
pinned = dbench.random_architecture(seed=7, fixed={"methane_interlock": "local", "pump": "large"})
with_my_ranges = dbench.random_architecture(seed=7, ranges={"methane_timeout_s": (10.0, 60.0)})      # supply a range of your own
assert dbench.random_architecture(seed=3) == dbench.random_architecture(seed=3)
```

### 2.3 Validation

Invalid choices raise `dbench.InvalidArchitecture` (a subclass of `ValueError`) when the architecture is created;
out-of-range override values raise it when the architecture is first used with the model.

```python
for bad in (dict(pump="huge"), dict(water_low_m=2.5), dict(methane_release_pct=0.9), dict(overrides={"pump.colour": 1.0})):
    try:
        dbench.Architecture(**bad)
    except dbench.InvalidArchitecture as e:
        print("InvalidArchitecture:", e)
try:
    dbench.simulate(dbench.Architecture(overrides={"pump.tau_up_s": -1.0}), seed=1)
except dbench.InvalidArchitecture as e:
    print("InvalidArchitecture:", e)
```

To test a candidate without running it, build the graph: `dbench.graph(candidate)` performs the same validation.

### 2.4 The structural graph

`dbench.graph(architecture)` returns the components and their typed connections as plain data, read off a system that was
actually built (so it never names a connection that does not exist).

```python
g = dbench.graph(dbench.Architecture(methane_interlock="local"))
print(g.keys())                              # schema, architecture_id, structure_id, nodes, edges, injection_points
print(sorted(g["nodes"][0]))                 # id, kind, variant, component, parameters, decisions, signals, injection_points, ...
for e in g["edges"]:
    print(f'{e["source_id"]:24s} -> {e["target_id"]:24s} {e["signal"]:22s} {e["data_type"]:8s} points {e["fault_point_ids"]}')
```

Node ids: `water_environment`, `methane_source`, `ventilation`, `methane_zone`, `sump`, `water_sensor`,
`methane_sensor`, `water_link` and `methane_link` (or `sensor_link` in the shared topology), `supervisory_controller`,
`command_link`, `pump_motor`, `pump_hydraulics`, and with the interlock `methane_interlock_sensor`,
`methane_interlock_gate`. Each edge has `source_id`, `target_id`, `signal`, `units`, `data_type`, `latency_semantics`,
`fault_point_id` (the first point on the edge or `None`), `fault_point_ids` (all of them), `signals` (the recorded
signals that show what travels along it) and `architecture_presence_condition`. The injection points on the edges are
exactly the points that exist in that architecture (section 5). Each node also lists its `parameters` with their
values, the architecture `decisions` that concern it, the `signals` it owns, its `injection_points`, and the short
`component` name used in events and as prefix of signal names (`supervisory_controller` is `controller` there; see
[`RESEARCH_WORKFLOWS.md`](RESEARCH_WORKFLOWS.md), section 1).

## 3. Operating conditions

`dbench.Conditions` is an immutable, validated dataclass. `dbench.Conditions()` is the nominal scenario for 7,200 s on a 1 s
grid.

| Field | Default | Meaning |
|---|---|---|
| `profile` | `"minepump_v2_illustrative"` | the model profile (there is one) |
| `scenario` | `"nominal"` | `nominal`, `low_demand`, `high_demand`, `high_methane`: inflow statistics and methane release rate |
| `horizon_s` | `7200.0` | duration in seconds; a whole number of steps |
| `physics_dt_s` | `1.0` | physics step in seconds; must not exceed the controller period (5 s) |
| `inflow_mean_m3_s`, `inflow_std_m3_s`, `methane_release_rate_per_s` | `None` | override the scenario's values |
| `stochastic_releases` | `True` | `False`: no random methane releases |
| `release_events` | `()` | deterministic methane releases `(onset_s, duration_s, total_volume_m3)` |
| `ventilation_schedule` | `()` | external requests `(time_s, requested_flow_m3_s)`: from that time on that air flow is requested |
| `initial_level_m`, `initial_methane_pct` | `None` | fix the initial state instead of drawing it |
| `methane_thresholds_pct` | `(1.0,)` | levels for which "time at or above" metrics are reported (1.0 is always included) |
| `overrides` | `()` | environmental parameters, for example `{"station.volume_m3": 400.0, "sump.surge_rate_per_s": 0.0}` |

```python
nominal = dbench.Conditions()
short = dbench.Conditions(scenario="high_methane", horizon_s=1800.0)
deterministic = dbench.Conditions(horizon_s=900.0, stochastic_releases=False, inflow_std_m3_s=0.0, initial_level_m=2.5, initial_methane_pct=0.3,
                              release_events=[(100.0, 300.0, 6.0)], ventilation_schedule=[(600.0, 0.45)],
                              methane_thresholds_pct=(1.0, 1.5), overrides={"sump.surge_rate_per_s": 0.0})
changed = short.replace(physics_dt_s=0.5)
print(dbench.SCENARIOS["high_methane"])
print(short.environment_values())             # every environmental parameter as it will be used
print(short.conditions_digest, short.n_steps)
try:
    dbench.Conditions(scenario="storm")
except dbench.InvalidConditions as e:
    print("InvalidConditions:", e)
```

**The seed** is a separate argument of the simulation functions: a non-negative integer. Together with the conditions
it fixes the whole environmental realisation. You can look at that realisation without simulating:

```python
exo = dbench.generate_exogenous(short, seed=4)            # dbench.Exogenous
print(exo.initial_level_m, exo.initial_methane_pct)   # m, %
print(exo.inflow_m3_s.shape, exo.surge_m3.shape)      # background inflow and surge volume of every step
print([(round(e.onset_s, 1), e.duration_s, round(e.total_volume_m3, 3), e.event_id) for e in exo.releases])     # dbench.ReleaseEvent
print(exo.exogenous_scenario_id, exo.source_event_digest)
```

Environmental quantities are conditions, not architectural choices: the station volume, the inflow and the methane
source cannot be set through `Architecture`.

## 4. Running simulations

### 4.1 One execution

```text
dbench.simulate(architecture=None, conditions=None, faults=None, seed=0, record="minimal", fault_seed=None) -> dbench.Result
```

- `architecture`: an `Architecture`, or a mapping of its choices, or `None` for the default.
- `conditions`: a `Conditions`, or a mapping of its fields, or `None` for the default.
- `faults`: `None`, a `fiblock.Campaign`, or `{injection point: FaultInjector or list of FaultInjector}` (section 5).
- `seed`: non-negative `int`.
- `record`: `"minimal"` (no signals; metrics, fault evidence, infrequent events), `"all"` (every signal and every
  event), or a list of signal names.
- `fault_seed`: root seed of the fault injector's random streams; derived from `seed` when omitted.

```python
arch = dbench.Architecture(methane_interlock="local")
cond = dbench.Conditions(scenario="high_methane", horizon_s=1800.0)
r = dbench.simulate(arch, cond, seed=4, record=["sump.level_m", "methane.concentration_pct", "pump.energized"])
t, level = r.signal("sump.level_m")
print(len(t), t[0], t[-1], level.min(), level.max())
print(r.metrics["peak_methane_pct"], r.metrics["motor_energized_s"])
quick = dbench.simulate({"pump": "large"}, {"horizon_s": 600.0}, seed=4)           # plain mappings are accepted
```

### 4.2 A matched pair: nominal and faulty

```text
dbench.simulate_pair(architecture=None, faults=None, conditions=None, seed=0, record="minimal", fault_seed=None) -> (dbench.Result, dbench.Result)
```

Runs the execution without faults and the execution with `faults` on the *same environmental realisation object*.
The only difference between the two is the fault configuration.

```python
faults = {"methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(600.0), ConstantTime(600.0), name="methane_reads_low")}
nominal, faulty = dbench.simulate_pair(arch, faults, cond, seed=4, record=["methane.concentration_pct", "methane_sensor.reading_pct", "pump.energized"])
assert nominal.provenance["exogenous_scenario_id"] == faulty.provenance["exogenous_scenario_id"]
assert np.array_equal(nominal.signal("methane.concentration_pct")[1], faulty.signal("methane.concentration_pct")[1])   # this fault does not touch the air
print(faulty.provenance["pair"])              # role, partner_run_id, what was matched, what was varied
print(nominal.metrics["motor_energized_above_1pct_s"], faulty.metrics["motor_energized_above_1pct_s"])
```

### 4.3 Many seeds

```text
dbench.simulate_many(architecture=None, seeds=(), conditions=None, faults=None, workers=1, record="minimal") -> list[dbench.Result]
```

One execution per seed, returned in the order of `seeds`. With `workers > 1` the executions run in separate
processes and give the same results as with `workers=1`.

```python
results = dbench.simulate_many(arch, seeds=[1, 2, 3, 4], conditions=cond)
print([round(x.metrics["water_removed_m3"], 2) for x in results])
parallel = dbench.simulate_many(arch, seeds=[1, 2, 3, 4], conditions=cond, workers=2)
assert [x.digest() for x in results] == [x.digest() for x in parallel]
```

In a script, call `simulate_many(..., workers > 1)` from under `if __name__ == "__main__":` on macOS and Windows
(worker processes import your script), and run the script from a file: a program piped into the interpreter through
standard input cannot start worker processes there, and fails with Python's `BrokenProcessPool`. The fault
configuration must be picklable for `workers > 1`. A failure inside an execution raises `dbench.SimulationError` with the
attribute `.seed`.

`dbench.Experiment(architecture, conditions, faults, seeds, record)` holds the same arguments as one immutable object;
`Experiment.run(workers=1)` is `simulate_many` on it.

### 4.4 Cost

On an Apple M4 with Python 3.9 a 7,200 s execution takes about 45 ms with `record="minimal"`, 69 ms with
`record="all"`, and about 85 executions per second run on ten processes. Measure your machine with
`python scripts/benchmark.py`. Record only the signals you need.

## 5. Fault injection

FIBlock-Python is the only implementation of faults. DependBench provides **injection points**: named places where a
value passes from one component to another. A fault is a FIBlock `FaultInjector(fault_type, event, effect, name=...)`
placed at a point: the *type* says what the error looks like, the *event* when it starts, the *effect* how long it lasts.

### 5.1 Finding the points

```text
dbench.injection_points(architecture=None, profile="minepump_v2_illustrative") -> tuple[dbench.PointInfo, ...]
```

Always returns all 27 points of the model in a stable order; `active_in_architecture` says which exist in the given
architecture (19 in the default one).

```python
points = dbench.injection_points(arch)
for p in points:
    if p.active_in_architecture:
        print(f"{p.id:30s} {p.value_kind:8s} {str(p.unit):5s} may be absent: {p.allows_missing!s:5s} {p.source} -> {p.destination}")
by_id = {p.id: p for p in points}
print(by_id["methane_link.message"].allowed_fault_families)       # ('PacketLoss', 'Delay', 'Freeze')
print(by_id["methane_sensor.reading_pct"].to_dict())
```

`dbench.PointInfo` fields: `id`, `source`, `destination` (graph node ids), `signal`, `value_kind` (`"float"`,
`"boolean"`, `"message"`), `unit`, `allowed_fault_families` (names of FIBlock fault types), `writable`,
`active_in_architecture`, `allows_missing`, `description`.

| Group | Points |
|---|---|
| Sensors | `water_sensor.input_m`, `water_sensor.reading_m`, `methane_sensor.input_pct`, `methane_sensor.reading_pct`, `interlock_sensor.input_pct`, `interlock_sensor.reading_pct` |
| Sensor links, independent topology | `water_link.payload_m`, `water_link.message`, `methane_link.payload_pct`, `methane_link.message` |
| Sensor link, shared topology | `sensor_link.water_payload_m`, `sensor_link.methane_payload_pct`, `sensor_link.message` |
| Controller | `controller.water_input_m`, `controller.methane_input_pct`, `controller.command` |
| Command path | `command_link.payload`, `command_link.message`, `pump.command_received` |
| Pump | `pump.power_available`, `pump.capacity_m3_s` |
| Ventilation | `ventilation.request_m3_s`, `ventilation.available`, `ventilation.actual_m3_s` |
| Interlock | `interlock.sensor_input_pct`, `interlock.enable`, `interlock.gate` |

`*.input_*` is the true value entering a sensor; `*.reading_*` the reading leaving it; `*.payload_*` the number inside a
message on a link; `*.message` the delivery of the message itself.

### 5.2 Which fault type fits which point

| Kind of value | Fault types that apply |
|---|---|
| `float` | `Bias`, `Drift`, `Noise`, `Gain`, `StuckAt(number)`, `Freeze`, `Delay`, `PacketLoss` |
| `boolean` | `StuckAt(True/False)`, `Freeze`, `Delay`, `PacketLoss` |
| `message` | `PacketLoss` (without substitute), `Delay`, `Freeze` (repeats the last message) |

Where `allows_missing` is false (a physical quantity or a state, for example `pump.capacity_m3_s`, `ventilation.*`,
`interlock.gate`), `PacketLoss` needs a `substitute` value and `Delay` needs `gap="hold"`. `BitFlip` is not accepted at
any point. A fault type of your own must derive from one of FIBlock's types. Anything that does not fit is refused
**before** the execution starts (section 10).

### 5.3 Configuring and applying faults

Three equivalent forms: a mapping from point to injector(s), a `fiblock.Campaign`, or FIBlock's plain-data campaign
specification (`Campaign.spec()`, which is also what a result stores in `result.faults.campaign_spec`; giving that
back to `simulate` repeats the execution).

```python
faults = {
    # deterministic window: what, from when, for how long
    "methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(600.0), ConstantTime(300.0), name="methane_reads_low"),
    # stochastic: failure rate per second, random repair time
    "pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1.0 / 600.0), MeanTimeToRepair(120.0), name="pump_wear"),
    # chained: starts 60 s after another injector activates
    "command_link.message": FaultInjector(PacketLoss(1.0), Never(), ConstantTime(120.0), trigger=Trigger(by="methane_reads_low", delay=60.0), name="command_lost"),
    # several injectors at one point: give a list
    "interlock.gate": [FaultInjector(StuckAt(True), Deterministic(1200.0), ConstantTime(200.0), name="gate_stuck_letting_power_through")],
}
r = dbench.simulate(arch, cond, faults, seed=4, record="all")

campaign = Campaign({"ventilation.actual_m3_s": FaultInjector(Gain(0.4), Deterministic(300.0), ConstantTime(600.0), name="weak_air")}, seed=123)
r2 = dbench.simulate(arch, cond, campaign, seed=4)
r3 = dbench.simulate(arch, cond, campaign, seed=5)        # the same campaign object can be reused; it is never modified
assert campaign.t == 0.0 and len(campaign.log) == 0
```

DependBench copies your objects for every execution, wires the copies to the points, and seeds their random streams from
the execution's `seed` (the seed of a `Campaign` you pass is recorded but not used). Give injectors names: evidence is
retrieved by name. Names must be unique within one execution.

Timing: the fault injector is advanced once per physics step, the first time at `t = 0`. A fault scheduled at 100.3 s
on a 1 s grid becomes active at 101 s; a fault scheduled at 0 is active from the first instant. A fault active at tick
`T` acts on the physics step that starts at `T` and on every sample, message and decision from `T` on.
`FailureProbability(p)` is a probability per tick; `FailureRate(rate)` is a rate per second and does not depend on
the step.

### 5.4 Configured, activated, effective

Three different facts about an injector in one execution:

- **configured**: it is in your fault configuration;
- **activated**: FIBlock made it active at least once (`activated_s` is not `None`);
- **effective**: it actually changed, suppressed or delayed at least one value (`observed_effect`, `modified_count`).

A `Bias(0.0)` is activated and never effective. A packet loss during which nothing was sent is activated and not
effective. A lost message is an effect, although no value appears downstream.

```python
fr = r.faults                                         # dbench.FaultResults
print(fr.names())
for row in fr.summary():                              # list of dicts, one per injector
    print(row)
a = fr.activation("methane_reads_low")                # dbench.FaultActivation
print(a.point, a.fault_type, a.scheduled_s, a.activated_s, a.deactivated_s)
print(a.first_modified_s, a.last_modified_s, a.modified_count, a.observed_effect, a.active_at_end)
print(a.intervals)                                    # ((start_s, end_s or None), ...): every active interval
print(a.configured_event, a.configured_effect)        # FIBlock's own plain-data description

tick, active = fr.flag("pump_wear")                   # active state at every tick of the injection clock (0, dt, ..., horizon)
tick, changed = fr.effect_flag("pump_wear")           # True at tick t when a value was changed during [t, t + dt)
print(int(active.sum()), int(changed.sum()), fr.effect_times("pump_wear")[:5])
print(fr.affected("methane_reads_low"))               # {component: first time its values carried the fault's tag}
print([(e.time_s, e.component, e.kind) for e in r.events(fault="methane_reads_low")][:5])
print(len(fr.log), fr.campaign_spec["points"].keys())  # FIBlock's activation / deactivation records and its specification
print(r.metrics["faults_configured"], r.metrics["faults_activated"], r.metrics["faults_effective"])
```

`dbench.FaultActivation` fields: `name`, `point`, `fault_type`, `configured_event`, `configured_effect`, `scheduled_s`,
`activated_s` (first activation), `deactivated_s` (last deactivation; `None` if never active or still active at the
end), `first_modified_s`, `last_modified_s`, `modified_count`, `active_at_end`, `observed_effect`, `intervals`,
`provenance`; property `activated`.

`affected(name)` reports where the fault's tag was seen. The tag travels with messages, decisions and the physical
quantities they drive; it is evidence of a possible path of influence, not a proof of cause.

## 6. Results and signals

### 6.1 The result object

| Member | Type | Content |
|---|---|---|
| `run_id` | `str` | identity of the execution: digest over package version, model profile, architecture, conditions, seed, fault seed, fault specification |
| `schema_version` | `str` | `"dependbench-result-1"` |
| `architecture` | mapping | `schema`, `architecture_id`, `structure_id`, `choices`, `components` (every component value as used) |
| `conditions` | mapping | `schema`, `conditions_digest`, `settings`, `parameters` (every environmental value as used), `model_profile`, `exogenous_scenario_id`, `source_event_digest` |
| `times` | mapping | `physics_dt_s`, `horizon_s`, `n_steps`, `timing`, `grid`, `injection_clock_period_s`, `injection_clock_first_tick_s` |
| `signal(name)` | `(ndarray, ndarray)` | times in seconds and values, read-only |
| `signals(names=None)` | `dict` | recorded signals as `{name: (times, values)}` |
| `recorded()` | `list[str]` | names of the recorded signals |
| `registry` | mapping `name -> dbench.SignalInfo` | every signal of this architecture, recorded or not |
| `unit(name)` | `str` or `None` | unit of a signal or a metric |
| `events(kind=None, component=None, fault=None)` | `tuple[dbench.Event, ...]` | time-ordered events |
| `faults` | `dbench.FaultResults` | section 5.4 |
| `metrics`, `metric_units` | mappings | physical quantities and counts, with units |
| `details` | mapping | `initial` (initial water level and methane), `links`, `sensors`, `controller`, `ventilation`, `interlock`, `releases`, `surges` |
| `provenance` | mapping | section 9 |
| `digest` or `digest()` | `str` | digest of everything the execution produced; equal digests mean equal outcome |
| `summary()` | `dict` | identity, metrics, units, fault summary (no signals) |
| `save(path)`, `Result.load(path)` | | section 9.4 |

All mappings and arrays are read-only.

### 6.2 Signals, time stamps, units

`dbench.signal_registry(architecture)` lists the signals of an architecture; `result.registry` is the same for a result.

```python
registry = dbench.signal_registry(arch)                   # dict name -> dbench.SignalInfo
for name, info in registry.items():
    print(f"{name:34s} {str(info.unit):5s} {info.dtype:5s} {info.sampling:13s} {info.nature:10s} owner {info.source}")
```

`dbench.SignalInfo` fields: `name`, `unit`, `dtype` (`"float"`, `"bool"`, `"str"`), `source` (graph node id), `sampling`,
`nature` (`"physical"` = true plant state, `"measured"` = a reading, `"control"`, `"electrical"`, `"external"`),
`description`.

**Sampling decides how to read the time stamps.**

- `step_end`: one value per physics step; the value is the state **at** the sample's time. Times are
  `dt, 2·dt, …, horizon` (the initial state is in `result.details["initial"]`).
- `step_interval`: one value per physics step; the value **held during the step that ends** at the sample's time.
- `event`: one value per occurrence, with its own time stamps (a sensor's sampling instants, a controller's decisions).

All per-step signals share the same time array, so `energized[k]` (during the step ending at `t[k]`) pairs with
`methane[k]` (at `t[k]`).

| Signal | Unit | Type | Sampling | Meaning |
|---|---|---|---|---|
| `sump.level_m` | m | float | step_end | true water level |
| `sump.inflow_background_m3_s`, `sump.inflow_total_m3_s` | m³/s | float | step_interval | inflow without / with surges |
| `sump.surge_m3` | m³ | float | event | volume of each surge |
| `methane.concentration_pct` | % by volume | float | step_end | **true** methane concentration |
| `methane.emission_m3_s` | m³/s | float | step_interval | methane entering the station |
| `ventilation.request_m3_s`, `ventilation.actual_m3_s`, `ventilation.raw_actual_m3_s` | m³/s | float | step_interval | requested, delivered, and delivered-before-saturation air flow |
| `ventilation.available` | – | bool | step_interval | ventilation able to run |
| `pump.command` | – | bool | step_interval | command last delivered to the pump (may be old) |
| `pump.command_age_s` | s | float | step_interval | age of that command; NaN before the first |
| `pump.energized` | – | bool | step_interval | motor actually supplied with power |
| `pump.power_kw` | kW | float | step_interval | electrical input |
| `pump.speed_fraction` | 1 | float | step_end | rotor speed, 0 to 1 |
| `pump.hydraulic_active` | – | bool | step_interval | speed above the cut-off, pump able to deliver |
| `pump.discharge_m3_s` | m³/s | float | step_interval | water actually removed |
| `water_sensor.reading_m`, `methane_sensor.reading_pct`, `interlock_sensor.reading_pct` | m, %, % | float | event | readings as sent (**measured**, with noise and faults) |
| `controller.water_input_m`, `controller.methane_input_pct` | m, % | float | event | readings as delivered to the controller |
| `controller.state` | – | str | event | `Stopped`, `Ready`, `Running`, `WaterLowStopped`, `MethaneHighStopped`, at each decision |
| `controller.command` | – | bool | event | command issued at each decision |
| `controller.methane_stale`, `controller.water_stale`, `controller.stuck` | – | bool | event | reading expired; status flag |
| `controller.methane_age_s`, `controller.water_age_s` | s | float | event | age of the readings at each decision |
| `interlock.inhibit`, `interlock.gate_open` | – | bool | step_interval | interlock demands a cut; gate lets power through (`True`) |
| `interlock.input_age_s` | s | float | step_interval | age of the interlock's reading; NaN before the first |
| `interlock.sensor_reading_pct` | % | float | event | reading as received by the interlock |

The interlock's signals exist only with `methane_interlock="local"`. Four different things about the pump must not be
confused: `pump.command` (what it was told), `pump.energized` (whether the motor has power), `pump.speed_fraction`
(whether it turns), `pump.discharge_m3_s` (whether water leaves).

```python
full = dbench.simulate(arch, cond, faults, seed=4, record="all")
t, methane = full.signal("methane.concentration_pct")            # float64 arrays, length n_steps
_, energized = full.signal("pump.energized")                     # bool array on the same time grid
ts, reading = full.signal("methane_sensor.reading_pct")          # its own time stamps (every 10 s)
td, state = full.signal("controller.state")                      # array of str at the decision instants (every 5 s)
print(full.registry["methane.concentration_pct"].unit, full.unit("pump.discharge_m3_s"), full.unit("water_removed_m3"))
print(t[:3], ts[:3], td[:3], state[:3])
print(full.details["initial"])                                   # {'water_level_m': ..., 'methane_pct': ...}

# a per-step signal resampled at event times, and an event signal held on the step grid
methane_at_readings = methane[np.searchsorted(t, ts, side="left")]              # true value at each sampling instant
state_on_grid = state[np.clip(np.searchsorted(td, t, side="right") - 1, 0, None)]   # last decision at or before each step end
```

### 6.3 Events and state transitions

`dbench.Event` fields: `time_s`, `component`, `kind`, `before`, `after`, `caused_by` (tuple of fault names), `order`
(total order within the execution).

```python
for e in full.events(kind="state", component="controller")[:5]:                # controller state transitions
    print(e.time_s, e.before, "->", e.after, e.caused_by)
print([(e.time_s, e.kind) for e in full.events(component="pump") if e.kind in ("energized", "de_energized")][:4])
print([(e.time_s, e.after["total_volume_m3"]) for e in full.events(kind="release_start")])     # methane release events
print(sorted({(e.component, e.kind) for e in full.events()}))
```

Kept in every recording mode: `controller/state`, `pump/energized`, `pump/de_energized`, `pump/command_expired`,
`pump/command_fresh`, `pump/capacity_saturated`, `controller/methane_reading_expired`, `…_fresh`,
`controller/water_level_reading_expired`, `…_fresh`, `interlock/inhibit`, `interlock/release`,
`methane_source/release_start`, `water_environment/surge`, `ventilation/scheduled_request`,
`ventilation/actual_flow_saturated`. Kept only with `record="all"`: every reading (`reading`, `reading_absent`), every
message (`sent`, `delivered`, `dropped`), every controller input, decision and command, every command received by
the pump.

### 6.4 Metrics

`result.metrics` are physical quantities and counts computed during the execution, available in every recording mode:

```python
for name, value in full.metrics.items():
    print(f"{name:36s} {value!r:24} {full.metric_units[name]}")
```

Water: `water_incoming_m3`, `water_removed_m3`, `water_balance_residual_m3`, `peak_water_level_m`,
`final_water_level_m`, `time_above_flood_level_s`. Pump: `pump_electrical_energy_kwh`, `motor_energized_s`,
`pump_discharging_s`, `motor_energization_changes`. Methane and air: `peak_methane_pct`, `final_methane_pct`,
`methane_time_above_1pct_s`, `motor_energized_above_1pct_s` (and one pair per further level in
`Conditions.methane_thresholds_pct`, for example `methane_time_above_1p5pct_s`), `methane_emitted_m3`,
`methane_exhausted_m3`, `methane_mass_balance_residual_m3`, `ventilation_air_volume_m3`. Counts:
`controller_transitions`, `messages_sent`, `messages_delivered`, `messages_dropped`, `faults_configured`,
`faults_activated`, `faults_effective`. These are descriptions; none is a judgement.

## 7. Your own evaluation

A requirement, a robustness value, a reward or any other measure is a function **you** write over results. DependBench
neither provides nor expects one. The inputs available to such a function are the signals (arrays), the events, the
metrics, the fault evidence and the provenance of one or several results.

The following shows the mechanics only. The quantities, thresholds and formulas are placeholders for yours.

```python
def my_margin(result, limit_pct):
    """A signed margin of the caller's own choosing: distance of the true methane concentration from `limit_pct`
    over the steps in which the motor was energized (positive = always below, negative = exceeded)."""
    _, methane = result.signal("methane.concentration_pct")
    _, energized = result.signal("pump.energized")
    return float("inf") if not energized.any() else float((limit_pct - methane[energized]).min())


def my_longest_time_above(result, level_m):
    """Longest uninterrupted time with the water level above `level_m`, in seconds."""
    t, level = result.signal("sump.level_m")
    longest = current = 0
    for above in level > level_m:
        current = current + 1 if above else 0
        longest = max(longest, current)
    return longest * result.times["physics_dt_s"]


def my_score(result, energy_price):
    """A scalar of the caller's own choosing, computed from metrics only (works with record='minimal')."""
    m = result.metrics
    return m["water_removed_m3"] - energy_price * m["pump_electrical_energy_kwh"]


needed = ["methane.concentration_pct", "pump.energized", "sump.level_m"]
nominal, faulty = dbench.simulate_pair(arch, faults, cond, seed=4, record=needed)
print(my_margin(nominal, 1.0), my_margin(faulty, 1.0))
print(my_longest_time_above(nominal, 2.5), my_score(nominal, energy_price=2.0))
effect_of_fault = my_score(nominal, 2.0) - my_score(faulty, 2.0)          # a relational measure over a matched pair
```

Practical points:

- Record the signals your functions read (`record=[...]`) or use `record="all"`. Reading a signal that was not recorded
  raises `dbench.SignalNotRecorded`; nothing is ever filled in. Functions that use only `result.metrics` work with
  `record="minimal"`.
- Use the **true** signals (`nature == "physical"`, for example `methane.concentration_pct`) for what really happened
  and the **measured** ones for what the system believed.
- For measures over many executions, collect per-result values over seeds (`simulate_many`) and aggregate as your
  method requires. An outcome on sampled executions describes those executions.
- For measures that compare a faulty execution with its fault-free counterpart, use `simulate_pair` so that the
  environment is identical.
- Fault evidence lets an evaluation tell "the fault never activated" from "it activated and changed nothing" from "it
  had an effect" (`result.faults.activation(name)`), which usually matter differently.

## 8. Connecting a search method

There are three ways; all use the same execution path.

### 8.1 Call the simulation functions directly

The most flexible way. Your method proposes architectures (its own encoding, `dbench.random_architecture`, or the
`design_space()` manifest), DependBench executes, your code evaluates.

```python
def evaluate_candidate(choices, seeds=(1, 2), horizon_s=1800.0):
    """What an external optimiser would call: choices in, the optimiser's own numbers out."""
    try:
        candidate = dbench.Architecture.from_dict(choices)
    except dbench.InvalidArchitecture as error:
        return {"feasible": False, "reason": str(error)}
    results = dbench.simulate_many(candidate, seeds, dbench.Conditions(horizon_s=horizon_s))
    return {"feasible": True, "architecture_id": candidate.architecture_id,
            "score": float(np.mean([my_score(x, energy_price=2.0) for x in results])),
            "executions": len(results)}


print(evaluate_candidate({"pump": "large", "methane_interlock": "local"}))
print(evaluate_candidate({"water_low_m": 2.5}))
```

Comparing architectures fairly: run them with the **same conditions and seeds**. They then face the same water inflow
and the same methane releases (`provenance["exogenous_scenario_id"]` is equal), and differences in outcome come from
the architecture.

```python
a = dbench.simulate(dbench.Architecture(), cond, seed=4)
b = dbench.simulate(dbench.Architecture(overrides={"ventilation.nominal_flow_m3_s": 1.8}), cond, seed=4)
assert a.provenance["exogenous_scenario_id"] == b.provenance["exogenous_scenario_id"]
print(a.metrics["peak_methane_pct"], b.metrics["peak_methane_pct"])           # same releases, different concentration
```

### 8.2 The plain-data adapter

For methods that prefer JSON-compatible data in and out. `dependbench.adapters.dse` validates the decisions, runs the
executions and returns what was observed.

```text
dse.design_space(profile=..., ranges=None) -> dict
dse.evaluate(decisions=None, conditions=None, seeds=(0,), faults=None, record="minimal", workers=1) -> dse.Observation
```

```python
from dependbench.adapters import dse

obs = dse.evaluate(decisions={"methane_interlock": "local", "pump": "large"}, conditions={"scenario": "nominal", "horizon_s": 1800.0},
                   seeds=[1, 2], faults=None)
data = obs.to_dict()                                   # JSON-compatible
print(list(data))                                      # schema, design, conditions, seeds, runs, metric_units, graph, fault_provenance, versions, cost
print(data["design"]["architecture_id"], data["cost"], data["versions"]["model_profile"])
print(list(data["runs"][0]))                           # seed, run_id, result_digest, metrics, exogenous_scenario_id, source_event_digest, faults, fault_seed
print(data["runs"][0]["metrics"]["water_removed_m3"], data["metric_units"]["water_removed_m3"])
my_values = [my_score(x, energy_price=2.0) for x in obs.results]       # the Result objects, for your own evaluation
```

`decisions` is a mapping of architecture choices (anything left out keeps its default). `faults` may be FIBlock
objects or the plain-data specification produced by `Campaign.spec()`. `cost` is the cost of observing (number of
executions, wall time), not an objective. The adapter evaluates nothing.

### 8.3 The Gymnasium adapter (optional)

`dependbench.adapters.gym.DesignEnv` is a Gymnasium environment for *design selection*: one action chooses an
architecture, one step runs its executions. It is not runtime control of the pump. It needs
`pip install "dependbench[gym]"`. **You supply the objective**; DependBench has none.

```python
from dependbench.adapters.gym import DesignEnv


def my_objective(results, info):                       # (list[dbench.Result], dict) -> float; defined by you
    return float(np.mean([my_score(x, energy_price=2.0) for x in results]))


env = DesignEnv(objective=my_objective, conditions={"horizon_s": 900.0}, executions_per_step=2, budget=3,
                invalid_action="penalty", invalid_reward=0.0)
print(env.action_space)                                # Dict: Discrete per categorical decision, Box(shape=(1,)) per numerical decision with a range
print(env.observation_schema())                        # name of every entry of the observation vector
obs_vector, info = env.reset(seed=0)
action = env.encode_architecture(dbench.Architecture(methane_interlock="local"))
assert env.decode_action(action) == dbench.Architecture(methane_interlock="local")
obs_vector, reward, terminated, truncated, info = env.step(action)
print(reward, terminated, truncated, info["run_ids"], info["total_executions"], info["architecture"]["architecture_id"])
```

Constructor: `DesignEnv(objective, conditions=None, faults=None, executions_per_step=1, budget=20, fixed=None,
ranges=None, profile=None, run_seeds=None, invalid_action="penalty", invalid_reward=0.0, terminate_when=None,
observed_metrics=(…), record="minimal", action_form="dict", metric_bounds=None)`.

- Action: `gymnasium.spaces.Dict` (`action_form="dict"`), or a `Box` over the unit cube with one coordinate per free
  decision (`action_form="flat"`), which is the form accepted by learning libraries that support only flat action
  spaces. Decisions in `fixed` are pinned and absent from the action.
- Invalid action (a constraint is violated): with `invalid_action="penalty"` (default) nothing is simulated, the reward
  is `invalid_reward` and `info["invalid_action"]` gives the reason, so that randomly sampled actions never stop the
  environment (Gymnasium's own checker passes). With `"raise"` `step` raises `dbench.InvalidArchitecture`. An action is
  never repaired.
- Observation: `Box`, float32, fixed length: `has_design`, the encoding of the last valid architecture, the mean over
  the step's executions of each metric in `observed_metrics`, a 0/1 mask per metric, `budget_remaining`. Metric entries
  are unbounded unless `metric_bounds={metric: (low, high)}` is given.
- `terminated`: `terminate_when(results, info)` if you give one, else always `False`. `truncated`: `True` when `budget`
  steps have been taken.
- `info`: `invalid_action`, `executions`, `total_executions`, `run_ids`, `seeds`, `results` (the `Result` objects),
  `summaries`, `architecture`.
- `reset(seed=...)` starts a reproducible stream of execution seeds; `run_seeds=[...]` uses the same seeds in every step.

## 9. Reproducibility

### 9.1 What determines an execution

`(package version, model profile, architecture, conditions, seed, fault configuration, fault seed)`. The same tuple
gives the same result in any process and for any number of workers. No global random state is used; setting
`numpy.random.seed` has no effect.

```python
one = dbench.simulate(arch, cond, faults, seed=4, record="all")
two = dbench.simulate(arch, cond, faults, seed=4, record="all")
assert one.digest() == two.digest() and one.run_id == two.run_id
```

`run_id` identifies *what was asked* (it does not depend on the recording mode); `digest()` identifies *what came out*,
including the recorded signals.

### 9.2 Seeds

- `seed` drives the environment (initial state, inflow, surges, methane releases), the noise of every sensor, and,
  unless you pass `fault_seed`, the random streams of the fault injector.
- Each random process has its own named stream, so adding a component or a fault never changes another process's
  draws. A fault's random draws never shift a sensor's noise.
- `fault_seed=k` fixes the realisation of stochastic faults independently of the environment (same faults over
  different environments, or different fault realisations over one environment).

```python
wear = {"pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1.0 / 300.0), MeanTimeToRepair(60.0), name="pump_wear")}
same_faults = [dbench.simulate(arch, cond, wear, seed=s, fault_seed=7).faults.activation("pump_wear").intervals for s in (1, 2)]
assert same_faults[0] == same_faults[1]
```

### 9.3 Matched experiments

| You want to isolate | Keep equal | Vary | How |
|---|---|---|---|
| the effect of a fault | architecture, conditions, seed | faults | `simulate_pair`, or two `simulate` calls with the same seed |
| the effect of an architecture choice | conditions, seed | architecture | `simulate` each architecture with the same conditions and seeds |
| variability over environments | architecture, conditions | seed | `simulate_many` |
| the effect of the fault realisation | architecture, conditions, seed | `fault_seed` | `simulate(..., fault_seed=k)` |

Check a match instead of assuming it: executions with equal conditions and seed have equal
`provenance["exogenous_scenario_id"]` (whole environment) and `provenance["source_event_digest"]` (methane releases).
Changing `scenario`, `horizon_s`, `physics_dt_s` or an environmental override changes the environment; changing only
`physics_dt_s` keeps the methane release events and the surge times and changes the per-step inflow series.

### 9.4 Provenance, saving, loading

```python
p = one.provenance
print({k: p[k] for k in ("dependbench_version", "fiblock_version", "python_version", "numpy_version", "source_sha", "dirty_state")})
print(p["model_profile"])                              # id, version, equations_version, provenance_status
print(p["architecture_id"], p["conditions_digest"], p["exogenous_scenario_id"], p["source_event_digest"])
print(p["seed"], p["fault_seed"], p["campaign_spec_digest"], p["record"], p["pair"])

import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as folder:
    path = one.save(Path(folder) / "my_run")           # a directory: manifest.json (readable) + arrays.npz (compressed), no pickle
    print(sorted(x.name for x in path.iterdir()))
    again = dbench.Result.load(path)                       # schema version and integrity digests are checked
    assert again.digest() == one.digest() and again == one
```

`source_sha` and `dirty_state` are `None` when DependBench was installed from a wheel instead of a Git checkout.

### 9.5 Parallel campaigns

`simulate_many(..., workers=N)` preserves the order of the seeds and gives the same digests as `workers=1`. To run
*different architectures* in parallel, use your own process pool around `dbench.simulate` (the arguments and the returned
`Result` are picklable), or call `simulate_many` per architecture. Keep fault configurations picklable (no lambdas
inside FIBlock objects) when using processes.

## 10. Errors, limitations, common mistakes

### 10.1 Errors

All derive from `dbench.DependBenchError`.

| Error | Also a | Raised when |
|---|---|---|
| `InvalidArchitecture` | `ValueError` | unknown option, value out of range, violated constraint, unknown override |
| `InvalidConditions` | `ValueError` | unknown scenario or profile, bad horizon or step, bad seed, bad `record`, bad `workers` |
| `InvalidFaultConfiguration` | `ValueError` | faults of the wrong type, duplicate injector names, unknown trigger source, configuration not picklable with `workers > 1` |
| `UnknownInjectionPoint` | `KeyError` | no point of that name exists (the message suggests close names) |
| `UnavailableInjectionPoint` | `ValueError` | the point exists in the model but not in this architecture |
| `UnsupportedFaultAtPoint` | `TypeError` | the fault type cannot act on the kind of value at the point |
| `UnknownSignal` | `KeyError` | no signal of that name in this architecture (also for names in `record=[...]`) |
| `SignalNotRecorded` | `KeyError` | the signal exists but was not recorded in this execution |
| `IncompatibleResultSchema` | `ValueError` | a saved result cannot be read or fails its integrity check |
| `CampaignReuseError` | `RuntimeError` | a fault configuration could not be copied |
| `MissingOptionalDependency` | `ImportError` | `dependbench.adapters.gym` without Gymnasium |
| `SimulationError` | `RuntimeError` | an execution failed (for example inside a custom fault type); has `.seed` |

Every configuration error is raised before the execution starts:

```python
window = lambda fault: FaultInjector(fault, Deterministic(10.0), ConstantTime(10.0))
attempts = {
    "a number added to a message":          (arch, {"methane_link.message": window(Bias(0.5))}),
    "a misspelled point":                   (arch, {"methane_sensor.readin_pct": window(Bias(0.5))}),
    "a point of another architecture":      (dbench.Architecture(), {"interlock.gate": window(StuckAt(True))}),
    "a physical quantity made absent":      (arch, {"pump.capacity_m3_s": window(PacketLoss(1.0))}),
    "arithmetic on a Boolean":              (arch, {"controller.command": window(Gain(2.0))}),
}
for what, (architecture, bad_faults) in attempts.items():
    try:
        dbench.simulate(architecture, cond, bad_faults, seed=1)
    except dbench.DependBenchError as error:
        print(f"{what}: {type(error).__name__}: {error.args[0][:150]}")
for name in ("pump.energized", "pump.temperature"):
    try:
        dbench.simulate(arch, cond, seed=1).signal(name)
    except (dbench.SignalNotRecorded, dbench.UnknownSignal) as error:
        print(type(error).__name__, error.args[0][:120])
```

The fixes for the first, fourth and fifth case: use `methane_link.payload_pct` for a numerical fault on the
transmitted value; give `PacketLoss(1.0, substitute=0.0)` or use `Gain(0.0)`; use `StuckAt(True)` / `StuckAt(False)`.

### 10.2 Modelling assumptions you should know

- All parameters are illustrative. The equations are simple mass balances and first-order responses; nothing has been
  validated against measurements, and no methane level in this package is a regulatory statement.
- One well-mixed methane volume: both methane sensors see the same concentration and differ only by sampling instant,
  noise and faults. No layering, no transport delay.
- The methane source and the water inflow are exogenous: they do not react to the pump, the ventilation or the water.
- The pump is a surrogate (first-order rotor speed, quadratic head curve, rated electrical input while energized).
- Sensors add white Gaussian noise and have no response time. Links have a fixed latency.
- The motor's electrical state changes on the physics grid (1 s by default).
- Ventilation is requested at its rated flow or by `Conditions.ventilation_schedule`; nothing reacts to methane
  automatically.
- Details and the full list: [`PHYSICAL_MODEL.md`](PHYSICAL_MODEL.md), [`LIMITATIONS.md`](LIMITATIONS.md).

### 10.3 Limits of the interface

- **An execution runs from 0 to the horizon in one call.** There is no stepping interface. Decision logic of your own
  can take the place of the supervisory controller's built-in logic for a whole execution
  (`simulate(controller=...)`, see [`RESEARCH_WORKFLOWS.md`](RESEARCH_WORKFLOWS.md), section 6); it is called at the
  controller's decision instants with what the controller has received. Time-varying external inputs are limited to
  `release_events` and `ventilation_schedule`.
- **The design space is fixed** (section 2.1). New components or variants cannot be added from outside. Only one
  ventilation variant has a value; other flows are set with `overrides={"ventilation.nominal_flow_m3_s": …}`, which
  `design_space()`, `random_architecture` and `DesignEnv` do not vary.
- **Numerical decisions without a range** (timeouts, hysteresis) are not varied by `random_architecture` or `DesignEnv`
  unless you pass `ranges={...}`.
- **Fault types are FIBlock's**; a type of your own must derive from one of them.
- **No evaluation.** Results are arrays and plain data. Plotting and a notebook panel are optional
  (`dependbench.viz`, [`VISUALISATION.md`](VISUALISATION.md)) and never imported by the simulator.

### 10.4 Common mistakes

1. Reading `pump.command` as "the pump runs". The motor's state is `pump.energized`; water leaves when
   `pump.discharge_m3_s > 0`.
2. Using a sensor reading where the true value is meant (or the reverse). `methane.concentration_pct` is the truth;
   `methane_sensor.reading_pct` is what the controller is told.
3. Assuming a signal exists in `record="minimal"`. It records no signals.
4. Comparing architectures on different seeds, or treating two executions as a matched pair without checking
   `exogenous_scenario_id`.
5. Treating "fault configured" as "fault happened". Check `activated_s` and `observed_effect`.
6. Expecting a fault scheduled between ticks to start at its exact time. It starts at the next tick; both times are
   recorded.
7. Passing the seed inside `Conditions`. The seed is an argument of `simulate`.
8. Putting environmental parameters (station volume, inflow) into `Architecture.overrides`. They belong in
   `Conditions.overrides`.
9. Calling `simulate_many(workers > 1)` at module level of a script on macOS or Windows, or from a program piped
   through standard input. Put it under `if __name__ == "__main__":` in a file.
10. Modifying a returned array. Arrays are read-only; copy first (`values.copy()`).
11. Indexing per-step arrays as if sample 0 were `t = 0`. Sample `k` is at `(k + 1)·dt`; the initial state is in
    `details["initial"]`.
12. Comparing results across model versions or package versions by `run_id`. Compare `digest()` for outcomes and read
    `provenance["model_profile"]` for the model.

## 11. Complete example

A self-contained program of the kind an external method would be: it generates architectures, runs each under
nominal conditions and under a fault on matched environments, extracts signals, metrics and fault evidence, passes
them to an evaluation function defined in the program, and ranks the candidates by that function. Save it as a file
and run it. Everything named `my_…` is the user's and is not part of DependBench.

```python
# end_to_end_example.py
"""An external method using DependBench: generate architectures, simulate nominal and faulty, evaluate with own functions."""
import json

import numpy as np
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

import dependbench as dbench

SIGNALS = ["sump.level_m", "methane.concentration_pct", "pump.energized", "pump.discharge_m3_s"]
CONDITIONS = dbench.Conditions(scenario="high_methane", horizon_s=3600.0)
SEEDS = [1, 2, 3]


def my_candidates(n_random=4):
    """The method's own way of proposing designs: here two hand-picked structures and some random draws."""
    yield dbench.Architecture()
    yield dbench.Architecture(methane_interlock="local", methane_sensor="precise")
    for i in range(n_random):
        yield dbench.random_architecture(seed=100 + i)


def my_fault(architecture):
    """The fault this study is interested in: the controller loses its methane readings for ten minutes.
    The injection point depends on the architecture's topology."""
    point = "sensor_link.message" if architecture.comm_topology == "shared" else "methane_link.message"
    assert any(p.id == point and p.active_in_architecture for p in dbench.injection_points(architecture))
    return {point: FaultInjector(PacketLoss(1.0), Deterministic(1200.0), ConstantTime(600.0), name="methane_readings_lost")}


def my_evaluation(nominal, faulty):
    """The user's evaluation of one matched pair. Every quantity and threshold here is the user's choice."""
    assert nominal.provenance["exogenous_scenario_id"] == faulty.provenance["exogenous_scenario_id"], "not a matched pair"
    out = {}
    for label, result in (("nominal", nominal), ("faulty", faulty)):
        _, methane = result.signal("methane.concentration_pct")
        _, energized = result.signal("pump.energized")
        _, level = result.signal("sump.level_m")
        out[label] = {
            "margin_pct": float((1.0 - methane[energized]).min()) if energized.any() else None,   # user's limit: 1.0 %
            "highest_level_m": float(level.max()),
            "water_removed_m3": result.metrics["water_removed_m3"],
            "energy_kwh": result.metrics["pump_electrical_energy_kwh"],
        }
    activation = faulty.faults.activation("methane_readings_lost")
    out["fault"] = {"activated": activation.activated, "effective": activation.observed_effect,
                    "active_from_s": activation.activated_s, "active_until_s": activation.deactivated_s,
                    "messages_suppressed": activation.modified_count,
                    "reached": sorted(faulty.faults.affected("methane_readings_lost"))}
    out["service_lost_m3"] = out["nominal"]["water_removed_m3"] - out["faulty"]["water_removed_m3"]
    return out


def my_figure_of_merit(evaluations):
    """One number per architecture, as this user defines it: worst margin under the fault, then least service lost."""
    margins = [e["faulty"]["margin_pct"] for e in evaluations if e["faulty"]["margin_pct"] is not None]
    worst_margin = min(margins) if margins else float("inf")
    return (worst_margin > 0, -float(np.mean([e["service_lost_m3"] for e in evaluations])))


def main():
    table = []
    for architecture in my_candidates():
        evaluations = []
        for seed in SEEDS:
            nominal, faulty = dbench.simulate_pair(architecture, my_fault(architecture), CONDITIONS, seed=seed, record=SIGNALS)
            evaluations.append(my_evaluation(nominal, faulty))
        table.append({"architecture_id": architecture.architecture_id, "structure": architecture.structure_id,
                      "choices": architecture.choices(), "merit": my_figure_of_merit(evaluations), "evaluations": evaluations,
                      "run_ids": [faulty.run_id], "model": dict(faulty.provenance["model_profile"])})
    table.sort(key=lambda row: row["merit"], reverse=True)
    for row in table:
        worst = [e["faulty"]["margin_pct"] for e in row["evaluations"]]
        lost = np.mean([e["service_lost_m3"] for e in row["evaluations"]])
        print(f'{row["architecture_id"]}  {row["structure"]:55s} margins under fault {[None if w is None else round(w, 2) for w in worst]}'
              f'  mean service lost {lost:6.2f} m3')
    best = table[0]
    print("\nbest by this user's figure of merit:", best["architecture_id"])
    print(json.dumps({k: v for k, v in best["choices"].items() if k != "overrides"}, indent=1)[:400])
    print("fault evidence of its first pair:", best["evaluations"][0]["fault"])
    print(f"{len(table)} architectures x {len(SEEDS)} seeds x 2 executions = {len(table) * len(SEEDS) * 2} executions;"
          f" model {best['model']['id']} {best['model']['version']}, dependbench {dbench.__version__}")
    return table


if __name__ == "__main__":
    main()
```

What to take from it: architectures are values that your method creates freely; the fault is chosen per architecture
from the points that exist in it; each pair shares its environment and the program checks that; the evaluation reads
signals, metrics and fault evidence and is entirely the program's; the ranking criterion is the program's too.

## 12. Quick reference

```text
import dependbench as dbench

dbench.Architecture(**choices)                                   immutable; .replace(**changes) .choices() .to_dict() .from_dict(mapping)
                                                             .architecture_id .structure_id .interlock_release_pct .canonical_json()
dbench.Conditions(**settings)                                    immutable; .replace(**changes) .settings() .to_dict() .from_dict(mapping)
                                                             .environment_values() .conditions_digest .n_steps
dbench.design_space(profile=..., ranges=None)             -> dict       decisions, constraints, overrides
dbench.random_architecture(seed, fixed=None, profile=..., ranges=None, max_tries=200) -> Architecture
dbench.graph(architecture=None, profile=..., conditions=None) -> dict   nodes (parameters, decisions, signals, points), edges (points, signals)
dbench.injection_points(architecture=None, profile=...)   -> tuple[PointInfo, ...]
dbench.signal_registry(architecture=None, profile=...)    -> dict[str, SignalInfo]
dbench.generate_exogenous(conditions, seed)               -> Exogenous
dbench.parameter_table(profile=...)                       -> list[dict]  every model parameter with unit and status
dbench.get_profile(name) / dbench.PROFILES / dbench.SCENARIOS / dbench.DEFAULT_PROFILE

dbench.simulate(architecture=None, conditions=None, faults=None, seed=0, record="minimal", fault_seed=None, controller=None)       -> Result
dbench.simulate_pair(architecture=None, faults=None, conditions=None, seed=0, record="minimal", fault_seed=None, controller=None)  -> (Result, Result)
dbench.simulate_many(architecture=None, seeds=(), conditions=None, faults=None, workers=1, record="minimal", controller=None)      -> list[Result]
dbench.Experiment(architecture, conditions, faults, seeds, record, controller).run(workers=1)                                      -> list[Result]
dbench.run_sweep(architectures=None, conditions=None, faults=None, seeds=(0,), record="minimal", workers=1, pairs=False, out=None,
             keep="results", controller=None, on_error="raise", progress=None)                                 -> Sweep
dbench.architecture_grid(base=None, skip_invalid=True, **decision_values)                                          -> {label: Architecture}
dbench.compare(a, b, signals=None, abs_tol=0.0, rel_tol=0.0, tolerances=None, time_tol_s=1e-9)                     -> Comparison
dbench.aligned(result, names=None, grid=None, status=False, numeric=True, states=None)                             -> {column: array}
dbench.metrics_table(results, labels=None)  dbench.fault_table(results)  dbench.events_table(result, ...)                  -> list of rows
dbench.write_csv(rows_or_columns, path)  dbench.to_frame(rows_or_columns, index=None)  dbench.to_networkx(graph)           (pandas / NetworkX optional)
dbench.node_of(short_name) -> graph node    dbench.COMPONENT_NODES

faults: None | {point: FaultInjector or list} | fiblock.Campaign | FIBlock's plain-data specification (Campaign.spec(), result.faults.campaign_spec)
controller: None (built-in) | an object with decide(observation) -> True / False / None | a class or factory of one   (dependbench.control)

Result:        .run_id .schema_version .architecture .conditions .times .registry .metrics .metric_units .details .provenance
               .signal(name) -> (times, values)   .signals(names=None)   .recorded()   .unit(name)
               .events(kind=None, component=None, fault=None, node=None) -> tuple[Event, ...]      Event.node = graph node
               .faults -> FaultResults   .digest (also .digest())   .summary()   .save(path)   Result.load(path)
FaultResults:  .names() .summary() .activation(name) -> FaultActivation .activations
               .flag(name) -> (ticks, active)   .effect_flag(name) -> (ticks, changed)   .effect_times(name)   .clock()
               .affected(name) -> {component: first time}   .affected_nodes(name) -> {graph node: first time}
               .log   .configured   .campaign_spec   .to_dict()
Sweep:         .cases .table() .results .result(i) .pairs() .select(**labels) .failed() .settings
Comparison:    .matched .faults .signals .diverging() .identical() .by_node() .structure(fault) .timeline() .metrics .to_dict()

from dependbench.adapters import dse
dse.design_space(profile=..., ranges=None) -> dict
dse.evaluate(decisions=None, conditions=None, seeds=(0,), faults=None, record="minimal", workers=1) -> Observation
Observation:   .design .conditions .seeds .runs .metric_units .graph .fault_provenance .versions .cost .results   .to_dict()
dse.DesignEncoding(fixed=None, ranges=None)  .variables .names .decode(x) .encode(decisions) .violations(decisions) .is_valid(d) .sample(rng)

from dependbench.adapters.gym import DesignEnv                   # needs gymnasium
DesignEnv(objective, conditions=None, faults=None, executions_per_step=1, budget=20, fixed=None, ranges=None, profile=None,
          run_seeds=None, invalid_action="penalty", invalid_reward=0.0, terminate_when=None, observed_metrics=(...), record="minimal",
          action_form="dict" | "flat", metric_bounds=None)
          .reset(seed=None) -> (obs, info)   .step(action) -> (obs, reward, terminated, truncated, info)
          .decode_action(action) -> Architecture   .encode_architecture(architecture) -> action   .observation_schema() -> list[str]
```

Units: time s; water level m; area m²; volume m³; water, methane and air flow m³/s; methane concentration % by volume
(`*_pct`); rotor speed as a fraction (0 to 1); power kW; energy kWh; rates 1/s. A name ending in `_m`, `_m3`, `_m3_s`,
`_pct`, `_s`, `_kw`, `_kwh` carries that unit.
