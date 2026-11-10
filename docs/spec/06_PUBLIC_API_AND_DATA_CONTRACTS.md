# 06 — Canonical Python API, typed results and provenance

## 6.1 Public package contract

Use a minimal, documented, importable `riskcps` API. The following is the **normative target** (precise Python syntax may adapt to supported versions with a documented compatibility rationale; semantics and outputs may not be weakened):

```python
import riskcps as rc

arch = rc.Architecture(  # immutable, JSON-serializable, validated
    comm_topology="independent",
    methane_interlock="local",
    pump="standard",
    methane_sensor="basic",
    ventilation="baseline",
    methane_stale_policy="fail_safe_on_timeout",
    command_stale_policy="fail_safe_on_timeout",
)
conditions = rc.Conditions(  # environmental, not an architecture
    profile="minepump_v2_illustrative", scenario="nominal", horizon_s=7200.0, physics_dt_s=1.0,
)
points = rc.injection_points(arch)
space = rc.design_space()
result = rc.simulate(architecture=arch, conditions=conditions, faults=None,
                     seed=42, record="minimal")
nominal, faulty = rc.simulate_pair(arch, faults=..., conditions=conditions, seed=42,
                                   record="minimal")
repeated = rc.simulate_many(arch, seeds=[42, 43, 44], conditions=conditions,
                            faults=None, workers=1, record="minimal")
```

`Architecture` must be constructible with zero arguments (documented default) and reject unknown keys or invalid combinations. `Conditions` must default sensibly but not use implicit study qualification campaigns. Use frozen dataclasses or equivalent immutable, explicit constructor; no nested mutable default dictionaries. An `Experiment` descriptor may hold faults/seeds/recording but cannot replace the simple `simulate` convenience.

**Important:** the `Architecture` constructor above is a **proposed usage shape**, not evidence that these names exist today. The final API reference must show actual importable signatures, with all kwargs/units/defaults enumerated. `Faults` accepts genuine FIBlock Campaign or typed point mapping; no paper-specific `FaultScenario` required.

## 6.2 Arguments and validation

| Operation | Contract |
|---|---|
| `design_space()` | JSON-compatible parameter schema with type, options/bounds, defaults, applicability, validity constraints, model version |
| `injection_points(arch)` | point catalogue from **actual architecture wiring**, including unit/type/allowed fault families |
| `simulate(...)` | executes exactly one fresh system run; never runs P1–P5 or computes study reward implicitly |
| `simulate_pair(...)` | exactly two runs with identical exogenous schedule; first nominal, second with supplied faults; pair metadata explains matching |
| `simulate_many(...)` | seed order preserved irrespective of workers; no shared mutable campaign or nondeterministic aggregation; errors identify failed seed |
| `Result.signal(name)` | `(times, values)` NumPy arrays or typed arrays; sorted, deterministic; clearly raises `SignalNotRecorded` rather than returning fabricated zeros |
| `Result.signals(names=None)` | keyed observable map, no private `._signals` required |
| `Result.events(...)` | typed sparse events, optional filters including `fault` |
| `Result.faults` | configured spec, activation records, active and effect flags, affected signals |
| `Result.metrics` | descriptive physical quantities with explicit units, no reward/qualification |
| `Result.provenance` | complete reproducible run identity, code/dependency/model versions and seeds |
| `Result.save(path)` / `Result.load(path)` | safe versioned round-trip, no pickle; checks schema and content integrity |

Return read-only arrays (or defensive copies) to prevent silent mutation of saved evidence. Missing optional signals must be marked unavailable, not inferred from another signal. Signal registry with `name, unit, dtype, source, sampling semantics, physical versus measured` is public; include separate true methane and measured methane names.

## 6.3 Recording modes and performance

- `record="minimal"`: mandatory physical summary accumulators, all fault lifecycle records, seed/provenance and any signals strictly necessary to calculate included metrics. No heavy per-step TraceRecord list unless requested.
- `record="all"`: complete public signal traces at documented time stamps and separate sparse event log; this mode supports legacy visualizations.
- `record=["sump.level_m", "methane.concentration_pct", ...]`: record only named signals while retaining essential metadata and fault records; reject unknown names before run. The implementation may need internal working signals without retaining them; that's acceptable.
- Long traces use column-oriented contiguous arrays or equivalent, not one Python object per scalar unless it is an event. Query a signal without scanning entire unrelated log; cached index or per-column store.
- Recording mode may change memory/time, but not state dynamics or fault activation; prove `minimal`/`all` produce identical endpoint physics and event activation digests.

## 6.4 Result schema (public data)

At least these fields; units and types are normative:

```text
Result
  run_id: str                  # stable digest over model, arch, conditions, seed, faults, code context
  architecture: Mapping       # validated choices + component values + canonical identity
  conditions: Mapping         # complete environment profile including source schedule identity
  times: Mapping              # step, horizon, integration schedule identifier
  signals: signal registry    # requested traces; typed numeric/boolean arrays and timestamps
  events: tuple[Event,...]    # sparse time-ordered domain/command/fault events
  faults: FaultResults        # configured, active/effective, FIBlock log and intervals
  metrics: Mapping            # names, units, values, validity and sampling basis
  provenance: Mapping         # source commit, dirty status, package + FIBlock versions,
                             # physical-model id, RNG schema, experiment id, dataset/source digest
  schema_version: str
```

Minimum default metrics: `water_removed_m3`, `water_incoming_m3`, `pump_electrical_energy_kwh`, `motor_energized_s`, `peak_water_level_m`, `peak_methane_pct`, `methane_time_above_1pct_s`, `ventilation_air_volume_m3`, `methane_emitted_m3`, `methane_exhausted_m3`, `methane_mass_balance_residual_m3`, `water_balance_residual_m3`. Thresholds for extra exposure metrics must be supplied/configurable and indicated in metric key/metadata.

An `Event` has `time_s`, `component`, `kind`, `before`/`after` when meaningful, `caused_by` tags (possibly empty), and stable event ordering key. Input/result enumerations have stable string meanings and schema versions. If `np.nan` is genuinely observed, it is not equal to `undefined` monitor status; serialization must preserve typed missingness.

`save/load`: JSON manifest for metadata and events plus compressed NPZ (or another non-executable, documented format) for arrays; specify a stable directory or archive layout, hashes, format version; round-trip exact numeric/boolean arrays and fault intervals. Avoid pickle and executable data formats for untrusted loads. Loading unsupported newer major schema should fail clearly.

## 6.5 Reproducibility and IDs

- `seed` is an explicit integer or a fully specified seed object; never mix global Python/NumPy random state.
- Derive separate named streams for environmental inflow, methane bursts, initial state, each sensor and each FIBlock injector; collisions documented in audit L7 must be fixed. Stream name hashing must be process-independent.
- Matched runs: same exogenous *inputs* and event times, not necessarily same endogenous methane or water trajectories; save the environment source digest. Designs that change ventilation may legitimately yield different concentration paths.
- `workers=1` versus `workers=N` must yield bit-for-bit identical per-seed results under a fixed supported platform/version, or documented tight numeric equivalence if unavoidable. Preserve result order and errors.
- A `run_id`/digest must include physical model, architecture, conditions, seed, fault campaign specification, and meaningful code version; do not silently reuse a digest for distinct physics or campaigns. Distinguish execution identity from output-file path.

## 6.6 Explicit errors and backward compatibility

Typed public errors: `InvalidArchitecture`, `InvalidConditions`, `UnknownSignal`, `SignalNotRecorded`, `UnknownInjectionPoint`, `UnsupportedFaultAtPoint`, `IncompatibleResultSchema`, `CampaignReuseError` (if non-cloneable), `MissingOptionalDependency`, `SimulationError` with inner context.

Keep `run_station`, `seams.evaluate`, `seams.adapter` as **deprecated compatibility wrappers** for a documented transition period. Make them route through the new core where physical equivalence is intended, or explicitly reject new physical profile if their old semantics cannot be preserved. Never silently reinterpret a historical experiment. Existing Attention-DSE import `riskcps.seams.adapter` should continue importing until coordinate migration; no direct modification of that other repository. Legacy P1–P5 and viewer results must be traceable to explicit profile/protocol versions.

## 6.7 Mandatory API examples and round-trip

1. `res = riskcps.simulate(seed=1)` works in a clean installation without explicit optimizer or study modules.
2. `res.signal("sump.level_m")` and `res.signal("pump.energized")` work in `record="all"`; `SignalNotRecorded` for unrequested columns in `minimal`.
3. Existing FIBlock objects inject through public API; result carries activation and actual-effect data.
4. Pair with same seed and a fault yields identical source-event hash; faults show differing endogenous responses when applicable.
5. `simulate_many(..., workers=1)` equals `workers=4` by seed and output digest, modulo explicitly documented execution metadata like host process ID (which should not affect semantic digest).
6. Save/load preserves trajectories, units, labels and provenance; no Python object pickling required.
