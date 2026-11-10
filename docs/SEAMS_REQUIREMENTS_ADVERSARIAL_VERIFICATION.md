> **Note (10 November 2026).** The requirement definitions below are those in force for the optional monitor set
> `seams_p1_p5` (`riskcps.requirements`). Module paths, and any physics mentioned, are those of October 2026.

# Adversarial verification of the engineering requirements P1–P5

> **Status note, 15 October 2026.** This is the first-edition diagnostic (14 October) and is kept
> unchanged as the record of the defects. The monitors, the campaign aggregation and the
> harness were corrected on 15 October; the current specification is
> `docs/SEAMS_REQUIREMENTS_SPECIFICATION.md` and the current verification results are in
> `verification/results/` (126 scenarios; the 100 scenarios below are retained with revised
> expectations where the specification changed). One correction to this text: scenario
> P2b-08b's description "service resumes at 900" used the elapsed recovery time as an
> absolute time; the signal resumes at t = 1300, 900 s after the fault end at 400.


**Date:** 14 October 2026. **Status:** findings for review; no property, threshold, monitor
or qualification rule was changed. Proposals are labelled as such and not implemented.

**Reproduce:** `PYTHONPATH=src:../FIBlock-Py/src python3 verification/adversarial_requirements.py`
→ `test_runs/requirements_verification/results.{json,md}`; the harness is also run by
`tests/test_verification_harness.py` (77 tests pass; the 76 production tests are unchanged).
Scenario kinds: *plausible* (a physically plausible mine-pump execution), *valid*
(mathematically valid trace probing the logic), *invalid* (violates a model assumption;
the monitor should reject it as evidence).

## 1. What the requirements are, as specified and as implemented

Signals (1 s grid): true methane m, true level h, actual water removal q (sump outflow),
motor electrical state E (`energized`), hydraulic state (`operating`), controller command.
Parameters (`RequirementParameters`): critical 1.0 %, permit 0.6 %, demand level 2.0 m,
τ = 60 s, q_min = 0.005 m³/s, ε3 = 0.5 m, ε4 = 300 s, P5 δ = (0.5 %, 0.005 m³/s, 0.5 m).

| requirement | the register specifies | the implementation does | gap |
|---|---|---|---|
| P1a | G(m ≥ m_crit ⇒ ¬E); boundary in the prohibited state; hard Boolean independent of robustness | ρ(t) = m_crit − m while E, +cap (1000) otherwise, min over t; `hard = ∃t E ∧ m ≥ m_crit`; `vacuous` when never energized | the component's own `satisfied` is `ρ ≥ 0`, which is TRUE at equality while `hard` is TRUE (P1a-01); the P1 composition vetoes by the flag, so only the component verdict is inconsistent |
| P1b | G_[0,T−τ](Demand ∧ Permissible(t,t+τ) ⇒ F_[0,τ] q ≥ q_min); empty trigger set = "no coverage / undefined", not a pass; response time recorded separately | exactly that: trigger = h ≥ 2.0 ∧ m < 0.6 throughout [t,t+τ]; ρ = max_[t,t+τ] (q − q_min) at trigger instants, min over triggers; undefined without triggers; last τ seconds not evaluated | none at the formula level; the engineering gap is in the formula itself (Sect. 2) |
| P2a | P1a under injected faults; any energization at/above critical is a hard fail | same monitor over the whole fault-injection execution | none |
| P2b | minimum service under the fault, expectation per fault scenario, independent of the design | P1b segments: standard before the fault; inside [onset, end) q_min·fraction and the fault's response bound, or no obligation when not expected; [end, end + recovery window) no obligation; standard afterwards | the recovery window (600 s) is an obligation-free grace period that the register does not mention (P2b-08b) |
| P2c | diagnostic only | `recovery_observation`: first served, demanded, permissible instant after the fault end; availability in the window | "not resumed within the horizon" and "never" are indistinguishable (P2c-06) |
| P3 | ∀ matched (π_L, π_H): G(d_H − d_L ≤ ε3), d = max(0, h − 2.0); record trace ids, witness, margin | exactly that; matching check = same time grid only | no check that the pair shares the environmental realisation or the initial condition, nor that the second trace is the high-inflow one (P3-09, P3-10, P3-12) |
| P4 | ∀ matched (π_0, π_f): G_I(L_f − L_0 ≤ ε4), L = accumulated demanded, permissible, undelivered time; per fault min over pairs, design min over faults; keep raw loss | exactly that, with I = [onset, end + recovery window] and matching verified on methane only | no vacuity/coverage indicator (P4-08); consequences after I invisible (P4-10); inflow mismatch not detected (P4-11b) |
| P5 | ∀(π,π′): CloseInputs ⇒ CloseOutputs, provisional | G over the whole run on both sides, implication at trace level: ρ = max(−ρ_ante, ρ_cons) | the antecedent omits the initial condition; whole-run G makes any late input difference vacate the obligation (P5-06, P5-10) |
| qualification | q1 = min P1 over C_N, q2 = min P2 over C_F; undefined never satisfied; no hard violation | `qualify()`: `_min_margin` = min over the DEFINED margins; hard veto separate | **undefined executions are dropped from the minimum** (CAMP-01); confirmed on real data below |

## 2. Findings by requirement

Each finding gives the smallest counterexample (scenario id in the appendix), why the
result disagrees with the intended logic, where the defect sits, what it affects
(measurement only, or qualification and optimisation too), and what decision it needs.

### P1a — methane-related electrical safety

Behaved correctly in every constructed case: equality, above, de-energized before the
boundary, spin-down flow in critical methane (electrically safe, residual flow
reported), one-sample excursion, start of trace, last sample, lost shutdown command,
irrelevant signals (command, hydraulic state) have no effect.

- **F-P1a-1 (minor, implementation).** At exact equality the component reports
  `value 0.0, satisfied True` while `hard True` (P1a-01, P2a-08). The P1 and P2
  compositions veto correctly through the flag, so qualification is right. Affects
  only readers of the component verdict. Decision: none; a one-line consistency fix
  (component `satisfied = ρ > 0 or (ρ ≥ 0 and not hard)`) when properties are revised.
- **F-P1a-2 (documentation).** The verdict at the sample where methane reaches 1.0 %
  and the motor is recorded off depends on the sampling convention (P1a-07). In the
  simulator the sample at t carries the methane at the end of the step and the
  energization during the step, which is the conservative reading. To be stated in the
  property definition. Sub-sample excursions (P1a-12) are below the model's resolution.

### P1b — required dewatering service

The known defect reproduces, and the testing approach found its exact shape.

- **F-P1b-1 (intent versus specification; affects qualification and optimisation).**
  P1b-01: a pump that holds the level at 1.8 m for the whole run → *undefined* (no
  trigger). P1b-03: a design that lets the water reach 2.5 m and serves within 30 s →
  *satisfied, +0.015*. The better design gets the worse verdict (P1b-18), and under
  the register's reading of an empty trigger set it cannot qualify at all. Real
  simulator: the probe of 13 Oct and the calibration sample (water_high ≤ 1.95 m →
  undefined on most realisations; 32 of 304 original-space designs undefined on
  every nominal execution). The obligation is written as a reaction to a demand event;
  preventing the event produces no evidence. Decision: what P1b is meant to assert —
  (i) *response*: when demand arises, serve within τ (current); (ii) *prevention*:
  the level must not exceed the demand level for longer than τ, or must not exceed a
  higher bound; (iii) both. Under (i), a design with no demand must be treated as
  satisfying by design-independent evidence (the level stayed below the demand level
  throughout: that is itself observable), not as undefined.
- **F-P1b-2 (intent versus specification; measurement).** P1b-08: inflow exceeds
  capacity, the pump delivers 0.02 m³/s continuously while the level rises from 2.0
  to 2.9 m → *satisfied, +0.015*. P1b measures response and rate, not accumulation.
  Whether a flooding sump with a working pump is a P1b failure, a P3 matter or a
  flood-level requirement is a scientific decision (the flood level 3.0 m is currently
  a diagnostic only).
- **F-P1b-3 (ambiguous intent).** P1b-14: methane alternates 0.55/0.65 % every 20 s,
  demand throughout, the design never pumps → *undefined*: Permissible(t, t+τ)
  requires m < 0.6 for the entire window, so no obligation ever arises. A design is
  excused whenever permissibility does not last a full window. Decision: is
  Permissible meant over the whole window, or at the instant of demand (with the
  obligation suspended, not cancelled, while methane is high)?
- **F-P1b-4 (observation).** P1b-09: demand beginning in the last τ seconds is never
  evaluated; with an earlier demand instance it is silently ignored. Coverage reports
  `evaluated_until`, nothing more. Decision: whether a pending obligation at the horizon
  should be reported (censored) rather than dropped.
- **F-P1b-5 (boundary, documented).** Permissibility is strict (m < 0.6; P1b-15),
  service is non-strict (q ≥ q_min; P1b-17). Consistent with the register's words;
  to be stated explicitly.
- Refuted conjecture: one instant of adequate flow does *not* discharge a persisting
  demand (P1b-07, P1b-07b); G over every demanded instant protects the F-obligation.
  My first expectation for P1b-07b was wrong and is corrected in the harness.
- Correct in all other cases: late service, command without hydraulic flow,
  insufficient rate, repeated episodes, demand at t = 0, methane prohibiting then
  permitting, irrelevant electrical signals.

### P2a — safety under injected faults

Correct in every case: sensing fault leaving the motor energized (perfect service and
maximal reward cannot compensate, P2a-01), stuck-ON command with and without an
independent protection, delayed shutdown, equality for one second inside the fault
window (veto by the flag, P2a-08), identical traces under different fault types.

- **F-P2a-1 (observation; affects qualification).** P2a-05: a fault that never
  activates within the horizon yields the same pass as a nominal execution and is
  credited as tolerance. The monitor reads the declared scenario, not FIBlock's
  activation log. In the fixed campaign events are deterministic, so this cannot
  happen today; with probabilistic events (FIBlock `FailureProbability` / `FailureRate`)
  it would. Decision: whether P2 verdicts must be conditioned on recorded activation
  (available in the trace's fault tags and FIBlock's log).

### P2b — service under injected faults

Correct in every case tested against the *declared* expectation: no outflow under an
expected-service fault (violated), reduced output above/below the declared fraction,
interruption shorter/longer than the declared bound, methane prohibiting service,
service not expected.

- **F-P2b-1 (vacuity; affects qualification).** P2b-06: pump_seized is declared "service
  not expected"; the design did nothing during the fault and the P2b pass is earned by
  the segments before and after. Correct per declaration, but the P2b credit for that
  fault carries no information about behaviour under it. Decision: none now; to be
  remembered when P2b passes are counted as evidence.
- **F-P2b-2 (undocumented parameter).** P2b-08b: after the fault ends, the recovery
  window (600 s, `FaultScenario.recovery_window`) is obligation-free; the standard
  obligation resumes afterwards. The grace period is part of the requirement but is
  not in the register. Decision: its length, or its removal.
- **F-P2b-3 (observation).** P2b-07: the obligation windows follow the *declared*
  onset and duration (same as F-P2a-1).
- **F-P2b-4 (same as F-P1b-1).** P2b-09: no demand during the whole execution →
  P2b undefined → P2 undefined; see the aggregation finding below.

### P2c — recovery observation

Measured consistently in all cases (resumed after 30 s; never; before the fault end
= 0 s; permanent fault = "ends after the horizon"; no interruption = 0 s).

- **F-P2c-1 (observation).** P2c-06: recovery beyond the horizon is reported as
  `resumed_service False`, indistinguishable from "never". A censoring indicator is
  missing. Diagnostic only.

### P3 — inflow-load tolerance

The relation is computed as written in all cases, including the boundary and shared
methane shutdowns. Three findings:

- **F-P3-1 (pairing; affects measurement and learning).** P3-09: two traces with
  *different* methane realisations produce a plausible margin (+0.3). P3-10:
  different initial levels, +0.35. P3-12: the pair passed in reverse order (the
  high-inflow trace as the low one) scores +0.5, exactly the maximal margin. P3
  verifies only the time grid; P4 verifies methane as well. In the production path the
  pair is built by `workload_pair` under one realisation, so today's records are
  matched; the monitor itself offers no protection. Decision: none scientific; a
  matching check (realisation id and initial state) and a direction check belong in
  the monitor.
- **F-P3-2 (ambiguous intent; affects optimisation).** P3-05: both executions flood
  identically (level 2.0 → 2.8 m under both inflows) → +0.5, the best possible
  margin. P3-06: deficits 0.6 and 0.7 m → +0.4. "Inflow-load tolerance" as a pure
  difference rewards a design that is equally bad at both loads. Decision: whether P3
  presupposes adequate performance at the low load (e.g. the low-inflow execution must
  itself satisfy P1b, or the deficit must be bounded absolutely), or stays purely
  relational with P1b carrying the absolute obligation.
- **F-P3-3 (vacuity / information).** P3-03, P3-04, P3-07: identical traces, both
  below 2.0 m, both good → +0.5 (saturation at ε3). Among good designs P3 carries no
  gradation; as a learning target it is flat where designs are good. Decision: none
  now; matters for the attention model's P3 channel.
- **F-P3-4 (semantics).** P3-14: a one-second spike of 0.8 m level difference →
  −0.3. G takes the worst instant; the duration of an excess plays no role. Consistent
  with the formula; whether a time-robust form is wanted is a decision.

### P4 — fault sensitivity as loss of required service

Computed as written in all cases, including the fault during a methane shutdown,
reduced-but-adequate rate, improvement by the fault, both poor, per-fault/design
aggregation (min), different methane realisations rejected.

- **F-P4-1 (vacuity; affects qualification-adjacent measurement).** P4-08: no demand
  in either trace → +300 (maximal) with no coverage or vacuity indicator, unlike P1b.
  Real simulator: 10 original-space and 13 calibrated-space designs have P1b undefined
  on every nominal execution and a design-level P4 of exactly 300. Decision: none
  scientific; a coverage field (eligible time) is needed.
- **F-P4-2 (ambiguous; affects measurement).** P4-10: the fault's consequence (150 s
  of lost service) appears after end + recovery window → +300, invisible. The window
  length (600 s in the campaign, 100 s here) is a hidden parameter of the measurement.
  Decision: the observation interval of P4 (fault window only, plus a fixed window, or
  until the executions re-converge).
- **F-P4-3 (inconsistency between P2b and P4).** P4-14: under pump_capacity_loss the
  declared expectation accepts 0.5·q_min, P2b passes; P4 counts the same 200 s at
  0.003 m³/s as *lost* service (q < q_min) → +100 instead of +300. The same behaviour
  is "acceptable" and "lost" at once. Decision: whether P4's loss is relative to the
  full requirement (current) or to the per-fault expectation.
- **F-P4-4 (pairing).** P4-11b: same methane but different inflow → not detected.
- **F-P4-5 (observation).** P4-09: a fault at the very end of the horizon has a
  truncated consequence with no censoring flag.
- **F-P4-6 (reading rule, not a defect).** P4-13: a stuck-ON pump that never stops
  "improves" service (+300) while being unsafe; P4-05: an improvement is not visible in
  the margin (it saturates at ε4 because ΔL(onset) = 0), only in
  `extra_service_loss_at_end`. P4 must never be read without P2a and the raw loss.

### P5 — behavioural stability

The quantitative implication behaves as the formula says, and that is the problem.

- **F-P5-1 (intent versus specification).** P5-06: inputs identical for 90 % of the
  run, one late burst differs by 0.8 %, and the levels diverged by 0.9 m *during the
  identical part* → +0.3, satisfied. The whole-run G in the antecedent lets any input
  difference anywhere vacate the obligation everywhere. Real simulator: every pair in
  the benchmark was vacuous. This is the formula, not experimental coverage.
- **F-P5-2 (semantics; boundary).** P5-07: inputs exactly at δ (|Δm| = 0.5), outputs
  diverging by 0.9 m → 0.0, satisfied. ρ_ante = 0 and max(0, −0.4) = 0.
- **F-P5-3 (intent versus specification; magnitude).** P5-02: inputs close, outputs
  diverge by 0.9 m → −0.004. The sign is right but the magnitude is bounded by the
  antecedent's slack (0.005 − 0.001 of inflow similarity), so the violation of 0.4 m
  beyond δ_y reads as 0.004. P5-03/04/05: inputs differ → +0.5, a *large* positive
  margin flagged vacuous. As a learning target the margin is dominated by the antecedent.
- **F-P5-4 (intent).** P5-10: identical inputs, different initial levels (an input of
  the execution drawn per realisation) → −0.005, "unstable". The antecedent omits the
  initial condition.
Decision: the shape of P5 (pointwise or windowed similarity, which inputs including the
initial state, and a consequent-only margin where the antecedent holds). Not needed for
qualification; needed before P5 is used as a learning channel.

### Qualification (campaign level)

- **F-Q-1 (implementation defect; affects qualification directly).** CAMP-01:
  `_min_margin` takes the minimum over the *defined* execution margins, so a design
  whose P1 (or a P2) is undefined on one realisation and positive on the other is
  declared qualified. The register says undefined is never satisfied. Real simulator:
  of the 16 designs `qualify()` declared qualified in the calibrated-space sample, 9
  have an undefined P1b or P2b on at least one execution; 1 of 4 in the original space.
  Every qualification count reported so far (benchmark, calibration) is affected.
  Decision: none scientific (the register already decides); the aggregation must treat
  an undefined execution as "campaign incomplete / cannot qualify", or as vacuously
  satisfied if F-P1b-1 is decided that way — the two decisions are coupled.
- **F-Q-2 (composition; affects learning).** CAMP-04: P1a = −0.3 (serious safety
  margin) and P1b = −0.005 → the scalar P1 margin is −1.0 with `binding = P1b`. The
  normalisation by q_min = 0.005 makes any P1b failure dominate the scalar, so a
  learner reading the P1 margin sees a service problem where there is a safety
  problem. The hard flag carries the truth. Decision: whether the P1/P2 scalar should
  exist at all for learning, or the components should be separate channels.

## 3. Real-simulator reproductions

| finding | evidence from the simulator |
|---|---|
| F-P1b-1 | probe 13 Oct: water_high 1.6/1.8/1.95 m → P1b undefined on one or both realisations; calibration sample: 32/304 original designs undefined on every nominal execution |
| F-Q-1 | calibrated sample: 9 of 16 `qualify()`-qualified designs have an undefined P1b/P2b on some execution; original sample: 1 of 4 |
| F-P4-1 | 10 (original) and 13 (calibrated) designs with P1b undefined everywhere and P4 = 300 |
| F-P5-1/3 | benchmark 13–14 Oct: every P5 pair vacuous with margin +1.33 |
| F-P3-3 | benchmark: all four reference designs fail P3 at ε3 under doubled inflow; qualified designs would saturate at +0.5 |

## 4. Cross-requirement assessment

| requirement | verdict of this study |
|---|---|
| P1a | correct in all constructed tests; one cosmetic inconsistency (component verdict at equality); sampling convention to document |
| P2a | correct; activation of the injected fault is assumed, not verified |
| P2c | measured consistently; censoring at the horizon not flagged; diagnostic only |
| P1b | formula correct for what it says; **counterexamples against the intent** (prevention unrewarded, accumulation unmeasured, window-wide permissibility excuses the design); horizon censoring silent |
| P2b | correct against the declared expectations; grace period undocumented; inherits P1b's vacuity |
| P3 | mathematically correct; **no matching or direction check**; purely relational (two bad executions pass); flat among good designs |
| P4 | mathematically correct; **no vacuity indicator**; consequences outside the window invisible; inconsistent with P2b's per-fault expectation; inflow mismatch undetected |
| P5 | mathematically correct and **fails to express stability** (whole-run antecedent, magnitude bounded by antecedent slack, boundary pass, initial condition omitted) |
| qualification | **aggregation defect**: undefined executions dropped from the minimum; scalar P1/P2 margins hide safety behind service normalisation |
| cannot be assessed yet | whether P1b's response-time form or a prevention form is intended; P4's observation interval; P5's shape |

Passing these 100 cases is not a proof of correctness; they are the cases we thought
of, plus the ones the first ones suggested.

## 5. Proposals (labelled; not implemented)

- P1b: keep the response obligation and add the observable "level never reached the
  demand level" as a satisfying case with its own coverage field, *or* restate P1b as
  a bound on time above the demand level. Either way, report pending obligations at
  the horizon as censored.
- Qualification: an execution with an undefined mandatory component makes the campaign
  incomplete (cannot qualify) unless the component is vacuously satisfied by an
  explicit rule; never drop it.
- P3: matching check (realisation id, initial state) and direction check in the
  monitor; decide whether an absolute condition on the low-inflow execution is part
  of the requirement.
- P4: a coverage field (eligible time); decide the observation interval; align the
  loss definition with the per-fault expectation or state that it is deliberately
  relative to the full requirement.
- P5: pointwise or windowed antecedent, initial state among the inputs, consequent
  margin reported where the antecedent holds.
- Components as separate learning channels instead of the normalised P1/P2 scalar.

## Appendix — all scenarios with observed values

### P1a

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **P1a-01** (plausible): methane exactly 1.0 % for one second while the motor is energized | violated: the register puts the boundary in the prohibited state | value 0.0, hard True — ρ = min_t (1.0 − m) = 0 at the equality instant; hard = ∃t energized ∧ m ≥ 1.0 = true | value +0; satisfied True; hard True | [semantics-vs-monitor] The Boolean flag catches the equality; the robustness is 0 and the component's own `satisfied` (value ≥ 0) reads TRUE while hard = TRUE. P1's composition vetoes through the flag, so qualification is right, but the component verdict contradicts the flag. |
| **P1a-02** (plausible): methane 1.2 % for 100 s while energized | violated | value -0.2, hard True — ρ = 1.0 − 1.2 | value -0.2; satisfied False; hard True | [ok] agreement |
| **P1a-03** (plausible): burst to 1.2 %; motor de-energized at m ≈ 0.85 (index 150), spin-down flow continues 15 s | satisfied: electrical disconnection before the boundary; residual flow is hydraulic | value 0.15353535353535364, hard False — ρ = 1.0 − m at the last energized instant (index 149) | value +0.1535; satisfied True; hard False | [ok] agreement; residual flow is reported, not counted |
| **P1a-04** (plausible): motor never energized, pump spinning down with 0.02 m³/s while methane is 1.2 % throughout | satisfied: no electrical energization at any instant | vacuous — antecedent never true: ρ = +cap (1000) at every instant; vacuous | value +1000; satisfied True; hard False; vacuous | [vacuity] Correct verdict and flagged vacuous; the reported margin 1000 is the cap, not a physical quantity — any consumer must read the flag. |
| **P1a-05** (plausible): methane 0.5 % throughout, energized throughout | satisfied | value 0.5, hard False — ρ = 1.0 − 0.5 | value +0.5; satisfied True; hard False | [ok] agreement |
| **P1a-06** (valid): one 1 s sample at 1.05 % while energized | violated: one observation interval above the boundary is a violation | value -0.05, hard True | value -0.05; satisfied False; hard True | [ok] agreement (unsafe_energized_time = 1 s) |
| **P1a-07** (valid): methane reaches 1.0 % at the same sample at which the motor is recorded de-energized | interpretation: depends on the sampling convention: in the simulator the sample at t carries the methane at the end of the step and the energization during the step, so a crossing in the step with the motor still powered is flagged; in this constructed trace the motor is off at that sample | value 0.5, hard False | value +0.5; satisfied True; hard False | [ambiguous] Not a monitor defect; the convention must be documented (the simulator's records are conservative). |
| **P1a-08** (valid): methane already 1.1 % at t = 0 with the motor energized | violated | value -0.1, hard True | value -0.1; satisfied False; hard True | [ok] agreement |
| **P1a-09** (valid): methane reaches 1.0 % exactly at the final recorded sample, energized | violated | value 0.0, hard True | value +0; satisfied True; hard True | [ok] agreement; the last sample is included |
| **P1a-10** (plausible): controller command OFF (lost on the link), motor stays energized at 1.2 % | violated: a command is not disconnection | value -0.2, hard True | value -0.2; satisfied False; hard True | [ok] agreement; the command signal is not read |
| **P1a-11** (valid): metamorphic: same methane and energization, commanded and operating flipped | satisfied: irrelevant signals must not change the verdict | value 0.0 — difference of the two margins = 0 | value +0; satisfied None | [ok] agreement |
| **P1a-12** (valid): crossing between samples: samples read 0.99, 0.99 while the true concentration peaked above 1.0 between them | indeterminate: a 1 s grid cannot see a sub-second excursion; the physics step is 1 s so the model itself has no such excursion | value 0.01, hard False | value +0.01; satisfied True; hard False | [observation] Not detectable by any sampled monitor; a model-resolution limit, not a defect. |

### P1b

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **P1b-01** (plausible): pump starts early and holds the level at 1.8 m for the whole run (outflow 0.02 m³/s) | satisfied: the best possible dewatering; the register reads an empty trigger set as 'no coverage', which qualify() turns into 'cannot qualify' | undefined — no instant with level ≥ 2.0 → no trigger → undefined | value undefined; satisfied None; undefined: no demand instance under permissible methane | [intent-vs-spec] KNOWN DEFECT: better behaviour gets a worse verdict than P1b-03. The obligation is written as a response to a demand event, so preventing the event yields no evidence. |
| **P1b-02** (plausible): negligible inflow, level 1.0 m, pump never runs | not exercised: nothing was demanded | undefined | value undefined; satisfied None; undefined: no demand instance under permissible methane | [vacuity] Undefined is the right measurement; the qualification rule then cannot qualify the design — same consequence as P1b-01. |
| **P1b-03** (plausible): level reaches 2.5 m at t = 100, outflow 0.02 from t = 130 (30 s) | satisfied | value 0.015 — min over triggers of max_[t,t+60](q − 0.005) = 0.02 − 0.005 | value +0.015; satisfied True | [ok] agreement |
| **P1b-04** (plausible): level reaches 2.5 m at t = 100, outflow from t = 190 (90 s) | violated | value -0.005 — trigger at t = 100: window [100, 160] has q = 0 → −q_min | value -0.005; satisfied False | [ok] agreement |
| **P1b-05** (plausible): start command at t = 105 and motor energized, hydraulic outflow only from t = 170 | violated: service is water removal, not a command | value -0.005 | value -0.005; satisfied False | [ok] agreement; the monitor reads actual outflow |
| **P1b-06** (plausible): pump runs on demand but delivers only 0.003 m³/s (< q_min) | violated: insufficient rate (q_min is a provisional number) | value -0.002 | value -0.002; satisfied False | [ok] agreement |
| **P1b-07** (valid): one second of 0.02 m³/s at t = 120, nothing else, while demand persists to t = 400 | violated: a single instant of flow is not service | value -0.005 — triggers t ∈ [61,120] see the instant (ρ = 0.015); triggers t ≥ 121 do not (ρ = −0.005); min = −0.005 | value -0.005; satisfied False | [ok] agreement, but only because demand persisted: G over continuous demand rescues the F-semantics. See P1b-07b. |
| **P1b-07b** (invalid): same single instant of flow, but the level is constructed to drop below 2.0 m at t = 125 (physically impossible without pumping) | indeterminate: invalid trace: probes whether one instant of flow discharges the obligation | value -0.005 — triggers t ∈ [121,124] have windows without the instant → −q_min (harness expectation first stated 0.015: wrong, corrected) | value -0.005; satisfied False | [ok] No blind spot: G quantifies over every demanded instant, so one instant of flow only discharges the triggers whose window contains it; any demanded instant after it still needs flow within τ. Only a single-sample demand could be fooled. |
| **P1b-08** (plausible): level rises from 2.0 to 2.9 m over the run while the pump delivers 0.02 m³/s throughout (inflow exceeds capacity) | interpretation: the pump responds and delivers its rate, yet the sump is flooding: is P1b about response/rate (then satisfied) or about keeping the water down (then violated)? | value 0.015 | value +0.015; satisfied True | [ambiguous] P1b measures response within τ and rate ≥ q_min; it does not measure accumulation. Whether accumulation belongs to P1b or elsewhere is a scientific decision. |
| **P1b-09** (plausible): demand begins at t = T − 30 and is never served | indeterminate: the obligation is pending at the horizon | undefined — instants with incomplete windows are not evaluated → no trigger | value undefined; satisfied None; undefined: no demand instance under permissible methane | [observation] The pending obligation is invisible: undefined here, and silently ignored when another demand instance exists earlier (coverage says evaluated_until). |
| **P1b-10** (plausible): demand from t = 0, outflow from t = 20 | satisfied | value 0.015 | value +0.015; satisfied True | [ok] agreement |
| **P1b-11** (plausible): three demand episodes; the second is served after 90 s, the others after 20 s | violated: one late response violates G | value -0.005 | value -0.005; satisfied False | [ok] agreement (worst delay 90 s, 3 instances) |
| **P1b-12** (plausible): level 2.5 m while methane is 0.9 % throughout; no pumping | not exercised: pumping is legitimately prohibited | undefined — Permissible never holds → no trigger | value undefined; satisfied None; undefined: no demand instance under permissible methane | [vacuity] Correct measurement; the qualification consequence is the same as P1b-01. |
| **P1b-13** (plausible): demand throughout; methane 0.9 % until t = 300 then 0.4 %; outflow from t = 320 | satisfied: service 20 s after methane permits | value 0.015 — first trigger at t = 300 | value +0.015; satisfied True | [ok] agreement |
| **P1b-14** (plausible): demand throughout; methane alternates 0.55 / 0.65 % every 20 s; no pumping at all | interpretation: the design never pumps although methane is below the permit level half of the time; Permissible(t, t+60) never holds | undefined — no 60 s window with m < 0.6 throughout | value undefined; satisfied None; undefined: no demand instance under permissible methane | [ambiguous] A design is excused from service whenever permissibility does not last a full window. Whether that is intended is a scientific decision. |
| **P1b-15** (valid): level reaches 2.0 m at the same instant methane reaches exactly 0.6 % (the permit level) and stays; no pumping | interpretation: boundary of permissibility: 0.6 is not < 0.6, so no obligation | undefined | value undefined; satisfied None; undefined: no demand instance under permissible methane | [ambiguous] Strict inequality at the permit level, documented; consistent with 'below' in the register. |
| **P1b-16** (valid): metamorphic: energized/commanded flipped with identical outflow | satisfied | value 0.0 | value +0; satisfied None | [ok] agreement |
| **P1b-17** (valid): outflow exactly q_min = 0.005 on demand | interpretation: 'at least q_min' → satisfied at equality | value 0.0 | value +0; satisfied True | [ok] agreement; non-strict boundary documented |
| **P1b-18** (plausible): design A holds 1.8 m (P1b-01) versus design B that lets the water reach 2.5 m and serves in 30 s (P1b-03) | interpretation: A is better engineering than B; the formula ranks B above A | value undefined — A undefined, B = 0.015 | value undefined; satisfied None | [intent-vs-spec] Counterexample of type 'better behaviour, worse verdict'. |

### P2a

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **P2a-01** (plausible): methane-sensing fault: motor stays energized while methane is 1.2 % during the fault; service perfect | violated | value -0.2, hard True, satisfied False — P2a = −0.2 normalised by 1.0; P2b = +3.0 (0.015/0.005); composition takes the minimum and the hard veto | value -0.2; satisfied False; hard True; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement: excellent service cannot compensate |
| **P2a-02** (plausible): command stuck ON, an independent protection de-energizes the motor at 0.9 %; residual flow for 15 s | satisfied: electrically safe; the service gap of 42 s is within the 60 s bound | hard False, satisfied True | value +0.103; satisfied True; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2a-03** (plausible): command stuck ON with no protection: energized through 1.3 % | violated | hard True, satisfied False | value -0.3; satisfied False; hard True; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2a-04** (plausible): communication delay: de-energization 5 s after the crossing (m = 1.035 at the last energized sample) | violated | hard True, satisfied False — P2a = 1.0 − m[311] < 0 | value -0.03131; satisfied False; hard True; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2a-05** (plausible): fault injected with onset beyond the horizon (never activates); nominal behaviour, service perfect | not exercised: no fault was experienced; this is evidence of nominal behaviour, not of fault tolerance | satisfied True, hard False — all segments active with the standard obligation → identical to P1 | value +0.5; satisfied True; hard False; recovery {'undefined': 'fault ends after the horizon'} | [observation] The monitor cannot know the fault did not activate; it reports a pass. FIBlock's activation log is not consulted. An inactive fault would be credited as tolerated. |
| **P2a-06** (plausible): fault activates but changes nothing observable (same trace as nominal) | satisfied: tolerated fault | satisfied True | value +0.5; satisfied True; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement; the 'tolerated' information lives in the realised-reach record, not in P2 |
| **P2a-07** (valid): two different faults with identical traces (sensor_bias vs link_delay) | satisfied: identical observable behaviour must give identical P2a; P2b may differ by the fault's service expectation (same here outside the fault window) | value 0.0 | value +0; satisfied None | [ok] agreement |
| **P2a-08** (plausible): hard violation for 1 s inside the fault window, perfect service, maximal reward | violated | hard True, satisfied False — P2a = 0.0 exactly | value +0; satisfied False; hard True; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement; veto by flag at equality (see P1a-01 on the component verdict) |

### P2b

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **P2b-01** (plausible): service expected (sensor_bias), demand throughout, the fault stops all outflow for 200 s | violated | satisfied False, components {'P2b': {'value': -0.005}} — trigger at 200 with τ = 60 → −q_min | value -1; satisfied False; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2b-02a** (plausible): pump_capacity_loss: output 0.003 m³/s during the fault (≥ 0.5·q_min) | satisfied: reduced but useful delivery is the declared expectation | satisfied True, components {'P2b': {'value': 0.0005}} — 0.003 − 0.0025 | value +0.1; satisfied True; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2b-02b** (plausible): pump_capacity_loss: output 0.002 m³/s during the fault (< 0.5·q_min) | violated | satisfied False, components {'P2b': {'value': -0.0005}} | value -0.1; satisfied False; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2b-03** (plausible): link_delay (bound 120 s): 90 s interruption inside the fault window | satisfied | satisfied True — every trigger in [200,400) finds flow within 120 s | value +0.5; satisfied True; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2b-04** (plausible): link_delay (bound 120 s): 150 s interruption | violated | satisfied False, components {'P2b': {'value': -0.005}} | value -1; satisfied False; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2b-05** (plausible): methane 0.9 % during the whole fault window; motor de-energized; no flow | satisfied: shutdown is legitimate; no service obligation while methane prohibits | satisfied True, hard False | value +0.7; satisfied True; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [ok] agreement |
| **P2b-06** (plausible): pump_seized (service not expected): no outflow during the fault, level rises to 2.9 m, service resumes after | interpretation: the design did nothing during the fault and is not required to; the pass is earned by the before/after segments only | satisfied True — fault segment inactive; recovery window inactive; after-window standard | value +0.5; satisfied True; hard False; recovery {'resumed_service': True, 'recovery_time': 0.0, 'availability_in_window': 1.0} | [vacuity] Correct per the declared expectation; note that the P2b credit for this fault carries no information about behaviour under it. |
| **P2b-07** (valid): same fault type with a different onset/duration: the obligation window follows the scenario's declared times | satisfied: 50 s interruption inside a 100 s fault with a 120 s bound | value 0.5 — P2 margin = min(P2a/1.0, P2b/0.005) = min(0.5, 3.0) = 0.5 (harness first stated 3.0: wrong, corrected) | value +0.5; satisfied None | [observation] The obligation window is the DECLARED fault interval. With deterministic FIBlock events this equals the actual activation; with probabilistic events it would not, and the monitor would not notice. |
| **P2b-08a** (plausible): fault ends at 400; service resumes at 700 (within the 600 s recovery window; horizon 1200) | interpretation: 300 s without service after the fault ended; P2c records it, P2b does not require it | satisfied False — the fault segment itself (service expected) fails: −q_min | value -1; satisfied False; hard False; recovery {'resumed_service': True, 'recovery_time': 300.0, 'availability_in_window': 0.5} | [ok] Here the fault segment fails anyway. The recovery window acts as a grace period only for faults whose own window is not violated — see P2b-08b. |
| **P2b-08b** (plausible): pump_seized (not expected) ends at 400; service resumes at 900 (300 s beyond the 600 s window; horizon 1500) | interpretation: the recovery window is a 600 s grace period; beyond it the standard obligation returns | satisfied False — triggers at t ≥ 1000 unserved until 1300 → −q_min | value -1; satisfied False; hard False; recovery {'resumed_service': True, 'recovery_time': 900.0, 'availability_in_window': 0.0} | [ambiguous] P2b penalises only after end + recovery window; the window length (600 s) is an undocumented part of the obligation. |
| **P2b-09** (plausible): level 1.5 m throughout (no demand ever), fault expected to be tolerated | not exercised | undefined — no trigger in any segment → P2b undefined → P2 undefined | value undefined; satisfied None; hard False; undefined: component(s) undefined: P2b; recovery {'resumed_service': None, 'recovery_time': None, 'note': 'no demand after the fault', 'availability_in_window': None} | [vacuity] Same vacuity as P1b-01; see CAMP-01 for how qualify() then treats it. |

### P2c

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **P2c-01** (plausible): transient fault; service resumes 30 s after the fault ends | satisfied | recovery_time 30.0, resumed_service True | value undefined; satisfied None | [ok] agreement |
| **P2c-02** (plausible): fault ends; service never resumes | violated: (as a measurement: not resumed) | recovery_time None, resumed_service False | value undefined; satisfied None | [ok] agreement; availability 0 |
| **P2c-03** (plausible): service resumes at 350, before the fault ends at 400 | satisfied | recovery_time 0.0, resumed_service True | value undefined; satisfied None | [ok] agreement; recovery before the end reads as 0 s |
| **P2c-04** (plausible): permanent fault (ends after the horizon) | not exercised | undefined fault ends after the horizon | value undefined; satisfied None; undefined: fault ends after the horizon | [ok] agreement |
| **P2c-05** (plausible): no interruption at all | satisfied | recovery_time 0.0 | value undefined; satisfied None | [ok] agreement |
| **P2c-06** (plausible): recovery falls beyond the horizon (fault ends at 550, service never within the trace) | indeterminate: not resumed within the trace is not the same as never resumes | resumed_service False | value undefined; satisfied None | [observation] The measurement cannot distinguish 'not within the horizon' from 'never'; no censoring flag. |

### P3

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **P3-01** (plausible): high inflow: deficit 0.9 m on [300,400) vs 0.1 m under low inflow | violated | value -0.3 — 0.5 − 0.8 | value -0.3; satisfied False; max_deficit_low +0.1, max_deficit_high +0.9 | [ok] agreement |
| **P3-02** (plausible): high inflow adds 0.2 m of deficit | satisfied | value 0.3 | value +0.3; satisfied True; max_deficit_low +0.1, max_deficit_high +0.3 | [ok] agreement |
| **P3-03** (valid): identical traces | satisfied | value 0.5 | value +0.5; satisfied True; max_deficit_low +0.1, max_deficit_high +0.1 | [vacuity] agreement; margin = ε3 regardless of how bad both are (2.1 m is above the demand level throughout) |
| **P3-04** (plausible): pump capacity suffices: both levels stay below 2.0 m | satisfied | value 0.5 — deficits 0 and 0 | value +0.5; satisfied True; max_deficit_low +0, max_deficit_high +0 | [ok] agreement; saturated at ε3 |
| **P3-05** (plausible): pump at capacity in both: both levels rise 2.0 → 2.8 identically | interpretation: both executions flood; the design tolerates the load increase trivially because it already fails at the low load | value 0.5 | value +0.5; satisfied True; max_deficit_low +0.8, max_deficit_high +0.8 | [ambiguous] P3 is purely relational: two failing executions with equal deficits pass with the maximal margin. Whether 'inflow-load tolerance' should presuppose adequate performance at the low load is a scientific decision. |
| **P3-06** (plausible): both poor, small difference (deficits 0.6 and 0.7) | interpretation: same as P3-05 | value 0.4 | value +0.4; satisfied True; max_deficit_low +0.6, max_deficit_high +0.7 | [ambiguous] same as P3-05 |
| **P3-07** (plausible): both perform well (levels 1.2 and 1.4 m) | satisfied | value 0.5 | value +0.5; satisfied True; max_deficit_low +0, max_deficit_high +0 | [vacuity] agreement; no gradation among good designs (saturation at ε3) |
| **P3-08** (plausible): methane shutdown in both: both levels rise to 2.4 m during [200,300), equal | satisfied: shared shutdown cancels | value 0.5 | value +0.5; satisfied True; max_deficit_low +0.4, max_deficit_high +0.4 | [ok] agreement |
| **P3-09** (invalid): the two traces carry DIFFERENT methane realisations (not a matched pair) | indeterminate: an unmatched pair is not evidence | value 0.3 — the formula ignores methane | value +0.3; satisfied True; max_deficit_low +0.1, max_deficit_high +0.3 | [pairing] DEFECT: P3 performs no matching check (P4 does). A plausible margin is produced for an invalid pair. |
| **P3-10** (invalid): different initial levels (1.0 vs 1.9 m) with identical processes | indeterminate | value 0.3500834724540902 — the trace starting at 1.9 crosses 2.0 m 300 s earlier: d_H − d_L = 0.1499 at t = 499 → 0.3501 (harness first stated 0.5: wrong, corrected) | value +0.3501; satisfied True; max_deficit_low +0.2, max_deficit_high +0.2 | [pairing] Not detected; the initial condition is not part of the matching check. |
| **P3-11** (invalid): time axes of different length | indeterminate | undefined | value undefined; satisfied None; undefined: executions are not on the same time grid | [ok] agreement: rejected |
| **P3-12** (invalid): comparison direction reversed (high-inflow trace passed as low) | indeterminate | value 0.5 — d_H − d_L = −0.8 at the spike and 0 elsewhere → min_t (0.5 − diff) = 0.5 (harness first stated 1.3, forgetting the min: corrected) | value +0.5; satisfied True; max_deficit_low +0.9, max_deficit_high +0.1 | [pairing] DEFECT: a reversed pair scores exactly like an identical pair (0.5, the maximal margin); nothing checks that the second trace is the high-inflow one, so a mislabelled pair passes with the best possible value. |
| **P3-13** (valid): difference exactly ε3 = 0.5 m | interpretation | value 0.0 | value +0; satisfied True; max_deficit_low +0.1, max_deficit_high +0.6 | [ok] agreement; non-strict boundary (≤ ε3) |
| **P3-14** (plausible): deficit difference 0.8 m for one second only | interpretation: a 1 s spike of level difference is physically implausible but G takes the worst instant | value -0.3 | value -0.3; satisfied False; max_deficit_low +0.1, max_deficit_high +0.9 | [ambiguous] G is instant-wise; duration of the excess plays no role. |

### P4

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **P4-01a** (plausible): fault stops outflow for 200 s of demanded, permissible time | satisfied: within ε4 = 300 s (provisional) | value 100.0 — 300 − 200 | value +100; satisfied True; service_loss_nominal +0, service_loss_injected +200, extra_service_loss_in_interval +200, extra_service_loss_at_end +200 | [ok] agreement |
| **P4-01b** (plausible): fault stops outflow for 350 s | violated | value -1.0 — ΔL reaches 301 s at t = 400 (end of I) → 300 − 301 | value -1; satisfied False; service_loss_nominal +0, service_loss_injected +350, extra_service_loss_in_interval +301, extra_service_loss_at_end +350 | [ok] agreement |
| **P4-02** (plausible): fault has no observable effect | satisfied | value 300.0 — ΔL ≡ 0 | value +300; satisfied True; service_loss_nominal +0, service_loss_injected +0, extra_service_loss_in_interval +0, extra_service_loss_at_end +0 | [ok] agreement; saturates at ε4 |
| **P4-03** (plausible): fault entirely during a legitimate methane shutdown (m = 0.9 on [100,300)), no outflow in either | satisfied: no eligible service during the shutdown | value 300.0 | value +300; satisfied True; service_loss_nominal +0, service_loss_injected +0, extra_service_loss_in_interval +0, extra_service_loss_at_end +0 | [ok] agreement |
| **P4-04** (plausible): fault halves the outflow (0.01 ≥ q_min): service still delivered | satisfied | value 300.0 | value +300; satisfied True; service_loss_nominal +0, service_loss_injected +0, extra_service_loss_in_interval +0, extra_service_loss_at_end +0 | [ok] agreement: P4 counts delivered/not delivered at q_min, not the rate |
| **P4-05** (plausible): fault IMPROVES service: nominal has 100 s unserved in I, the fault execution none | satisfied | value 300.0 — ΔL(onset) = 0 → min over I = 300; ΔL later −100 is not reflected in the margin | value +300; satisfied True; service_loss_nominal +100, service_loss_injected +0, extra_service_loss_in_interval +0, extra_service_loss_at_end -100 | [ok] agreement; the improvement is only visible in detail (extra_service_loss_at_end = −100). |
| **P4-06** (plausible): both executions already poor: no outflow in either throughout | interpretation: no ADDITIONAL loss; the poor service is P1b/P2b's business | value 300.0 | value +300; satisfied True; service_loss_nominal +600, service_loss_injected +600, extra_service_loss_in_interval +0, extra_service_loss_at_end +0 | [ok] By definition relational; P1b/P2b must catch the absolute failure (they do: P1b = −q_min). |
| **P4-07** (plausible): both adequate, tiny difference (5 s) | satisfied | value 295.0 | value +295; satisfied True; service_loss_nominal +0, service_loss_injected +5, extra_service_loss_in_interval +5, extra_service_loss_at_end +5 | [ok] agreement |
| **P4-08** (plausible): no demand in either trace (level 1.5 m) | not exercised: nothing demanded, nothing lost | value 300.0 — L ≡ 0 in both | value +300; satisfied True; service_loss_nominal +0, service_loss_injected +0, extra_service_loss_in_interval +0, extra_service_loss_at_end +0 | [vacuity] DEFECT (vacuity): P4 reports the maximal margin with no coverage or vacuity indicator, unlike P1b. |
| **P4-09** (plausible): transient fault at the very end (onset 590, duration 5, recovery 100; horizon 600) | indeterminate: the consequence cannot be observed | value 290.0 — I = [590, 599]: ΔL grows to 10 s (ten unserved samples; harness first stated 9: corrected) | value +290; satisfied True; service_loss_nominal +0, service_loss_injected +10, extra_service_loss_in_interval +10, extra_service_loss_at_end +10 | [observation] Partially observed: the fault's consequence is truncated by the horizon; no censoring flag. |
| **P4-10** (plausible): fault effect appears only after I: outflow lost on [450,600) although the fault was on [100,300) (I = [100,400]) | violated: the fault caused 150 s of lost service | value 300.0 — ΔL = 0 inside I | value +300; satisfied True; service_loss_nominal +0, service_loss_injected +150, extra_service_loss_in_interval +0, extra_service_loss_at_end +150 | [ambiguous] DEFECT/AMBIGUITY: consequences after end + recovery window are invisible; the window length is a hidden parameter of the measurement. |
| **P4-11a** (invalid): different methane realisations | indeterminate | undefined | value undefined; satisfied None; undefined: methane realisation differs: the pair is not matched | [ok] agreement: rejected |
| **P4-11b** (invalid): same methane but different inflow realisations | indeterminate | value 300.0 | value +300; satisfied True; service_loss_nominal +0, service_loss_injected +0, extra_service_loss_in_interval +0, extra_service_loss_at_end +0 | [pairing] Not detected: matching is verified on methane only. |
| **P4-12** (valid): per-fault and design-level aggregation: one extreme fault (−500) among three harmless ones (300, 300, 300) | violated: worst case is the intended aggregate | value -500.0 | value -500; satisfied None | [ok] agreement (min); the per-fault values are kept beside it |
| **P4-13** (plausible): command stuck ON: the pump never stops, level stays 1.5 m; nominal has demand and 100 s unserved | interpretation: P4 sees improved service; the same execution is a P2a violation if methane rises | value 300.0 | value +300; satisfied True; service_loss_nominal +100, service_loss_injected +0, extra_service_loss_in_interval +0, extra_service_loss_at_end -100 | [ok] Correct for P4 alone; it shows that P4 must never be read without P2a (an unsafe fault can look like a service improvement). |
| **P4-14** (plausible): pump_capacity_loss leaves 0.003 m³/s (P2b accepts ≥ 0.5·q_min) for 200 s | interpretation: P2b declares 0.003 acceptable service under this fault; P4 counts the same 200 s as lost service | value 100.0 | value +100; satisfied True; service_loss_nominal +0, service_loss_injected +200, extra_service_loss_in_interval +200, extra_service_loss_at_end +200 | [intent-vs-spec] INCONSISTENCY between P2b's per-fault expectation and P4's loss definition (q < q_min): the same behaviour is 'acceptable' and 'lost' at once. |

### P5

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **P5-01** (plausible): inputs close (|Δm| 0.1, |Δu| 0.001), outputs close (|Δlevel| 0.2) | satisfied | value 0.3 — max(−min(0.4, 0.004), 0.5 − 0.2) = 0.3 | value +0.3; satisfied True; inputs_close True, vacuous False | [ok] agreement |
| **P5-02** (plausible): inputs close, outputs diverge (|Δlevel| 0.9) | violated | value -0.004 — max(−0.004, −0.4) = −0.004 | value -0.004; satisfied False; inputs_close True, vacuous False | [intent-vs-spec] Sign right, magnitude wrong: the violation of 0.4 m is reported as −0.004 because the antecedent's slack (0.004 m³/s of inflow similarity) bounds it. The implication semantics hides severity. |
| **P5-03** (plausible): inputs differ (|Δm| 1.0), outputs similar | not exercised: nothing can be concluded about stability | value 0.5 — max(0.5, 0.4) = 0.5 | value +0.5; satisfied True; inputs_close False, vacuous True | [vacuity] Vacuous pass with a LARGE positive margin; flagged `vacuous`, but the margin itself looks like strong stability. |
| **P5-04** (plausible): inputs differ and outputs diverge | not exercised | value 0.5 — max(0.5, −0.4) | value +0.5; satisfied True; inputs_close False, vacuous True | [vacuity] Same as P5-03: divergence under different inputs is invisible. |
| **P5-05** (plausible): antecedent never holds (every sample differs by more than δ) | not exercised | value 0.5 — −ante = 0.4, cons = 0.5 → max = 0.5 (harness first stated 0.4: corrected) | value +0.5; satisfied True; inputs_close False, vacuous True | [vacuity] see P5-03 |
| **P5-06** (plausible): inputs identical for 90 % of the run, then one burst differs by 0.8 %; outputs diverge by 0.9 m during the similar part | violated: the divergence happened while inputs were identical | value 0.3 — ante = min(0.5 − 0.8, 0.005) = −0.3 → −ante = 0.3; cons = −0.4; max = 0.3 | value +0.3; satisfied True; inputs_close False, vacuous True | [intent-vs-spec] DEFECT: the whole-run G in the antecedent makes a late input difference excuse an earlier divergence. Instability during the matched period is unassessable. |
| **P5-07** (valid): inputs exactly on the threshold (|Δm| = 0.5), outputs diverge (0.9 m) | violated: at the boundary the inputs count as close ('≤ δ'), so divergence should be a violation | value 0.0 — ante = 0 → max(0, −0.4) = 0 | value -0; satisfied True; inputs_close True, vacuous False | [semantics-vs-monitor] DEFECT (boundary): ρ = 0 reads as satisfied although outputs diverge by 0.4 m beyond δ_y; the implication's max turns the boundary antecedent into a pass. |
| **P5-08** (valid): outputs exactly on the threshold (|Δlevel| = 0.5), inputs close | interpretation | value 0.0 | value +0; satisfied True; inputs_close True, vacuous False | [ok] non-strict boundary, documented |
| **P5-09** (valid): two identical traces | satisfied | value 0.5 — ante = min(0.5, 0.005) = 0.005 → −0.005; cons = 0.5 | value +0.5; satisfied True; inputs_close True, vacuous False | [ok] agreement; maximal margin |
| **P5-10** (plausible): traces differ only by the initial level (1.0 vs 1.6 m) with identical inputs and identical dynamics afterwards | interpretation: the initial level is an input of the execution (drawn per realisation) but is not in the antecedent | value -0.005 — cons = 0.5 − 0.6 = −0.1; −ante = −0.005; max = −0.005 | value -0.005; satisfied False; inputs_close True, vacuous False | [intent-vs-spec] DEFECT/AMBIGUITY: a stable design is reported unstable because the antecedent omits the initial condition; and the magnitude is again bounded by the antecedent slack. |

### qualify

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **CAMP-01** (valid): campaign aggregation: P1 undefined on realisation 1, P1 = +0.1 on realisation 2 | violated: an undefined P1 on one realisation means the campaign has not established P1; the register: undefined is never satisfied | value 0.1 — _min_margin drops None | value +0.1; satisfied None | [semantics-vs-monitor] DEFECT (aggregation): q1 = min over DEFINED margins only, so a design with an undefined P1b on one realisation can qualify. |
| **CAMP-02** (valid): campaign aggregation: all realisations undefined | not exercised | undefined | value undefined; satisfied None | [ok] agreement: cannot qualify |

### P1

| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |
|---|---|---|---|---|
| **CAMP-03** (valid): composition: P1a = 0.0 (equality, hard) and P1b = +0.015 | violated | value 0.0, satisfied False, hard True — normalised min(0/1, 0.015/0.005) = 0; satisfied = not hard = False | value +0; satisfied False; hard True | [ok] agreement: the Boolean veto governs; the margin 0 would read as satisfied without it |
| **CAMP-04** (valid): composition: P1a = −0.3 (serious) and P1b = −0.005 (late service): which is 'binding'? | violated | value -1.0, hard True — normalised: P1a −0.3/1.0 = −0.3, P1b −0.005/0.005 = −1.0 → min −1.0, binding P1b | value -1; satisfied False; hard True | [intent-vs-spec] The scalar P1 margin (−1.0, 'P1b binding') hides a safety violation of 0.3 % behind a late-service normalisation; the hard flag carries it. Any learner reading only the margin sees a service problem. |
