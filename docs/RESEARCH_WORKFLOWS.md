# Research workflows

How to do, with a few calls, the things most studies with DependBench need: read the structure of an architecture, keep
fault scenarios as plain data, run sweeps, compare a faulty execution with its fault-free twin, get tables and files,
and connect a controller of your own. It continues [`HOW_TO_USE.md`](HOW_TO_USE.md) and describes package version
0.5.0. Every code block in this file is executed by `tests/test_guides.py`, in order.

None of these functions evaluates anything: they run executions and describe what happened. Requirements, objectives,
dependability measures and judgements remain yours.

The code blocks of this document build on one another; run them in order from the top.

```python
import numpy as np
import dependbench as dbench
from fiblock import Bias, Campaign, ConstantTime, Deterministic, FaultInjector, Gain, PacketLoss

arch = dbench.Architecture(methane_interlock="local", methane_stale_policy="hold_last")
gassy = dbench.Conditions(scenario="high_methane", horizon_s=3600.0)
lost = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(1200.0), ConstantTime(600.0), name="readings lost")}
```

## 1. One vocabulary, and the structure graph

The identifiers of the structure graph are the reference names of the components. Signals, injection points and events
use shorter prefixes for some of them; the mapping is fixed and published.

| Graph node | Short name in events and as prefix of signals and points |
|---|---|
| `supervisory_controller` | `controller` |
| `pump_motor` (and `pump_hydraulics`) | `pump` |
| `methane_zone` | `methane` |
| `methane_interlock_gate` | `interlock` |
| `methane_interlock_sensor` | `interlock_sensor` |
| all others (`sump`, `ventilation`, `water_sensor`, `methane_sensor`, the links, `water_environment`, `methane_source`) | the same |

```python
print(dbench.COMPONENT_NODES, dbench.node_of("controller"))            # 'supervisory_controller'
g = dbench.graph(arch)
nodes = {n["id"]: n for n in g["nodes"]}
ctrl = nodes["supervisory_controller"]
print(ctrl["kind"], ctrl["component"])                         # control controller
print(ctrl["parameters"])                                      # {'controller.period_s': 5.0, 'controller.stuck_after_s': 3600.0}
print(ctrl["decisions"])                                       # thresholds, expiry policies and time-outs of this architecture
print(ctrl["signals"])                                         # the recorded signals this component owns
print(ctrl["injection_points"])                                # the points attached to it
edge = next(e for e in g["edges"] if e["source_id"] == "methane_link")
print(edge["target_id"], edge["fault_point_ids"], edge["signals"])     # what lies on, and what shows, this connection
```

Where each kind of record carries the graph identifier:

| Record | Graph identifier |
|---|---|
| a signal | `result.registry[name].source` |
| an injection point | `PointInfo.source` and `PointInfo.destination` (it lies on the connection between them) |
| an event | `event.node`; filter with `result.events(node="supervisory_controller")` |
| components reached by a fault's tag | `result.faults.affected_nodes(name)` |

`dbench.graph(architecture, conditions=...)` lists the environment values of those conditions under the nodes they belong
to. With NetworkX installed, `dbench.to_networkx(g)` gives a `MultiDiGraph` with the same node and edge attributes:

```python
G = dbench.to_networkx(g)                                          # needs the optional package networkx
import networkx as nx
print(sorted(nx.descendants(G, "methane_link")))               # what the wiring makes reachable from the methane link
```

## 2. Fault scenarios as plain data

Every execution function accepts, as `faults`, FIBlock objects or FIBlock's own plain-data description of a campaign.
A result stores that description, so a scenario can be kept in a file and run again.

```python
first = dbench.simulate(arch, gassy, lost, seed=5)
spec = first.faults.campaign_spec                              # plain data: json.dumps(spec) works
again = dbench.simulate(arch, gassy, spec, seed=5)
assert again.digest == first.digest and again.run_id == first.run_id
written_by_hand = Campaign(lost, seed=1).spec()                # or write the same structure yourself
assert dbench.simulate(arch, gassy, written_by_hand, seed=5).faults.names() == ["readings lost"]
```

`result.digest` can be read as an attribute or called (`result.digest()`); both give the same text.

## 3. Sweeps

`dbench.run_sweep` runs every combination of the architectures, conditions, fault scenarios and seeds it is given, through
the ordinary `simulate` path, serially or in worker processes.

```python
architectures = dbench.architecture_grid(pump=["standard", "large"], methane_stale_policy=["fail_safe_on_timeout", "hold_last"])
print(list(architectures))                                     # labels such as 'pump=large, methane_stale_policy=hold_last'
conditions = {"nominal": {"horizon_s": 1800.0}, "gassy": {"scenario": "high_methane", "horizon_s": 1800.0}}
scenarios = {"no fault": None, "readings lost": {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(600.0), ConstantTime(300.0), name="readings lost")}}
sweep = dbench.run_sweep(architectures, conditions, scenarios, seeds=[1, 2], pairs=True)
print(sweep)                                                   # Sweep(48 executions, 0 failed)
rows = sweep.table()                                           # one row per execution: labels, identity, architecture, metrics
print(rows[0]["architecture_label"], rows[0]["conditions_label"], rows[0]["faults_label"], rows[0]["seed"], rows[0]["pair_role"])
nominal, faulty = sweep.pairs()[0]                             # matched: same environment, only the fault differs
assert nominal.provenance["exogenous_scenario_id"] == faulty.provenance["exogenous_scenario_id"]
i = sweep.select(architecture="pump=large, methane_stale_policy=hold_last", conditions="gassy", faults="readings lost", seed=2, role="faulty")
print(sweep.result(i[0]).metrics["motor_energized_above_1pct_s"])
```

- `architectures`, `conditions`: a list (labelled `a0, a1, …`, `c0, c1, …`) or a mapping `{label: value}`; a single value
  is allowed. `dbench.architecture_grid(base=None, **decision_values)` makes every valid combination of the given values.
- `faults`: `{label: scenario}` or a list, where a scenario is anything `simulate` accepts (`None` = no fault).
- `seeds`: each seed fixes the environment, so the same seed gives the same environment to every architecture and
  fault scenario under the same conditions.
- `pairs=True`: for each case with a fault scenario the fault-free execution on the same environment is run as well;
  `sweep.pairs()` returns `(nominal, faulty)` results.
- `workers=n`: processes. The results do not depend on it. In a script, call from under `if __name__ == "__main__":`.
- `out=folder`: each result is saved in its own sub-folder and an index (`index.jsonl`) is kept; calling the same sweep
  again with the same folder runs only the cases that are not there yet, so an interrupted sweep continues and a sweep
  can be extended (more seeds, more scenarios) without repeating what exists. Results are then read from disk on demand.
- `keep="summaries"`: keep only the table rows in memory (for sweeps too large for memory when `out` is not used).
- `on_error="record"`: mark a failing execution in the table and continue; the default stops at the first failure.
- `controller=`: as in `simulate` (section 6).
- `compute=` and `compute_pair=`: functions of your own, applied to every execution (or matched pair) where it runs.

**Quantities of your own, computed in parallel.** A quantity defined on the signals, for example the robustness of a
temporal-logic requirement, is given as a function `compute(result) -> {column: value}`. It is applied in the process
that ran the execution (a worker process when `workers > 1`), and what it returns becomes columns of the table, so the
signals never have to be kept or sent back. `compute_pair(nominal, faulty)` does the same for a matched pair and its
values are stored in the faulty execution's row. Record the signals the function needs.

```python
def my_quantities(result):                                     # defined by you; for worker processes: at the top level of a module
    t, level = result.signal("sump.level_m")
    return {"my_mean_level_m": float(level.mean()), "my_time_above_2p5_m_s": float((level > 2.5).sum() * result.times["physics_dt_s"])}


def my_pair_quantity(nominal, faulty):
    d = dbench.compare(nominal, faulty, signals=["sump.level_m"]).signals["sump.level_m"]
    return {"my_first_level_difference_s": d.first_time_s}


sweep = dbench.run_sweep(architectures, conditions, scenarios, seeds=[1, 2], pairs=True, record=["sump.level_m"],
                     compute=my_quantities, compute_pair=my_pair_quantity)
row = next(r for r in sweep.table() if r["pair_role"] == "faulty")
print(row["my_mean_level_m"], row["my_time_above_2p5_m_s"], row["my_first_level_difference_s"])
```

With `out=`, the computed values are stored with each row; a case reused from disk keeps the values it was stored
with, so use a new folder when you change what the function returns.

**Two faults may be written with the same event or effect object** (for example `window = dict(event=Deterministic(600.0),
effect=ConstantTime(300.0))` used for both): each injector is given objects of its own for the execution.

## 4. Comparing two executions

`dbench.compare(nominal, faulty)` describes how two executions differ. It reports four kinds of information and keeps them
apart, because they answer different questions.

| | Question | Where |
|---|---|---|
| 1. Fault activation | When did FIBlock report the injector active? | `c.faults[name]["intervals"]` |
| 2. Direct modification | When did the active injector actually change, suppress or delay a value at its point? | `c.faults[name]["first_modified_s"]`, `["modified_count"]`, `["modification_times"]` |
| 3. Observed difference | Where and when does the recorded behaviour of the two executions differ? | `c.diverging()`, `c.signals[name]`, `c.by_node()` |
| 4. Structural connectivity | Which components can be reached from the injection point along the connections? | `c.structure(name)` |

An observed difference is an observation about two traces. In a matched pair the environment and all noise are the
same, so the fault is the only thing that was changed; even so, a difference at a component says that its behaviour
differs, not by which path the difference arrived. Reachability is a property of the wiring and says nothing about
what happened. Neither is a causal attribution, and DependBench offers none.

```python
nominal, faulty = dbench.simulate_pair(arch, lost, gassy, seed=23, record="all")
c = dbench.compare(nominal, faulty)
print(c.matched)                                               # same architecture, conditions, seed, environment, controller
f = c.faults["readings lost"]
print(f["intervals"], f["first_modified_s"], f["modified_count"], f["tag_reached_nodes"])      # 1 and 2
for s in c.diverging():                                        # 3, ordered by the time of the first difference
    print(f"{s.first_time_s:8.1f} s  {s.name:30s} {s.node}")
print(c.by_node())                                             # per component: first time, differing signals
print(len(c.identical()), "recorded signals do not differ")
for row in c.structure("readings lost")["nodes"]:              # 4, next to what was observed
    print(row["node"], row["connections_from_point"], row["divergence_first_time_s"])
print(c.timeline()[:4])                                        # activation, modification, first differences, in order of time
```

**Time alignment.** Signals recorded once per physics step share their time grid in both executions and are compared
sample by sample. Signals recorded when something happens (a reading sent, a message delivered, a decision taken) have
their own instants, which differ between the executions; they are compared in two ways that are reported separately:

- by their own instants: `missing_in_b` (the first execution has a sample at an instant where the second has none: an
  observation that is missing), `additional_in_b`, and `changed_samples` (the same instant, another value);
- as *held* values on the per-step grid (the value last recorded at or before each time: what the component was
  holding): `intervals`, `n_different`; `staler_intervals` where the held values agree but their ages differ; and
  `presence_intervals` where one execution holds a value and the other holds none.

**Tolerances.** A numerical sample differs when `|a - b| > abs_tol + rel_tol * max(|a|, |b|)`; Boolean and text samples
differ when they are not equal. The defaults are zero, which is meaningful for matched pairs because they are
reproducible to the last digit. `tolerances={name: (abs_tol, rel_tol)}` sets them per signal.

```python
d = c.signals["controller.methane_input_pct"]
print(len(d.missing_in_b), len(d.additional_in_b), len(d.changed_samples))     # 60 samples absent in the faulty execution
loose = dbench.compare(nominal, faulty, tolerances={"sump.level_m": (0.5, 0.0)})
print(loose.signals["sump.level_m"].differs)
```

Only signals recorded in both executions are compared (use `record="all"` or name the signals); the others are listed
in `c.not_compared` with the reason. Two results that are not a matched pair can be compared as well, for example two
architectures in the same environment; `c.matched` says what they share, and every difference between them is then
what the comparison reflects.

## 5. Signals on one time grid, tables and files

```python
cols = dbench.aligned(faulty, ["sump.level_m", "pump.energized", "controller.methane_input_pct", "controller.state"], status=True)
print(list(cols))                                              # time_s, the signals, and .has_value / .new / .age_s for event-sampled ones
k = int(np.searchsorted(cols["time_s"], 1500.0))
print(cols["controller.methane_input_pct"][k], cols["controller.methane_input_pct.age_s"][k], cols["controller.methane_input_pct.new"][k])
```

`dbench.aligned(result, names=None, grid=None, status=False, numeric=True, states=None)` returns columns on one grid (by
default the per-step grid `dt, 2 dt, …, horizon`):

| Kind of signal (`registry[name].sampling`) | Value on the grid |
|---|---|
| `step_end` | the state at the end of the step |
| `step_interval` | the value that held during the step ending at that time |
| `event` | the value last recorded at or before that time (what was most recently known) |

For an event-sampled signal three companion columns keep apart what a held value would hide: `<name>.has_value` is
False until the first sample exists (a missing observation, not a zero); `<name>.new` is True when a sample was recorded
in the grid interval ending there (newly delivered information) and False while the value is merely being held;
`<name>.age_s` is how old the held value is. With `numeric=True` Booleans become 0.0 / 1.0, missing values NaN and
text values numbers (`states={name: {text: number}}` to choose them), which is the form tables, statistics and
monitoring tools expect.

```python
rows = dbench.metrics_table([nominal, faulty], labels=[{"what": "nominal"}, {"what": "faulty"}])   # one row per execution
print(rows[1]["what"], rows[1]["faults"], rows[1]["water_removed_m3"])
print(dbench.fault_table([faulty])[0])                             # one row per configured fault: activation and effect
print(dbench.events_table(faulty, fault="readings lost")[0])       # events as rows, each with its graph node
import tempfile, pathlib
folder = pathlib.Path(tempfile.mkdtemp())
dbench.write_csv(rows, folder / "executions.csv")                  # rows or columns to CSV
dbench.write_csv(cols, folder / "signals.csv")
frame = dbench.to_frame(cols, index="time_s")                      # a pandas.DataFrame (needs the optional package pandas)
print(frame.shape)
```

## 6. A controller of your own

The supervisory controller decides every `controller.period_s` seconds whether the pump is commanded ON or OFF. By
default the built-in five-state logic takes that decision. You can supply the decision logic instead, without touching
the simulator:

```python
class MyController:
    name = "my rule"

    def reset(self, context):                    # optional: start of every execution
        self.limit = context.parameters["methane_inhibit_pct"]
        self.state = "Idle"                      # optional: recorded as the signal controller.state

    def decide(self, obs):                       # every decision instant
        if obs.water_level_m is None or obs.methane_pct is None:
            return None                          # issue no command
        on = obs.water_level_m > 2.0 and obs.methane_pct < self.limit and not obs.methane_expired
        self.state = "Pumping" if on else "Idle"
        return on                                # True = ON, False = OFF


mine = dbench.simulate(arch, gassy, seed=23, record="all", controller=MyController())
print(mine.provenance["controller"], sorted(set(mine.signal("controller.state")[1].tolist())))
n, f = dbench.simulate_pair(arch, lost, gassy, seed=23, record="all", controller=MyController)     # faults act on it as on the built-in one
print(dbench.compare(n, f).by_node())
```

What your logic receives (`dependbench.ControllerObservation`): `time_s`; `water_level_m`, `water_sampled_s`,
`water_received_s`, `water_age_s`, `water_expired`; the same five for `methane_pct`; `last_command`; `decision`. These
are the readings last *delivered to the controller*, after noise, transport and any fault on the way, with the time
they were sampled: never the true state of the plant. Values are `None` until the first reading has arrived.

What it is told once (`dependbench.ControllerContext`, in `reset`): `parameters` (the controller-side settings of the
architecture: period, thresholds, time-outs, the two expiry policies), `architecture` (all choices), `horizon_s`,
`physics_dt_s`, and `rng`, a random generator of its own derived from the execution's seed.

Optional members: `on_reading(kind, value, sampled_s, received_s)` is called whenever a reading is delivered; `state`
(text) is recorded; `describe()` returns plain data stored in `result.provenance["controller"]`.

What stays exactly as it is: the decision instants, sensing, the links and their latencies, fault injection (including
the points on the controller's inputs and on its command), the command link, the pump's own treatment of an expired
command, the physics, the recording, and **the independent methane interlock**, which acts on the motor's supply
whatever any controller decides. The architecture's controller-side choices (thresholds, `methane_stale_policy`,
`water_stale_policy`, time-outs) are passed to your logic as information; whether to apply them is its business.

`controller=` accepts an object (used as it is; its `reset` is called at the start of each execution), or a class or
zero-argument function that makes one (called for each execution). For worker processes it must be picklable: define
the class at the top level of a module. Executions with the built-in controller keep the identifiers they would have
without this argument; an execution with your controller has its own `run_id`, and its name and description are in the
provenance. DependBench contains no adaptation algorithm; `examples/09_custom_controller.py` is a complete example.
