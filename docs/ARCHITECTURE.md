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
- **FIBlock** is attached, not imported. The hooks accept any object with
  `advance(t)` and `inject(point, value)` returning `value`, `missing`,
  `caused_by`.

## One step of the clock

1. The scheduler moves time forward and tells the injector (fault events and effects act).
2. Physics step: methane concentration, then sump level, asking each pump for its outflow. The pump's effective capacity passes its injection point.
3. Sensors due at this time sample the true value, pass it through their injection point, and send a message over their link.
4. Links pass the message through their injection point (a delay or a loss acts here) and schedule delivery after the latency.
5. The controller, when due, decides from the latest readings it holds, passes the command word through its injection point, and sends it over the command link.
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

## Deliberately absent

Multiple zones and stations (the wiring in `station.py` is the only place to
extend), the design space, scenarios, risk metrics beyond the three
properties, a real network backend, calibration of the physical parameters.
