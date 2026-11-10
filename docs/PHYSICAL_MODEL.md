# Physical model

Default profile `minepump_v2_illustrative`, version 2.0 (specification v1.0, decisions S02–S08). All values are in
[REFERENCE_TABLES.md](REFERENCE_TABLES.md). **The form of the equations is established practice (see
`docs/audits/PHYSICAL_MODEL_REFERENCES_2026-11-10.md`); the parameter values are illustrative and nothing has been
validated against measurements.**

Units: seconds, metres, cubic metres, m³/s, kW, kWh. Methane concentration is a volume fraction inside the model and a
percentage by volume (`*_pct`) at every public boundary.

## 1. Time

One scheduler. Events that fall on the same instant run in this order, whatever order components were built in:

1. the fault injector's clock advances (one tick per physics step, the first at `t = 0`);
2. messages due at that instant are delivered;
3. the controller decides, on the readings delivered so far;
4. sensors sample the last committed physical state;
5. the physical state advances over the step that starts at that instant;
6. bookkeeping.

The physics step starting at `T` is computed at `T` from what is known at `T` (commands delivered up to `T`, fault state
of the tick at `T`), and its end state is committed for `T + dt`. A sensor sampling at `t` therefore reads the state at
`t`. A per-step signal has samples at `dt, 2·dt, …, horizon`; sample `k` (time `(k+1)·dt`) is either the state at that
time (`step_end`: level, concentration, speed) or the value that held during the step ending there (`step_interval`:
flows, electrical state). The motor's electrical state changes on the physics grid.

The physics step `dt` is configurable (it must not exceed the controller period). Methane is integrated exactly, so its
trajectory does not depend on `dt`; the pump's discharge over a step is the mean of the curve at the step's two ends,
and the inflow is piecewise constant per step, so water quantities converge with `dt` but are not identical across steps.

## 2. Water

`A · dh = (inflow − discharge) · dt`, with `A` the sump's area. The discharge of a step is limited to the water present
at its start plus the water entering during it: the level never becomes negative. Water above the configured flood level
is reported as time above that level; nothing is diverted.

Inflow = a slowly varying background plus surges.
Background: first-order autoregressive around the scenario mean with a **correlation time** `τ = −1/ln(0.99) s ≈ 99.5 s`:
at step `h` the persistence is `ρ(h) = exp(−h/τ)` and the innovation spread `σ·sqrt(1 − ρ²)`, so the 60 s correlation
(0.547) and the stationary spread do not depend on the step. Values are truncated at zero.
Surges: Poisson arrivals in continuous time, exponential volume, added in the step that contains the arrival.
`sump.inflow_total_m3_s` includes surges; `sump.inflow_background_m3_s` does not.

## 3. Methane and ventilation

One well-mixed volume `V` at constant pressure and temperature, clean incoming air, methane inflow `q(t)`, fresh-air
flow `Q(t)`:

```
V dc/dt = q (1 − c) − Q c = q − (Q + q) c
```

Over an interval `h` with constant `Q` and `q`, with `a = (Q + q)/V` and `c∞ = q/(Q + q)`:

```
c(t + h) = c∞ + (c(t) − c∞) · exp(−a h)            (a = 0: c unchanged)
exhausted = (Q + q) · [ c∞ h + (c(t) − c∞) (1 − exp(−a h)) / a ]
```

Both are evaluated in closed form. A physics step is split wherever a release event starts or ends, so no event is
spread into the wrong interval. Invariant, checked on every execution: `V·(c_end − c_start) = emitted − exhausted`
(reported as `methane_mass_balance_residual_m3`).

**Methane source.** `q(t)` = background emission + the sum of the rates of all release events active at `t`. A release
event has an onset, a duration and a total methane volume, released at a constant rate; overlapping events add, and a
later event never changes an earlier one. Stochastic events: Poisson onsets in continuous time (rate per scenario),
duration 120 s, volume `min(Exp(1.5 m³), 4.5 m³)`. The cap is a design choice, not a geological maximum. Deterministic
events can be given in `Conditions.release_events`. The source depends on nothing in the system (not on the pump, not
on the water).

**Ventilation** is a component. It is asked for an air flow (its rated flow, or the latest entry of
`Conditions.ventilation_schedule`, an external input), it is available or not, and it delivers
`min(request, rated flow)` when available and the passive flow (0) otherwise, immediately or, with a response time
`τ_v > 0`, as `dQ/dt = (Q_target − Q)/τ_v` (the methane balance then uses the exact mean flow of the step). Faults can
act on the request, the availability and the actual flow. A faulted actual flow outside `[0, rated flow]` is confined to
that range; the raw value is recorded (`ventilation.raw_actual_m3_s`) and an event marks the saturation. There is no
automatic reaction of the ventilation to methane.

**Both methane sensors read the same concentration** (one volume), at their own instants and with independent noise.
This is a simplification, not a claim of spatial accuracy.

## 4. Pump

Four quantities, never interchangeable:

| Signal | Meaning |
|---|---|
| `pump.command` | the command last delivered to the pump (may be old) |
| `pump.energized` | the motor is actually supplied: command ON, not expired (fail-safe policy), supply available, interlock gate letting power through |
| `pump.speed_fraction` | rotor speed `r ∈ [0, 1]` |
| `pump.discharge_m3_s` | water actually leaving the sump |

Speed: `dr/dt = (r_target − r)/τ`, `r_target = 1` while energized and `0` otherwise, `τ = τ_up` or `τ_down`, integrated
exactly. Discharge at speed `r`: intersection of the pump curve with a static head,

```
Q(r) = Q_rated · sqrt( max(H0 r² − Hs, 0) / (H0 − Hs) )
```

so there is no discharge below the cut-off speed `sqrt(Hs/H0)` (0.577 with `H0 = 12 m`, `Hs = 4 m`) and the rated
discharge at full speed. After the motor loses power the discharge declines with the speed and stops at the cut-off;
there is no period of full flow without power. Electrical input is the rated power while energized and zero otherwise;
`pump_electrical_energy_kwh` is its integral. Flow during coast-down is fed by the rotor's stored energy and draws
nothing. This is a deliberately simple surrogate, not a calibrated machine model.

## 5. Control, old information, interlock

**Controller.** Five states (Stopped, Ready, Running, WaterLowStopped, MethaneHighStopped) with hysteresis on water
(high / low) and methane (inhibit / release), deciding every 5 s on the readings last delivered. Every reading carries
the time it was sampled; its age is `now − sampling time`; it is *expired* when the age has reached the timeout (`>=`).
A repeated or delayed message keeps its original sampling time, so it cannot make old content look fresh.

| Policy | Expired methane reading | Expired water reading | Expired command at the pump |
|---|---|---|---|
| `hold_last` | keep using it, report `stale` | keep using it, report `stale` | keep the last command |
| `fail_safe_on_timeout` | not trusted: treated as methane at the inhibition level (no energization, command OFF) | not trusted: treated as low water (no demand) | motor de-energized |

Defaults: fail-safe for methane (25 s) and for the command (25 s), hold-last for water (30 s). A message that is lost is
*absent*; a command forced to OFF is a delivered value; the two are different faults with different consequences.
Until both readings have arrived once, the controller waits in Ready and sends nothing.

**Interlock** (optional): its own methane sensor (own variant, own sampling, own noise), wired directly, and a gate in
the motor's supply. It inhibits at or above 0.9 % and releases at or below 0.9 − 0.2 = 0.7 % (the hysteresis is an
explicit setting). Under fail-safe (default) it also inhibits while it has no reading or its reading is expired (25 s).
`interlock.gate_open = True` means the gate lets power through. The gate acts on the motor's supply only. A fault on the
gate, on the enable signal or on the interlock's sensor can defeat the protection, and the motor's recorded electrical
state then shows it. It is not a certified safety function.

## 6. Legacy profile

`legacy_2026` reproduces the code of commit `3089a32`: explicit-Euler methane in percent with unbounded exponential
concentration bursts whose remaining amount is re-spread when another burst arrives; full pump flow from 5 / 8 s after
energization until 15 / 25 s after de-energization; hold-last everywhere; inflow persistence per step; physical state
committed one step late (a sensor reads the state of one step earlier). It is marked `legacy_unvalidated`, is never the
default, and exists so that earlier results can be reproduced; `tests/test_legacy_profile.py` checks 60 stored
executions exactly.
