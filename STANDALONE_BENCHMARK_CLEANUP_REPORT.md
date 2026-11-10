# RiskCPS — Standalone benchmark cleanup report

10 November 2026. Removal of the legacy research infrastructure from RiskCPS, on branch `SEAMS2027` of
`~/Documents/RiskCPS-SEAMS2027`, starting from commit `a57109d` (package 0.2.0).

**State of the work:** the cleanup, the developer guide and this report are one commit on `SEAMS2027` (the commit that
adds this file), made and pushed on your approval of 10 November 2026. Nothing was merged and no release was published.
The package version is 0.3.0 (a development number, not a release). The physical-model version is unchanged:
`minepump_v2_illustrative` 2.0.

"Verified" below means: shown by a test or a measurement in this repository, on the machine named in §8. It does not
mean that the physical model is validated; its parameters remain illustrative.

---

## 1. What RiskCPS is after the cleanup

A standalone executable benchmark: configure the mine-pump CPS, run it under chosen operating conditions, inject
FIBlock faults, get back signals, events, fault evidence, physical metrics and provenance. It contains no
requirements, no monitors, no reward, no objective, no qualification procedure, no study protocol, and one physical
model. What a user does with the results is defined by the user.

| | Before (`a57109d`) | After |
|---|---|---|
| Python files in the package | 56 | 21 |
| Lines of package source | 10,059 (of which viewers 3,327) | 3,524 |
| Model profiles | 2 | 1 |
| Execution paths / public entry points for running the system | `simulate` + `run_station` wrapper + study `evaluate` | `simulate` (with `simulate_pair`, `simulate_many`) |
| Tests | 271 in 18 files | 130 in 9 files |
| Dependencies of the package | NumPy, FIBlock (+ NetworkX, Matplotlib, pandas, ipywidgets, PySide6 for optional parts) | NumPy, FIBlock (+ Gymnasium for one optional adapter) |

Working-tree change against `a57109d`: about 140 files touched, roughly 25,000 lines removed and 600 added in tracked
files (70 files deleted, 22 moved to `records/history/`, 46 modified); new: this report, `docs/HOW_TO_USE.md` with its test,
`examples/07_user_defined_evaluation.py`, `scripts/behaviour_digests.py`, `records/README.md` and the evidence files in
`records/verification/`.

## 2. What was removed

### A. Requirements, qualification, reward, study code

| Removed | What it was |
|---|---|
| `src/riskcps/requirements/` (`seams_p1_p5.py`, `stl.py`, `original.py`, `__init__.py`) | P1–P5 with margins and statuses, the signal-temporal-logic and two-trace utilities they used, the original five monitors, the `evaluate(...)` convenience |
| `src/riskcps/studies/seams2027/` (`design.py`, `scenarios.py`, `architecture.py`, `evaluate.py`, `campaign.py`, `reward.py`, `adapter.py`) | the study's design vector, fault catalogue and service expectations, NetworkX graph analysis, evaluation records, fixed qualification campaign and verdict, reward, study adapter with protocols and realisation sets |
| `src/riskcps/seams/` | the earlier import location (module aliases) |
| `verification/adversarial_requirements.py`, `verification/results/` | the 134 constructed requirement scenarios and their results |
| `tests/test_seams.py`, `test_seams_requirements.py`, `test_verification_harness.py`, `test_requirements_optional.py`, `test_requirements_original.py` | their tests |
| `examples/07_properties_optional.py`, `examples/archive/` (`seams_milestone.py`, calibration scripts) | requirement example; scripts that no longer ran |
| In `riskcps.adapters.dse`: the `requirements=` argument, `Observation.requirements`, the per-run `properties` | the only place where an adapter reached into the monitors |
| In `riskcps.adapters.gym`: `water_removed_objective` | a built-in example objective; the environment now only accepts the user's |
| `provenance["requirements"]` | a field that existed only to say "none" |
| `docs/SEAMS_CASE_STUDY.md`, `SEAMS_REQUIREMENTS_SPECIFICATION.md`, `SEAMS_REQUIREMENTS_ADVERSARIAL_VERIFICATION.md`, **`SEAMS_2027_Consolidated_Methodology.md`** (repository root), `docs/verification/study_campaign_by_profile_2026-11-10.json` | documents of the study and its requirements |

No replacement requirements, monitors or objectives were added.

### B. Legacy physical model

| Removed | Where |
|---|---|
| Profile `legacy_2026`, its parameters and pump variants, the `legacy_unvalidated` status, the per-profile switches (`methane_law`, `pump_law`, `inflow_law`, `timing`, `rng_schema`, `stale_policies`) | `profiles.py` |
| Explicit-Euler methane with concentration bursts; `legacy_bursts` in the exogenous scenario; per-step inflow and surge draws | `components/plant.py`, `conditions.py` |
| Full-flow pump delay model | `components/plant.py` |
| One-step-late commitment of the physical state | `build.py` |
| Legacy random-stream names | `core/simulation.py` |
| `Architecture.legacy(...)`, the per-profile check of expiry policies | `architecture.py` |
| `tests/test_legacy_profile.py`, `tests/fixtures/legacy_2026_baseline_3089a32.json`, `docs/verification/legacy_baseline/` (script and logs) | the 60 legacy reference executions and what produced them |
| Legacy contrasts inside the physics and kernel tests | `tests/test_physics.py`, `tests/test_kernel.py` |

`Conditions(profile="legacy_2026")` now raises `InvalidConditions: unknown model profile`.

### C. Earlier interfaces and compatibility

| Removed | What it was |
|---|---|
| `src/riskcps/station.py` | `StationConfig`, the parameter records of the first slice, `run_station`, `build_station` |
| `src/riskcps/compat.py`, `src/riskcps/core/trace.py` | the record-list trace view of a result and the `Trace` class |
| Earlier injection point names (`PointInfo.aliases`, alias resolution, deprecation warnings) | `faults.py`, `components/` |
| Per-step tag columns kept only for the trace view (`Recorder.tag_column`, `Result._step_tags`, `step_tags` in saved results) | `recording.py`, `result.py`, `components/plant.py` |
| `riskcps.__getattr__` for the earlier names; `LEGACY_PROFILE` export | `__init__.py` |
| `tests/test_legacy_station.py`; the `API-05` test | tests |
| `docs/MIGRATION.md`, `docs/ARCHITECTURE.md`, `docs/OLD_MODEL_MAPPING.md`, root `report_2026-11-10.md` (duplicate of the audit copy) | documents of the earlier interfaces |

No wrapper was left in place. Fault propagation tags themselves are kept: `result.faults.affected(name)` and
`caused_by` on events work as before.

### D. Viewers — removed

`src/riskcps/viewer/` (10 modules) and `src/riskcps/viewer_app/` (7 modules), their three test files,
`examples/legacy_viewer/` (two scripts and the notebook), the `riskcps-viewer` command and the extras `viewer`,
`desktop`.

Reason, after inspecting them: both viewers are built on `StationConfig` / `run_station`, read the record-list trace
by the earlier component and variable names, show the verdicts of the original five monitors, and take fault
activations from the caller's campaign log. Keeping them would have required either the removed interfaces or
rewriting most of their 3,300 lines against `Result`, which is the redevelopment you excluded.

### Removed files of yours that I want to name explicitly

`SEAMS_2027_Consolidated_Methodology.md` (repository root, tracked) and the three `docs/SEAMS_*.md` documents are
research documents of the earlier study, not software documentation. I removed them from the working tree because the
repository is no longer the place for that study. They are in the Git history and can be restored with, for example,
`git show a57109d:SEAMS_2027_Consolidated_Methodology.md`. Say so if they should stay.

Your untracked folder `RiskCPS_Implementation_Spec/` is untouched.

## 3. What was kept, and the final structure

```
src/riskcps/
  __init__.py          public names                         version.py   0.3.0
  errors.py            typed errors
  ── 1. CPS components
  components/plant.py  Sump, MethaneZone, Ventilation, Pump (+ methane_step, pump_flow, first_order)
  components/cyber.py  Sensor, Link, Controller, Interlock
  ── 2. configuration and operating conditions
  profiles.py          the model profile: every parameter with unit, status and rule; scenarios
  architecture.py      Architecture, design_space, random_architecture
  conditions.py        Conditions, ReleaseEvent, Exogenous, generate_exogenous
  ── 3. execution
  core/                scheduler with explicit event order, named random streams, Message
  build.py             System: the one place where components are created and wired; point catalogue, graph
  api.py               simulate, simulate_pair, simulate_many, Experiment, injection_points, signal_registry, graph
  ── 4. FIBlock-Python connection
  faults.py            PointInfo, checks before the run, run-local campaign, injection clock, FaultResults
  ── 5. signals, events, metrics, results
  recording.py         Recorder, SignalInfo               result.py    Result, Event, save / load
  ── 6. optional generic adapters
  adapters/dse.py      plain data in, plain data out      adapters/gym.py   DesignEnv (user-supplied objective)
tests/                 9 files (kernel, physics, control, faults, api, adapters, examples, reference executions, the guide)
examples/              01 … 08
scripts/               benchmark, exposure, behaviour_digests, make_reference_tables, make_reference_executions
docs/                  all user documentation in one place: HOW_TO_USE (developer guide), API, REFERENCE_TABLES (generated),
                       PHYSICAL_MODEL, FIBLOCK_QUICKSTART, SCENARIOS_AND_FAULTS, LIMITATIONS, README (index)
records/               not documentation: verification/ (current evidence), history/ (specification v1.0, audits, 0.2.0 report)
```

No module was added and no abstraction layer introduced; the layout is what remained after the removal.

### Public API (all importable from `riskcps`)

`simulate`, `simulate_pair`, `simulate_many`, `Experiment`, `Architecture`, `Conditions`, `design_space`,
`random_architecture`, `injection_points`, `signal_registry`, `graph`, `generate_exogenous`, `parameter_table`,
`Result`, `Event`, `FaultResults`, `FaultActivation`, `PointInfo`, `SignalInfo`, `ReleaseEvent`, `Exogenous`,
`ModelProfile`, `PROFILES`, `SCENARIOS`, `DEFAULT_PROFILE`, `get_profile`, and the error types `RiskCPSError`,
`InvalidArchitecture`, `InvalidConditions`, `InvalidFaultConfiguration`, `UnknownSignal`, `SignalNotRecorded`,
`UnknownInjectionPoint`, `UnavailableInjectionPoint`, `UnsupportedFaultAtPoint`, `IncompatibleResultSchema`,
`CampaignReuseError`, `MissingOptionalDependency`, `SimulationError`.

Adapters: `riskcps.adapters.dse.design_space`, `.evaluate(decisions, conditions, seeds, faults, record, workers)`
→ `Observation` (schema `riskcps-dse-observation-2`); `riskcps.adapters.gym.DesignEnv(objective, …)`.

Changes to what remains, all of them removals: `Architecture.legacy` gone; `PointInfo.aliases` gone; `ModelProfile` has
only `id, version, equations_version, provenance_status, parameters, variants, description`; `Exogenous.legacy_bursts`
gone; `provenance["requirements"]` gone; `Conditions.profile` accepts the one profile. `Result`, `FaultResults`, the
signal names, the metric names, the 27 injection points and the result file format (`riskcps-result-1`) are unchanged.

## 4. Verification that the removed parts are gone from active code

- `tests/test_api.py::test_removed_research_infrastructure_is_gone_from_the_package` (passes): the package consists of
  exactly the modules of §3; `riskcps.requirements`, `.studies`, `.seams`, `.station`, `.compat`, `.viewer`,
  `.viewer_app`, `.properties` raise `ModuleNotFoundError`; `StationConfig`, `run_station`, `LEGACY_PROFILE`,
  `evaluate`, `qualify`, `reward` are not attributes of `riskcps`; `Architecture.legacy` does not exist; no source file
  of the package contains `legacy`, `seams`, `qualif`, `stationconfig`, `run_station`, `networkx`, `deprecat`, `p1` or
  `hyperstl`.
- `tests/test_api.py::test_SCI02_the_package_imports_nothing_optional_and_evaluates_nothing` (passes): a full execution
  imports neither Gymnasium nor any adapter; metrics, provenance and details contain no key beginning with `reward`,
  `qualif`, `requirement`, `p1`, `p2`, `objective`, `verdict`, `satisf`.
- `tests/test_adapters.py` (passes): the DSE observation contains none of `reward`, `qualif`, `pareto`, `requirement`,
  `propert`, `objective`; `dse.evaluate(..., requirements=…)` is a `TypeError`; the Gymnasium module exports no name
  containing `objective` or `reward`; `DesignEnv(objective=None)` is refused.
- Search of the tree outside `records/history/`, your specification folder and the virtual environment for
  `legacy_2026`, `riskcps.seams`, `riskcps.requirements`, `riskcps.studies`, `run_station`, `StationConfig`,
  `seams_p1_p5`, `qualification_campaign`, `P1b`, `hyperstl`, `networkx`, `riskcps.compat`, `riskcps.viewer`:
  found only in `CHANGELOG.md` (the list of what was removed), in the test that asserts their absence, and in this report.
- Static check (`pyflakes`) of `src`, `tests`, `examples`, `scripts`: no unused import, no undefined name.
- The wheel built from the tree contains exactly the 21 files of §3.

## 5. Verification that the v2 physical behaviour is unchanged

Method: before touching anything, `scripts/behaviour_digests.py` ran 272 executions of the then-current code
(6 architectures × 4 sets of conditions, including a 0.5 s and a 2 s step, scheduled releases, a ventilation schedule
and environmental overrides × up to 6 fault configurations, deterministic and stochastic × 2 seeds), each with every
signal recorded, and stored one digest per execution over: all signals bit for bit, all events, all metrics, and the
fault evidence (intervals, modification instants, reached components). After the cleanup the same script ran again.

| Check | Result |
|---|---|
| 272 behaviour digests, before (`records/verification/behaviour_before_cleanup.json`, package 0.2.0) against after (`behaviour_after_cleanup.json`, package 0.3.0) | **0 differ** |
| 60 stored reference executions of model version 2.0 (`tests/test_reference_executions.py`, fixture not regenerated) | pass, including identical `exogenous_scenario_id` and `source_event_digest` |
| Exposure over 400 seeds × 2 scenarios × 5 architectures (`exposure_v0.3.0.json` against the 0.2.0 file) | identical counts and shares in all 10 rows |
| `simulate(seed=1)`: `water_removed_m3` | 48.57465536330982 before and after |
| Physics tests PHY-01 … PHY-09 (closed forms, balances, step-size agreement, pump curve) | pass, unchanged except for removed legacy contrasts |

No equation, parameter value, stochastic law, timing rule or component behaviour of `minepump_v2_illustrative` was
edited. What did change in identifiers: `run_id` values, because they include the package version (0.2.0 → 0.3.0).
Text of some parameter descriptions lost its references to decision numbers of the historical specification.

## 6. FIBlock-Python integration

FIBlock-Python was not modified (still `1ae6d5d`; its 57 tests pass from source and from the installed wheel).

`tests/test_faults.py`: **43 passed**. Unchanged coverage: the catalogue of 27 typed points read off the wiring and
their architectural applicability (FI-01, including all 27 points against 9 fault types and the absence rules);
payload faults and refusal of arithmetic on messages before the run (FI-02); scheduled / activated / first modified /
deactivated as four instants, and activated-but-ineffective faults (FI-03); flags and tags against FIBlock's own log
for a stochastic fault (FI-04); onset at zero and between ticks, per-tick probability against per-second rate (FI-05);
reuse of a campaign without modifying it, independent and chained faults, repair, no collision of random streams
(FI-06); shared-link faults; ventilation faults with an identical source digest; identical results in a fresh process.

One test changed in content: the earlier point names are no longer accepted, so the test now asserts that
`methane_sensor.reading` is an `UnknownInjectionPoint` (with `methane_sensor.reading_pct` suggested).

## 7. Tests

`python -m pytest`: **130 passed, 0 failed, 0 skipped** (`records/verification/tests_riskcps_v0.3.0.txt`).

| File | Tests | Covers |
|---|---|---|
| `test_kernel.py` | 8 | event order, sample timing on 1 s and 0.5 s grids, command timing, random streams |
| `test_physics.py` | 30 | water and methane conservation, closed forms, overlapping releases, step-size agreement, inflow statistics, ventilation, pump |
| `test_control.py` | 12 | controller logic, expiry policies with exact boundaries, missing / zero / delayed, interlock and faults on it |
| `test_faults.py` | 43 | FIBlock connection (§6) |
| `test_api.py` | 16 | public calls, validation, identities, design space, graph, recording modes, typed results, save / load, pairs, workers, processes, independence, absence of removed parts |
| `test_adapters.py` | 7 | DSE adapter, Gymnasium adapter (its own environment checker passes) |
| `test_examples.py` | 10 | the eight examples, the generated tables, the number in the README |
| `test_reference_executions.py` | 1 | 60 stored executions of model version 2.0 |
| `test_how_to_use.py` | 3 | every code block of `docs/HOW_TO_USE.md`, in order; its complete example as a separate program |

Removed with their subject (144 tests): legacy profile 63, legacy station 8, study 15, requirements 23 + 4 + 6,
verification harness 1, viewers 23, earlier import paths 1. Added: 1 (absence of removed parts) and 3 (the developer
guide). Reduced: kernel 9 → 8.
No test of maintained behaviour was removed or loosened; the "performance regression" check is the benchmark of §8,
which is a measurement, not a test with a time limit.

Clean environment (`records/verification/clean_install_v0.3.0.txt`): wheels of FIBlock and RiskCPS in an empty virtual
environment, tests, examples and documentation run from a copy outside the repository against the installed package:
122 passed, 2 skipped (Gymnasium absent), the guide's code blocks included; with `riskcps[gym]`: 130 passed;
FIBlock's 57 pass; all eight examples run.

## 8. Examples

All eight run, in quick mode and in full, in the development environment and in the clean environment.

| Example | Result |
|---|---|
| `01_nominal.py` | ok |
| `02_fiblock_fault.py` | ok |
| `03_ventilation_fault.py` | ok |
| `04_matched_pair.py` | ok |
| `05_external_dse.py` | ok (objective defined in the example) |
| `06_gym_design.py` | ok (objective `my_objective` defined in the example) |
| `07_user_defined_evaluation.py` | ok. New; replaces the P1–P5 example. The user's own quantities (longest time above a level, response delays), thresholds and two requirements, written with NumPy on returned signals, over matched nominal / faulty pairs |
| `08_batch_and_save.py` | ok |

## 9. Performance before and after

Apple M4, 10 cores, macOS 26.6.2, Python 3.9.6, NumPy 2.0.2. `scripts/benchmark.py`, medians of 15 serial executions,
nominal scenario, 7,200 s, step 1 s. "Before (today)" was measured on `a57109d` immediately before the cleanup, in
the same session, to separate the cleanup from the state of the machine.

| Measurement | Reference (0.2.0, earlier today) | Before (today) | After |
|---|---|---|---|
| `record="minimal"` | 48 ms | 47.2 ms | **45.0 ms** |
| `record="all"` | 98 ms | 85.0 ms | **68.8 ms** |
| 4 selected signals | 53 ms | 50.7 ms | 47.0 ms |
| one active fault | 73 ms | 78.8 ms | 66.0 ms |
| four dormant faults | 118 ms | 123.0 ms | 106.4 ms |
| with the local interlock | 55 ms | 54.8 ms | 51.6 ms |
| save / load a full result | 155 / 105 ms | 168 / 124 ms | 161 / 102 ms |
| `simulate_many`, 1 / 4 / 10 workers | 20 / 63 / 78 per s | 17 / 54 / 66 per s | **22 / 72 / 85 per s** |
| peak memory over 300 full-trace executions | 83 → 83 MB | 86 → 86 MB | 85 → 85 MB |

No regression. Full recording is about 20 % faster because the per-step tag columns, kept only for the removed trace
view, are no longer written. The spread between the two "before" columns shows the run-to-run variation of the machine;
differences of a few percent elsewhere are within it. Nothing was optimised on purpose.

## 9a. Developer guide and documentation layout (added after the cleanup)

- **`docs/HOW_TO_USE.md`**: a self-contained guide for a developer who connects an independent method: installation
  and a first check, architecture (discovery, configuration, validation, graph), operating conditions and seeds,
  `simulate` / `simulate_pair` / `simulate_many`, fault injection (points, FIBlock campaigns, configured / activated /
  effective), results and signals (time stamps, units, events, state transitions, metrics, fault flags), the user's own
  evaluation, connecting a search method (direct calls, the plain-data adapter, the Gymnasium adapter),
  reproducibility, errors and limitations, a complete end-to-end program, a quick reference.
- It was verified against the implementation, not written from memory: `tests/test_how_to_use.py` executes all 29
  Python blocks of the guide in order (3 tests, passing) and runs the complete example as a separate program
  (6 architectures × 3 seeds × nominal and faulty = 36 executions). No implementation was changed for the guide.
- Limitations it documents as they are: an execution runs from 0 to the horizon in one call (no stepping, no external
  controller at run time); the design space is fixed; ventilation flow is varied only through an override; numerical
  decisions without a range are not varied by the random search or the Gymnasium adapter unless ranges are supplied;
  worker processes cannot be started from a program piped through standard input.
- **Layout**: `docs/` holds all user documentation and nothing else (guide, API, reference tables, physical model,
  FIBlock quick start, scenarios and sample faults, limitations, an index). Development records and measured evidence
  are in `records/`.

## 10. Consequences outside this repository

- **The attention-DSE repository was not modified.** Its case-study adapter imports `riskcps.seams.adapter`,
  `.campaign`, `.evaluate`, `.scenarios`; its four integration tests therefore fail now (checked without writing to
  that repository). Connecting that method to RiskCPS is the task of its own session, through `riskcps.simulate` or
  `riskcps.adapters.dse`; the requirements, campaign and reward it needs must live there.
- Anything else that used `run_station`, `riskcps.seams`, the viewers or the legacy profile needs the code of commit
  `a57109d` or earlier.

## 11. Decisions I took that you may want to reverse

1. **Viewers removed** rather than ported (§2 D).
2. **Study documents removed from the tree** (`SEAMS_2027_Consolidated_Methodology.md` and the three `docs/SEAMS_*.md`);
   recoverable from Git (§2).
3. **Earlier injection point names removed**, as compatibility; only the current names are accepted.
4. **Package version set to 0.3.0** in the tree, because public names were removed. No release was made.
5. **Historical records moved** to `records/history/` (specification copy, audits, the 0.2.0 compliance report and its
   measurements), each marked as not describing the current software; current evidence is in `records/verification/`.
   `docs/` now contains user documentation only.
6. **The identifier digests keep their layout** (a constant law name and an empty burst list remain inside what is
   hashed), so that `exogenous_scenario_id` and `source_event_digest` of model version 2.0 stay what they were.
7. **`Conditions.profile` and `PROFILES` are kept** although there is one profile: the profile's identifier and version
   are part of every result's provenance.
8. **The Gymnasium adapter has no objective of its own** any more; examples and tests define theirs.

## 12. Remaining limitations

Unchanged in substance (`docs/LIMITATIONS.md`): illustrative parameters; no empirical validation; no regulatory claim;
one well-mixed methane volume; exogenous methane source with a chosen law; surrogate pump; white-noise sensors without
response time; electrical state on the physics grid; one ventilation variant with a value; no redundancy variants.

Specific to the present state:

- No visual front end; results are arrays and plain data.
- Tested on one platform and one Python version (3.9.6); the CI workflow file is updated but has not been run.
- FIBlock-Python is not on PyPI; installation is two steps (README). Publishing it is still open.
- No licence has been chosen.
- The open scientific points of the 0.2.0 report that concerned the removed requirements (its §12, items 1 and 6) no
  longer apply to this repository. Still open here: fault-free energization at high methane with the default
  architecture (4 of 400 nominal executions, an observation, not tuned); a value for a second ventilation variant;
  confirmation of the 25 s interlock timeout.

## 13. Reproduce

```bash
.venv/bin/pip install -e ../FIBlock-Py -e ".[test,gym]"
.venv/bin/python -m pytest                                                        # 130 passed
.venv/bin/python scripts/behaviour_digests.py --compare records/verification/behaviour_before_cleanup.json   # 0 differ
.venv/bin/python scripts/benchmark.py
for f in examples/0*.py; do .venv/bin/python "$f" --quick; done
(cd ../FIBlock-Py && python -m pytest)                                            # 57 passed
```
