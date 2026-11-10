# RiskCPS — Implementation compliance report

10 November 2026. Implementation of `RiskCPS_Implementation_Spec/` version 1.0 (copies in `docs/spec/`).

**How to read this report.** "Verified" means: a test or a measurement in this repository shows it, on the machine
named in §8. It never means that the physical model has been validated: the parameters are illustrative benchmark
values, and agreement with a mass-balance equation is not empirical validation. Section 11 lists every place where I
had to interpret the specification, and section 12 the points that need a scientific decision from you. Nothing in
section 12 was decided by me.

---

## 1. Identity

| Item | Value |
|---|---|
| Repository / branch | `~/Documents/RiskCPS-SEAMS2027`, branch `SEAMS2027` |
| Starting commit | `6886fbb` (= audited `3089a32` + the audit report). Clean, apart from two untracked files of yours (specification folder, physical-model note). |
| Implementation commits (local) | `59b8de5` (M0), `eece058` (M1–M6), `a231f8f` (M7), and the commit that adds this report |
| Ending state | clean working tree after the last commit; the untracked folder `RiskCPS_Implementation_Spec/` is left as you put it (its content is copied to `docs/spec/`) |
| Safeguards | branch `backup/SEAMS2027-pre-v2-6886fbb`, tags `baseline-audit-3089a32` and `pre-v2-refactor-6886fbb`, bundle `~/Documents/RiskCPS-SEAMS2027_backup_2026-11-10.bundle` (verified) |
| **Not done** | nothing was pushed, merged, force-pushed, deleted or published. `origin/SEAMS2027` is still at `3089a32`; `main` and `~/Documents/RiskCPS` are untouched. |
| FIBlock-Python | `~/Documents/FIBlock-Py`, branch `main`, was `7a32825`, now `1ae6d5d` (one local commit, not pushed; §6) |
| Package version | `riskcps` 0.2.0 (was 0.1.0) |
| Physical-model versions | `minepump_v2_illustrative` **2.0** (default; status `illustrative_not_validated`), `legacy_2026` **1.0** (status `legacy_unvalidated`) |
| Result schema | `riskcps-result-1` |
| Decision record | `SCIENTIFIC_DECISIONS_APPROVED: v1.0`, given by you in the implementation conversation on 10 November 2026, without amendments (recorded in `docs/spec/README.md`) |
| Licence (S11) | **not approved, not applied**: no licence file was added; `pyproject.toml` declares none; README says so |
| The other working copy | `~/Documents/RiskCPS` (`main`, `aa8a22d`) was verified and not used as a basis |

Size of the change relative to `6886fbb`: 38 source files under `src/riskcps` outside the viewers (was 34), 18 test
files with 271 tests (was 12 files, 89 tests), 8 examples, 4 scripts, 11 new documents (README rewritten).

## 2. Milestones

| Milestone | Status | Evidence |
|---|---|---|
| **M0** safeguard, installable baseline | done | backup branch, tags, bundle; `docs/audits/`, `docs/spec/`; baseline test logs `docs/verification/legacy_baseline/` (89 RiskCPS, 57 FIBlock passed before any change); 60 reference executions of the old physics in `tests/fixtures/legacy_2026_baseline_3089a32.json`, made with the script kept beside the logs |
| **M1** core correctness, deterministic timing | done | D1, D3, D4, D5, D6, L3, L6, L7 (§5); `tests/test_kernel.py`, `tests/test_legacy_profile.py` |
| **M2** FIBlock point layer, fault visibility | done | `src/riskcps/faults.py`; FI-01 … FI-06, ten scenarios of 05 §5.7 (`tests/test_faults.py`, 43 tests) |
| **M3** unified API, architecture, result | done | `architecture.py`, `conditions.py`, `build.py`, `api.py`, `result.py`, `recording.py`; API-01 … API-05; the legacy profile reproduces all 60 reference executions exactly through the new core |
| **M4** approved physical model | done, as approved | `components/plant.py`, `components/cyber.py`, `profiles.py`; PHY-02 … PHY-11; reference executions of the new version in `tests/fixtures/reference_minepump_v2_illustrative_v2.0.json` |
| **M5** optional monitors, study separation | done | `riskcps/requirements/`, `riskcps/studies/seams2027/`; SCI-01, SCI-02; the 134 constructed scenarios pass unchanged |
| **M6** adapters | done | `riskcps/adapters/dse.py`, `riskcps/adapters/gym.py`; ADP-01, ADP-02; `ControlEnv` deliberately **not** implemented (deferred by 08 §8.4) |
| **M7** documentation, release readiness | done except what needs you | 8 examples, documentation, benchmark, clean installation from wheels, this report. Not done: push / publication (not authorised), licence (not approved), CI run on a hosted runner (needs a push) |

## 3. What exists now

```
src/riskcps/
  __init__.py        public names                      errors.py      typed errors
  profiles.py        model profiles, every parameter with unit / status / rule, scenarios
  architecture.py    Architecture, design_space, random_architecture
  conditions.py      Conditions, ReleaseEvent, generate_exogenous (the exogenous scenario and its digests)
  build.py           System: the only place where components are created and wired; point catalogue, graph
  components/        plant.py (Sump, MethaneZone, Ventilation, Pump)   cyber.py (Sensor, Link, Controller, Interlock)
  faults.py          PointInfo, checks, run-local campaign, injection clock, FaultResults / FaultActivation
  recording.py       Recorder (columns, sparse events), SignalInfo       result.py   Result, Event, save / load
  api.py             simulate, simulate_pair, simulate_many, Experiment, injection_points, signal_registry, graph
  core/              scheduler with explicit event order, named random streams, Message, record-list Trace
  requirements/      OPTIONAL: seams_p1_p5.py, stl.py, original.py, evaluate(...)
  studies/seams2027/ OPTIONAL: design, scenarios, evaluate, campaign, reward, adapter, architecture (NetworkX)
  adapters/          OPTIONAL: dse.py, gym.py
  compat.py          legacy_trace(result), earlier names          station.py   deprecated StationConfig / run_station
  seams/             deprecated import location (aliases of the modules above)
  viewer/, viewer_app/   unchanged viewers, now through run_station -> simulate (legacy physics)
```

Public interface (all importable from `riskcps`; full description in `docs/API.md`):
`simulate`, `simulate_pair`, `simulate_many`, `Experiment`, `Architecture`, `Conditions`, `design_space`,
`random_architecture`, `injection_points`, `signal_registry`, `graph`, `generate_exogenous`, `parameter_table`,
`Result`, `Event`, `FaultResults`, `FaultActivation`, `PointInfo`, `SignalInfo`, `ReleaseEvent`, `Exogenous`,
`ModelProfile`, `PROFILES`, `SCENARIOS`, and the thirteen error types.

Removed from the public namespace: the low-level classes `MethaneZone`, `Sump`, `Sensor`, `DirectLink`,
`PumpController`, `Pump`, `MethaneInterlock`, `InjectionHooks` and the packages `physics`, `sensing`, `communication`,
`control`, `actuation`, `properties`. Kept as deprecated wrappers over the same core: `riskcps.station`
(`StationConfig`, `run_station`, `build_station`), `riskcps.seams` and its submodules. Migration table: `docs/MIGRATION.md`.

## 4. Acceptance matrix (specification 09 §9.2)

All tests are in `tests/`; run with `python -m pytest`. Result of the complete suite on the final code:
**271 passed, 0 failed, 0 skipped** (`docs/verification/tests_riskcps_2026-11-10.txt`).

| ID | Test(s) | Result |
|---|---|---|
| PHY-01 | `test_physics.py::test_PHY01_water_is_conserved_over_a_long_run_with_surges_and_pumping` (3 seeds), `…_total_inflow_includes_surges_and_the_background_is_kept_apart`, `…_an_empty_sump_gives_no_negative_level_and_no_water_from_nowhere` | pass. Residual ≤ 1e-9·max(1, volume); observed 2e-12 m³ on 51 m³ |
| PHY-02 | `…PHY02_exact_methane_step_agrees_with_an_independent_integration` (4 cases, Runge–Kutta reference), `…_no_air_and_no_methane_flow_leaves_the_concentration_unchanged`, `…_closed_form_at_600_s_for_every_step_size` (0.5, 1, 2 s), `…_equilibrium_bounds_and_percent_fraction_conversion` | pass. 0.41601 % at 600 s to 1e-12 for all three steps; equilibrium 0.49751 % |
| PHY-03 | `…PHY03_methane_balance_for_nominal_and_failed_ventilation` (2 seeds × nominal / ventilation off) | pass. Residual of order 1e-12 m³ on 40 m³ emitted |
| PHY-04 | `…PHY04_overlapping_releases_add_and_a_later_one_never_changes_an_earlier_one` | pass. First release ends at 120 s, second at 180 s, total 1.1 units exactly |
| PHY-05 | `…PHY05_the_same_source_schedule_gives_the_same_trajectory_at_half_and_double_step`, `…_stochastic_source_events_do_not_depend_on_the_time_grid` | pass. Agreement < 1e-12 % with off-grid events and a ventilation schedule |
| PHY-06 | `…PHY06_inflow_correlation_and_surge_rate_are_the_same_in_physical_time_for_every_step` | pass. 60 s correlation 0.547 ± 0.04 for 0.5 / 1 / 2 s (400,000 s samples); surge counts within 4σ; legacy step dependence shown in the legacy profile only |
| PHY-07 | `…PHY07_a_ventilation_fault_changes_methane_but_not_the_release_schedule`, `…_air_flow_is_never_negative_and_never_above_the_rating_raw_value_kept`, `test_ventilation_request_schedule_and_first_order_response` | pass |
| PHY-08 | `…PHY08_PHY09_speed_discharge_and_energy_through_start_and_loss_of_supply` (standard, large) | pass. Commanded ON, not energized, still discharging while coasting; energy = rated power × energized time |
| PHY-09 | `…PHY09_pump_curve_cut_off_speed_and_duty_point`, the test above, `…PHY09_the_legacy_full_flow_plateau_exists_only_in_the_legacy_profile` | pass. Cut-off speed 0.577; no plateau in the default profile, 15 s plateau in the legacy one |
| PHY-10 | `test_control.py::test_PHY10_expired_methane_reading_hold_last_versus_fail_safe_with_the_exact_boundary`, `…_expired_command_at_the_pump_and_missing_zero_delayed_are_three_different_things`, `…_a_repeated_old_message_does_not_refresh_the_reading`, `…_water_reading_policy_is_separate_and_selectable` | pass. Age 24 s fresh, 25 s expired (`>=`) |
| PHY-11 | `test_control.py::test_PHY11_…` (4 tests), `test_requirements_optional.py::test_methane_safety_monitor_reads_the_true_concentration_and_the_actual_motor_state`, `test_requirements_original.py::test_methane_safety_reads_the_electrical_state_not_the_command` | pass |
| PHY-12 | `test_kernel.py::test_events_at_the_same_instant_run_by_priority…`, `…PHY12_a_sensor_reads_the_state_committed_at_its_sampling_instant`, `…PHY12_a_command_delivered_at_T_acts_on_the_step_that_starts_at_T`, `…PHY12_event_order_is_the_same_for_every_architecture_variant` | pass |
| FI-01 | `test_faults.py::test_FI01_point_catalogue_is_typed_stable_and_read_off_the_wiring`, `…_every_point_accepts_the_supported_fault_families_and_rejects_the_others_before_running` (27 points × 9 fault types + absence rules) | pass |
| FI-02 | `…FI02_numeric_fault_on_a_payload_works_and_on_a_message_is_rejected_before_the_run`, `…FI02_unknown_inactive_duplicate_and_malformed_fault_configurations_fail_before_the_run` | pass |
| FI-03 | `…scenario1_FI03_…`, `…FI03_scheduled_activated_first_modified_and_deactivated_are_four_different_instants`, `…scenario4_activated_but_ineffective_faults_are_reported_as_such` | pass |
| FI-04 | `…FI04_flags_and_tags_agree_with_the_fiblock_log_for_a_stochastic_fault` | pass |
| FI-05 | `…scenario5_FI05_onset_at_zero_and_between_ticks`, `…FI05_the_injection_clock_is_fixed_failure_probability_is_per_tick_failure_rate_is_per_second` | pass |
| FI-06 | `…scenario6_FI06_a_campaign_object_can_be_reused_and_is_never_modified`, `…scenario7_FI06_…`, `…FI06_fault_streams_cannot_collide_with_simulator_streams` | pass |
| 05 §5.7, scenarios 1–10 | `test_faults.py::test_scenario1…` to `…scenario10…` (8 → `scenario8`, 9 → `scenario9`, 10 → `scenario10` plus `docs/verification/clean_install_2026-11-10.txt`) | pass |
| API-01 | `test_api.py::test_API01_…` (4 tests) | pass |
| API-02 | `test_api.py::test_API02_…` (2 tests) | pass |
| API-03 | `test_api.py::test_API03_…` (3 tests) | pass |
| API-04 | `test_api.py::test_API04_…` (5 tests), `test_faults.py::test_scenario1_the_same_seeded_execution_is_identical_in_another_process` | pass. Bit-identical digests in fresh processes with three hash seeds and for 1 / 4 workers |
| API-05 | `test_legacy_profile.py` (63 tests: 60 reference executions and 3 others), `test_legacy_station.py` (8), `test_api.py::test_API05_…`, `test_seams.py` (15) | pass |
| SCI-01 | `test_seams_requirements.py` (23), `test_verification_harness.py` (the 134 constructed scenarios), `test_requirements_optional.py`, `test_requirements_original.py` | pass. Monitor mathematics unchanged; only where the signals come from changed (D1) |
| SCI-02 | `test_api.py::test_SCI02_the_core_imports_no_optional_package_and_evaluates_no_requirement`, `test_requirements_optional.py::test_requirements_are_evaluated_after_and_outside_the_simulation`, `…test_pair_relations_and_statuses_that_are_not_pass` | pass |
| ADP-01 | `test_adapters.py::test_ADP01_…` (3 tests) | pass |
| ADP-02 | `test_adapters.py::test_ADP02_…` (4 tests; Gymnasium's own `check_env` passes) | pass (Gymnasium 1.1.1) |
| DOC-01 | `test_examples.py` (8 examples executed, structure of output checked; generated tables and the README number checked) | pass |
| PKG-01 | `docs/verification/clean_install_2026-11-10.txt`; `test_faults.py::test_scenario10_…`; `.github/workflows/tests.yml` | **local part pass; hosted CI not run** (§7) |
| REL-01 | this report | — |
| PERF | `scripts/benchmark.py`, `docs/verification/benchmark_2026-11-10.json` | measured (§8) |

Reference computations in the tests are independent of the production code: closed forms written out again, a
fourth-order Runge–Kutta integration for the methane step, sums over recorded signals for the balances, FIBlock's own
log for the fault flags.

## 5. Audit findings → what was done

| Item | Done | Where / test |
|---|---|---|
| D1 monitors and viewers read the command | original monitors read `energized`; viewers plot and judge the motor's electrical state; P1–P5 already did | `requirements/original.py`, `viewer/signals.py`; PHY-11 |
| D2 inflow persistence per step | correlation time in seconds (default profile); legacy behaviour kept in the legacy profile only | `conditions.py`; PHY-06 |
| D3 surges missing from the inflow series | `sump.inflow_total_m3_s` includes them; background and `sump.surge_m3` separate; balance uses the total | PHY-01 |
| D4 hidden interlock hysteresis | `Architecture.interlock_hysteresis_pct`, in every result | PHY-11 |
| D5 event order by construction | six explicit priorities in `core/scheduler.py` | PHY-12 |
| D6 pump imports a controller constant | the pump receives a Boolean command; no import between them | — |
| M1 readings and commands held for ever | ages, expiry, two policies at controller, pump and interlock | PHY-10 |
| M2 ideal interlock | own sensor variant, expiry policy, optional response delay, three injection points | PHY-11, FI-01 |
| M3 simplified hydraulics | rotor speed and head curve, explicitly a surrogate | PHY-08, PHY-09 |
| M4 untouchable ventilation | ventilation component with three injection points | PHY-07 |
| M5 no redundancy variants | excluded from version 1 by decision S10; stated in `docs/LIMITATIONS.md` | — |
| M6 conditions constant within a run | deterministic release events and a ventilation request schedule in `Conditions` | PHY-04, PHY-05 |
| M7 inert `online` / `stuck` | `online` removed; `stuck` kept as a recorded status flag that changes nothing | `test_control.py::test_stuck_is_a_status_flag_only` |
| M8 one fault per execution in the SEAMS wrapper | the core accepts any FIBlock campaign; the restriction remains only inside the study helper | FI-06 |
| L1 FIBlock version mismatch, path workaround | FIBlock metadata 0.2.0; declared dependency; tests against installed packages | PKG-01 |
| L2 numerical fault on a message crashed | payload points; typed refusal before the run | FI-02 |
| L3 unknown point ignored; campaign reuse failed | `UnknownInjectionPoint` / `UnavailableInjectionPoint`; fresh copy per execution | FI-02, FI-06 |
| L4 no interval helper | `FaultActivation.intervals`, `flag`, `effect_flag`, `effect_times` (in RiskCPS; upstream candidate, §6) | FI-03, FI-04 |
| L5 failure probability depended on the host's events | fixed injection clock | FI-05 |
| L6 fault at t = 0 active only later | first tick at t = 0 | FI-05 |
| L7 random-stream collision | namespaces and a derived fault seed | FI-06 |
| L8 idle polling overhead | measured, not changed: +25 ms for one injector, +70 ms for four dormant ones per 7,200 s execution (§8) | PERF |
| L9 few injection points | 27 typed points | FI-01 |
| V1 full flow without power | replaced in the default profile; kept in the legacy profile | PHY-09 |
| V2 unbounded bursts | capped release volume as methane inflow | PHY-04, PHY-05 |
| V3 demanding environment | reported with counts and intervals, not tuned (§9) | `scripts/exposure.py` |
| V4 illustrative parameters | status of every parameter in code and in `docs/REFERENCE_TABLES.md` | DOC-01 |
| V5 regulatory reference | wording in README, `docs/LIMITATIONS.md`, package docstring | DOC-01 |
| V6 sensor noise and response | unchanged (white noise, no response time); stated as a limitation; interlock sensor independent | PHY-11 |
| V7 electrical state on a 1 s grid | unchanged; timing semantics written down; step configurable | PHY-12 |

## 6. FIBlock-Python integration

FIBlock remains the only implementation of fault types, events, effects and triggers. `riskcps/faults.py` defines no
fault class (checked by `test_scenario10_…`).

**Change made upstream** (`~/Documents/FIBlock-Py`, commit `1ae6d5d`, local, not pushed): `pyproject.toml` version
`0.1.0` → `0.2.0`, to agree with `fiblock.__version__`, with the version written into campaign specifications and with
RiskCPS's requirement `fiblock>=0.2`. Nothing else was touched. FIBlock's 57 tests pass from the source tree and from
the installed wheel.

**Verified behaviour** (tests in §4): typed points read off the wiring; refusal before the run with point, kind of
value, fault type and alternatives; payload faults keep message time stamps and tags; the caller's campaign is never
modified and can be reused; fault randomness follows the execution seed (or `fault_seed`); injection clock at
`0, dt, …`; `scheduled_s` / `activated_s` / `deactivated_s` / `first_modified_s` distinct; `Bias(0)` activated and not
effective; a suppressed message is an effect; triggers, repair and simultaneous injectors follow FIBlock; identical
results across processes.

**Candidates for FIBlock itself** (not done, to avoid depending on unmerged code): an `InjectionLog.intervals()`
helper; a cheaper dormant path (L8). **Limits of the integration:** a custom fault type must derive from one of
FIBlock's nine types to be accepted; `BitFlip` is refused everywhere; a campaign that cannot be pickled runs with
`workers=1` only.

## 7. Installation and packaging

`docs/verification/clean_install_2026-11-10.txt`: wheels of both packages built, installed into an empty virtual
environment (NumPy, FIBlock, RiskCPS, pytest), tests run from a copy of `tests/` outside the repository:
**222 passed, 7 skipped** (optional packages absent); FIBlock's 57 tests against its wheel pass; after
`riskcps[gym,study]`: **245 passed, 4 skipped** (viewer packages); all eight examples run. The core imports none of
Gymnasium, NetworkX, Matplotlib, PySide6, pandas.

Not established: FIBlock is not on PyPI, so `pip install riskcps` alone cannot resolve it; the README gives the
two-step installation. `.github/workflows/tests.yml` exists but has **not been executed** (no push). Python support is
claimed for 3.9 only (3.9.6 is what was tested).

## 8. Performance and reproducibility

Machine: Apple M4, 10 cores, macOS 26.6.2, Python 3.9.6, NumPy 2.0.2. `python scripts/benchmark.py`; medians of 15
serial executions after warm-up; nominal scenario, 7,200 s, step 1 s (`docs/verification/benchmark_2026-11-10.json`).

| Measurement | Now | Audit baseline (same machine) |
|---|---|---|
| Default profile, `record="minimal"` | 48 ms | — |
| Default profile, `record="all"` (28 signals, 14,403 events) | 98 ms | — |
| Legacy profile, `record="all"` (comparable to the audited full-trace run) | 72 ms | 140 ms |
| Legacy profile, `record="minimal"` | 46 ms | — |
| Simulate with the monitors' signals + evaluate P1 | 53 ms | 237 ms (`evaluate`) |
| One active fault (sensor bias, 1,800 s) | 73 ms | — |
| Four dormant faults | 118 ms | — |
| Save / load a full result (2.6 MB) | 155 / 105 ms | — |
| `simulate_many`, 1 / 4 / 10 workers (80 executions, process start included) | 20 / 63 / 78 per s | 5.3 / 18.4 / 31.7 per s |
| Peak resident memory over 300 sequential full-trace executions | 83 MB → 83 MB | no growth |

No regression; the comparable full-trace execution is about twice as fast and the minimal mode about three times.
Idle FIBlock injectors are the largest remaining overhead (§5, L8).

Reproducibility (API-04): identical `Result.digest()` for repeated executions, for fresh processes with different hash
seeds, and for 1 / 4 workers; `record` does not change metrics or fault evidence; paired executions share
`exogenous_scenario_id` and `source_event_digest`.

## 9. Exposure of the default conditions (reported, not tuned)

`python scripts/exposure.py` → `docs/verification/exposure_2026-11-10.json`. Fault-free executions, 7,200 s, seeds 0–399,
default profile. Intervals are 95 % Wilson intervals. These are observations on those seeds with illustrative
parameters, not guarantees.

| Scenario | Architecture | Executions reaching 1.0 % | Motor energized at ≥ 1.0 % in | Time at ≥ 1.0 % / ≥ 1.5 % |
|---|---|---|---|---|
| nominal | default | 250 / 400 | 4 / 400 (1.0 %; 0.4–2.5 %) | 2.89 % / 0.42 % |
| nominal | local interlock | 250 / 400 | 0 / 400 (0–1.0 %) | same |
| nominal | precise methane sensor | 250 / 400 | 0 / 400 (0–1.0 %) | same |
| high methane | default | 359 / 400 | 12 / 400 (3.0 %; 1.7–5.2 %) | 9.37 % / 1.91 % |
| high methane | local interlock | 359 / 400 | 3 / 400 (0.8 %; 0.3–2.2 %) | same |
| high methane | precise methane sensor | 359 / 400 | 0 / 400 (0–1.0 %) | same |

Highest concentration seen 2.87 %. Water above the 3.0 m level in 10 / 400 nominal executions (legacy profile: 6 / 400,
so this comes from the surge law both profiles share). For comparison the legacy profile, nominal: 258 / 400 reach
1.0 %, motor energized at ≥ 1.0 % in 5 / 400.

## 10. Examples and how to reproduce everything

```bash
python -m venv .venv
.venv/bin/pip install -e ../FIBlock-Py -e ".[test,gym,study]"
.venv/bin/python -m pytest                                  # 271 passed (viewer tests need matplotlib, ipywidgets, pandas, PySide6)
(cd ../FIBlock-Py && python -m pytest)                      # 57 passed
.venv/bin/python examples/01_nominal.py                     # 02_fiblock_fault, 03_ventilation_fault, 04_matched_pair,
                                                            # 05_external_dse, 06_gym_design, 07_properties_optional, 08_batch_and_save
.venv/bin/python scripts/benchmark.py
.venv/bin/python scripts/exposure.py --seeds 400 --workers 8
.venv/bin/python scripts/make_reference_tables.py --check
```

All eight examples were executed in the development environment and in the clean environment (§7); each accepts `--quick`.

## 11. Deviations and interpretations

Where the specification left a choice, or I read it in a particular way. None changes an approved equation or value.

1. **Commits.** I committed locally at milestone boundaries without asking each time, relying on specification 10 §10.1
   and your authorisation message. Your standing rule is to be asked before every commit; say so if these should have
   waited, and I will keep to asking again from here on. Nothing was pushed.
2. **Timing of the default profile** (02 §2.5, item 5 taken literally): the step starting at `T` is computed at `T` and
   its end state belongs to `T + dt`, so a sensor reads the state of its sampling instant. The old code committed the
   state one step late; that is kept in the legacy profile only. This is a change of timing semantics relative to the
   reference executions, which the specification asks me to raise.
3. **Expiry under fail-safe uses the existing five states.** An expired methane reading is treated as methane at the
   inhibition level (state `MethaneHighStopped`, command OFF); an expired water reading as low water. No new state was
   introduced; `controller.methane_stale` / `water_stale` say which case it is.
4. **Freshness is measured from the sampling (or decision) time of the content**, not from its delivery, for readings
   and for commands.
5. **Interlock timeout 25 s**: S06 gives one methane-input timeout; I applied it to the interlock's methane input as
   well (`interlock_timeout_s`, a separate setting).
6. **Ventilation rating = its nominal flow.** "Explicit maximum rating" was needed for the saturation rule; no separate
   number was introduced.
7. **Only one ventilation variant has a value** (`baseline`, 0.9 m³/s). Other flows are set with
   `overrides={"ventilation.nominal_flow_m3_s": …}`. I did not invent a second variant or a search range; ventilation
   is therefore not varied by `random_architecture` or `DesignEnv`. See §12.
8. **Search ranges** exist only for the five thresholds that had them in the earlier study; timeouts and hysteresis are
   settable without a range (`design_space(ranges=…)` accepts yours).
9. **Pump discharge over a step** is the mean of the head curve at the step's two ends (the speed itself is exact).
10. **A fault active at tick `T`** acts on the physics step starting at `T`.
11. **Fault seeds are derived from the execution seed**; the seed of a campaign you pass is recorded, not used.
    `fault_seed=` pins the fault realisation. For the legacy profile this means stochastic faults draw differently
    from before 10 November; deterministic ones are unaffected.
12. **Fault tags.** Sensors do not inherit tags from the water level (otherwise a tag circulates for ever through
    controller, pump and sump); methane sensors do inherit the tag of a ventilation fault acting in that step.
13. **`FaultActivation`** has `intervals` in addition to the specified fields; `activated_s` is the first activation and
    `deactivated_s` the last deactivation.
14. **Messages out of order**: the last delivered message wins, with its own sampling time.
15. **Gymnasium**: an invalid action raises by default (as recommended); `check_env` therefore passes with
    `invalid_action="penalty"` or with ranges that make every action valid (both tested). Categorical decisions are
    observed as option index.
16. **`simulate(seed=0)` by default**; a seed is always recorded.
17. **Viewers** were not moved to the new model; they run the legacy physics through the common core and say so.
18. **SEAMS study package** runs the legacy physics by default; record version `seams-record-2026-11-10`
    (adds `physics`, `run_id`). P1–P5 are unchanged; they read `pump.hydraulic_active` as "operating" and the
    background inflow as "inflow", as before.
19. **Stored reference executions** are compared exactly for the legacy profile (showing the reorganisation changed
    nothing) and with a 1e-9 tolerance for the new version. They are a working aid, not a statement that results are final.
20. **`source_sha` is `None`** for a package installed from a wheel.
21. **`dt` must not exceed the controller period** (the only bound enforced on the step).
22. **Not implemented by decision:** `ControlEnv`, redundancy variants, multi-volume gas model, automatic ventilation control.

## 12. Points that need your scientific decision

Nothing here was decided by me, and none of it blocks using the software.

1. **The October requirements and the approved fail-safe policies pull in opposite directions.** P2b (unchanged,
   D17/D18) holds every fault-injection execution to the same dewatering obligations as a fault-free one. S06 makes
   the controller and the pump give up dewatering when methane information or commands are missing. Under the new
   model the study's qualification campaign (seeds 1, 2; `docs/verification/study_campaign_by_profile_2026-11-10.json`)
   therefore reports, for the default design, P2 violated in 17 of 24 fault executions (legacy physics: 2 of 24),
   mostly `P2b_response` under link loss, link delay and sensor dropout; and `not_qualified` also with the interlock
   (legacy physics: `qualified`). I changed neither the requirements nor the policies. Which side gives way (service
   obligations conditional on trusted information, a different default policy, or accepting the result as the finding)
   is yours to decide.
2. **Fault-free behaviour of the default architecture**: motor energized at ≥ 1.0 % in 4 of 400 nominal executions and
   12 of 400 under high methane; 0 of 400 with the precise methane sensor (§9). Same question as before the change
   (audit J.2.1), now with the new source law. Also: one of the two campaign seeds violates the water-accumulation
   bound in a fault-free execution (surges; 10 of 400 executions pass 3.0 m).
3. **A second ventilation variant** needs a value (or a search range) from you, if ventilation is to be a design choice.
4. **Interlock timeout**: confirm 25 s or give another value.
5. **Licence** (S11).
6. **Whether the study and the viewers move to the new model.** Doing so produces new results under a new record
   version; the old ones remain archival.
7. **Repository structure**: `SEAMS2027` versus `main`, and pushing. Untouched, as you asked.

## 13. Remaining limitations

`docs/LIMITATIONS.md` lists them in full. In short: illustrative parameters, no empirical validation, no regulatory
claim; one well-mixed volume; exogenous methane source with a chosen law; surrogate pump; white-noise sensors without
response time; electrical state on the physics grid; no redundancy variants; tested on one platform and one Python
version; hosted CI not run; FIBlock not on PyPI (a reminder you asked for: publishing `fiblock` is still open).
