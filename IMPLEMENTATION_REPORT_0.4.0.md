# RiskCPS 0.4.0 — implementation report

Date: 2026-11-26. Covers the work approved after `RESEARCH_INSTRUMENT_ASSESSMENT.md`: the Simulink implementation,
the research-facing functions, the connections to external libraries, support for a researcher's own controller, and
the correction of FIBlock-Python. Organised by work package.

**Nothing is committed or pushed**, in either repository. The changes are in the working trees of
`~/Documents/RiskCPS-SEAMS2027` (branch `SEAMS2027`, on top of `c63e18a`) and `~/Documents/FIBlock-Py` (on top of
`1ae6d5d`). The historical Simulink models, the MATLAB FIBlock toolbox, earlier results and Attention-DSE were not
modified (the toolbox's files were compared by checksum before and after).

## 0. Summary

| | State |
|---|---|
| Physical model and scientific meaning of the Python implementation | unchanged (`minepump_v2_illustrative` 2.0); the 60 stored reference executions are reproduced |
| RiskCPS (Python) | package 0.4.0; 192 tests pass in the development environment (run twice); 141 pass and 13 are skipped in an empty environment with only NumPy, FIBlock-Python and pytest |
| Speed of one execution | unchanged: 47 ms for 7,200 s with minimal recording (46 ms before) |
| FIBlock-Python | 0.3.0; 77 tests pass (57 before) |
| Simulink implementation | new, in `simulink/`; built, run and verified in MATLAB R2024b: 10 verification scripts pass (my own re-run of the first nine: 199 checks passed, none failed) |
| MATLAB | runs without its window from the command line; models are built and simulated by script |

Requirements, rewards, risk measures, optimisation objectives, adaptation algorithms and verdicts: none was added,
in either implementation. Every objective, reward and requirement that appears is defined inside an example file and
labelled as that example's own.

## 1. Simulink–Python consistency

### WP1-2 The Simulink implementation (`simulink/`)

**Can MATLAB be driven from here?** Yes. `matlab -batch` works; models are built with a script, simulated and
checked. One technical point: MATLAB's output must be written to a file, because a helper process keeps a pipe open.

**What was built** (new; nothing taken from the historical models; the Python implementation is the reference for
every point S1-1 to S1-9):

- `build_riskcps_model.m` generates `riskcps_minepump.slx`: subsystems Environment, Physical processes, Sensors,
  Network, Control, Protection, Actuators; a five-state Stateflow chart for the supervisory controller; variant
  subsystems for the communication topology and the interlock. Simscape is not used.
- `riskcps_parameters.m`, `riskcps_architecture.m`, `riskcps_conditions.m`: the same parameters, the same 22
  decisions with their constraints, the same conditions and four scenarios, under Python's names.
- `riskcps_generate_exogenous.m` and `riskcps_load_exogenous.m` with `python/export_exogenous.py`: the environment for
  a seed, or an environment exported from Python, so that one identical environment can be run in both.
- `riskcps_injection_points.m`, `riskcps_fault.m`: the 27 injection points with Python's names, one FIBlock block at
  each, disabled by default; fault scenarios are given from a script.
- `run_riskcps.m`, `run_riskcps_pair.m`: one execution, and a matched pair on one environment.
- `riskcps_signals.m`, `riskcps_signal.m`: the 33 signals Python records, under the same names (a dot is written
  `__` in MATLAB), plus 8 that exist only here; the same physical metrics.
- Three example scripts, a README, and `verification/` with ten scripts and their logs.

Physical states are continuous and integrated with a fixed step of 0.5 s (fourth-order method). A message is a
value with its sampling time and a validity mark, so that receivers know its age. Message loss is true loss: the
fault block's flag suppresses delivery. The flag of every injector is recorded, which gives the Simulink side
evidence of fault activation.

**Verification** (`simulink/verification/logs/`):

| Check | Result |
|---|---|
| Methane against the closed form | 0.41601 % at 600 s, equilibrium 0.49751 %; largest difference 8e-15 % |
| Water and methane balances | residuals ≤ 1.3e-12 m³ and ≤ 1.5e-11 m³ |
| Pump | rotor speed within 3.3e-7 of the first-order law; discharge equal to the head curve at every sample |
| Controller | 5,760 decisions replayed against the transition table: no difference; all 7 transitions observed and no other; both expiry policies act at the expected instants; `stuck` changes nothing |
| Architecture alternatives | 17 alternatives run; 16 invalid inputs refused; numbers of points 19 / 18 / 24 / 23 as in Python |
| Faults | at each of the 27 points the flag is raised exactly for the scheduled window and no other injector is active; in the fault-free model every flag is 0 and values pass unchanged |
| Matched pair | inputs, initial state and sensor noise identical |
| Environment statistics | 400 seeds within four standard errors of the laws |
| Common fault scenario | same activation windows and the same 30 lost messages as on the Python side |

**Comparison with Python** on five cases in identical environments with noise-free sensors, nothing tuned: the
controller is in the same state at every decision (0 of 720 and 0 of 1,440 differ) with identical transition times;
under loss of the methane link the same 60 messages are lost and the reading is reported expired at the same 118
decisions; methane differs by at most 7e-7 %. With the fast link the motor switches 0.5 s earlier in Simulink
(Python's motor changes on its 1 s physics grid), which gives level differences up to 1.0 mm; with Python's physics
step set to 0.5 s, or with the slow link, the instants coincide and the differences fall to 0.12–0.26 mm.

Computing time: about 0.1 s per execution in Python, 1.3–1.6 s per call in Simulink (6–17 s the first time).

I ran the model myself as well: methane 0.41601 % at 600 s; a matched pair with 10 messages lost in the faulty
execution and none in the fault-free one on the same inflow; and the whole verification set.

### WP1-1 Correspondence document

`docs/SIMULINK_PYTHON_CORRESPONDENCE.md` (368 lines): what the two have in common (processes and units, components,
controller, decisions, injection points, observables, as tables with the names on both sides); their legitimate
differences (time base and order of actions, random generators, how the environment is supplied, fault semantics per
fault kind, evidence of activation, what each offers that the other does not, computing time); the measured
comparison; what was not verified; provisional choices.

### Preserved inventory

`records/simulink_inventory/`: the 2,553-line inventory of the historical model, the scripts that produced it and the
extracted tables.

### WP3-5 One fault scenario for both implementations

A small JSON description covering only the four fault kinds that mean the same in both libraries (`offset`,
`forced_value`, `held_value`, `absent`), each with a point, a start time and a duration:
`riskcps.adapters.common_faults.faults_from_common` on the Python side, `simulink/riskcps_common_faults.m` on the
Simulink side, the shared example `simulink/examples/common_fault_scenario.json`. Noise, delay, gain, drift, bit
flips, repeated messages and all randomly timed faults are deliberately left out, because the libraries differ there;
equivalence was not forced.

### Limitations and what was not verified (Simulink)

- For the same seed the random realisations differ from Python's (other generators); a Python environment can be
  exported and run instead.
- Periods and latencies must be whole solver steps; a deterministic fault must start at an instant at which its
  injector executes (refused otherwise).
- The Simulink side records fault activation only: no evidence of effect, no fault tags, no events.
- Not verified: agreement with Python under sensor noise or over many seeds; interactive use of the diagram (all runs
  were from the command line); other MATLAB releases; zero link latency; solver steps other than 0.5 s and 0.1 s; many
  executions in sequence or in parallel.

## 2. Research-facing functions (Python)

| WP | What was implemented | Where | Tested by |
|---|---|---|---|
| WP2-1 | One vocabulary of component names: the graph's identifiers are the reference; `COMPONENT_NODES`, `node_of`, `Event.node`, `events(node=...)`, `FaultResults.affected_nodes` | `names.py`, `result.py`, `faults.py` | `test_research_workflows.py` |
| WP2-2 | FIBlock's plain-data campaign description accepted by `simulate`, `simulate_pair`, `simulate_many`, `run_sweep` and the adapters; a result's stored description repeats its execution with the same identifier | `faults.py` | same |
| WP2-3 | `run_sweep`, `architecture_grid`, `Sweep`: architectures × conditions × fault scenarios × seeds, matched pairs, worker processes, storage on disk from which an interrupted or extended sweep continues, summaries-only mode | `sweep.py` | same; 96 executions give identical results with 1 and 6 processes |
| WP2-4 | `compare`, `Comparison`, `SignalDifference` (details below) | `compare.py` | same |
| WP2-5 | `aligned`, `align_signal`, `step_grid`, `metrics_table`, `fault_table`, `events_table`, `write_csv`, `to_frame` (pandas), `to_networkx` (NetworkX) | `export.py` | same |
| WP2-6 | Structure graph, schema `riskcps-graph-2`: per node its parameters with values, decisions, signals, injection points; per connection the points on it and the signals that show it | `build.py` | same |
| WP2-7 | Static plots: one execution, a matched pair, a signal across seeds, a sweep table, a timeline of a comparison | `viz/plots.py` | `test_viz.py` (31 tests) |
| WP2-8 | Schematic of the architecture as built, with the status of each component at a chosen time, or with one execution's values | `viz/schematic.py` | same |
| WP2-9 | Notebook panel: choose architecture, conditions and faults from the lists the package provides, run, inspect; opens existing results; exports | `viz/notebook.py`, `examples/viewer.ipynb` | same (driven from code) |
| WP2-10 | `result.digest` can be read or called; comparing the uncalled method used to be silently False | `result.py` | `test_research_workflows.py` |

### Comparison of executions and error propagation (S2-1)

`rc.compare(nominal, faulty)` reports four kinds of information separately, in the code, in the returned data and in
every label of the plots:

1. **fault activation** — when FIBlock reported the injector active;
2. **direct modification** — when it actually changed, suppressed or delayed a value at its point;
3. **observed difference** — where and when the recorded behaviour of the two executions differs;
4. **structural connectivity** — what the connections make reachable from the injection point.

Observed difference and reachability are never presented as cause; the documents and the legends say so, and the
tests assert the wording. Time alignment is explicit: per-step signals are compared sample by sample; signals
recorded when something happens are compared both by their own instants (missing, additional, changed samples) and
as held values on the per-step grid, with separate reports of "same value but older" and "one execution holds a value,
the other none". Tolerances are configurable globally and per signal; the default is exact comparison.

For the case examined in the assessment (methane readings lost for 600 s) the comparison now returns in one call the
chain that took twenty lines by hand: controller's reading missing from 2400.5 s, age 2405 s, marked expired 2415 s,
command 2505 s, motor, discharge and level 2507 s, water reading 2510 s; and it shows the command link as reachable
with no difference observed, and the interlock as not reachable.

### Visualisation

Optional (`pip install "…[viz]"`); never imported by the simulator (tested: importing `riskcps` imports no optional
package); uses `simulate_pair` and ordinary FIBlock objects (tested: the panel's result has the same digest as the
direct call). I looked at the three pictures in `docs/img/`. Limits: the panel's layout has not been seen in a
browser (no Jupyter here; its logic and output are tested); on the short shared-link connection five point markers
crowd each other; the default one-execution figure is tall (14 panels).

## 3. External library integration

| WP | What was implemented | Actually executed here |
|---|---|---|
| WP3-1 | `DesignEnv`: default `invalid_action="penalty"`; `action_form="flat"` (a box over the unit cube); `metric_bounds`; `results_in_info`; a fault scenario that does not apply to the selected architecture is treated like an invalid action | Gymnasium 1.1.1 `check_env` passes for both action forms with default settings (no warning at all in the flat form with bounds); Stable-Baselines3 2.7.1 (PyTorch 2.8.0) PPO trained for 256 steps in `examples/13` |
| WP3-2 | `DesignEncoding`: the free decisions as declarations and as points of the unit cube, constraint check before execution, applicability of conditional decisions, sampling | Optuna 5.0.0: single- and two-objective studies in `examples/14` |
| WP3-3 | A requirement written in the example and evaluated on aligned signals | RTAMT 0.4.10 in `examples/15`; its robustness values equal the same formula written out in NumPy |
| — | Tables and graphs | pandas 2.3.3 and NetworkX 3.2.1 in `examples/16` |
| WP3-4 | FIBlock-Python correction (below) | its 77 tests; my own independence test |

`docs/INTEGRATIONS.md` describes each connection, the versions run, and the limits; `tests/test_integrations.py` has
13 tests. All on Python 3.9.6, macOS, Apple silicon; nothing else was tried.

### WP3-4 FIBlock-Python 0.3.0 (separate repository)

- **Corrected:** each fault event is polled once per step. Chained activation is resolved through the trigger inputs
  only, which draw no random number (`poll_trigger`; `Campaign._dispatch`).
- **Verified:** my test from the assessment now gives 32.0 % activation with another fault active on every step, the
  same as alone (it was 54.5 %). Deterministic activation and chains of triggers behave as before (20 new tests).
- **Reproducibility, including one thing I had not told you:** a single stochastic fault was also affected when it
  repeats and has a finite duration, because its own expiry gave it a second draw. So: deterministic campaigns, and a
  single stochastic fault that does not repeat or never ends, are unchanged; other stochastic campaigns give different
  random realisations than with 0.2.0. This is recorded in FIBlock-Python's README and in RiskCPS's change log. The
  campaign description stored in a result names the library version that produced it.
- **Noticed, not changed:** calling `advance` twice with the same time gives a `FailureProbability` event another
  draw; a trigger's probability and delay are drawn from the dependent injector's own random stream.

## 4. A researcher's own controller (simplified WP3-6)

`rc.simulate(..., controller=logic)` (also on `simulate_pair`, `simulate_many`, `run_sweep`, `Experiment`). The logic
is any object with `decide(observation)` returning ON, OFF or "no command"; optional `reset(context)`,
`on_reading(...)`, a recorded `state` text, and `describe()`. It receives what the controller has received (readings
as delivered, their sampling and arrival times, ages, expiry flags, its previous command), never the plant.

Implemented inside the existing controller component: only the mapping from received readings to the command is
replaced. No stepping engine was introduced. Unchanged, and tested as such: the decision instants, sensing, links,
the injection points on the controller's inputs and on its command, the command link, the pump's treatment of an
expired command, the physics, the recording, and the independent interlock (a test with a controller that always
commands ON shows the interlock still keeping the motor without power at 1 % methane). Executions with the built-in
controller keep the identifiers they would have had. `examples/09_custom_controller.py` is the example;
`docs/RESEARCH_WORKFLOWS.md` §6 the description.

## 5. Documentation, examples, tests

- New documents: `docs/RESEARCH_WORKFLOWS.md` (its 10 code blocks are executed by `tests/test_guides.py`),
  `docs/VISUALISATION.md`, `docs/INTEGRATIONS.md`, `docs/SIMULINK_PYTHON_CORRESPONDENCE.md`, `simulink/README.md`.
- Updated where behaviour changed: `README.md`, `docs/HOW_TO_USE.md`, `docs/API.md`, `docs/LIMITATIONS.md`,
  `docs/README.md`, `docs/REFERENCE_TABLES.md` (regenerated), `CHANGELOG.md`, `CITATION.cff`, `pyproject.toml`
  (extras `viz`, `tables`, `rl`, `optuna`, `stl`; requires FIBlock-Python ≥ 0.3).
- Examples `09` to `16` and `examples/viewer.ipynb`.
- Tests: 192 (130 before), in 13 files.

## 6. Defects found and corrected on the way

1. In the shared-link topology, `injection_points` listed some points with neighbouring components that do not exist
   there. Corrected; the reference tables changed in five lines.
2. An existing test drew an unseeded random design and failed occasionally. Made deterministic.
3. The default numbering of text-valued states depended on the execution; a value missing from a user's own mapping
   became silently missing. Now a fixed numbering, and an error.

## 7. Remaining limitations

- Everything was run on one machine: macOS on Apple silicon, Python 3.9.6, MATLAB R2024b. Linux, Windows and newer
  Python versions remain untested, as recorded in the audit of 10 November.
- A controller of one's own acts at the simulator's decision instants only, and only on the pump command.
- The comparison covers recorded signals only, and attributes no cause.
- Design-time selection is what the Gymnasium environment offers; learning a run-time policy is the researcher's own
  loop around `simulate(controller=...)`.
- The notebook panel was not seen in a browser.
- The Simulink limits listed in §1.

## 8. Decisions that need your attention

| # | Decision | Background |
|---|---|---|
| 1 | **Commit.** Nothing is committed in either repository. Say when, and whether as one commit or several. | your standing rule |
| 2 | **The graph identifier `methane_zone`.** It conflicts with your rule never to say "zones". Pictures already show "mine atmosphere (methane)"; the identifier in the graph, in fault evidence and in the Simulink signal names is unchanged. Renaming is mechanical but touches a public name on both sides. | found during the visualisation work |
| 3 | **Simulink: an absent value written as NaN.** At points whose value may be absent, the toolbox's 'Package drop' with the value NaN makes a reading or command absent. This is a convention of the model, not of the toolbox, and the only way to silence the directly wired interlock sensor. Keep or remove? | provisional in the correspondence document |
| 4 | **Simulink: how often an injector executes.** Each executes at the rate of the value it sits on, so a 'Failure probability' per execution means a different rate per second at different points. The alternative is every injector at the solver step. | provisional |
| 5 | **MATLAB FIBlock toolbox**, observed and left untouched: the flag stays raised after 'Once'; 'Time delay' leaves a lasting lag; mean times to failure and repair have a 1 s standard deviation; bit flips reach only the lowest 32 bits of a 64-bit value; the copy in use has uncommitted edits of its own. | whether to correct the toolbox is yours |
| 6 | **The generated model file** `simulink/riskcps_minepump.slx` (1.2 MB): keep it in the repository beside the script that builds it, or build on first use? | repository content |
| 7 | **FIBlock-Python**: the two observations under WP3-4 that I did not change. | fault semantics |
