# 03 — Methane, ventilation and stochastic physical environment

## 3.1 Units and boundary

Internal methane concentration `c(t)` is **dimensionless volume fraction**, `0 <= c <= 1`; API-facing `methane.concentration_pct = 100*c`. Ventilated station volume `V` m³, clean-air ventilation inflow `Q(t)` m³/s, methane emission `q(t)` m³/s. Single, uniformly mixed zone; constant volume, pressure, and temperature; no spatial stratification or transport-delay field in v1. Both existing methane sensors observe this common concentration at their distinct sample times with independent sensor noise, failure and response paths. This is a deliberate simplification, **not a claim of spatially accurate methane conditions**.

## 3.2 Conservation equation and integration

For clean incoming air and a methane source whose added gas displaces mixed zone gas, use:

`V dc/dt = q(t)*(1-c) - Q(t)*c = q(t) - (Q(t)+q(t))*c`.

Set `a=(Q+q)/V` (1/s) and `b=q/V` (1/s). Over an interval of duration `h`, if Q and q are constant:

- if `a > 0`: `c_next = b/a + (c_now - b/a)*exp(-a*h)`;
- if `a = 0`: `c_next = c_now` (when Q=q=0; avoid division by zero).

This exact constant-input substep preserves `[0,1]` for physically valid Q,q >= 0; test finite precision and mass balance. If source or ventilation input changes inside a step, either split the step at the change or apply a documented sample-and-hold boundary rule; **do not silently spread an event into the wrong interval**. No Euler stability-induced accuracy drift by default. Optional legacy Euler must be separate and versioned for archival comparability.

Cumulative methane accounting integrates emitted `q`, methane content `V*c`, and exhausted methane `(Q+q)*c`. A precise balance must use the analytic integrated exhaust term over each constant-input substep, not just `flow_end*dt`. Required invariant:

`V*c(t1) - V*c(t0) = emitted_m3 - exhausted_m3` within numerical tolerance.

`Q` is fresh-air airflow; if an implementer uses a different convention (e.g. gross exhaust airflow) it must be labeled and conserved consistently. Avoid mixing CONTAM mass-fraction units with MFIRE volumetric concentrations without conversion.

## 3.3 Baseline scenario / proposed numeric profile

Read `01:S02` before implementation. Proposed **illustrative** profile: V=300 m³; nominal Q=0.9 m³/s; background methane q=0.0045 m³/s; `c_init` drawn from a valid physical distribution with specified mean and spread around 0.5%. These represent roughly 10.8 air changes/hour and ≈0.4975% burst-free equilibrium by the full equation; they are **not measured mine parameters**.

Keep four named legacy operating scenarios as compatibility examples. Their exact existing inflow distribution and methane burst rates are to be mapped into versioned `Conditions` by the implementer; no silent changes to scenario names or semantics. New benchmark profiles must record their own name, version and full parameter values. The reference report (`PHYSICAL_MODEL_REFERENCES.md`) explains why the form is justified but the numeric profile is not empirically validated.

`initial_c` must never be negative or >1. Proposed approach: sample the existing Gaussian distribution by **resampling out-of-range values with a bounded retry and deterministic fallback/error policy**, not silent clipping; record actual initial value. Since sampling is from a separate named RNG, seed-matched runs share it. If user passes an exact initial concentration, validate it and do not resample.

## 3.4 Methane source events

A **release event** has immutable `{event_id, onset_s, duration_s, total_volume_m3, rate_m3_s}`; rate = volume/duration for a rectangular release (`duration>0`). Deterministic event lists must be accepted as-is after validation. Stochastic release arrivals are simulated as a Poisson process in continuous physical time, with exponential interarrival intervals; event magnitudes use the explicit *proposed* capped-volume law in `01:S03` after approval. Stochastic source events are **sampled once for the exogenous scenario**, independently of design and fault path; they are held fixed for paired comparisons.

Each active release contributes its own `rate_m3_s` during `[onset, onset+duration)`. If events overlap, rates **sum**. Arrival of another event MUST NOT redistribute or extend a prior event. Onsets, ends and volumes are retained in result provenance/trace. Provide a diagnostic deterministic test for a 1.0-unit release at t=0, 120 s and a 0.1-unit release at t=60, 120 s; first release still ends at t=120, second at t=180.

Never use an unbounded exponential without explicit declaration, and never assert the proposed cap is geological reality. If the owner rejects `01:S03`, retain the stochastic source as a blocked numerical decision while developing the deterministic event API.

## 3.5 Ventilation component

`Ventilation` has explicit requested airflow `Q_cmd`, actual airflow `Q_actual`, availability state, timestamp and faultable boundary. The simplest v1 model is a source of airflow, not a full mine-airway pressure network. In the proposed profile, `Q_actual=Q_cmd` immediately if available (response time 0). If time response `tau>0` is configured, use `dQ/dt=(Q_target-Q)/tau` and its exact constant-target step solution; `Q_target` may include configurable passive airflow when powered off. Enforce nonnegative flows, explicit maximum ratings and units. Do not produce negative ventilation rates from value faults without a declared reject/clip/error rule; recommended rule is validation error for invalid configuration and **recorded physical saturation** for runtime faults, with raw and saturated values separately available.

Provide at least `ventilation.request_m3_s`, `ventilation.actual_m3_s`, `ventilation.available`/`powered` as distinct observable signals. Fault effects may act on request, actuation, or effective flow according to point types. A FIBlock fault on ventilation that changes actual Q should alter methane concentration evolution, while nominal/faulty exogenous methane **release schedule** remains identical.

Do not invent a methane-triggered ventilation feedback controller in v1. If an operator wishes to test ventilation intervention, allow a deterministic external schedule via `Conditions` or an optional predefined command schedule, recorded as an external input, not hidden safety logic.

## 3.6 Water inflow time semantics

From audit D2: current AR(1) persistence `rho=0.99` per physics step changes 60-s autocorrelation with dt. Define a physical correlation time `tau_inflow_s = -1 / ln(0.99)` for historical dt=1 s (≈99.5 s). At step h, set `rho(h)=exp(-h/tau)` and choose innovation variance so stationary inflow variance is invariant with h: `sigma_innov(h) = sigma_stationary*sqrt(1-rho(h)^2)` if stationary sigma is the supplied parameter. Existing initial and surge processes must be documented, with event rates in s⁻¹ and reproducibility across physical grids considered; exact path identity is only guaranteed for a specified grid unless the source is generated as a continuous-time exogenous schedule. No timestep-dependent arbitrary surge probability `rate*h >1`: validate or use Poisson event counts.

Audit D3: the public `water.inflow_total_m3_s` or integrated `water.incoming_volume_m3` must include surges. Keep regular inflow and surge events separately available. Mass-balance metrics must use the actual total inflow, not just the background series.

## 3.7 Validation matrix (required tests)

- No methane: Q=q=0 -> constant c. Constant q,Q -> analytic steady state `q/(Q+q)`, exponential approach for at least two dt values.
- Methane conservation for source burst, overlapping sources, ventilation failure and source restart; normalized balance residual reported.
- Halve/double dt under deterministic inputs -> agreement to rounding for piecewise-constant exact substeps; under stochastic sources compare *matched schedules*, not draws with different grid-dependent RNG consumption.
- Airflow failure -> concentration increases relative to matched nominal where background q>0, under same exogenous source and state; no claim all scenarios must violate a threshold.
- At least one numerical example in README specifying V, Q, q, start c and expected c at t=600 s, generated from closed form.
- Sensitivity of safety outcomes under nominal/demanding profiles reported as observed frequencies **with counts and uncertainty**, never as unconditional guarantee.
- Tests fail on unrecorded gas emission, negative concentration or mass-balance residual exceeding specified scale-aware tolerance.

## 3.8 Sources / evidence limits

Reference: NIST CONTAM TN 1887r1, Eq. (6), well-mixed volume balance; MFIRE (1990 Fortran code, 1995 manual) steady dilution/mixing. See `PHYSICAL_MODEL_REFERENCES.md` for source locations and limitations. These references support the **form and limiting assumptions**, not our stochastic parameters, mixing validity for a specific mine or model validation against measured methane data.
