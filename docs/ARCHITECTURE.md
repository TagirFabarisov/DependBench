> **Historical document.** It describes the repository before the consolidation of 10 November 2026 (module paths, signal
> names and physics of that time). For the current code see `docs/README.md`.

# RiskCPS architecture, first slice

## Boundaries

```
host / experiment ──► riskcps.station (wiring) ──► riskcps.core (clock, hooks, trace)
                                                        ▲
   fiblock.Campaign ── attach_injector ─────────────────┘   (only through InjectionHooks)
```

- **core** knows nothing about pumps, methane or FIBlock. It provides the
  clock, the component base classes, messages with tags, the injection hooks
  and the trace.
- **physics, sensing, communication, control, actuation** each contain
  component types (parameter records) and component instances (behaviour).
  They talk to each other only through messages over links and through the
  physical coupling (a pump's outflow into a sump).
- **properties** read the trace after the run. They never touch components.
- **station** is the only place that knows the whole system: it instantiates
  types, names components, wires links and declares the physics step.
- **viewer** sits above everything: it builds campaigns from the `fiblock`
  registry, calls `run_station`, and reads the trace, the fault log and the
  verdicts. Its plotting and widget dependencies are optional extras; nothing
  below it imports them. `viewer.labels` is the only place that knows how an
  internal identifier (an injection point, a FIBlock class, a property) is
  named for a person; `viewer.experiment` runs, beside the campaign, the
  reference runs (same seed without faults, and without each single fault)
  that tell a tolerated error from a changed behaviour. The simulator is not
  involved in that comparison: it is a reading of two traces.
- **viewer_app** (PySide6) sits above the viewer layer and depends only on
  it: `riskcps.viewer.presentation` turns experiments into plain strings and
  rows, `riskcps.viewer.labels` names every identifier, and the desktop
  application shows them. No Qt type reaches the simulator, the trace,
  `FaultSpec`, the properties or FIBlock; the notebook is a second client of the
  same layer.
- **FIBlock** is attached, not imported. The hooks accept any object with
  `advance(t)` and `inject(point, value)` returning `value`, `missing`,
  `caused_by`.

## One step of the clock

1. The scheduler moves time forward and tells the injector (fault events and effects act).
2. Physics step: methane concentration, then sump level, asking each pump for its outflow. The pump's effective capacity passes its injection point.
3. Sensors due at this time sample the true value, pass it through their injection point, and send a message over their link.
4. Links pass the message through their injection point (a delay or a loss acts here) and schedule delivery after the latency.
5. The controller, when due, moves its state machine (Stopped, Ready, Running, WaterLowStopped, MethaneHighStopped) from the latest readings it holds, updates the stuck watchdog, passes the command word (running or not) through its injection point, and sends it over the command link.
6. The pump receives the command and changes state.

## Fault tags (Requirement 1, first form)

A fault that changes a value at an injection point puts its name on that
value. Messages carry tags; a decision carries the union of the tags of the
readings it used plus its own point's; the pump's state carries the
command's tags; the outflow carries the pump's tags plus any capacity fault;
the level carries the outflow's tags. The trace records tags on every value,
so `Trace.first_tagged(fault)` lists, per component, the first time the
fault's error reached it. A fault that is active but changes nothing (a lost
command when the pump was already in the right state) shows up only at the
link, which is the "dormant or tolerated" case of Requirement 1.

## Properties

Evaluated after the run on the true physical state and the recorded pump and
controller state: methane safety, flood protection, pump reactivity,
fail-safe shutdown and non-stuck. Reactivity and shutdown use instance
semantics: each onset of the demand is one instance, resolved when the pump
reaches the required state, with the delay compared to the deadline;
instances open at the end of the run are reported as unresolved, not
counted either way.

## Deliberately absent

Multiple zones and stations (the wiring in `station.py` is the only place to
extend), the design space, scenarios, risk metrics beyond the three
properties, a real network backend, calibration of the physical parameters.
