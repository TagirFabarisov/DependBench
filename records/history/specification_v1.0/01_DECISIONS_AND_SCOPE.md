# 01 — Scientific decision register, scope and provisional defaults

## Decision labels and approval gate

- **[AGREED DIRECTION]**: established in research discussion (e.g. independent benchmark, ventilation component, single well-mixed volume, no external solver, native FIBlock, optional adapters).
- **[PROPOSED FOR APPROVAL]**: this package makes a *specific* proposed choice to eliminate coder discretion. The user/researcher must approve these as a set or edit individual entries before Claude changes the physical model. Do **not** interpret this draft file alone as that approval.
- **[ILLUSTRATIVE PARAMETER]**: not field-calibrated or measured; must be reported as illustrative in public docs and provenance even after approved.
- **[ENGINEERING]**: may implement without scientific approval if public behavior and tests are respected.
- **[FUTURE]**: excluded from v1; no speculative scaffolding beyond simple extension points.

**Approval mechanism:** after reviewing this file, the researcher can approve a revision as `SCIENTIFIC_DECISIONS_APPROVED: version X` in the Claude conversation or record it in a separate signed-off `APPROVAL.md` (do not let the coder self-approve). Until then, work on M0/M1 and other nonblocking interface/test infrastructure; do not change affected physical dynamics. Any later scientific change increments the decision version and model version.

## S01 — Methane physics [AGREED DIRECTION]

- Use one well-mixed, constant-volume station; methane input and ventilation airflow explicitly modeled in m³ and m³/s. Concentration exposed publicly in **percent by volume**; internally use dimensionless fraction.
- Gas conservation with clean inlet and constant chamber volume as in `03`: `V dc/dt = q - (Q + q)c`. No dependence of source generation on pump or water level unless future evidence warrants it. This is **model form**, not validated mine parameters.
- Treat 1.0% as the benchmark's *chosen* electrical-safety threshold, separate from claims of actual legal compliance. Optional 1.5%/2.0% observation thresholds are informative, not automatic new P1–P5 requirements.

## S02 — Gas baseline quantities [PROPOSED FOR APPROVAL; ILLUSTRATIVE PARAMETERS]

To preserve the previously modeled **burst-free** steady concentration and nominal ventilation time constant while exposing units, propose the consistent initial profile:

| Field | Proposed default | Basis/status |
|---|---:|---|
| `station_volume_m3` | `300.0` | Illustrative volume; **not** tied to a specific mine |
| `ventilation_nominal_m3_s` | `0.900` | `Q/V = 0.003 s⁻¹` from legacy equivalent |
| `methane_background_m3_s` | `0.0045` | `q/V = 0.000015 s⁻¹` corresponds to legacy `0.0015 %/s`; the consistent equation yields c_ss = 0.0045/(0.9045) ≈ 0.4975% |
| `methane_initial_mean_pct` | `0.5` | Legacy illustrative mean |
| `methane_initial_std_pct` | `0.1` | Legacy illustrative standard deviation; sample with physically valid bounds |
| `horizon_s` | `7200.0` | Existing benchmark horizon |
| `physics_dt_s` | `1.0` | Existing reference time grid |

These are numerical continuity values, **not empirical validation**. No defaults should be chosen to make individual architectures qualify. If literature/experimental values are obtained later, introduce a clearly named calibrated profile, not a silent change to the illustrative profile.

## S03 — Stochastic methane releases [PROPOSED FOR APPROVAL]

- Burst = **temporary elevated methane inflow**, not an instantaneous concentration jump. Each event has start time, duration, methane-volume integral and derived average `q_extra` (m³/s).
- Independent events **add** while overlapping; no restarting or rescaling the remaining volume of earlier events.
- Use a continuous-time Poisson onset process (event times in seconds, seeded independently of the physics time grid); supports nominal rate `1/2400 s⁻¹`, demanding `1/900 s⁻¹` as legacy illustrative profiles.
- Propose 120 s duration as an explicitly illustrative profile value; allow other values in `Conditions` and deterministic event schedules.
- For v1 stochastic magnitude, propose a **capped exponential** *total methane volume* with `scale = V × 0.005 = 1.5 m³` and **cap = 4.5 m³**, following `min(Exp(scale), cap)`. This cap is a *design proposal*, not a cited physical maximum. It changes historical output distributions, so the benchmark must preserve a separate `legacy_2026` profile for reproducibility. Do not claim the capped distribution matches measured mine statistics.
- Source profile and seed are recorded; provide deterministic testing with a user-specified list of source events independent of the random generator. The physical and safety consequences are to be reported, not tuned away.

**Rationale:** the user approved the direction of a physically interpretable finite-range release but has not approved the numerical cap or magnitude law. This entry requires explicit sign-off.

## S04 — Ventilation [AGREED DIRECTION + PROPOSED DETAILS]

- Make ventilation a first-class observable/fault-injectable **physical component** that supplies `actual_flow_m3_s` to the methane balance. Retain **single-volume** gas physics; no full airflow network, no CFD.
- Propose: `VentilationType(nominal_flow_m3_s, passive_flow_m3_s, response_time_s)` with `passive_flow_m3_s = 0` for default illustrative model and `response_time_s = 0` for immediate-flow legacy-consistent behavior; when dynamics are enabled, step toward requested flow via an explicitly specified first-order law (`03`).
- Ventilation commands and actual airflow must be distinct signals; target, actual and power/availability states must be available for fault injection where type-compatible.
- Basic/default: constantly requested on. Variant `supervised` (optional automatic response to high methane) **is not in v1**; no invented closed-loop ventilation control.
- Allow independently configured nominal flows as architecture/component variants (e.g. baseline and higher-flow parameter settings), subject to model bounds; their values must be labeled illustrative.

## S05 — Pump physical dynamics [PROPOSED FOR APPROVAL]

- Reject the **legacy full-flow, no-power 15–25 s plateau** as an unverified default. Retain separate command, actual electrical energization, rotation proxy, and hydraulic discharge.
- Proposed lightweight replacement: nonnegative rotor speed fraction `r in [0,1]` follows first-order rise/decay according to electrical state, and flow uses a simple pump/head intersection giving zero discharge below a speed threshold (`04`). This is an engineering surrogate, **not** a calibrated mechanical pump model.
- Preserve legacy rated capacities/power and their variants, but treat rotor time constants, shutoff head, static head and loss coefficient as **illustrative parameters requiring approval**. Proposed parameters are in `04`, with consistency checks and tests.
- Energy is integrated **only from positive electrical input power** while energized; post-disconnection coast-down may deliver declining flow from stored rotation, never an arbitrary full-capacity plateau. Energy accounting must reconcile emitted measurements.
- Preserve a versioned legacy behavior mode for archival comparison; never silently transfer old study results to the new physics profile.

## S06 — Communication loss [PROPOSED FOR APPROVAL]

- Explicitly track age/validity for every sensor input and delivered command.
- Represent `hold_last` (historical behavior) and `fail_safe_on_timeout` (after configurable timeout, inhibit/de-energize) as **separately identified policies**. No reinterpretation of missing/zero/frozen messages.
- Proposed illustrative initial timeouts: methane input `25 s`, water input `30 s`, actuator command `25 s`; timeout event priority and boundary rules in `04`. These are **not sourced industrial thresholds**.
- Default new benchmark profile: `fail_safe_on_timeout` on methane measurement, `hold_last` on water (subject to configurable policy), `fail_safe_on_timeout` at actuator command. A dedicated protective interlock is an independent safety path. Timeout parameters/variant choice must be visible in the architecture and results.
- Safety rule: stale safety-critical methane information must not silently be interpreted as a valid low concentration.

## S07 — Interlock [PROPOSED FOR APPROVAL]

- Optional independent protection channel; own sensor instance, clock, fault-injection points, input-age and output gate; preserve **physical independence from main controller/link** but permit common-cause exposure where specified (shared methane field or external power).
- Default inherit legacy inhibition threshold `0.9%`, release hysteresis `0.2 percentage points` (explicit setting); sensor model configurable independently instead of tied to main methane sensor; use its own sampling period, response delay `0` initially, and a fail-safe behavior on stale input.
- A fault on the interlock sensor, command, or gate must have an observable consequence rather than being blocked by hidden ideal mechanisms.
- No claim of a certified redundant safety instrumented system.

## S08 — Time, stochastic semantics and comparisons [PROPOSED FOR APPROVAL]

- Continue supporting configurable physics `dt` subject to documented stability/accuracy bounds. Specify explicit event priority independent of component construction order.
- Use exact step integration for constant methane flow and emission over the step (or split step at source/ventilation events), and physically time-scaled inflow persistence; numerical results must be tested at `dt/2, dt, 2dt` (`03`, `04`, `09`).
- FIBlock `FailureProbability` uses a documented **fixed injection clock** of nominal period `physics_dt_s`; for actual physical-time hazard, prefer FIBlock `FailureRate`. Do not poll FIBlock once per incidental scheduler event. Advance at t=0. Fault onsets on off-grid instants are quantized and recorded as such.
- Paired runs share *exogenous* water/methane source histories, even when changed ventilation causes different gas concentrations. Endogenous states are not forced identical.

## S09 — Benchmark versus study scope [AGREED DIRECTION]

- Core: physics, architecture, signals, fault integration, reproducible simulation and descriptive physical metrics.
- Optional benchmark library: documented operating scenarios, fault examples, typed property monitors (including P1–P5) with explicit versions; **never** automatically invoked by `simulate`.
- Study-specific: reward, campaign, qualification, QDE/DSN/SEAMS interpretations and any optimizer. Preserve these in compatibility/study packages; users choose to invoke them. Do **not** rewrite P1–P5 semantics as part of this package without separate researcher approval.

## S10 — Architectural variability [AGREED DIRECTION + PROPOSED SCOPE]

- Preserve current links shared/independent, interlock absent/present, sensor/link/pump variants, thresholds. Add ventilator as an explicit component and permit component-level airflow alternatives. Add timeout-policy variants because they express genuine failure-response differences.
- **Not in v1:** duplicate voting sensors, standby pump, multi-zone atmosphere, fire/CFD, coupling gas emission to water/pump, dynamic ventilation supervisor, additional mine subsystems. No fabricated complexity to help attention-DSE. These may be future extension tasks based on independent research need.

## S11 — License and distribution [PENDING LEGAL/OWNER SIGN-OFF]

- Proposal: Apache-2.0, matching FIBlock-Python; **do not apply a license or publish artifacts before owner approval**. The coder can prepare packaging, LICENSE draft and notices but cannot choose the repository's license unilaterally.
- Source/package version mismatch in FIBlock must be resolved *in its own repository*, following FIBlock's versioning policy; do not silently alter FIBlock's published identity.

## S12 — Publication and evidence interpretation [AGREED DIRECTION]

- A finite campaign qualifies **only its prescribed finite evaluations**, with explicit coverage and unresolved statuses; it never proves universal methane safety or physical validity. Historical results under old physics are invalid as *new-physics* evidence.
- No mandatory QDE object, attention learner or DSN formalism in RiskCPS.
- Regulatory thresholds are **benchmark choices/reference anchors**, not certification. Verify applicability of 30 CFR 75.323 and 75.342 to any publication claim; 1.0% equipment de-energization and the machine-monitor rule at 2.0% are not interchangeable.

## Sign-off checklist

Before authorizing physical modifications or a release, researcher signs off on: gas volume/flow profile; gas burst distribution cap/duration; ventilation component parameters; pump curve/time constants/energy; stale-data policy/timeouts; interlock independence/fault semantics; fixed FIBlock sampling interpretation; legal threshold usage; included variant set; license.

The choices above form a **single proposed, internally coherent package**. Individual edits should be checked for effects on equations, schema, tests, and benchmark documentation before approval.
