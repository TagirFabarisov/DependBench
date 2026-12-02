# Injecting faults with FIBlock-Python

FIBlock is the only implementation of faults. DependBench provides the *injection points*: named places where a value
passes from one component to another. You build ordinary FIBlock injectors and say at which point each one sits.

```python
import dependbench as dbench
from fiblock import Bias, Gain, PacketLoss, StuckAt, Delay, Deterministic, FailureRate, ConstantTime, MeanTimeToRepair, FaultInjector, Trigger, Never, Campaign

for p in dbench.injection_points(dbench.Architecture(methane_interlock="local")):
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
result = dbench.simulate(dbench.Architecture(), dbench.Conditions(), faults, seed=1, record="all")
```

A `fiblock.Campaign` works as well: `dbench.simulate(..., faults=Campaign({...}, seed=...))`. Either way DependBench copies your
objects, wires the copies to the points, seeds them from the execution's `seed` (or from `fault_seed=` if you give one)
and leaves yours untouched; the same campaign can be passed to any number of executions.

## The arguments of the fault types, events and effects

FIBlock itself has no units: a time is in the unit of the simulation clock, which in DependBench is the second, and a
value is in the unit of the injection point (listed by `dbench.injection_points`).

| | Meaning of the argument |
|---|---|
| `Bias(v)` | adds `v`, in the unit of the point (`relative=True`: multiplies by `1 + v`) |
| `Drift(v)` | adds `v` × (seconds since activation): `v` is in units of the point per second |
| `Noise(v)` | adds `v` × a random draw (standard normal unless a distribution is given) to each value |
| `Gain(v)` | multiplies by `v` (0.5: half) |
| `StuckAt(v)` | replaces every value by `v` |
| `Freeze()` | holds the last value seen before activation |
| `Delay(v)` | values arrive `v` seconds late |
| `PacketLoss(p)` | drops each value with probability `p` while active (1.0: every value); `substitute=` gives a value to use instead |
| `Deterministic(t)` | activates once, at the first tick at or after `t` seconds |
| `FailureRate(r)` | activates at random with rate `r` per second |
| `FailureProbability(p)` | activates with probability `p` at each tick of the injection clock |
| `MeanTimeToFailure(m)` | activates after a random time with mean `m` seconds |
| `Never()` | activates only through a `Trigger` |
| `ConstantTime(d)` | stays active for `d` seconds |
| `MeanTimeToRepair(m)` | stays active for a random time with mean `m` seconds |
| `InfiniteTime()`, `Once()` | until the end of the execution; for a single tick |

The complete description of each is in the documentation of FIBlock-Python (its `README.md` and `docs/`).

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
