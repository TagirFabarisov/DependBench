# 12 — Glossary, units, canonical schema notes and examples

## 12.1 Domain definitions

| Term | Precise meaning |
|---|---|
| Architecture | Complete selected structural/component/control-policy alternatives; independent of random seed and environmental realization |
| Conditions | Operating assumptions, physical environment, source-event and observation horizon definitions |
| Fault configuration | FIBlock injector(s), target point(s), event and effect specifications selected for a run |
| Scheduled | Event time requested by fault configuration |
| Activated | FIBlock reported injector active, irrespective of whether a value changes |
| Effective | Injector altered/suppressed/delayed at least one real value/delivery at a valid target |
| Trace | Time-stamped physical or observed signal records; may be selectively retained |
| Evidence | Run + provenance + signal/event metadata and optional monitored property result |
| Qualification | **Study-level** claim from prescribed finite experiments and obligations; not an unconditional simulator attribute |
| Exogenous | Water inflow, methane emission/source event schedule and other external inputs independent of the design |
| Endogenous | Water level, methane concentration, delivered readings, motor electrical state, discharge and other state affected by design/faults |
| Matched | The declared exogenous factors are shared under an explicitly stated intervention protocol; equal seed alone is insufficient |
| True concentration | Simulated plant methane percentage, not a possibly noisy/delayed/faulted sensor reading |
| Motor energized | Actual electrical supply to the motor, not command or hydraulic flow |
| Model profile | Named, versioned set of equations, stochastic laws and physical parameters |
| Result schema | Named version of the serialized public output structure, separate from model profile |
| Optional requirement | Post-simulation property evaluator, not part of core physical simulation |
| Gym DesignEnv | One action selects an architecture; one step evaluates a complete design, not runtime motor control |

## 12.2 Unit registry (mandatory)

| Quantity | Internal unit | Public representation |
|---|---|---|
| Time | s | `*_s` |
| Water level | m | `*_m` |
| Water/sump area | m² | `*_m2` |
| Volume | m³ | `*_m3` |
| Water/methane/air flow | m³/s | `*_m3_s` |
| Methane concentration | fraction `0..1` internal | `*_pct` (0..100 numeric percent by volume) |
| Methane concentration rise | fraction/s internal | `pct_per_s` only if a legacy auxiliary field is exposed |
| Rotational speed proxy | dimensionless 0..1 | `speed_fraction` |
| Electrical power | kW or W with explicit conversion | `*_kw` public |
| Electrical energy | kWh | `*_kwh` |
| Fault activation | Boolean | active `true/false` at specified sampling instants |
| Fault effect | sparse modifications or Boolean flags | explicit time/event meaning |
| Probability rate | s⁻¹ | `*_per_s` |
| Per-tick failure probability | dimensionless per specified fixed tick | `*_prob_per_tick` plus tick period |

No field may use `methane=0.9` without specifying whether that means 0.9% or fraction 0.9. Do not reuse `Q` for water flow and ventilation in the same API without qualifiers.

## 12.3 Stable identities, status versions and result compatibility

- Architecture canonical JSON sorted by keys + schema version; never hash Python's randomized object repr.
- `ModelProfile`: `{id, version, equations_version, parameter_values, provenance_status}`.
- `ExperimentProvenance`: `{source_sha, dirty_state, riskcps_version, fiblock_version, python_version, numpy_version, architecture_id, model_profile, conditions_digest, exogenous_scenario_digest, seed, campaign_spec_digest, recording_schema_version}`.
- If model profile changes, old Results stay readable as archival evidence but are not to be numerically compared as though they used the same physics.
- Optional status names exactly `satisfied`, `violated`, `not_exercised`, `pending`, `undefined`; their meanings and null handling are defined in `07`.
- JSON schema must be complete and human-readable; array numeric data in NPZ or similarly safe standardized binary format; integrity digests checked on load.

## 12.4 Example acceptance fixture: methane analytical trajectory

For deterministic no-burst flow `V=300 m³`, `Q=0.9 m³/s`, `q=0.0045 m³/s`, `c(0)=0.0`:

`c(t)=q/(Q+q) * (1-exp(-(Q+q)t/V))`.

At t=600 s, expected concentration percent = `100 * (0.0045/0.9045) * (1-exp(-(0.9045/300)*600))` (evaluate independently in test using high precision or an independent expression). The same result should occur for exact-update substeps of 0.5, 1, 2 s within round-off for this constant-input case.

For a ventilation interruption starting at t=300s, use *same* q and release schedule, but Q=0 during interruption; the concentration trajectory must not be overwritten by the nominal run's methane path.

## 12.5 Example activation semantics fixture

A sensor Bias(0) scheduled at t=100.3s, fixed fault clock 1s:

- configured=True throughout;
- scheduled_s=100.3;
- activated_s=101.0 (given first-tick-at-or-after convention);
- active flag true on ticks from activation through actual FIBlock end (precise duration convention documented);
- `first_modified_s=None`, `modified_count=0` **if** FIBlock correctly records no net change; test this against the actual engine and surface semantic conflicts rather than inventing a tag.

A message-loss fault may have active=True with zero effective message modifications if nothing was sent during activation. For a delivered value fault, first modification time differs from activation if the sensor samples later.

## 12.6 Explicit source boundaries

`report.md` is a code audit at commits indicated in `00`; `PHYSICAL_MODEL_REFERENCES.md` is a technical comparison based on MFIRE manuals, CONTAM TN 1887r1 and a Cornell copy of US regulatory sections. Source claims in these documents are not peer-reviewed validation of the proposed RiskCPS physical parameters; specifically the gas-volume defaults, burst cap, pump head curve and failure policies remain proposed illustrative decisions awaiting user sign-off. Do not silently upgrade them to verified facts because they appear in a formal specification.
