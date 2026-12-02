# DependBench in Simulink

A MATLAB/Simulink implementation of the mine-pump CPS (a mine drainage pump station with a methane hazard),
corresponding to the Python reference implementation in this repository (`src/dependbench`, model profile
`minepump_v2_illustrative` 2.0). The two are complementary executable implementations of the same exemplar: the
same physical processes, components, controller, architecture decisions, injection points and observables, with the
same names. They are **not** numerically identical and are not meant to be. What they share and where they
legitimately differ is described in [`docs/SIMULINK_PYTHON_CORRESPONDENCE.md`](../docs/SIMULINK_PYTHON_CORRESPONDENCE.md).

**Every numerical value is an illustrative benchmark parameter; nothing has been validated against measurements.**
The implementation runs the system and reports what happened. It contains no requirements, properties, rewards,
objectives or verdicts.

## Requirements

- **MATLAB R2024b with Simulink and Stateflow.** This is the only release on which the implementation has been run;
  nothing is claimed for other releases. The Statistics and Machine Learning Toolbox is needed only for the fault
  events and effects that draw random times.
- **The MATLAB fault-injection toolbox FIBlock**, which is a separate project under its own licence (GPL-3.0):
  <https://github.com/TagirFabarisov/FIBlock>. It is used from where it is and never modified. Download it and put
  the folder, named `FIBlock`, beside this repository or inside `simulink/`; or keep it anywhere and give its
  location with the environment variable `DEPENDBENCH_FIBLOCK_PATH` or `dependbench_setup(dependbench_settings('fiblock_path', '...'))`.
  The implementation was developed and verified with the branch `RLFI` of that repository (commit `40e1548`); the
  example below gives the same quantities with the branch `master` (commit `93dacdb`).
- Python is **not** needed to run the model. It is needed only for the optional helpers in `python/` and for the
  comparisons with the Python implementation in `verification/`.

A first build and run takes about one to two minutes (MATLAB start, generation of the model from the script, one
execution of one hour of simulated time).

## Use

```matlab
cd simulink
dependbench_setup                      % paths; the toolbox folder is a setting (dependbench_settings, or DEPENDBENCH_FIBLOCK_PATH)
build_dependbench_model                % once: generates dependbench_minepump.slx from the script

arch   = dependbench_architecture('methane_interlock', 'local', 'link', 'slow');   % same decisions as Python's Architecture
cond   = dependbench_conditions('scenario', 'high_methane', 'horizon_s', 3600);    % same settings as Python's Conditions
faults = [dependbench_fault('methane_sensor.reading_pct', 'Sensor: Offset', -0.3, 'Deterministic', 1800, 'Constant time', 600), ...
          dependbench_fault('command_link.message', 'Network: Package drop', 0, 'Deterministic', 2400, 'Constant time', 120)];

result = run_dependbench(arch, cond, faults, 1);          % seed 1 fixes the environment and the sensors' noise
[t, c] = dependbench_signal(result, 'methane.concentration_pct');
result.metrics, result.faults, result.messages

pair = run_dependbench_pair(arch, cond, faults, 1);       % fault-free and faulty in one identical environment
common = dependbench_common_faults('examples/common_fault_scenario.json');   % a scenario written once for both implementations
dependbench_injection_points(arch)                        % the injection points this architecture has
dependbench_signals(arch)                                 % the 41 recorded signals (40 logged in the model, one taken from the environment data), units, how to read them
```

Nothing in the diagram is edited to change the architecture, the conditions or the faults. Short scripts are in
`examples/`.

**What to expect from the block above** (MATLAB R2024b, FIBlock toolbox as stated under Requirements):
`result.metrics` shows `water_removed_m3: 21.8550`, `peak_methane_pct: 1.4819`, `messages_dropped: 24`,
`faults_activated: 2`, and both rows of `result.faults` have `activated = 1`. The build takes about 15 s, the first
execution about 20 s (the model is compiled), later ones a few seconds.

**Verification.** `run_all_verification` (about two minutes) runs the eleven verification scripts and writes their
logs to `verification/logs_of_my_run/`. The logs obtained by the authors are supplied in `verification/logs/`; the two
folders can be compared line by line (computing times and dates differ). V08, V09 and V11 compare with the Python
implementation and need it installed in an environment `.venv` in the repository root (or the environment variable
`DEPENDBENCH_PYTHON` naming its interpreter); without it they say that the comparison was not carried out.

## Files

| File | What it is |
|---|---|
| `build_dependbench_model.m` | builds `dependbench_minepump.slx`; the whole model can be read there as text |
| `dependbench_minepump.slx` | the generated model (rebuild it rather than editing it) |
| `dependbench_parameters.m` | the model profile: every parameter with unit, the variants, the four scenarios |
| `dependbench_architecture.m` | the 22 architecture decisions with validation of the constraints |
| `dependbench_conditions.m` | scenario, horizon, initial state, release events, ventilation schedule |
| `dependbench_generate_exogenous.m` | the environment for a seed (inflow, surges, methane releases, initial state) |
| `dependbench_load_exogenous.m`, `python/export_exogenous.py` | run an environment exported from Python |
| `dependbench_injection_points.m` | the 27 injection points and which of them an architecture has |
| `dependbench_fault.m` | one fault: type, value, event, event value, effect, effect value at a point |
| `dependbench_signals.m`, `dependbench_signal.m` | the recorded signals; access by the Python name |
| `run_dependbench.m`, `run_dependbench_pair.m` | one execution; a matched fault-free / faulty pair |
| `dependbench_transfer.m`, `run_dependbench_transfer.m`, `python/export_transfer_example.py` | read, and run, architectures exported from the Python implementation (`dependbench.adapters.simulink.export_transfer`) with their conditions, environments and fault scenario |
| `dependbench_common_faults.m`, `examples/common_fault_scenario.json` | a fault scenario written once for both implementations |
| `dependbench_resolve.m` | the parameters `P` and inputs `X` that the model reads for one execution |
| `dependbench_settings.m`, `dependbench_setup.m` | toolbox folder, solver step, work folder; session set-up |
| `python/reference_run.py`, `python/environment_statistics.py` | run the Python reference for the comparisons in `verification/` |
| `verification/` | verification scripts (`run_all_verification`), the logs supplied with the repository (`verification/logs/`), and the logs of your own run (`verification/logs_of_my_run/`) |

## Things to know

- The solver step is 0.5 s (`dependbench_settings('fixed_step_s', ...)`); every period and latency must be a whole number
  of steps. The physical states are continuous and integrated with a fourth-order fixed-step method.
- Signal names are the Python names with `.` written as `__` in the model and in `result.signals`
  (`sump.level_m` is `result.signals.sump__level_m`); `dependbench_signal(result, 'sump.level_m')` takes the Python name.
- A sample of a quantity that holds during a step is stamped with the instant from which it holds (Python stamps the
  end of the step).
- Each injection point holds one block of the fault-injection toolbox, disabled unless a fault is given for it. The
  block is executed when the value it sits on is produced (per sensor sample, per decision, per message, or per
  solver step: `dependbench_injection_points(arch, result.parameters)`), so a deterministic fault must start at one of
  those instants and "failure probability" is per such execution.
- For the same seed the environment differs from Python's (other random generators); the laws are the same.
- Simulink's generated files go to `work/` (not under version control).
