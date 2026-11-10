# Public interface

Everything below is importable from `riskcps`. Tables of names, units and options: [REFERENCE_TABLES.md](REFERENCE_TABLES.md).

## Functions

```python
simulate(architecture=None, conditions=None, faults=None, seed=0, record="minimal", fault_seed=None) -> Result
simulate_pair(architecture=None, faults=None, conditions=None, seed=0, record="minimal", fault_seed=None) -> (Result, Result)
simulate_many(architecture=None, seeds=(), conditions=None, faults=None, workers=1, record="minimal") -> list[Result]
injection_points(architecture=None, profile="minepump_v2_illustrative") -> tuple[PointInfo, ...]
signal_registry(architecture=None, profile=...) -> dict[str, SignalInfo]
design_space(profile=..., ranges=None) -> dict            # JSON-compatible manifest
random_architecture(seed, fixed=None, profile=..., ranges=None) -> Architecture
graph(architecture=None, profile=...) -> dict             # nodes and typed directed edges, read off a built system
generate_exogenous(conditions, seed) -> Exogenous         # the exogenous inputs of an execution, on their own
parameter_table(profile=...) -> list[dict]
```

- `architecture`: an `Architecture`, or a mapping of its choices; `None` = `Architecture()`.
- `conditions`: a `Conditions`, or a mapping of its settings; `None` = `Conditions()`.
- `faults`: `None`, a `fiblock.Campaign`, or `{injection point: FaultInjector or list of them}`. Your objects are copied
  and re-seeded for each execution and are never modified, so a campaign can be reused.
- `seed`: a non-negative integer. It determines the environment (initial state, inflow, surges, methane releases), all
  component noise and, unless `fault_seed` is given, the random streams of the fault injector. No global random state is used.
- `record`: `"minimal"`, `"all"`, or a list of signal names.
- `simulate_pair` runs the nominal execution and the faulty one on the *same* exogenous scenario object.
- `simulate_many` returns results in the order of `seeds` for any `workers`; with `workers > 1` call it under
  `if __name__ == "__main__":` (worker processes import your script). A failure during a run raises `SimulationError`
  with `.seed`.

`Experiment(architecture, conditions, faults, seeds, record).run(workers=1)` holds the same arguments as one object.

## Architecture

Immutable, validated on creation, zero-argument constructible. Fields: `comm_topology`, `methane_interlock`,
`water_sensor`, `methane_sensor`, `interlock_sensor`, `link`, `pump`, `ventilation`, the four `*_stale_policy`,
the thresholds `water_high_m`, `water_low_m`, `methane_inhibit_pct`, `methane_release_pct`, `interlock_inhibit_pct`,
`interlock_hysteresis_pct`, the timeouts `methane_timeout_s`, `water_timeout_s`, `command_timeout_s`,
`interlock_timeout_s`, and `overrides` (component parameters, e.g. `{"pump.tau_down_s": 3.0}`).
`architecture_id` is a digest of the canonical JSON (independent of key order, seed and conditions).
`to_dict()`, `from_dict()`, `replace(...)`, `choices()`, `canonical_json()`.

## Conditions

`profile`, `scenario`, `horizon_s`, `physics_dt_s`, `inflow_mean_m3_s`, `inflow_std_m3_s`,
`methane_release_rate_per_s`, `stochastic_releases`, `release_events` (`(onset_s, duration_s, total_volume_m3)`),
`ventilation_schedule` (`(time_s, requested_flow_m3_s)`), `initial_level_m`, `initial_methane_pct`,
`methane_thresholds_pct`, `overrides` (environmental parameters, e.g. `{"station.volume_m3": 400.0}`).
Environmental quantities are conditions, not architectural choices.

## Result

| Member | Content |
|---|---|
| `run_id` | digest over package version, model profile, architecture, conditions, seed, fault seed and campaign specification |
| `schema_version` | `riskcps-result-1` |
| `architecture`, `conditions`, `times` | what was run, as plain data (choices, resolved component values, environment values, grid) |
| `signal(name)` | `(times, values)` read-only arrays; `SignalNotRecorded` if not recorded, `UnknownSignal` if no such signal |
| `signals(names=None)`, `recorded()`, `registry`, `unit(name)` | the recorded signals and the registry of all signals |
| `events(kind=None, component=None, fault=None)` | time-ordered `Event(time_s, component, kind, before, after, caused_by, order)` |
| `faults` | `FaultResults` (below) |
| `metrics`, `metric_units` | descriptive physical quantities with units |
| `details` | initial state, per-link and per-sensor counts, release events, surges |
| `provenance` | source commit and cleanliness, package / FIBlock / Python / NumPy versions, model profile and its version, digests, seeds, record mode, pair information |
| `digest()` | digest of everything produced (signals, events, metrics, fault evidence); equal digests = same outcome |
| `summary()` | plain data without signals |
| `save(path)`, `Result.load(path)` | a directory with `manifest.json` and `arrays.npz` (compressed, no pickle); schema and integrity digests are checked on load |

Recording modes change what is kept, never what happens (`tests/test_api.py::test_API02_*`):

- `"minimal"`: metrics, fault evidence, provenance and infrequent events (state transitions, energization changes,
  expiries, saturations, surges, release starts). No signals.
- a list of names: those signals, plus the above.
- `"all"`: every signal and every event (each reading, message, command).

## Fault evidence

`result.faults` holds, per injector, a `FaultActivation(name, point, fault_type, configured_event, configured_effect,
scheduled_s, activated_s, deactivated_s, first_modified_s, last_modified_s, modified_count, active_at_end,
observed_effect, intervals, provenance)`.

- **configured**: the injector is in the list; **activated**: FIBlock reported it active; **effective**: it changed,
  suppressed or delayed at least one value. A `Bias(0)` is activated and not effective; a lost message is an effect.
- `flag(name)` → `(times, active)` on the injection clock (`0, dt, …, horizon`); `effect_flag(name)` the same grid with
  "changed something during `[t, t + dt)`"; `effect_times(name)` the exact instants.
- `affected(name)` → components whose values carried the fault's tag, with first times: observed propagation of a tag
  that is passed on conservatively, not a proof of cause.
- `summary()`, `activation(name)`, `names()`, `log` (FIBlock's own records), `campaign_spec`, `configured`.

A fault scheduled between ticks activates on the first tick at or after its time; both times are recorded.
`FailureProbability` is a probability per tick of the injection clock; `FailureRate` is a rate per second.

## Errors

All derive from `RiskCPSError`: `InvalidArchitecture`, `InvalidConditions`, `InvalidFaultConfiguration`, `UnknownSignal`,
`SignalNotRecorded`, `UnknownInjectionPoint`, `UnavailableInjectionPoint`, `UnsupportedFaultAtPoint`,
`IncompatibleResultSchema`, `CampaignReuseError`, `MissingOptionalDependency`, `SimulationError`. Typical messages:

```
InvalidArchitecture: pump='huge' is not one of ['standard', 'large']
InvalidConditions: unknown scenario 'storm'; known scenarios: ['high_demand', 'high_methane', 'low_demand', 'nominal']
UnknownInjectionPoint: unknown injection point 'methane_sensor.readin'. Did you mean 'methane_sensor.reading_pct', ...?
UnavailableInjectionPoint: injection point 'interlock.gate' does not exist in this architecture (...)
UnsupportedFaultAtPoint: fault Bias cannot be injected at point 'water_link.message' (value kind: message): Bias does
    not apply to a message. Supported fault types at this point: PacketLoss, Delay, Freeze. A message is not a number;
    to alter the transmitted value use the payload point(s) ['water_link.payload_m'].
SignalNotRecorded: signal 'pump.energized' was not recorded in this execution (record='minimal'); run with record='all' or ...
MissingOptionalDependency: riskcps.adapters.gym needs the optional package Gymnasium: pip install riskcps[gym]
```

## Reproducibility

Same arguments, same result, in any process and for any number of workers (compare `Result.digest()`). Random streams
are named and hashed with SHA-256: `riskcps.environment.*`, `riskcps.component.*`, and a derived root seed for FIBlock,
so no two independent streams can coincide. Executions with the same conditions and seed share
`provenance["exogenous_scenario_id"]` and `provenance["source_event_digest"]` whatever the architecture or the faults;
endogenous quantities (water level, methane concentration, readings, motor state) differ when the design or a fault
makes them differ.

## Evaluation is yours

A `Result` contains no evaluation: no requirement outcome, no objective value, no verdict. Requirements (for example
in signal temporal logic), statistics over many executions, objectives and decisions are written by the user on the
returned signals, events and metrics. `examples/07_user_defined_evaluation.py` shows the pattern.

## Generic adapters (optional)

- `riskcps.adapters.dse.design_space(...)` and
  `riskcps.adapters.dse.evaluate(decisions, conditions, seeds, faults, record, workers) -> Observation`: validates the
  decisions, runs the executions, returns plain data (`to_dict()`): design, conditions, per-run identities, metrics
  with units and fault summaries, the graph of the built architecture, fault provenance, versions, and the cost in
  executions. `faults` may also be FIBlock's plain-data campaign specification. `Observation.results` holds the
  `Result` objects for your own evaluation.
- `riskcps.adapters.gym.DesignEnv(objective, conditions, faults, executions_per_step, budget, fixed, ranges, run_seeds,
  invalid_action, invalid_reward, terminate_when, observed_metrics, record)`: one action selects an architecture, one
  step runs its executions; the reward is the value of the `objective(results, info)` **you** supply. Needs Gymnasium.

Neither adapter contains an objective, a requirement or a verdict.
