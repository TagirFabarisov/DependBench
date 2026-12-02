# Changelog

Two independent identifiers: the **package version** (software) and the **physical-model version** (of the model profile).

## Package 0.5.0 — 1 December 2026 (not released)

### Renamed: RiskCPS is now DependBench (2 December 2026)

The exemplar is about dependability, and its name now says so. The Python package is `dependbench`
(`import dependbench as dbench`), the MATLAB functions are `dependbench_*`, `run_dependbench*` and
`build_dependbench_model`, the Simulink model is `dependbench_minepump.slx`, the environment variables are
`DEPENDBENCH_*`, the base class of the errors is `DependBenchError`, and the repository is
`github.com/TagirFabarisov/DependBench`. The version number is unchanged because nothing else changed: with the same
arguments DependBench 0.5.0 gives the executions RiskCPS 0.5.0 gave, with the same identifiers (verified for
architecture identifiers, condition digests, environment identifiers, execution identifiers, result digests, metrics
and fault activations).

Three things keep the former name, on purpose:

- **The keys from which identifiers and random streams are derived.** Architecture identifiers, condition digests and
  the names of the random streams are computed from text that contains `riskcps`. Changing it would change every
  identifier and every random realisation, and with them every stored result. The identifier of the random-number
  scheme recorded in each result is therefore still `riskcps-v2`.
- **Files written before the renaming.** Their format names start with `riskcps-` (`riskcps-result-1`,
  `riskcps-simulink-transfer-1`, ...). They are still read; files written now use `dependbench-`.
- **The stored data of the paper's experiments** (`paper/data/`), which were produced under the former name and are
  kept as they were produced.

Earlier entries of this file use the name the exemplar had at their time, with the names of functions as they are now.

Artifact readiness and the infrastructure for the paper's experiments. **The physical model is unchanged**
(`minepump_v2_illustrative` version 2.0).

### Added
- `run_sweep(compute=, compute_pair=)`: functions of the user applied to every execution or matched pair where it
  runs (in the worker processes), their values becoming table columns.
- `DesignEnv`: `conditions` and `faults` may be labelled mappings as in `run_sweep`; one step evaluates the selected
  architecture under every combination, with `pairs`, `compute`, `compute_pair`, `workers`; `info["table"]`.
- `dependbench.adapters.simulink`: `export_transfer`, `environment_for_simulink`, `load_simulink_results`; on the Simulink
  side `dependbench_transfer.m`, `run_dependbench_transfer.m`, and the option `align_fault_starts` of `run_dependbench`.
- `scripts/check_installation.py`; `paper/` (the experiments of the paper, with the exact software
  environment and `check_environment.py`); `docs/INSTALLATION.md`; `examples/README.md`.
- An automated test procedure (`.github/workflows/tests.yml`): Linux and Windows with Python 3.10 to 3.14, macOS with
  the oldest and the newest of these. Its results are stated in `docs/INSTALLATION.md`.

- `paper/requirements-complete.txt`: every package of the experiment environment; the check compares all of
  them, the Python version and the commit of FIBlock-Python.
- Simulink: the MATLAB FIBlock toolbox is looked for in standard places (environment variable, MATLAB path, a folder
  `FIBlock` beside the repository or in `simulink/`, MATLAB's user folder) and its source is stated; `dependbench_setup`
  puts the verification scripts on the path; a verification run writes to `verification/logs_of_my_run/` and leaves
  the supplied record `verification/logs/` as it is; the supplied record now covers all eleven scripts.
- `docs/README.md`: a list of the words used in the documents; `docs/FIBLOCK_QUICKSTART.md`: the arguments of the
  fault types, events and effects with their units.

- `paper/`: the experiments of the paper (configuration, the shared evaluation procedure with four temporal
  properties monitored by RTAMT, two searches, re-evaluation, controlled comparisons, additional faults, matched
  executions, performance, transfer to Simulink), their stored data, tables, figures and report. It replaces the
  folder `experiments/`, whose environment record moved into it.

### Corrected
- Two tests started a second Python process with an almost empty environment, which Python 3.10 on Windows cannot
  survive; the tests failed there. The process now keeps the environment of the test.
- `simulink/run_dependbench_transfer.m` wrote the folder of the transfer file into its results; it writes the file name.
- The Simulink settings named a folder of the author's computer as the default place of the MATLAB toolbox.
- Statements about tested versions that had become untrue (`HOW_TO_USE.md`, `LIMITATIONS.md`, `INTEGRATIONS.md`,
  `SIMULINK_PYTHON_CORRESPONDENCE.md`); one installation recipe in all documents.
- Two faults given the same event or effect object (for example through a shared `dict(event=..., effect=...)`): the
  second never activated. Each injector now gets objects of its own for the execution.
- Stored reference executions are compared within a tolerance, and their environment identifiers only on the kind of
  machine on which they were written, so that the tests do not depend on the last digit of a platform's mathematics.

### Changed
- `README.md` is a short entry point; installation, the tested platforms and the hand-checkable number moved to
  `docs/INSTALLATION.md`. The repository now holds only what a user of the artifact needs: the
  development reports that lay in the repository root, the folder `paper/` (a preliminary exploration with draft
  figures) and the folder `records/` (development history, the earlier specification and audits, measured evidence of
  earlier versions) are no longer part of it. They remain in the history of the repository up to commit `5db0e4b`.
- The source distribution contains the documents, examples, tests and scripts (`MANIFEST.in`).

## Package 0.4.0 — 26 November 2026 (not released)

Research-facing functions around the unchanged simulator. **The physical model is unchanged**
(`minepump_v2_illustrative` version 2.0), and executions with the built-in controller give the same signals, events and
metrics as before. Requires FIBlock-Python 0.3.0, which corrects a defect in the sampling of stochastic fault events
(see "Reproducibility" below).

### Added
- One vocabulary of component names: `COMPONENT_NODES`, `node_of`, `Event.node`, `events(node=...)`,
  `FaultResults.affected_nodes` (`dependbench.names`).
- `graph()` schema `dependbench-graph-2`: nodes carry `component`, `parameters`, `decisions`, `signals`, `injection_points`;
  edges carry `signals`; optional `conditions` argument.
- Fault scenarios as plain data: every execution function accepts FIBlock's campaign specification
  (`Campaign.spec()`, `result.faults.campaign_spec`); a result's stored description repeats its execution.
- Sweeps: `run_sweep`, `architecture_grid`, `Sweep`, `Case` (`dependbench.sweep`): architectures × conditions × fault
  scenarios × seeds, matched pairs, worker processes, storage on disk with continuation.
- Comparison of two executions: `compare`, `Comparison`, `SignalDifference` (`dependbench.compare`): fault activation,
  direct modification, observed difference and structural connectivity, reported separately; tolerances; explicit
  alignment of event-sampled signals.
- Alignment, tables and files: `aligned`, `align_signal`, `step_grid`, `metrics_table`, `fault_table`, `events_table`,
  `write_csv`, and the conversions `to_frame` (pandas) and `to_networkx` (NetworkX) (`dependbench.export`).
- A controller supplied by the user: `simulate(..., controller=...)` and the same argument on `simulate_pair`,
  `simulate_many`, `run_sweep`, `Experiment`; `ControllerLogic`, `ControllerObservation`, `ControllerContext`,
  `InvalidControllerLogic` (`dependbench.control`). Only the decision is replaced.
- `dependbench.adapters.dse.DesignEncoding`: the free decisions as declarations and as points of the unit cube, with a
  constraint check before execution.
- Optional visualisation `dependbench.viz` (extra `viz`): plots, a schematic of the built architecture, a notebook panel.
- Examples `09` to `16` and `examples/viewer.ipynb`; documents `docs/RESEARCH_WORKFLOWS.md`, `docs/VISUALISATION.md`,
  `docs/INTEGRATIONS.md`, `docs/SIMULINK_PYTHON_CORRESPONDENCE.md`.
- A MATLAB/Simulink implementation of the same exemplar in `simulink/`, and a fault scenario written once for both
  implementations (`dependbench.adapters.common_faults`, `simulink/dependbench_common_faults.m`).

### Changed
- `DesignEnv`: `invalid_action` now defaults to `"penalty"` (it was `"raise"`), so that Gymnasium's environment checker
  and randomly sampled actions work with the default settings; new `action_form="flat"` and `metric_bounds`.
- `Result.digest` can be read as an attribute or called; comparing the uncalled method used to be silently False.
- `provenance["controller"]` and `details["controller"]["logic"]` say which controller logic ran.
- Extras: `viz`, `tables` added.

### Reproducibility
- Identifiers (`run_id`) contain the package version and therefore change with 0.4.0, as with every version.
- FIBlock-Python 0.3.0 polls each stochastic fault event once per step. In 0.2.0 an event was polled again in any step
  in which an injector of the campaign activated or expired (its own expiry included). Executions with deterministic
  faults, and with a single stochastic fault whose effect never ends or does not repeat, are unaffected; other
  stochastic campaigns give different random realisations than with 0.2.0. The 60 stored reference executions are
  reproduced unchanged.

## Package 0.3.0 — 10 November 2026 (not released)

DependBench becomes a standalone executable benchmark and nothing else. **The physical model is unchanged**
(`minepump_v2_illustrative` version 2.0): 272 executions recorded before the removal are reproduced bit for bit.

### Removed
- Requirement monitors and everything built on them: `dependbench.requirements` (P1–P5, the original five monitors, the
  temporal-logic utilities), their tests and the constructed-scenario verification harness.
- The study package `dependbench.studies.seams2027` (study design vector, fixed qualification campaign and verdict, reward,
  evaluation records, study adapter) and the import location `dependbench.seams`.
- The model profile `legacy_2026` with its methane, pump, inflow and timing laws, its parameters, `Architecture.legacy`,
  the 60 stored legacy executions and the scripts and tests that compared against them.
- Earlier interfaces: `dependbench.station` (`StationConfig`, `run_station`, `build_station`), `dependbench.compat`
  (record-list trace view), the record-list `Trace`, earlier injection point names (aliases), per-step tag columns.
- The notebook and desktop viewers (`dependbench.viewer`, `dependbench.viewer_app`) and the `dependbench-viewer` command: they were
  built on the removed interfaces and the removed model.
- From the adapters: the `requirements=` argument and the `properties` / `requirements` fields of the DSE observation
  (schema now `dependbench-dse-observation-2`); the built-in example objective of the Gymnasium adapter.
- `provenance["requirements"]`; the extras `study`, `viewer`, `desktop`; documents of the removed parts.

### Changed
- `examples/07_user_defined_evaluation.py` replaces the requirements example: quantities, thresholds and requirements
  defined by the user on returned signals.
- Documentation describes only the standalone benchmark and is all in `docs/`, with the developer guide
  `docs/HOW_TO_USE.md` (every code block executed by `tests/test_how_to_use.py`). Earlier specifications, reports and
  measured evidence are in `records/`.

Code using any removed name must be adapted; no compatibility layer is provided. The removed code is in the Git history
(last commit containing it: `a57109d`).

## Package 0.2.0 — 10 November 2026

Physical model: new profile **`minepump_v2_illustrative` version 2.0**. (In this version the earlier physics was also
available as `legacy_2026`; removed in 0.3.0.)

### Physical model (new profile)
- Methane: gas balance of one well-mixed volume in m³ and m³/s, `V dc/dt = q − (Q + q) c`, integrated exactly; methane
  accounting with a balance residual.
- Methane releases as temporary methane inflow: continuous-time Poisson onsets, 120 s, volume `min(Exp(1.5 m³), 4.5 m³)`;
  overlapping releases add; deterministic release schedules.
- Ventilation as a component with requested, available and actual air flow, optional response time, external schedule.
- Pump: rotor speed with first-order response, head curve against a static head, electrical input only while energized;
  the earlier period of full flow without power is gone.
- Message ages and expiry policies (`hold_last`, `fail_safe_on_timeout`) at the controller and at the pump.
- Interlock: own sensor variant, explicit hysteresis, expiry policy, enable signal and gate as injection points.
- Inflow persistence in physical time; surges as a continuous-time Poisson process; total inflow includes surges.
- Physical state committed at the end of the step that starts when it is computed; a sensor reads the state of its
  sampling instant.

### Software
- One simulation path: `Architecture`, `Conditions`, `simulate`, `simulate_pair`, `simulate_many`, `Result`.
- Explicit order of simultaneous events; column recording (`minimal`, named signals, `all`); results saved without pickle.
- 27 typed injection points read off the wiring; fault / point compatibility checked before the run; a fresh, re-seeded
  campaign per execution; fixed injection clock starting at t = 0; configured / activated / effective reported separately.
- Random streams in disjoint namespaces; fault seeds derived from the execution seed.
- Optional parts outside the core: `dependbench.requirements`, `dependbench.studies.seams2027`, `dependbench.adapters.dse`,
  `dependbench.adapters.gym`.
- Deprecated, still working: `dependbench.seams`, `dependbench.station` (`StationConfig`, `run_station`), earlier injection point names.
- Original monitors and viewers read the motor's electrical state instead of the received command.
- Removed: the low-level component classes from the public namespace; `examples/seams_milestone.py` and the calibration
  scripts are archived as not runnable.
- Packaging: `fiblock>=0.2` as a declared dependency (no import-path workaround), extras `gym`, `study`, `viewer`, `desktop`.

## Package 0.1.0 — September / October 2026

First runnable slice, viewers, SEAMS 2027 study layer (physics now called `legacy_2026`).
