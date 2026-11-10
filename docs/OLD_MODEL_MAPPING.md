> **Historical document.** It describes the repository before the consolidation of 10 November 2026 (module paths, signal
> names and physics of that time). For the current code see `docs/README.md`.

# Mapping the Simulink mine-pump case study onto RiskCPS

Source inspected (2026-09-28): `mine_pump_system_GA.slx` (unpacked XML: root
system, controller chart_76, monitor chart_60, reward chart_41), `init.m`,
`localResetFcn.m`, `setDefaultActionInputs.m`, `dse/runBOBatch.m`
(`createMinePumpMetadata`), and the monitor semantics reconstructed in July 2026.
Nothing from this document has been implemented; the last column lists candidates
for review.

## 1. What the old model contains

**Time and randomness.** Fixed step 0.1 s, run length 1500 s. Random generator
unseeded (`rng('shuffle')`). Initial water level drawn from N(3.3, 0.3²) and
initial methane from N(0.1, 0.1²) at every run.

**Water.** Level = integral of (intake − pumping out), in abstract level units.
Intake per second = a drift that switches at random each second between +0.001
and −0.001, plus a uniform draw in [−0.01, 0.02]. Pumping out = the flow of a
Simscape hydraulic circuit (centrifugal pump at 1750 rpm, resistive low-pressure
pipe with static head 10 m, diameter 2 in, length 500 m) scaled by 6, passed
through a pump fault block, plus a uniform draw in [−0.04, 0.02], multiplied by
the control signal (0/1). Pipe head, diameter and length were set up as variants
but only one value of each was ever used.

**Methane.** Level = integral of (inflow − decay + a cyclic pattern + noise).
Inflow switches at random each second between 0.01 and 0.02; decay is a
constant that switches between −0.008 and −0.015 (not proportional to the
concentration, so there is no ventilation term); a five-value pattern
[0.003, −0.004, 0.007, −0.008, −0.004] cycles with the integer clock; two uniform
draws at 0.1 s in [0.01, 0.1] and [−0.1, −0.01] are added. The result is a
random walk with drift and a periodic component.

**Sensing.** The controller receives the water level directly (no sensor, no
faults). The methane level goes through two FIBlock blocks in series before the
controller: a time delay (block 1: delay 10 samples, failure probability 0.0008
per step, constant 1 s) and a bias (block 2: −0.2, probability 0.0008 per step,
constant 5 s). The sensed methane is not logged.

**Control.** A five-state chart: Stopped, Ready, Running, WaterLowStopped,
MethaneHighStopped. Ready → Running when sensed methane < 2 and water > 2;
Running → WaterLowStopped when water < 1, back to Running when water > 2;
Running → MethaneHighStopped when sensed methane > 2, back to Running when
sensed methane < 2 (the restart latch is set true inside the state, so there
is no hysteresis on methane); Stopped ↔ Ready on a systemOnline input. Any
state held longer than 1000 s raises a stuck flag.

**Actuation.** Control signal → FIBlock block 4 (package drop, replaces the
signal by 0, probability 0.001 per step, constant 5 s) → multiplies the pump
flow. Pump flow → FIBlock block 3 (noise within 150 % of the value,
probability 0.005 per step, constant 1 s).

**Design variables.** Six integers in 1..10: controller, pump and sensor
dependability, and controller, pump and sensor recoverability. They reach the
fault blocks through the trigger input as encoded levels: a dependability
level sets the block's failure probability to 1e-4 × level per step (higher
level = worse component), a recoverability level sets its mean time to repair
to 0.01 × level. The reward charges 1.2 × (11 − level)² per component against
budgets of 100.

**Monitored properties** (evaluated on actual methane, 0.1 s grid):
φ1 methane safety: never pump while methane > 2.0. φ2 high-water reactivity:
if methane < 1.0 and water > 2.0 and pump off, pump on within 2 s. φ3 fail-safe
shutdown: if water < 1.0 or methane > 1.0 while pumping, pump off within 20 s.
φ4 prolonged inactivity: as φ2 with different edge handling. φ5 non-stuck:
stuck flag never raised. Reward penalties [5.0, 1.5, 4.2, 1.0, 1.8] per pulse,
plus budget terms, a compliance reward and a pump-usage bonus. Known structural
mismatch: the controller inhibits at sensed methane > 2 while φ3 demands
shutdown at actual methane > 1, so φ3 is violated in every run.

**Logged signals.** Reward, sp1..sp5, pumpOn, actualMethaneLevel, waterLevel,
stuckFlag, at 0.1 s.

## 2. Old concept → RiskCPS now → missing or different

| Old Simulink concept | RiskCPS first slice | Missing / different (candidates for review) |
|---|---|---|
| Fixed step 0.1 s, 1500 s horizon | discrete-event clock, physics step 1 s (configurable), horizon free | nothing missing; step and horizon are configuration |
| Unseeded randomness | one seed, one stream per process | improvement; nothing missing |
| Random initial water and methane per run | fixed initial values in the types | **missing**: randomised initial conditions as a run-level draw |
| Water: integrator, uniform noise intake with drift regime | sump with autoregressive inflow and surges, m³/s and m² | different model of the same function (stochastic inflow); nothing missing |
| Pump flow from a hydraulic circuit (head, pipe) × command | constant capacity while on | **missing**: a physical pump model where flow depends on head and pipe; optional, it is also a variant axis the old model set up but never used |
| Pump flow noise, uniform [−0.04, 0.02] | none | minor; expressible as an intrinsic noise parameter or a FIBlock Noise on `pump.capacity` |
| Methane: random walk with drift regimes, cyclic pattern, constant decay | baseline release, ventilation proportional to concentration, Poisson bursts | different model of the same function (stochastic methane with episodes); the periodic pattern and the constant decay were workarounds and are not reproduced |
| Methane sensing through delay and bias fault blocks | methane sensor + link, both with injection points; FIBlock Delay and Bias available | covered |
| Water level read directly, no sensor | water sensor + link with injection points | covered, richer than the old model |
| Five-state controller, thresholds sensed methane 2 / water 2 and 1, no methane hysteresis, systemOnline and allowRestart inputs | supervisory controller with hysteresis on water (2/1 m) and methane (0.8/0.6 %), no explicit states, no online/restart inputs | **missing**: explicit state machine (Ready, Running, WaterLowStopped, MethaneHighStopped) if it is to be reproduced; online/restart inputs; **decision**: threshold values and whether methane keeps a hysteresis |
| Stuck detection: any state > 1000 s → stuck flag | none | **missing**: time-in-state watchdog on the controller, feeds φ5 |
| Command fault: package drop replaces the signal by 0 | link controller→pump with FIBlock PacketLoss (message lost, pump keeps its last state); `controller.command` point for a value fault | covered with different semantics; FIBlock's `PacketLoss(substitute=0)` reproduces the old "drop to zero" if wanted (**decision**) |
| Pump fault: noise on the flow | `pump.capacity` point; Gain, Noise, Drift available | covered |
| Six design variables encoded into fault probabilities and repair times through the trigger input | none; fault parameters are set on injectors directly | deferred by decision; when the design space comes, the system sets injector parameters, no encoding through the trigger input |
| φ1 methane safety, critical 2.0 | methane safety, critical 1.0 (configurable) | covered; **decision** on the value |
| φ2 high-water reactivity, bound 2 s | pump reactivity, deadline 60 s (configurable) | covered; **decision** on the bound (2 s was one step of the old controller) |
| φ3 fail-safe shutdown, bound 20 s | none | **missing**: shutdown-within-deadline property after water low or methane unsafe |
| φ4 prolonged inactivity (formally φ2) | none | **missing** only if the distinction is wanted; formally identical to reactivity |
| φ5 non-stuck execution | none | **missing**, together with the stuck watchdog |
| Flood: none | flood protection, 3.0 m | new in RiskCPS |
| Reward function | none | out of scope of the CPS (an exploration objective, later) |
| Ten logged signals at 0.1 s, sensed methane not logged | full trace: true state, readings, messages, decisions, pump state, with fault tags | covered, richer |
| Horizon censoring of obligations | properties report unresolved instances | covered |

## 3. Candidates, in the order I would take them

1. Randomised initial conditions as a run-level draw from the seed.
2. Controller state machine with the four operating states, the stuck watchdog and φ5.
3. Fail-safe shutdown property (φ3), with the deadline as a parameter.
4. Threshold and bound values: one decision for the controller (sensed methane inhibit/release, water high/low) and one for the properties (critical methane, reaction bound, shutdown bound).
5. Command-fault semantics: message loss (current) versus drop to zero (old).
6. Optional: physical pump model with head and pipe parameters; pump flow noise.
7. Not now, by decision: design variables, reward, scenario library.
