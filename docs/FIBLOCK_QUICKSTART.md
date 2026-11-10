# Injecting faults with FIBlock-Python

FIBlock is the only implementation of faults. RiskCPS provides the *injection points*: named places where a value
passes from one component to another. You build ordinary FIBlock injectors and say at which point each one sits.

```python
import riskcps as rc
from fiblock import Bias, Gain, PacketLoss, StuckAt, Delay, Deterministic, FailureRate, ConstantTime, MeanTimeToRepair, FaultInjector, Trigger, Never, Campaign

for p in rc.injection_points(rc.Architecture(methane_interlock="local")):
    if p.active_in_architecture:
        print(p.id, p.value_kind, p.unit, p.allowed_fault_families)
```

## A fault = fault type + fault event + fault effect, at a point

```python
faults = {
    # a sensor reads 0.3 % too low from 1800 s for 600 s
    "methane_sensor.reading_pct": FaultInjector(Bias(-0.3), Deterministic(1800.0), ConstantTime(600.0), name="methane_bias"),
    # the pump loses half its capacity at random, with random repair
    "pump.capacity_m3_s": FaultInjector(Gain(0.5), FailureRate(1 / 3600.0), MeanTimeToRepair(300.0), name="wear"),
    # every message on the command link is lost for 2 minutes once the bias has started (chained through a trigger)
    "command_link.message": FaultInjector(PacketLoss(1.0), Never(), ConstantTime(120.0), trigger=Trigger(by="methane_bias", delay=60.0), name="command_lost"),
}
result = rc.simulate(rc.Architecture(), rc.Conditions(), faults, seed=1, record="all")
```

A `fiblock.Campaign` works as well: `rc.simulate(..., faults=Campaign({...}, seed=...))`. Either way RiskCPS copies your
objects, wires the copies to the points, seeds them from the execution's `seed` (or from `fault_seed=` if you give one)
and leaves yours untouched; the same campaign can be passed to any number of executions.

## What you get back

```python
result.faults.summary()                       # per injector: configured / activated / effective and the times
a = result.faults.activation("methane_bias")
a.scheduled_s, a.activated_s, a.deactivated_s, a.first_modified_s, a.modified_count, a.intervals
t, active = result.faults.flag("methane_bias")            # active state on the injection clock (0, dt, ..., horizon)
t, changed = result.faults.effect_flag("methane_bias")    # ticks during which a value was actually changed
result.faults.effect_times("methane_bias")                # the exact instants
result.faults.affected("methane_bias")                    # components reached by the fault's tag, with first times
result.events(fault="methane_bias")                       # events that carry the tag
result.faults.log                                         # FIBlock's own activation / deactivation records
result.faults.campaign_spec                               # FIBlock's plain-data specification of what ran
```

Three different things: an injector is **configured** when it is in your list; **activated** when FIBlock made it
active; **effective** when it changed, suppressed or delayed at least one value. A `Bias(0.0)` is activated and never
effective. A packet loss during which nothing was sent is activated and not effective. A lost message is an effect.

## Which fault fits which point

| Kind of value at the point | Fault types | Not possible |
|---|---|---|
| `float` (a reading, a flow, a capacity) | `Bias`, `Drift`, `Noise`, `Gain`, `StuckAt`, `Freeze`, `Delay`, `PacketLoss` | `BitFlip` |
| `boolean` (a command, an availability, a gate) | `StuckAt(True/False)`, `Freeze`, `Delay`, `PacketLoss` | arithmetic (`Bias`, `Gain`, ...) |
| `message` (a delivery on a link) | `PacketLoss`, `Delay`, `Freeze` (repeats the last message) | arithmetic, `StuckAt`, `PacketLoss(substitute=...)` |

To change the number *inside* a message use the link's payload point (`water_link.payload_m`,
`methane_link.payload_pct`, `command_link.payload`); the message keeps its sampling time and tags. Where a value cannot
be absent (a physical quantity, a state: `pump.capacity_m3_s`, `ventilation.*`, `interlock.gate`, ...), `PacketLoss`
needs a `substitute` and `Delay` needs `gap="hold"`. Anything else is refused **before** the execution starts, with the
point, the kind of value, the fault type and the alternatives in the message (`UnsupportedFaultAtPoint`); a misspelled
point is `UnknownInjectionPoint`, a point that the chosen architecture does not have is `UnavailableInjectionPoint`.

## Time

The fault injector is advanced on a fixed clock: once per physics step, the first time at `t = 0`. A fault scheduled at
100.3 s with a 1 s step becomes active at 101 s; `scheduled_s` and `activated_s` record both. A fault scheduled at 0 is
active from the first instant. `FailureProbability(p)` means probability `p` per tick of that clock (so it depends on
the step); `FailureRate(λ)` is a rate per second and does not. A fault that is active at tick `T` acts on the physics
step that starts at `T` and on every sample, message and decision from `T` on.

## Names before 10 November 2026

`methane_sensor.reading`, `water_sensor.reading`, `interlock_sensor.reading`, `pump.capacity`,
`link.water_sensor->controller`, `link.methane_sensor->controller`, `link.sensors->controller`, `link.controller->pump`
are still accepted (with a `DeprecationWarning`) and mean the points listed as "earlier name" in
[REFERENCE_TABLES.md](REFERENCE_TABLES.md).
