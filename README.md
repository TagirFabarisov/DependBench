# RiskCPS

A risk-aware cyber-physical system model for research on dependability,
fault injection and design-space exploration. This is the first runnable
slice: one methane-sensitive mine-pump station, built so that it can grow
into a multi-zone, multi-station system without changing its foundations.

```
sump ─────► water sensor ──link──►╮
                                  controller ──link──► pump ──► sump
methane ──► methane sensor ─link──►╯
```

Water flows into a sump and must be pumped out; methane accumulates in the
station's atmosphere and must inhibit the pump when it is high. Sensors
sample the physical state, send readings over links to a supervisory
controller, whose command travels over a link to the pump, whose outflow acts
back on the sump. Four domains, physical, sensing, control and actuation,
joined by communication. Every arrow is an injection point for a fault.

## What is in the first slice

- **One discrete-event clock** (`riskcps.core.Scheduler`). Physical dynamics are stepped at a fixed interval inside it; sensors, controller and links run at their own rates.
- **Component types and instances** (`riskcps.core.ComponentType`, `Component`). A type is a parameter record, a pump model or a sensor model; an instance is one such component placed under a name. A design instantiates types.
- **A replaceable link** (`riskcps.communication.Link`). Senders only call `send(message)`; the lightweight backend `DirectLink` delivers after a latency. A network simulator can replace the backend later without touching senders or receivers.
- **Generic injection hooks** (`riskcps.core.InjectionHooks`). Components pass values through named injection points; with no injector attached nothing changes. A FIBlock campaign attaches through `sim.attach_injector(...)`. RiskCPS does not import FIBlock.
- **Fault tags along the chain.** A value altered by a fault carries the fault's name; every message, decision, actuator state and physical state computed from it inherits the tag. `trace.first_tagged(name)` gives the propagation path in time order.
- **A runtime trace** of every recorded value, with time, component, domain and tags; CSV and JSON export.
- **A supervisory controller as a state machine**: Stopped, Ready, Running, WaterLowStopped, MethaneHighStopped, with hysteresis on water and on methane, a system-online input, and a watchdog that raises a stuck flag after too long in one state.
- **Initial conditions drawn per run** from the seed (mean and spread are parameters; spread 0 fixes them).
- **Property evaluation** on the true physical state: methane safety (pump never running above the critical concentration), flood protection (level never above the flood level), pump reactivity (pump running within a deadline once water is high and methane safe), fail-safe shutdown (pump off within a deadline once water is low or methane unsafe), and non-stuck (the watchdog never fires). Each verdict carries a margin where one exists.

Injection points of the station: `water_sensor.reading`, `methane_sensor.reading`, `link.water_sensor->controller`, `link.methane_sensor->controller`, `controller.command`, `link.controller->pump`, `pump.capacity`.

## Running it

Requires Python 3.9+, NumPy, and FIBlock (`fiblock`) for fault injection.
During development FIBlock is a sibling clone and the tests and examples find it there.

```bash
python -m pytest                      # 22 tests
python examples/first_slice.py        # nominal run plus five injected faults
```

The example writes one folder, `test_runs/first_slice_<UTC>/`, with
`analysis/REPORT.md` (verdict table, propagation chains, figure) and
`machine/` (traces as CSV, summary as JSON).

```python
from fiblock import Campaign, FaultInjector, StuckAt, Deterministic, ConstantTime
from riskcps import StationConfig, run_station

campaign = Campaign({"methane_sensor.reading": FaultInjector(StuckAt(0.2), Deterministic(1500.0), ConstantTime(900.0), name="stuck")}, seed=1)
sim, trace, verdicts = run_station(StationConfig(), seed=1, until=7200.0, injector=campaign)
for v in verdicts:
    print(v)
for component, record in trace.first_tagged("stuck").items():   # the propagation path
    print(record.t, component, record.variable, record.value)
```

## The desktop viewer

`riskcps-viewer` (or `python -m riskcps.viewer_app`) opens the case-study viewer:
a fixed engineering schematic of the station that can be clicked to choose where
a fault is injected, a Fault Injection (FI) Campaign builder in five steps
(where, what fault, when, how long, parameters, all with plain-language labels
and the target's units), and the results in tabs: an overview in a few
sentences, the synchronised signals with an event strip, the propagation of a
selected fault highlighted on the schematic with the timed chain underneath,
the property verdicts in obligation/deadline words, the event and trace log,
and statistics over many seeds. Runs execute off the GUI thread. *File → Save
experiment…* writes `analysis/` (report, figures) and `machine/` (fault
specifications, FIBlock campaign, verdicts, chains, traces). Internal
identifiers appear only under *View → Advanced / technical view*.

```bash
pip install -e ".[desktop]"                     # PySide6, matplotlib
riskcps-viewer
```

The desktop viewer and the notebook share one presentation layer
(`riskcps.viewer.labels`, `riskcps.viewer.presentation`), so both name things the
same way. `examples/desktop_screenshots.py` drives the application through the
first-time-user scenario without a display and saves screenshots.

## The viewer notebook

`examples/viewer.ipynb` is the programmatic and research example of the same
viewer (the desktop application above is the primary interface). It explains the station, draws
it with engineering symbols, and lets the user build a **fault injection (FI)
campaign** in five steps (where, what fault, when, how long, parameters) with
plain-language labels; internal identifiers and FIBlock class names appear only
in the optional advanced view. Running an experiment gives five tabs: an
overview in a few sentences, the synchronised signals with an event strip
(fault windows, property violations), the propagation of a selected fault
highlighted on the schematic with the timed chain underneath, the property
verdicts, and the event and trace log. A statistics panel runs the same
campaign over many seeds.

With the comparison box ticked, the experiment also runs the same seed without
faults and, for several faults, once per fault with only that fault removed.
This is what separates "a component received or computed from erroneous data"
(the fault tag reached it) from "the component behaved differently because of
it": a component that carried the tag but recorded exactly the same values as
without the fault tolerated it, and the schematic shows it as such.

```bash
pip install -e ".[viewer]"                      # jupyterlab, ipywidgets, matplotlib, pandas
python -m jupyterlab examples/viewer.ipynb
```

The viewer lives in `riskcps.viewer` and imports only the trace, the campaign and
the run function; the simulation core does not depend on it. Everything the
notebook does is also available as plain calls (`run_experiment`, `multi_seed`,
`plot_schematic`, `plot_signals`), and `Experiment.save(folder)` writes a report
with figures into `analysis/` and the data into `machine/`.

## Layout

| Package | Contents |
|---|---|
| `riskcps.core` | scheduler, component type and instance, message with tags, injection hooks, trace, simulation |
| `riskcps.physics` | `Sump`, `MethaneZone` and their types |
| `riskcps.sensing` | `Sensor` and its type |
| `riskcps.communication` | `Link` abstraction and the `DirectLink` backend |
| `riskcps.control` | `PumpController`: the five-state supervisory logic with hysteresis, methane inhibition and the stuck watchdog |
| `riskcps.actuation` | `Pump` |
| `riskcps.properties` | the five properties and `evaluate` |
| `riskcps.station` | `StationConfig`, `build_station`, `run_station`: the wiring of the single station |
| `riskcps.viewer` | viewer-neutral layer: plain-language `labels` and `presentation`, catalogue and campaign builder, `experiment` (run with reference runs), propagation inspector, multi-seed statistics, `schematic` and plots (matplotlib), notebook widgets |
| `riskcps.viewer_app` | the PySide6 desktop viewer: clickable schematic scene, campaign panel, results tabs, worker thread, main window |

See `docs/ARCHITECTURE.md` for the boundaries and what is deliberately not here yet.

Two ways to break the command path are worth telling apart: a lost message
on `link.controller->pump` leaves the pump in its last state, while a
`PacketLoss(1.0, substitute=0)` on `controller.command` forces the command
word to zero and switches the pump off, as the original case study's
package-drop block did. Both are in the demonstration.

## Not in this slice

The multi-zone mine architecture, the design space for exploration, a
scenario library, risk metrics beyond the five properties, a detailed
hydraulic pump model, and any real network simulator. All numerical values
(thresholds, deadlines, step sizes, spreads of the initial conditions) are
configuration with illustrative defaults, not calibrated to a real mine.
