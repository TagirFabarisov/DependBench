# RiskCPS as a research instrument — exemplar study and three-stage assessment

Date: 2026-11-26. Investigation only: nothing in RiskCPS, FIBlock-Python, the MATLAB FIBlock toolbox, the Simulink
models or Attention-DSE was changed. This report is the only new file in the repository.

## 0. Scope, sources and how to read the evidence

**What was inspected**

| Subject | Version inspected |
|---|---|
| RiskCPS (Python) | `~/Documents/RiskCPS-SEAMS2027`, branch `SEAMS2027`, commit `c63e18a`, package 0.3.0, model `minepump_v2_illustrative` 2.0 |
| RiskCPS (Simulink) | `~/Documents/WP3_project/case_studies/WMPumpSystem/mine_pump_system_GA.slx`, model version 1.729, saved 2026-09-04 with R2024b (an uncommitted working copy; the committed revision is 1.726, git `b320d30`); six sibling models compared against it |
| FIBlock-Python | `~/Documents/FIBlock-Py`, commit `1ae6d5d`, version 0.2.0 |
| MATLAB FIBlock toolbox | `~/Documents/MATLAB/RLFI` (last commit `a6352d6`, with uncommitted edits to `Fault_injection/wrapper.m` and `FaultInjector.m`) |
| Wildfire-UAVSim (SEAMS 2024) | `github.com/atenearesearchgroup/Wildfire-UAVSim`, commit `b63f19b` (2024-01-18) |
| Platooning LEGOs (SEAMS 2021) | the given address redirects to `github.com/KAIST-SE-Lab/Platooning-LEGOs`, commit `ad92abf` (2021-05-22) |
| FactorySim (SEAMS 2026) | `github.com/AliTrb/FactorySim`, commit `c730f39` (2026-05-01) |
| iFogSim-Placement (SEAMS 2026) | `github.com/DawnSpider96/iFogSim-Placement`, commit `296008e` (2025-12-15) |
| CCDUIT (SEAMS 2025) | the exemplar page links only the paper and Zenodo record `10.5281/zenodo.14753342` (`ccduit-prototype.zip`, 154 files) |

All five links were verified; one had moved.

**An assumption you should confirm.** Seven Simulink mine-pump models exist. I took `mine_pump_system_GA.slx` as *the*
Simulink implementation because the README of that folder names it as the environment model. The most recently saved
file, `mine_pump_system_slide.slx` (2026-10-20), is the older agent-in-the-loop model regrouped into four subsystems;
its plant, controller and fault settings are identical to the GA model, and as saved it is probably not runnable.

**Evidence labels**

- **[V]** verified by me: I read the file or ran the code. All statements about the behaviour of the Python RiskCPS are
  of this kind; the scripts I used are throw-away probes outside the repository.
- **[R]** read by a reader I instructed, from the files named, with nothing executed. For the Simulink model I
  spot-checked the central facts in the unpacked model files (step size, stop time, controller conditions, the four
  fault masks, the gain of 6, the seven random blocks and their seeds, the ten logged series). The full Simulink
  inventory (2,553 lines, with every block, parameter and the chart code verbatim) is at
  `/private/tmp/claude-501/-Users-tagir-fabarisov-Documents-RiskCPS/5df2c7c3-10a4-44f8-83e9-ce891dec1c7e/scratchpad/simulink/SIMULINK_INVENTORY.md`;
  it is a temporary location, so say if you want it kept.
- **[I]** my interpretation.
- **Not run:** no exemplar was built or executed; MATLAB was not opened; no Simulink model was simulated. Statements
  about run-time behaviour of those systems are read from code or from stored traces, as marked.

A note on earlier guidance: you ruled in September that RiskCPS carries nothing over from the summer Simulink model.
I have kept to that for what may be *copied* (nothing) and treated the present request as governing what is
*compared*.

---

## 1. Main findings

1. **The two implementations are not, today, two implementations of one system.** They share the application idea, the
   five state names of the supervisory controller, the water band (start above 2, stop below 1) and the idea of FIBlock
   blocks on the methane reading, the pump flow and the pump command. Beyond that they differ materially: the Simulink
   model has no ventilation (methane is an autonomous random process), no sump geometry or units, no water sensor, no
   network, no interlock and no structural variability; its "design vector" sets fault probabilities and repair times,
   and its model file contains the property monitor (sp1–sp5) and the reward. What can honestly be described jointly
   is narrow (§3.9). Closing the gap, or presenting the gap, needs your decisions (§3.10).
2. **The Simulink model has internal problems that matter independently of the comparison** [R]: the same plant
   disturbance and methane trajectory in every run (fixed seeds); a design-vector direction in which a *higher*
   "dependability" level means *more* faults and is *cheaper*; committed revisions in which the design vector did not
   reach the fault injectors at all (corroborated by 150 stored traces); dependence on uncommitted toolbox code; and
   feedback loops whose resolution by Simulink cannot be determined from the files.
3. **None of the five exemplars is a strong research instrument by engineering standards**, and RiskCPS already exceeds
   all of them in scriptable use, repeatability, fault injection and recorded evidence. The useful lessons are a small
   number of specific mechanisms (§2.3), not an overall design to imitate.
4. **All five exemplars concern run-time adaptation. RiskCPS supports design-time choice only**: an external method
   cannot observe or act during an execution [V]. Whether RiskCPS should offer that is the largest open decision for
   its fit as a SEAMS exemplar (§5.2).
5. **RiskCPS's raw material for research workflows is complete; several workflows cost the researcher unnecessary
   effort** [V]: joining structure with traces (three naming schemes), following a fault's consequences through the
   system (about twenty lines of the user's own code), running anything but a seed batch (no sweep facility), and
   getting results into tables. There is no visualisation at all since the earlier viewers were removed.
6. **Three defects found** [V]: the Gymnasium environment fails Gymnasium's own checker in its default setting;
   `simulate()` refuses the plain-data fault description that a result itself stores; and in FIBlock-Python a
   stochastic fault is polled twice on any step in which another fault starts or ends, so its activation probability
   on those steps is doubled.

---

## 2. Preliminary investigation of accepted exemplars

### 2.1 What each exemplar is, as an instrument

**Wildfire-UAVSim** (five Python files, 725 lines, on Mesa 1.2.1) [R]. A grid fire-spread model with UAVs, shown in
Mesa's browser page (Start/Step/Reset, speed slider; fuel, fire, smoke and each UAV's observation square drawn live).
Every setting is a constant in `common_fixed_variables.py`. A researcher's method is connected by editing
`WildFireModel.step()` at two `# TODO` comments (`wildfire_model.py:182-185`). Nothing is written to disk: two numbers
are printed and the process exits (`:169-174`). Most randomness comes from `random.SystemRandom()`, which cannot be
seeded. Smoke does not affect what a UAV observes (`agents.py:222-234`), although partial observability is in the
title. The adaptation strategies the paper mentions (DQN and another) are not in the repository.

**Platooning LEGOs** (four MicroPython programs, 909 lines; Best Artifact Award 2021) [R]. Three physical LEGO robots.
There is **no simulator**: "software implementation" means the control program on the robots. A researcher edits the
body of the control loop in each vehicle's file. Output is one CSV log per vehicle with unsynchronised clocks. The
published files contain undefined names (`vehicle-2.py:84-101`), so they are not exactly what produced the published
logs. *It therefore offers no precedent for presenting two implementations of one system*; it presents hardware,
control program and logs as layers of one system.

**CCDUIT** (a FastAPI service of 1,144 lines plus eleven modules; needs three Docker containers per node) [R]. Not a
simulator: a live distributed prototype with no plant model, no simulated time and no attachment point for an external
method. Experiments are set up by about twenty hand-made web requests in a fixed order; measurement is switched on by
un-commenting code lines. Only one of the paper's four experiments is packaged. Comparable to RiskCPS only in how
experiments are set up and recorded.

**FactorySim** (79 Java files, 4,575 lines; one Python planner of 698 lines) [R]. A JavaFX window showing stations,
moving parts, a jam button, a per-task history. It runs in wall-clock time only (a 400 s batch takes 400 s;
`TimeService` reads the system clock), has no mode without the window, no seeds, and one kind of disturbance (a station
jam). Its integration interface is one web request, `POST /plan`. **With the multi-objective planner selected, the
Java program does not simulate the factory**: `Scheduler.doScheduling` returns at once and `AnimationService` replays
the time stamps the planner computed, so the paper's comparison of two schedulers compares two different models.
The "evaluation mode" tab is a mock-up with a hard-coded table.

**iFogSim-Placement** (the authors' part is about 7,000 lines of Java on top of iFogSim2/CloudSim) [R]. Batch
simulations defined in YAML, eight shipped placement methods, four separate random seeds, one result CSV. No
visualisation, no faults or noise of any kind, Java only, no bridge to Python or learning libraries. The headline
metrics are computed at decision time, partly from values the method under test reports about itself
(`SPPMonitor`, `determineLatencyOfDecision`); the "partial observability" is a convention, since the method also
receives the live device objects; the `Failure ratio` column appears to be miscomputed.

### 2.2 Comparison across the ten questions

| Question | Wildfire-UAVSim | Platooning LEGOs | CCDUIT | FactorySim | iFogSim-Placement | RiskCPS 0.3.0 [V] |
|---|---|---|---|---|---|---|
| How a researcher interacts | run `main.py` from an IDE; browser page | build robots, paste programs, start by hand | start services, issue web requests | window, buttons | run a Java main class | Python functions; eight example scripts |
| How configuration and scenarios are given | constants in one source file | constants and literals in each file | four constants; API calls in order | layout files compiled into the program; one playback file | YAML list of runs; much else in source | checked `Architecture` and `Conditions` objects; overrides by parameter name |
| Interfaces | graphical only | none | web API | graphical only | none beyond main classes | programmatic only |
| Live or interactive inspection | live grid, hidden-quantity view | none | none | live view, task histories | none | none |
| Connecting an external method | edit the core's `step()` | edit the control loop | none | replace a web service at a fixed address | subclass + edit a factory + fill five internal maps | two plain-data adapters; no core edit |
| Access to internal state and events | through model objects; empty data collector | module variables | database queries, console | in-process event bus, by adding Java code | singleton monitor; console | 33 named signals with units, typed events, per-fault evidence |
| Outputs | two printed numbers | one CSV per robot | bare number files | one text file or one JSON, overwritten | one CSV without seeds; per-request data deleted | result object; folder with a description file and arrays |
| Repetition, sweeps, seeds | unseedable; exits after a run | none | fixed sleeps, unseeded | none; wall-clock | list of runs, four seeds; no grid | one seed fixes everything; seed batches in parallel; **no sweep facility** |
| Scientific / learning libraries | Mesa only | none | none | `pymoo` in the planner | a constraint solver, a routing library | NumPy; optional Gymnasium environment |
| Extension without touching the core | not possible | not possible | data through the API only | planner service and playback file only | placement methods, nearly | parameters, architecture, conditions, faults; **components and controller are fixed** |
| Disturbances and faults | two global switches | physical obstacles, unrecorded | none | station jam, button or file | none | 27 typed injection points, any FIBlock fault, recorded |
| Run-time adaptation by an external method | yes, by editing the step | yes, it is the program | by API client | yes, replanning on jam or goal change | yes, a decision every interval | **no** |

### 2.3 Engineering solutions worth learning from

Each is a specific mechanism, with where it was seen.

1. **One path for interactive and scripted disturbances** (FactorySim: the jam button and the playback file post the
   same two messages, `GUIOutgoingConnection.jamWorkstation` and `PlaybackService`). A scenario explored by hand and a
   replayed one exercise identical code. For RiskCPS: any viewer should build ordinary FIBlock campaigns and call
   `simulate`, never a path of its own.
2. **A minimal text form for a disturbance script** (FactorySim `docs/jamplayback.txt`: lines of `time:target`).
   RiskCPS has the richer equivalent in FIBlock's plain-data campaign description, but `simulate()` does not accept it
   (§4.2).
3. **Showing a hidden internal quantity, not only the state** (Wildfire-UAVSim's `PROBABILITY_MAP` mode draws each
   cell's ignition probability; the observation footprint of each UAV is drawn on the live view). For RiskCPS the
   analogues are: what the controller believes against the truth, message ages, and where a fault's effect has reached.
4. **A narrative history per object that can be opened during inspection** (FactorySim's per-task history). For
   RiskCPS: per-component event lists already exist (`result.events(component=...)`).
5. **Separate seeds for separate sources of randomness** (iFogSim-Placement's four seeds), so the environment can be
   held fixed while the method's randomness varies. RiskCPS already separates the environment, component noise and
   fault streams by name, and exposes `fault_seed`.
6. **Stale information arising from the simulation itself** (iFogSim-Placement: the decision-maker's ledger is updated
   only by delayed messages). RiskCPS already models message ages and expiry.
7. **Each party logs its own state beside the state it received, with the sender's time stamp** (Platooning LEGOs'
   follower logs: `front_time` etc.), so stale or repeated messages are visible afterwards. RiskCPS records
   `controller.methane_age_s` and the like.
8. **Pause, resume and terminate verbs on a running activity** (CCDUIT, `interaction_process` lines 277–298), as a
   pattern for outside intervention during a run. Relevant only if run-time interaction is wanted (§5.2).
9. **A scripted setup and teardown pair per experiment, and results shipped beside the scripts that produce them**
   (CCDUIT `Experiment_config.py`, `Experiment_clean.py`, `Results/`).
10. **A parameter table that reads identically in code, README and paper, with named scenario presets**
    (Wildfire-UAVSim). RiskCPS generates `docs/REFERENCE_TABLES.md` from the code, which is stronger.
11. **Two-phase update: compute, then commit** (Wildfire-UAVSim `agents.py:76-101`). RiskCPS's scheduler does this.

### 2.4 Limitations to avoid, all observed in accepted exemplars

- The method under test edits the core (Wildfire-UAVSim, Platooning LEGOs), or must fill internal bookkeeping the
  documentation does not mention (iFogSim-Placement).
- Results that are predictions of the method under test rather than outcomes of the simulated system (FactorySim;
  partly iFogSim-Placement).
- Experiments that can only be run by hand in a window, in wall-clock time (FactorySim).
- Unseeded or unseedable randomness (all five, in different ways).
- Outputs without identifiers, configuration or seeds (all five).
- Configuration duplicated in two places (FactorySim: Java resources and Python constants).
- A claimed capability that the code does not implement (Wildfire-UAVSim's smoke; FactorySim's evaluation tab;
  Platooning LEGOs' noise and failure injection, which exist only in the paper).

RiskCPS has none of these. The one item of this list it should watch is the last: the paper must claim only what the
code does.

---

## 3. Stage 1 — Simulink–Python consistency assessment

Classification used in the tables:

- **L** legitimate implementation-specific engineering decision.
- **D** intentional difference in modelling detail or functionality.
- **U** unintentional inconsistency (or a defect on one side). Where I cannot know the intent, I write "U?".
- **M** materially changes the modelled CPS, its functionality or its dependability characteristics.

"Simulink" means `mine_pump_system_GA.slx` revision 1.729 [R]; "Python" means RiskCPS 0.3.0 [V].

### 3.1 Physical models and environmental processes

| Aspect | Simulink | Python | Class |
|---|---|---|---|
| Water store | `waterLevel = ∫inflow − ∫pumped`; two plain integrators without limits; no area or volume; a dimensionless "level" that can become negative | volume balance of a sump of 10 m²; level in metres; a flood level of 3 m reported as an observation | **M**: no geometry and no units on one side |
| Inflow | uniform on [−0.01, 0.02] per second, redrawn each second, ± 0.001; mean 0.005; can be negative; no surges | slowly varying inflow with a correlation time, plus surges arriving as a Poisson process | D, **M** (surges are the main cause of flooding in Python) |
| Pump | a Simscape centrifugal pump running at a constant 1750 rpm through a pipe (2 in, 500 m, 10 m head); the controller's command only multiplies the measured flow before integration; flow in m³/s × 6 is used directly as "level per second"; an added uniform term on [−0.04, 0.02] can make "pumping" raise the level | motor electrical state, rotor speed with a first-order response, a head curve giving discharge; variants `standard` and `large` | D in the level of detail; **M**: no spin-up or run-down, and the pump hydraulics are not affected by the command, in Simulink |
| Methane | `∫` of random terms with a mean drift plus a fixed time schedule of rate changes at about 200, 300, 400, 500 and 600 s; independent of everything else; dimensionless; can become negative | mass balance of a well-mixed volume of 300 m³: emission and release episodes in, dilution by ventilation air out; per cent by volume | **M** |
| Ventilation | none | a component with a requested and an actual air flow, three injection points and a schedule | **M**: the causal path "ventilation degrades → methane rises" exists only in Python |
| Coupling between water and methane | only through the controller | only through the controller | same |
| Initial conditions | `3.3 + 0.3·randn` and `0.1 + 0.1·randn`, drawn by `init.m`; they enter as rates during the first second, so both levels start at 0 and ramp up; the search scripts do not set them (one value, about 2.79, was in force for a whole stored batch) | drawn per execution from the seed (level mean 1.5 m, methane mean 0.5 %), or set in `Conditions` | D; the ramp from zero and the unrecorded workspace value are **U?** |
| Randomness of the environment | all seven random blocks have fixed seeds; blocks with equal seeds are perfectly correlated; plant disturbances and the methane trajectory are identical in every run (confirmed in stored traces) | every stream derived from the execution's seed; independent named streams | **U?**, **M**: in Simulink only the fault process varies between runs |

### 3.2 Components and their interactions

| Component | Simulink | Python | Class |
|---|---|---|---|
| Water sensor | none: the controller reads the true level | sensor with period and noise (`basic` 10 s, `precise` 5 s) | **M** (no fault surface on water measurement) |
| Methane sensor | no nominal behaviour; two fault blocks in series on the true value, executed every 0.1 s | sensor with period and noise | D |
| Communication | none; two fault blocks carry network-flavoured fault types | links with latency, messages, ages, time-outs; shared or independent topology | **M** |
| What happens when data are missing | cannot occur: the controller always receives a number | four expiry policies (`hold_last`, `fail_safe_on_timeout`) | **M** |
| Independent methane interlock | none | optional, with its own sensor and a gate on the motor supply | **M** |
| Pump command path | controller output → fault block (replaces the command by 0 while active) → multiplier on the flow | controller → command link → motor, with command expiry | D |
| The logged "pump on" | the controller's command *before* the command fault, so a dropped command is invisible in `pumpOn` | command, energization, rotor speed and discharge are four separate signals | **U?** on the Simulink side |

### 3.3 Architectures and architectural variability

| | Simulink | Python | Class |
|---|---|---|---|
| Structural alternatives | none (no variants, no switches) | communication topology, interlock present or absent | **M** |
| Component alternatives | none | sensors, link, pump (ventilation has one variant) | **M** |
| Behavioural alternatives | none | four expiry policies; ten numerical decisions (thresholds, time-outs) | **M** |
| What "a design" is | six levels 1–10: `controlDep`, `pumpDep`, `sensorDep` set the per-execution probability of a fault start (0.0001 × level); `controlRec`, `pumpRec`, `sensorRec` set the mean repair time (level, in seconds); all six enter a cost term 1.2 × (11 − level)² | 12 categorical and 10 numerical decisions describing structure, components, policies and thresholds; no cost | **M**: the two design spaces have nothing in common |
| Direction of the scale | a higher "dependability" level gives a higher fault probability and a lower cost; the code comment says "higher level -> worse component" while the metadata calls the variables dependability and recoverability | – | **U?** |
| Whether the design reaches the model | in the committed revisions (1.724, 1.726) the six inputs came from `From` blocks with no matching `Goto`; in 150 stored traces of the 2026-07-12 batch, fault rates and durations were the same for every level. In revision 1.729 the wiring exists, but depends on uncommitted toolbox edits | every decision changes the built system; checked by tests | **U**, **M** for results obtained with the earlier revisions |

### 3.4 Controller behaviour

| | Simulink (Stateflow chart `MineWaterPumpController`) | Python (`components/cyber.py`, class `Controller`) | Class |
|---|---|---|---|
| States | Stopped, Ready, Running, WaterLowStopped, MethaneHighStopped | the same five names | same |
| Start | Stopped → Ready at once; Ready → Running when methane < 2 and water > 2 | the same pattern | same |
| Water band | start above 2, stop below 1 | start above `water_high_m` = 2 m, stop below `water_low_m` = 1 m (both decisions) | same numbers; Python's are in metres and adjustable |
| Methane limit | one threshold, 2, no band | inhibit at 0.8 %, release at 0.6 % (a band; both decisions) | D; the numbers are not comparable because the units differ |
| After a methane stop | MethaneHighStopped → Running directly when methane < 2 | MethaneHighStopped → Ready, then Running only if the water is high | **U?** — a behavioural difference for you to judge |
| From WaterLowStopped | → Running when water > 2, methane not checked on that transition (it is caught one step later) | → MethaneHighStopped when methane is at or above the inhibit level | small; equivalent in effect [I] |
| Output timing | outputs are set in `during` actions, so they change one 0.1 s step after a transition | decision every 5 s (`controller.period_s`) | L |
| "Stuck" flag | more than 1000 s in one state; triggers nothing | more than 3600 s in one state; a status flag, triggers nothing | same idea; different number |
| Missing or implausible data | no handling | expiry policies on both inputs | **M** |

The controller is the part the two implementations share most closely.

### 3.5 Temporal behaviour and simulation semantics

| | Simulink | Python | Class |
|---|---|---|---|
| Time base | fixed step 0.1 s; rates continuous, 0.1 s and 1 s | event scheduler with fixed priorities; physics step 1 s (configurable); sensors and controller on their own periods | L |
| Integration | `FixedStepAuto`; which method it selects is not determinable from the file | exact integration of the methane balance over a step; verified against the closed form | L |
| Run length | 1500 s | 7200 s by default | L |
| Order of events within a step | Simulink's sorted order; **two kinds of delay-free feedback loop** (around each fault block, and a switch fed by its own output) with the algebraic-loop message switched off; how many times a fault block executes per step is undetermined, and stored traces show about twice the configured fault rate | defined by priority: fault clock, delivery, decision, sensing, physics, commit | **U** on the Simulink side |
| Message timing | not modelled | latency, age, expiry | **M** |
| Repeatability of one execution | the fault process uses MATLAB's global generator, seeded once per search run, not per simulation; initial levels are whatever the workspace holds | same arguments give the same result in any process | **U?**, **M** for reproducibility |

### 3.6 Fault injection mechanisms

| | Simulink | Python | Class |
|---|---|---|---|
| Where | four fixed blocks: (1) delay and (2) bias on the methane reading, (3) noise on the pump flow, (4) drop of the pump command | 27 typed injection points (19 active in the default architecture) on sensors, links, controller, interlock, pump and ventilation | D, **M** in coverage |
| Which faults | "Time delay" (1 s), "Bias" (−0.2, 5 s), "Noise" (±150 % of the value, 1 s), "Package drop" (command replaced by 0, 5 s) | any FIBlock-Python type the point's kind allows | D |
| When | a probability per block execution (0.0008, 0.0008, 0.005, 0.001), overridden at run time by the design levels | deterministic time, rate per second, probability per step, distributions, triggers | D |
| Run-time rewriting of fault parameters by the model | yes, through the block's second input (`wrapper.m`): a value below 100 sets the probability, a value above 100 switches to a random repair time; exactly 100 (recovery level 1) matches neither | none; a campaign is fixed for an execution | **M**; the level-1 case is **U** |
| Semantics of "Time delay" | the value is held during the fault and the signal then stays lagged for the rest of the run, the lag growing with each episode | values arrive late by a stated amount and are on time again afterwards | **U?**, **M** |
| Evidence of what happened | none recorded: no activation times, no flags logged | per fault: scheduled, activated, deactivated, first and last modification, counts, intervals, affected components | **M** |
| Configuration actually in force | ambiguous: the block masks and a reset function (`localResetFcn.m`) both write the same global table, with different keys and fault types | the campaign passed to `simulate` | **U** |
| Toolbox version | depends on uncommitted local edits of `wrapper.m` and `FaultInjector.m` | committed, versioned | **U** |

A defect on the Python side found while comparing [V]: in FIBlock-Python, `Campaign._dispatch`
(`src/fiblock/campaign/campaign.py:135-148`) polls every dormant injector again whenever any activation or expiry was
produced in the same step, so `FailureProbability` and `FailureRate` events get a second random draw on those steps. In
a test with another fault producing records on every step, a fault with probability 0.0002 per step activated within
2,000 steps in 54.5 % of 400 runs, against 32.0 % alone (33.0 % expected for one draw per step, 55.1 % for two). In
ordinary campaigns such steps are rare, so the practical effect is small, but independent faults are not independent.

### 3.7 Observable quantities, meanings and units

| | Simulink | Python |
|---|---|---|
| What leaves an execution | ten series at 0.1 s: `Reward`, `sp1`–`sp5`, `pumpOn`, `actualMethaneLevel`, `waterLevel`, `stuckFlag` | 33 signals, typed events, 25 metrics, fault evidence, provenance |
| Units | none in the model; "level" and "concentration" in the metadata | every signal and metric carries a unit |
| True value against measured value | only the true methane level is logged; the reading the controller received is not | both, labelled `physical` and `measured` |
| Requirements and objective | **inside the model**: a monitor block computing five properties (thresholds 2.0, 1.0, 2 s, 20 s) and a reward block accumulated every step, dominated by the cost terms | **none**, by your decision of 10 November |

Class: **M**. The Simulink model *is* an evaluation environment with a built-in objective; the Python package is a
method-independent benchmark. The monitor's methane limit for one property (1.0) also differs from the controller's
(2.0) [R].

### 3.8 Configuration and customisation

| | Simulink | Python |
|---|---|---|
| Parameters | eleven base-workspace variables (six design levels, two initial levels, three pipe values); everything else in block dialogs | every parameter named, with unit, in one table; overrides by name |
| Scenarios | none beyond the fixed methane schedule | four named scenarios; release events and ventilation schedules can be given explicitly |
| Driving experiments | MATLAB scripts in `dse/` that rely on values left in the workspace | function arguments only |

Class: L for the mechanism; the absence of scenarios in Simulink is D.

### 3.9 What can be described jointly, and what must be attributed

**Jointly, without qualification**

- The application: a mine drainage pump station in which pumping must stop when methane is high.
- The supervisory controller's five states, the water band (start above 2, stop below 1) and the idea of a methane
  limit that stops the pump.
- Fault injection with FIBlock on the methane reading, on the pump's delivery and on the pump command.
- Three fault kinds in their plain form: an offset on a reading, noise on a quantity, loss of the command.

**Jointly, only with a stated qualification**

- "Stochastic fault activation": per block execution in Simulink, per step or per second in Python. A common statement
  needs a rate per second (0.0008 per 0.1 s execution corresponds to about 0.008 per second).
- "Methane hazard": present in both, but only in Python does it respond to anything.

**Attributable to the Python implementation only**

- Units and all numbers; sump geometry; surges; the ventilation and its effect on methane; pump dynamics.
- Sensors as components, links, message ages, expiry policies, the interlock.
- The architecture space (22 decisions) and structural variability.
- Typed injection points, deterministic and chained faults, fault evidence, matched nominal and faulty executions.
- Reproducibility from a seed; saving and reloading results; the adapters.

**Attributable to the Simulink implementation only**

- The Simscape pump and pipe model.
- The six dependability and recoverability levels and the run-time rewriting of fault parameters.
- The built-in property monitor and reward.
- Graphical block-diagram form.

### 3.10 Open scientific decisions from Stage 1 (I resolve none of them)

| # | Decision | Why it cannot be an engineering choice |
|---|---|---|
| S1-1 | **Which implementation defines the exemplar.** | Every row marked M above is resolved differently depending on the answer. |
| S1-2 | **The role of the Simulink model in the paper**: (a) brought up to the Python concept (ventilation-coupled methane, geometry and units, sensors, links, expiry, interlock, the Python design space); (b) presented as a reduced-detail companion with an explicit table of differences; (c) not presented as an implementation of the exemplar. | (a) is substantial modelling work in Simulink; (b) needs the paper to say plainly what differs; (c) changes the paper's claim of two implementations. |
| S1-3 | **Requirements and reward inside the Simulink model.** RiskCPS must contain none; the Simulink model contains sp1–sp5 and a reward. | Either the principle applies to both, or the paper must explain the asymmetry. |
| S1-4 | **What "a design" means**: fault-process levels with a cost (Simulink) or structure, components and policies (Python). | These are two different research questions. |
| S1-5 | **The direction of the Dep/Rec scale** and the level-1 recovery case. | It decides what earlier Simulink results mean. |
| S1-6 | **Results obtained with revisions in which the design vector did not reach the injectors.** | It concerns the validity of earlier evidence, not software. |
| S1-7 | **Controller after a methane stop**: straight back to Running (Simulink) or through Ready (Python); a single methane threshold or a band. | A behavioural property of the modelled controller. |
| S1-8 | **Whether the environment should vary between Simulink runs** (the seeds are fixed). | It changes what a set of Simulink runs samples. |
| S1-9 | **Semantics of a delay fault and of a lost command** (held value and growing lag, command replaced by 0, in Simulink; late arrival and a missing message subject to the expiry policy, in Python). | They define what the fault means for the system. |

---

## 4. Stage 2 — Research-facing functionality of RiskCPS (Python)

All statements [V] unless marked. Status words: **works** = implemented and convenient; **works, with effort** =
possible, but the researcher must write code that every user will have to write again; **missing**.

### 4.1 Workflow by workflow

| Workflow | Status | Evidence | What costs effort or is missing |
|---|---|---|---|
| Configure architectures and component parameters | works | `rc.Architecture(...)`, `.replace`, `overrides={"pump.tau_down_s": 3.0}`, `rc.design_space()`, `rc.parameter_table()`; wrong values are refused with the allowed ones listed | – |
| Configure physical and environmental processes | works | `rc.Conditions`: four scenarios, inflow, release events, ventilation schedule, initial state, overrides; `rc.generate_exogenous` returns the environment on its own | – |
| Structural analysis of the architecture | works, with effort | `rc.graph(arch)`: 15 nodes with kind, 16 directed edges with units, timing note and the injection points on each edge; converts to a NetworkX graph in three lines | nodes carry no parameters, no list of their signals, no state description; an edge's `signal` is a free-text label, not the name of a recorded signal |
| Component-level inputs, outputs, states, interconnections | works, with effort | 33 signals, each with `source` (a graph node), unit, sampling and nature | **three naming schemes**: graph nodes (`supervisory_controller`, `pump_motor`, `methane_zone`, `methane_interlock_gate`), event components (`controller`, `pump`, `interlock`), signal prefixes (`controller.`, `pump.`, `methane.`). Events cannot be joined to graph nodes without a hand-made table |
| Error propagation from structure and nominal/faulty traces | works, with effort | `simulate_pair` gives matched executions; `result.faults.affected(name)` gives components that carried the fault's tag | for a lost message the tag stops at the link (`{'methane_link': 2400.0}`), although the consequences run through controller, pump, sump and water sensor. Comparing the two traces by hand gave the chain: controller age 2405 s → marked expired 2415 s → command 2505 s → motor, discharge, level 2507 s → water reading 2510 s. That took about twenty lines; signals sampled on message arrival have different time grids in the two executions (719 against 659 samples) and cannot be compared without resampling |
| Discover and configure injection points | works | `rc.injection_points(arch)`: id, source, destination, unit, kind of value, allowed fault types, whether active in this architecture; refusals name the remedy | – |
| Inject faults with FIBlock | works | ordinary FIBlock objects in a dictionary keyed by point; deterministic, stochastic and chained faults in one campaign ran correctly | – |
| Define and execute fault scenarios and campaigns | works, with effort | one scenario per call | **`simulate()` refuses the plain-data description** that `result.faults.campaign_spec` itself returns (`InvalidFaultConfiguration`), while `adapters.dse.evaluate` accepts it; a set of scenarios (each point × each fault, say) is a loop the user writes, and it does not run in parallel |
| Matched nominal and faulty executions | works | `simulate_pair`; both results carry the same environment identifier | pairs for many seeds or scenarios are again a hand-written loop |
| Temporal behaviour, interactions, consequences | works | `record="all"`: 15,737 events of 20 kinds in a two-hour execution; `events(kind, component, fault)`; `details`; metrics | – |
| Repeated experiments | works | `simulate_many(seeds, workers)`; identical results serially and in parallel | – |
| Parameter sweeps | **missing** | `simulate_many` and `Experiment` vary the seed only | sweeping architectures, conditions or faults needs the user's own loop and own process pool; I had to write exactly that for the draft exploration (`paper/explore.py`) |
| Retrieve and filter results | works | `signal`, `signals`, `events(...)`, `metrics`, `summary()` | – |
| Compare results | works, with effort | digests for equality | no helper to difference two results (see propagation above) |
| Visualise | **missing** | no plotting or viewing code in the package | draft figure scripts exist in `paper/figures/` |
| Export | works, with effort | `result.save(path)`: a description file and an array file per result; pandas tables of metrics or per-step signals are one line each | no table across many results; no CSV; event-sampled signals (14 of 33) need resampling before they fit a table |

### 4.2 Defects and inconsistencies found

1. `simulate()` and `simulate_pair()` do not accept FIBlock's plain-data campaign description; the design adapter does
   (`src/riskcps/adapters/dse.py:61-68`). A result therefore cannot be re-run from its own stored description through
   the main entry point.
2. Three naming schemes for components (table above).
3. `result.registry` is an attribute while `recorded()` and `digest()` are methods; comparing `r.digest` without
   parentheses silently gives `False` (found in the audit of 10 November).

### 4.3 Earlier graphical interface and notebook viewer

Both existed until package 0.2.0 and were removed on 10 November [V, repository history]:

- `src/riskcps/viewer/` (10 modules): a schematic drawn with engineering symbols, a **propagation inspector** that
  combined fault tags with the comparison against the nominal execution of the same seed, a campaign builder from plain
  fault descriptions, plots, notebook controls (campaign builder, experiment panel with overview, signals, propagation,
  properties and event log, and a statistics panel over many seeds), and plain-language labels.
- `src/riskcps/viewer_app/` (7 modules): the same in a desktop window (PySide6).
- About 3,300 lines with 23 tests; last present at commit `a57109d`.

They were removed because they were built on interfaces that no longer exist (`StationConfig`, `run_station`, the
record-list trace) and showed the verdicts of the five removed monitors. They cannot be switched back on; the ideas
(schematic, propagation inspector, campaign builder, statistics panel) are sound and can be rebuilt on `Result`.

### 4.4 Would interactive visualisation help, and in what form?

*Interpretation.* Two of the five exemplars have a live view, and in both it is the main way to understand the system
(Wildfire-UAVSim's grid, FactorySim's factory floor). Both also show the cost of making the window the only interface:
no repetition, no batches, wall-clock time. RiskCPS is in the opposite position: fully scriptable, with nothing to look
at. A newcomer cannot currently *see* an execution.

Because a two-hour execution takes 46 ms, RiskCPS needs no live animation. What fits it is an **inspector of finished
results**, in three layers that can be adopted one at a time:

| Layer | What it is | Depends on |
|---|---|---|
| 1. Static plots | functions that draw one result, a nominal/faulty pair, and a set of results (level, methane true and as read, motor state, fault windows) | Matplotlib, optional |
| 2. Schematic with propagation | the system drawing with the components coloured by when their behaviour departed from the nominal execution; a time position chosen by the user | layer 1 and the trace comparison of §6 |
| 3. Interactive notebook panel | choose architecture, conditions and faults from the lists the package already provides; run; inspect with layers 1 and 2 | ipywidgets, optional |

Constraints taken from the exemplars: the viewer calls the same `simulate` as scripts do and builds ordinary FIBlock
campaigns (lesson 1 of §2.3); it can open saved results; the core never imports it; it shows no verdict. A desktop
application is not needed for this.

---

## 5. Stage 3 — External library integration and usability

### 5.1 Integration by library family

| Integration | Status | Evidence | Limitations |
|---|---|---|---|
| FIBlock-Python | works | native; `src/riskcps/faults.py` checks each fault against the point's kind, copies and reseeds the campaign per execution | the double-polling defect of §3.6 is in FIBlock-Python itself |
| MATLAB FIBlock toolbox | no connection | the two libraries share concepts, not a format [R] | the intersection that translates mechanically: offset, relative uniform noise, hold, substitute, deterministic time, per-second rate, normally distributed time to failure and to repair, constant and infinite duration. Not translatable: drift, gain, missing values, distributions, triggers, and the delay fault. The MATLAB side keeps no activation records. No table maps the four Simulink blocks to RiskCPS points |
| Gymnasium | works, with a defect | `riskcps.adapters.gym.DesignEnv`; with `invalid_action="penalty"` Gymnasium's `check_env` passes | **with the default `invalid_action="raise"` the checker fails**: a randomly sampled action that violates a constraint raises `InvalidArchitecture`. The observation space is unbounded and the action space is a dictionary of discrete and continuous entries; common reinforcement-learning libraries accept only flat action spaces (stated from their documentation; none was installed or run here) |
| Optimisation and design-space exploration libraries | works, with effort | `adapters.dse.evaluate(decisions, conditions, seeds, faults)` returns plain data; `design_space()` lists kind, options, range, default, conditions of applicability and constraints | the user must translate the design-space description into each library's own parameter declarations and handle the three constraints; no helper turns decisions into a numeric vector and back outside the Gymnasium class (`decode_action`, `encode_architecture`) |
| Statistical analysis and machine learning | works, with effort | metrics of many results into a pandas table: one line; per-step signals: one line | no ready table across executions with architecture, conditions, seed and fault columns; event-sampled signals need resampling; `controller.state` is text |
| Temporal-logic verification and monitoring | plausible, not run | the 19 per-step signals share one uniform time grid (sample k at (k+1)·dt), with units; this is the form such tools take | event-sampled signals are not on that grid; text-valued and boolean signals need a numeric encoding; no example. No such tool was installed or run |
| Graph-based analysis | works, with effort | `rc.graph()` → NetworkX in three lines; reachability from a node works (`nx.descendants`) | node and edge attributes are thin (§4.1); the graph is not linked to signals or events |
| Automated and parallel workflows | works for seeds | worker processes, identical results, 46 ms per execution, no memory growth | no parallel sweep; a script must keep the call under `if __name__ == "__main__":`; use from a notebook with several workers was not tested |

**Do the adapters genuinely simplify integration?** The design adapter does: one call takes plain decisions and returns
plain data including identities, units, fault summaries and the structure graph, and it validates before running. The
Gymnasium class is a real environment, not a thin wrapper, but as shipped it stops at the first invalid random action
and would need flattening for common libraries. Neither adapter helps with what users will do next: declaring the
design space to an optimiser, or collecting many results into a table.

### 5.2 Design-time exploration and run-time control

| | Support today |
|---|---|
| **Design-time exploration**: choose an architecture, execute, read results | supported: `simulate`, the design adapter, the Gymnasium environment (one action = one architecture, one step = its executions) |
| **Run-time control or adaptation**: observe during an execution and act on it | **not supported**. `simulate` runs the whole horizon (`build.System.run`, `core.Scheduler.run(until)`); there is no stepping interface, no callback, and the supervisory controller is a fixed class (`components/cyber.py`) whose parameters, not behaviour, can be chosen. The Gymnasium class says so itself: "not runtime control of the pump" |

*Interpretation.* All five exemplars are instruments for run-time adaptation; the call describes exemplars as posing
challenges "for self-adaptive and autonomous systems". RiskCPS already contains run-time reactions to faults (the
controller's states, the expiry policies, the interlock), but they are built in and only selectable at design time.

Offering run-time interaction would require deciding what an external method may observe (readings as the controller
sees them, or more), what it may change (the pump command, thresholds, expiry policies, a reconfiguration after a
fault), and at which instants. Those are behavioural semantics of the exemplar, which you asked me not to introduce.
The engineering beneath any such choice is the same and small: an execution object that can be advanced to a given
time and then continued, on which `simulate` would be one call and a run-time interface another. I list it in the plan
as dependent on your decision (S3-1).

---

## 6. Classification of findings

### 6.1 Existing and verified functionality (keep as it is)

- Checked architecture and condition objects; the design-space description; the parameter table.
- Typed injection points with refusals that name the remedy; native FIBlock injection; chained and stochastic faults.
- Matched nominal and faulty executions on the same environment.
- Signals with units, sampling and nature; typed events; per-fault evidence; metrics; provenance.
- Repeatability from one seed; seed batches in parallel; saving and reloading.
- The structure graph and its conversion to NetworkX.
- The plain-data design adapter.

### 6.2 Functionality that exists but has usability limitations

- Structure, signals and events use three sets of component names.
- Graph nodes and edges carry few attributes and are not linked to signals.
- Following a fault through the system needs the user's own trace comparison and resampling.
- Fault campaigns cannot be given to `simulate` as plain data; sets of scenarios are hand-written loops.
- The Gymnasium environment's default setting fails Gymnasium's checker; its action space is not flat.
- Tables across many executions, and event-sampled signals on a common grid, are left to the user.
- `digest` and `recorded` are methods while `registry` is an attribute.

### 6.3 Missing functionality

- A sweep over architectures, conditions and fault scenarios, executed in parallel.
- A comparison of two results (when and where they depart from each other).
- Any visualisation.
- Any run-time interaction (subject to S3-1).
- A common fault-scenario description for the Simulink and Python implementations (subject to Stage 1 decisions).

### 6.4 Recommended engineering improvements

Listed with their work-package number in §7. Each is confined to interfaces, data structures and optional helpers; none
adds a requirement, an objective or an interpretation of results.

- One component vocabulary across graph, signals, events and injection points (WP2-1).
- Plain-data fault descriptions accepted everywhere (WP2-2).
- A sweep runner (WP2-3).
- A result comparison for matched pairs (WP2-4).
- Tables and resampling for export (WP2-5).
- Richer structure graph, linked to signals (WP2-6).
- Optional plotting, then schematic, then notebook panel (WP2-7 to WP2-9).
- Gymnasium corrections (WP3-1); design-space declaration helpers (WP3-2); a monitoring example (WP3-3).
- Correction of the double polling in FIBlock-Python (WP3-4).

### 6.5 Open scientific decisions

S1-1 to S1-9 (§3.10), and:

| # | Decision |
|---|---|
| S3-1 | Whether RiskCPS offers run-time interaction to external methods, and if so what may be observed and changed. |
| S2-1 | Whether "departed from the nominal execution" may be offered as a neutral observation in the package (WP2-4). I regard it as a description of traces, not a risk-modelling method, but it is the nearest any proposed helper comes to interpretation, so I ask rather than assume. |

### 6.6 Possible improvements that are not necessary for the present scope

- A desktop application; live animation of a running execution.
- Multi-agent or robotics interfaces (PettingZoo, ROS).
- A database or a web service for results; execution on several machines.
- Replaceable components or a plug-in mechanism for new component types.
- Bit-for-bit agreement between Simulink and Python, which you have excluded.

---

## 7. Prioritised implementation plan

Scope words: small (hours), medium (a day or two), substantial (more). Nothing below is started. Experimental
demonstration, documentation consolidation, packaging and licensing are excluded, as you specified; each package
includes its tests and the corresponding lines of the existing documents, nothing more.

### Decisions needed first

| Decision | Blocks |
|---|---|
| S1-1, S1-2 (role of the Simulink model) | all of Stage 1's implementation work; WP3-5 |
| S1-3 to S1-9 | the content of any Simulink change and of the comparison table for the paper |
| S2-1 | WP2-4 and, through it, WP2-8 |
| S3-1 | WP3-6 |
| Which visualisation layers you want (§4.4) | WP2-7 to WP2-9 |

### Stage 1 — Simulink–Python consistency

| # | Work | Depends on | Scope |
|---|---|---|---|
| WP1-1 | A correspondence document kept with the code: the tables of §3 in final form after your decisions, stating what is common and what belongs to each implementation | S1-1, S1-2 | small |
| WP1-2 | Whatever S1-2 selects. For option (a): a specification of the Simulink changes, component by component, for you to carry out or to direct; I can prepare model changes as scripts but cannot verify them without running MATLAB, which I have not attempted. For option (b): the table of differences for the paper. For option (c): nothing | S1-2 | (a) substantial; (b) small |
| WP1-3 | If Simulink stays: record fault activations on the Simulink side (log the flag outputs), settle which fault configuration is in force, and commit the toolbox edits the model depends on | S1-2 | small to medium, in MATLAB |
| WP1-4 | Python-side changes that your decisions S1-7 and S1-9 may call for | S1-7, S1-9 | small each |

### Stage 2 — Research-facing functionality

Ordered so that each package is usable on its own.

| # | Work | Depends on | Scope |
|---|---|---|---|
| WP2-1 | One component vocabulary: events and injection points carry the graph's node identifier; a published mapping for the existing short names, which stay valid | – | small |
| WP2-2 | `simulate`, `simulate_pair` and `simulate_many` accept FIBlock's plain-data campaign description, as the design adapter already does | – | small |
| WP2-3 | A sweep runner: a list or grid of architectures, conditions, fault scenarios and seeds, executed in parallel, optionally as matched pairs, with results kept in memory or written one folder per execution with an index; a stopped sweep can be continued | WP2-2 | medium |
| WP2-4 | A comparison of two results: per signal, the first time and the intervals in which they differ, on a common grid; grouped by component and ordered along the structure graph; plain data out | S2-1, WP2-1 | medium |
| WP2-5 | Export: signals on a chosen common grid (event-sampled ones held), a table of metrics and identities across many results, CSV writers; pandas only as an optional convenience | – | small to medium |
| WP2-6 | Structure graph: nodes list their parameters and signals, edges name the recorded signals they carry | WP2-1 | small |
| WP2-7 | Optional plotting functions for one result, a pair and a set | your choice of layers | small to medium |
| WP2-8 | Optional schematic with propagation view | WP2-4, WP2-7 | medium |
| WP2-9 | Optional notebook panel | WP2-7, WP2-8 | medium |
| WP2-10 | Small corrections: guard against comparing `digest` without calling it | – | small |

### Stage 3 — External library integration

| # | Work | Depends on | Scope |
|---|---|---|---|
| WP3-1 | Gymnasium: a default that passes the library's checker; an optional flat action form; bounded observations | – | small |
| WP3-2 | Design-space helpers independent of Gymnasium: decisions to and from a numeric vector, constraint check before execution, and one worked example of declaring the space to an existing optimisation library (as an example with its own optional dependency) | – | small to medium |
| WP3-3 | One worked example of checking a user-written temporal-logic requirement on exported signals with an existing monitoring tool (example only; the requirement is the example's, not RiskCPS's) | WP2-5 | small |
| WP3-4 | FIBlock-Python: poll each fault event once per step; a test for independence of stochastic faults. This changes FIBlock-Python and will shift the random sequence of campaigns that contain several faults | your approval to change FIBlock-Python | small |
| WP3-5 | A neutral fault-scenario description for the intersection of the two FIBlock libraries, with a translation to each and a mapping of the four Simulink blocks to RiskCPS points | S1-2, S1-9 | medium |
| WP3-6 | Run-time interaction: an execution that can be advanced step by step, on which a run-time interface would rest | S3-1 | medium for the stepping object; the interface itself follows your decision |

### Suggested order

1. Your decisions (above); they cost no implementation time and unblock the rest.
2. WP2-1, WP2-2, WP2-10, WP3-1, WP3-4: small corrections that remove defects.
3. WP2-3, WP2-5, WP2-6: the facilities every user of the benchmark needs.
4. WP2-4, then the visualisation layers you choose.
5. WP3-2, WP3-3.
6. Stage 1 work and WP3-5, WP3-6, as your decisions allow.

Items 2 and 3 do not depend on any open decision and could begin as soon as you approve them.
