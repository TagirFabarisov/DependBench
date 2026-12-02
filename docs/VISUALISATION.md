# Visualisation (optional)

`dependbench.viz` draws what the ordinary interfaces return. It has three layers:

| Layer | Module | What it gives | Needs |
|---|---|---|---|
| 1. Pictures of executions | `dependbench.viz.plots` | one execution, a matched pair, a signal over several seeds, a sweep, the timeline of a comparison | matplotlib |
| 2. Schematic | `dependbench.viz.schematic` | the architecture as it was built, optionally with the status of each component at a chosen time | matplotlib |
| 3. Notebook panel | `dependbench.viz.notebook` | configure, run and inspect in a Jupyter notebook | matplotlib, ipywidgets |

Three properties hold for all of them.

- **Optional.** The rest of the package never imports `dependbench.viz`, and `import dependbench` imports neither matplotlib
  nor ipywidgets. The two packages are imported at the moment a picture or a panel is made; if one is absent,
  `dependbench.MissingOptionalDependency` says what to install. Simulation without a display is unaffected.
- **No execution mechanism of its own.** Executions come from `dbench.simulate`, `dbench.simulate_pair` and `dbench.run_sweep`,
  faults are ordinary FIBlock objects, differences come from `dbench.compare`, the structure from `dbench.graph`. The notebook
  panel calls the same functions; its results have the same digests as a direct call.
- **No verdict, no cause.** See [What the pictures do not show](#what-the-pictures-do-not-show).

Install the two packages with `pip install "matplotlib>=3.7" "ipywidgets>=8.0"` (the panel also needs a Jupyter
front end, e.g. JupyterLab). Every function returns the matplotlib `Figure`
and never opens a window; save a picture with `fig.savefig("name.png")`. In a script that only writes files, select
the file-only drawing mode first: `import matplotlib; matplotlib.use("Agg")`.

## Four things that are kept apart

Every picture, legend and table uses the same words for four different kinds of information, as `dbench.compare` does:

| Wording | Meaning | Source |
|---|---|---|
| fault **active** | FIBlock reported the injector active during this window | `result.faults`, `Comparison.faults[...]["intervals"]` |
| value **directly modified** | the active injector changed, suppressed or delayed a value at its injection point at this instant | `effect_times`, `first_modified_s`, `modified_count` |
| behaviour **differs** from the fault-free execution | the recorded signals of a component are not the same in the two executions | `Comparison.signals`, `Comparison.by_node()` |
| **reachable** by the structure / not reachable | a directed path of connections leads from the injection point to the component, or none does | `Comparison.structure()` |

A fault can be active without modifying anything. A component can be reachable without ever differing. A component
whose behaviour differs has not thereby been shown to differ *because of* the fault, nor along a particular path.

## Layer 1: pictures of executions

```python
import matplotlib
matplotlib.use("Agg")                                   # only in a script that writes files

import dependbench as dbench
from dependbench import viz
from fiblock import ConstantTime, Deterministic, FaultInjector, PacketLoss

architecture = dbench.Architecture(methane_interlock="local", methane_stale_policy="hold_last")
conditions = dbench.Conditions(scenario="high_methane")
faults = {"methane_link.message": FaultInjector(PacketLoss(1.0), Deterministic(2400.0), ConstantTime(600.0), name="loss")}
nominal, faulty = dbench.simulate_pair(architecture, faults, conditions, seed=23, record="all")
comparison = dbench.compare(nominal, faulty)
```

Record with `record="all"`, or with the signals of the panels wanted; a panel whose signals were not recorded raises
`SignalNotRecorded` with the names to record.

### One execution: `plot_execution`

```python
fig = viz.plot_execution(faulty)                                             # every panel this architecture has
fig = viz.plot_execution(faulty, panels=["faults", "physical", "controller"], t_start=1500, t_end=5100)
```

`plot_execution(result, panels=None, t_start=None, t_end=None, thresholds=True, axes=None, figsize=None, title=None)`

| Panel | Shows |
|---|---|
| `faults` | per fault: the window in which it was active, and one tick at each instant a value was directly modified |
| `water` | true water level; the readings as sent by the sensor; the reading as delivered to the controller, held until the next one |
| `methane` | true concentration; readings as sent; the reading as delivered to the controller |
| `interlock` | true concentration and the reading as received by the interlock (only with the interlock) |
| `ventilation` | air flow delivered and requested |
| `controller` | the state of the controller as a band (one row per state), and its status flag |
| `switching` | rows filled while true: command issued, command held by the pump, interlock gate conducting, motor energized, pump able to deliver, ventilation available |
| `speed`, `discharge` | rotor speed; water removed |
| `age_methane`, `age_water`, `age_command`, `age_interlock` | the age of the reading or command a component holds |
| `messages` | readings expired at the controller, the interlock demanding no power, and one tick per lost message on each link |

Groups: `"physical"`, `"components"`, `"communication"`, `"ages"`, `"all"`. Windows in which a fault was active are
shaded in every panel. The thin horizontal lines are the switching thresholds of the architecture (decisions of the
design, read from the result); they are not requirements, and `thresholds=False` leaves them out. The returned
figure carries `fig.dependbench_panels` (the panels drawn) and `fig.dependbench_signals` (the signals in each).

### A matched pair: `plot_pair`

```python
fig = viz.plot_pair(nominal, faulty, comparison, panels=["faults", "water", "methane", "controller", "switching", "discharge"],
                    t_start=1500, t_end=5100)
```

`plot_pair(nominal, faulty, comparison=None, panels=None, t_start=None, t_end=None, thresholds=True, axes=None, figsize=None, title=None)`

![A matched pair](img/matched_pair.png)

The fault-free execution is grey, the execution with the fault blue; where only one line is visible, the two are
identical. A dark bar along the bottom of a panel, or under a row, marks the intervals in which the quantities of
that panel differ between the two executions. In the example the fault is active from 2400 s to 3000 s (shaded):
the readings delivered to the controller stop (blue dots are missing in the methane panel), and later the state of
the controller, the commands, the motor and the water level are observed to differ.

### The timeline of a comparison: `plot_timeline`

```python
fig = viz.plot_timeline(comparison)
```

`plot_timeline(comparison, t_start=None, t_end=None, ax=None, figsize=None, title=None)`

![Timeline of a comparison](img/timeline.png)

One pair of rows per fault (active; value directly modified), then one row per component: the intervals in which its
recorded behaviour differs, with a dot at the first observed difference. Components are ordered by that time;
components without any difference are listed below; components without a recorded signal (the links) cannot be
compared and are not listed.

### Several executions: `plot_across_seeds`, `plot_sweep`

```python
pairs = [dbench.simulate_pair(architecture, faults, conditions, seed=s, record=["sump.level_m"]) for s in range(1, 5)]
fig = viz.plot_across_seeds({"fault-free": [n for n, _ in pairs], "with the fault": [f for _, f in pairs]},
                            "sump.level_m", reference="fault-free")

sweep = dbench.run_sweep(architectures=dbench.architecture_grid(methane_stale_policy=["fail_safe_on_timeout", "hold_last"]),
                     conditions=conditions, faults={"methane readings lost": faults}, seeds=range(1, 5), pairs=True)
fig = viz.plot_sweep(sweep, "peak_water_level_m")                # also: viz.plot_sweep(sweep.table(), ..., unit="m")
```

`plot_across_seeds(results, signal, t_start=None, t_end=None, reference=None, axes=None, figsize=None, title=None)`
draws every execution as a thin line, with the median and the range of the executions given; a mapping
`{label: results}` gives one panel per group (at most three) on the same scale.

`plot_sweep(table, metric, by="architecture_label", hue=None, unit=None, ax=None, figsize=None, title=None)` draws
one mark per execution of a sweep (a `Sweep`, or rows such as `sweep.table()` or `dbench.metrics_table(results)`),
grouped by a label, with the two roles of a matched pair told apart by colour and marker. Nothing is averaged or
ranked.

## Layer 2: the schematic

```python
fig = viz.draw_schematic(architecture, number_points=True)                   # the architecture as built
fig = viz.draw_schematic(result=faulty, time_s=2600.0)                       # with the values of one execution
fig = viz.draw_schematic(comparison=comparison, fault="loss", time_s=2600.0, result=faulty)
status = viz.status_at(comparison, "loss", 2600.0)                           # the same information as plain data
```

`draw_schematic(architecture=None, comparison=None, fault=None, time_s=None, result=None, show_points=True, number_points=False, connection_labels=True, ax=None, figsize=None, title=None)`

![The schematic at a time](img/schematic.png)

The picture is drawn from `dbench.graph(architecture)`: it shows exactly the components of the architecture that was
built (with or without the interlock, with one shared sensor link or two independent ones, with the chosen
variants), in fixed columns: environment, physical process, sensors, network, control, network, actuators. Solid
lines carry physical quantities, dashed lines information. Every injection point is a small diamond on the
connection it lies on; `number_points=True` numbers them and lists their identifiers.

With a comparison, the status at `time_s` is shown:

| Mark | Legend |
|---|---|
| orange diamond, hollow | fault placed at this injection point, not active at this time |
| orange diamond, filled | fault active at this time |
| dot in the diamond | a value was directly modified at this injection point by this time |
| blue component, heavy outline | behaviour differs from the fault-free execution by this time (with "differs since …") |
| grey component | reachable by the structure, no difference observed so far |
| white component, dotted outline | not reachable by the structure from the injection point |

A link has no recorded signal, so nothing can be observed there; it is marked "no recorded signal". With `result=`,
what that execution recorded at the time is written beside the components (`viz.values_at(result, time_s)`): level,
concentration, the readings last sent, the values held by the controller and the interlock with the time since they
arrived, the state of the motor, the number of messages lost so far.

`status_at(comparison, fault=None, time_s=None)` returns the same as data:

```python
print(status["point"]["active"], status["point"]["modified_count"])          # True 21
print(status["nodes"]["supervisory_controller"])                             # status "differs", since_s 2400.5, ...
print(status["nodes"]["methane_interlock_gate"]["status"])                   # "not_reachable"
```

## Layer 3: the notebook panel

```python
from dependbench.viz import notebook

panel = notebook.panel()             # in a notebook: displays the panel
```

The panel offers, in this order: (1) the architecture, from the decisions of `dbench.design_space()`; (2) the operating
conditions (scenario, horizon, seed); (3) zero or more faults, each an injection point of the *chosen* architecture,
one of the fault types that point allows (`PointInfo.allowed_fault_families`), a value, a start time and a duration;
(4) a **run** button, which calls `dbench.simulate_pair` when there is at least one fault and `dbench.simulate` otherwise;
(5) four tabs: the pictures of layer 1 (choice of panels, time window, pair or single execution), the schematic of
layer 2 with a time slider, the timeline, and tables (fault evidence, differing signals by component, status of the
components at the time of the slider, timeline, events filtered by component, metrics). A last row writes the
current pictures (PNG) and tables (CSV) to a folder.

It is a thin layer and can be driven from code, which is also how it is tested:

```python
panel.architecture_widgets["methane_interlock"].value = "local"
panel.architecture_widgets["methane_stale_policy"].value = "hold_last"
panel.scenario.value = "high_methane"
panel.seed.value = 23
panel.add_fault(point="methane_link.message", fault_type="PacketLoss", value=1.0, start_s=2400.0, duration_s=600.0, name="loss")
panel.run()                                                 # what the run button does
assert panel.faulty.digest() == faulty.digest()             # the same execution as the direct call above
panel.time.value = 2600.0                                   # the slider of the schematic
panel.figures["schematic"], panel.tables["fault evidence"]
```

`panel.architecture()`, `panel.conditions()` and `panel.faults()` return the ordinary objects the panel built.
`notebook.show(nominal, faulty)` and `notebook.show(result)` open the panel on results that already exist;
`panel.export("folder")` writes the pictures and tables. `examples/viewer.ipynb` contains the panel and the same
steps by plain function calls; `examples/12_plots_and_schematic.py` writes the pictures of layers 1 and 2 as files.

## What the pictures do not show

- **No cause.** "Differs from the fault-free execution" is an observation about two recorded traces. In a matched
  pair the fault is the only thing that was changed, yet the picture does not show by which path a difference arose,
  and with several faults it does not show which of them a difference belongs to. "Reachable" describes the
  connections only. The order of rows in the timeline is an order in time.
- **No verdict.** No picture says that a behaviour is acceptable, safe, correct or wrong. Threshold lines are
  switching decisions of the architecture. The methane levels of `Conditions.methane_thresholds_pct` are not drawn.
- **No measure of dependability, no statistics beyond what is drawn.** The median and range of `plot_across_seeds` describe
  the executions given, not other seeds; `plot_sweep` shows individual executions.
- **Nothing that was not recorded.** A component without a recorded signal shows no difference because none can be
  observed. An execution recorded with `record="minimal"` has no signals to draw.
- **No fidelity claim.** The schematic is a drawing of the structure graph, not a plant diagram; all physical
  parameters of the model are illustrative.

Requirements, statistics and conclusions are written by the user on the results, as everywhere in DependBench.

## Colours

One colour, one job, in every picture: dark ink for true physical quantities; blue for the execution looked at (in
a pair: the one with the fault); green for a second quantity of the same panel, always with a second cue (a stepped
line); grey for the fault-free execution; orange only for faults (active windows, the injection point). Status in
the schematic is carried by the outline as well as by the fill, so the pictures remain readable without colour.
