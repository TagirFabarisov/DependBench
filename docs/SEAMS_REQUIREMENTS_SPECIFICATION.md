# SEAMS 2027 — Engineering requirements of the mine-pump CPS: specification, implementation, verification

**Date:** 15 October 2026, updated 16 October (D21 agreed; aggregation precedence corrected). **Status:** living requirements document. It holds, for every
requirement, the current engineering interpretation, the mathematical formulation, the
parameters with their status, where the implementation lives, and the verification
evidence. Open scientific choices are listed as decisions with competing formulations
and concrete scenarios whose verdicts differ; none of them has been settled here.

**Companion documents.** `SEAMS_REQUIREMENTS_ADVERSARIAL_VERIFICATION.md` (14 Oct, the
diagnostic that motivated this revision; kept unchanged as the record of the defects);
the decision register `SEAMS2027_RiskCPS_Properties_Reward_Decision_Register_2026-10-15.md`
(Attention-DSE folder); `SEAMS_CASE_STUDY.md` (the case-study layer).

**Reproduce.** `PYTHONPATH=src:../FIBlock-Py/src python3 -m pytest -q` (83 tests) and
`PYTHONPATH=src:../FIBlock-Py/src python3 verification/adversarial_requirements.py`
(129 scenarios → `verification/results/`; every hand-computed expectation agrees with the
monitors; two brute-force oracles sharing no code with the monitors agree on 120 random
traces). Test suite: 87 tests.

---

## 0. What changed and why

The 14 October verification showed the monitors implementing the written formulas
faithfully while several formulas failed the engineering intent. The corrections below
follow the assignment of 15 October. Summary of the changes to the measurement:

| area | first edition (13 Oct) | now |
|---|---|---|
| outcome representation | margin + Boolean; `None` meant "undefined, never satisfied"; a vacuous Boolean antecedent reported the cap +1000 | explicit status on every outcome: satisfied / violated / not_exercised / pending / undefined; a missing margin never stands in for a number; no placeholder cap |
| P1a/P2a | component verdict `ρ ≥ 0` contradicted the hard flag at equality | the hard Boolean is the authority at every level; never-energized → satisfied, vacuous, no graded margin; sampling convention stated in the outcome |
| P1b/P2b | one formula: response to a demand event within τ, permissibility required over the whole window; empty trigger set = undefined; last τ seconds dropped | three separate measurements: (i) accumulation bound on the level, (ii) response with the deadline clock running on permissible, expected time (suspended, not cancelled), (iii) coverage with pending (censored) instances |
| P2 | declared fault times assumed; 600 s obligation-free grace after the fault | recorded activation (FIBlock log + tag reach) decides the windows; a fault that never activated is *not exercised*; no grace unless declared (`recovery_allowance`); the 600 s alternative is reported, not applied |
| P2c | `resumed_service` True/False | six explicit states; absolute times (`_at`) and elapsed durations (`_time`) are separate fields and asserted consistent |
| P3 | grid check only | same design, initial level, methane realisation; direction (higher realised mean inflow second); realised vs prescribed inflow; signed extra deficit kept |
| P4 | methane check only; I = [onset, end + 600 s]; +300 with no demand | methane, inflow, initial level, design; interval rule explicit (default: to the horizon; window and re-convergence reported); not exercised when no service was eligible; signed raw differences; loss relative to the per-fault expectation reported beside the full-requirement loss; truncation flags |
| P5 | trace-level `G(close inputs) ⇒ G(close outputs)`; margin `max(−ρ_ante, ρ_cons)` | prefix-closed antecedent with the initial level in the assumptions; consequent-only margin in metres over the eligible prefix; not exercised when the prefix is empty |
| qualification | `min` over the *defined* execution margins (undefined executions dropped) | status-based aggregation over every execution; `qualified` / `not_qualified` / `incomplete` with reasons; explicit response-coverage policy |

Names of the components in the records: `P1a`, `P1b_response`, `P1b_accumulation`;
`P2a`, `P2b_response`, `P2b_accumulation`. Record version `seams-record-2026-10-15`,
requirements version `seams-requirements-2026-10-15`, campaign version
`seams-qualification-2026-10-16`.

---

## 1. Signals, conventions, statuses

**Signals** (1 s grid, actual physical state): true methane concentration m (%), true
water level h (m), actual water removal q (sump outflow, m³/s), motor electrical state E
(`energized`), hydraulic state (`operating`), environmental inflow u (m³/s). Controller
commands and sensor readings are never read by a requirement.

**Sampling convention** (documented, F-P1a-2). The sample at time t carries the methane
concentration at the end of the physics step (t−1, t], the motor's electrical state
during that step and the level at the step's end. A crossing of the critical
concentration during a step in which the motor was still powered is flagged
(conservative). Sub-step events cannot be established from 1 s observations; this is a
limit of the model's resolution, not of the monitor (P1a-12).

**Boundary conventions.** m ≥ m_critical is prohibited (equality included). Permissible
= m < m_permit (strict). Served = q ≥ q_req (non-strict). Accumulation bound h ≤ h_max
(non-strict). Tolerances ≤ ε (non-strict). P5 input closeness ≤ δ (non-strict, at the
boundary the comparison is eligible).

**Statuses** (`riskcps.seams.stl.STATUSES`):

| status | meaning | counts as |
|---|---|---|
| satisfied | the obligation held on the evidence (graded margin, or vacuously when the triggering condition never arose and the formula is true by that; then flagged `vacuous` and without a graded margin) | pass |
| violated | the obligation failed (negative margin, or the Boolean authority says so) | fail |
| not_exercised | the obligation was never triggered; nothing is established either way | neither; counted and reported |
| pending | triggered, but the outcome cannot be observed within the horizon (censored) | neither; counted and reported |
| undefined | evidence missing or invalid (unmatched pair, empty interval) | campaign incomplete |

Never substitute zero for a missing value; never let one positive outcome compensate a
mandatory failed one; the hard electrical-safety Boolean vetoes unconditionally.

**Parameters** (`RequirementParameters`, version `seams-requirements-2026-10-15`):

| parameter | value | status |
|---|---|---|
| m_critical | 1.0 % | inherited (D02) |
| τ (response deadline) | 60 s | inherited |
| h_max (`water_max_level`) | 3.0 m | inherited flood-protection level; its role as the P1b accumulation bound: DECISION NEEDED (D15) |
| m_permit | 0.6 % | provisional (D05) |
| h_demand (`water_demand_level`) | 2.0 m | provisional (D06) |
| q_min | 0.005 m³/s | provisional (D06) |
| ε3 | 0.5 m | provisional (D09) |
| ε4 | 300 s | provisional (D10) |
| `p4_interval_rule` | "horizon" | provisional, DECISION NEEDED (D19) |
| δ_m, δ_u, δ_y | 0.5 %, 0.005 m³/s, 0.5 m | provisional (D11) |
| `recovered_within` | 0.05 m | diagnostic |
| `initial_level_tolerance` | 0.01 m | matching tolerance |
| `p3_inflow_tolerance` | 0.3 (relative) | matching tolerance |

---

## 2. P1a / P2a — methane-related electrical safety (AGREED meaning)

**Intent.** At any observed instant with m ≥ m_critical the motor must not be electrically
energized. Commands, mechanical rotation and hydraulic outflow are not the subject.

**Formula.** φ_1a = G_[0,T] ( m(t) ≥ m_critical ⇒ ¬E(t) ).
Boolean authority: hard = ∃t E(t) ∧ m(t) ≥ m_critical. Graded margin: min over the
energized instants of m_critical − m(t) (zero at equality, with the verdict *violated*).
Never energized: satisfied, `vacuous`, no graded margin. Residual flow after
de-energization is reported (`residual_flow_in_critical_time`), never counted.

**Implementation.** `properties.methane_safety`; P2a is the same monitor over the whole
fault-injection execution. The verdict is the same at the component, the composite and
the campaign level (CAMP-03, P2a-08).

**The former +1000 cap.** It could reach the learning side through
`detail.components.P1a.value` whenever the motor was never energized (and the campaign
component minimum). It is gone: the vacuous case carries `value: None`,
`status: satisfied`, `vacuous: true` (P1a-04). No production margin equals a cap any more.

**Verification.** P1a-01…12 (equality, above, de-energized before the boundary, spin-down
in critical methane, never energized, one-sample excursion, same-sample crossing, first
and last sample, lost shutdown command, metamorphic on command/hydraulic state, sub-sample
excursion); P2a-01…08 (sensing fault leaving the motor energized with perfect service,
stuck-ON with and without an independent protection, delayed shutdown, never-activated
fault, inert fault, identical traces under two fault types, 1 s equality in the fault
window).

---

## 3. P1b — adequate dewatering (AGREED concept; reformulated)

**Intent.** The mine-pump CPS must manage water accumulation adequately under conditions
where pumping is permissible: by preventing excessive accumulation, by responding when
accumulation requires pumping, and by delivering enough actual removal to avoid
unacceptable accumulation. The occurrence of a demand event is not success, and its
absence is not failure.

**Three separate measurements** (`dewatering_service` returns them separately; they are
not combined into one scalar).

**(i) Accumulation** (`accumulation_bound`). φ = G ( h(t) ≤ h_max ) over the instants
where the bound applies. Margin min(h_max − h), witness at the peak. Coverage: peak level
and time, time above the bound split into permissible and prohibited methane conditions
(the design could, or could not, have pumped), time above the demand level, longest
continuous demanded-permissible run (the quantity a stabilisation-time bound would need).
Always exercised (the level is always observed).

**(ii) Response** (`response_obligation`). For every instant t with Demand(t) ∧
Permissible(t) ∧ Expected(t): actual removal q(s) ≥ q_req(s) must occur at some s in the
window W(t) = { s ≥ t : clock(t, s) ≤ τ }, where clock(t, s) is the amount of permissible,
expected time in [t, s). The deadline clock pauses while methane prohibits pumping or no
service is expected (the obligation is suspended, not cancelled); removal at any instant
of W counts, including instants with m between the permit and the critical level. Margin
at a trigger: max over W of q − q_req; overall: the minimum over the evaluable triggers
(G over all demanded instants, so a persisting demand needs persisting service with gaps
≤ τ). A trigger whose window is cut by the horizon is *satisfied* if removal occurred
before the horizon and *pending* (censored) otherwise. No trigger: *not exercised*.
Coverage: triggers, demand instances, pending instances and triggers, lapsed instances,
demanded and demanded-permissible time, served fraction of the demanded-expected time,
worst delay in elapsed and in clock time, `censored_from`, per-segment counts, and the
conventions in words.

**(iii) Coverage** is (ii)'s coverage block plus the composite's `coverage` listing the
components not exercised or pending. A not-exercised response does not invalidate
successful water-level management (P1b-01, P1b-02, P1b-12); a no-demand execution is
never presented as a tested response (`demand_instances: 0`).

**Composite P1** = P1a ∧ P1b(i) ∧ P1b(ii), decided by statuses: violated if the hard flag
or any component is violated; undefined if any is undefined; pending if any is pending
(undecided); satisfied otherwise. The composite `margin` (each graded component divided
by its scale: m_critical, q_min, h_max − h_demand; minimum) is a summary kept for the
record interface; it is not the verdict and hides magnitudes across units (CAMP-04).

**Reference situations of the assignment** (all in the harness):

| situation | scenario | outcome |
|---|---|---|
| A early pumping holds 1.8 m | P1b-01 | satisfied; accumulation +1.2 m; response not exercised |
| B low water, negligible inflow | P1b-02 | satisfied; response not exercised, `demand_instances 0` |
| C timely service | P1b-03, -10, -13 | response satisfied, delay recorded |
| D late or absent service; command without outflow | P1b-04, -05, -06, -11 | response violated |
| E flooding despite pump operation | P1b-08 (2.9 m: +0.1 m against the candidate bound), P1b-08b (3.2 m: violated) | accumulation decides; flow alone establishes nothing |
| F methane shutdown; intermittent methane | P1b-12 (not exercised, no failure), P1b-13, P1b-14 (violated: suspended, not cancelled), P1b-19 (clock oracle) | |
| G demand at the end of observation | P1b-09 (pending), P1b-21 (earlier instance satisfied, pending one reported) | |

**Physical model and the accumulation bound (report for approval, D15).** Sump
cross-section 10 m²; demand level 2.0 m; the existing RiskCPS flood-protection level is
3.0 m (`StationConfig.flood_level`, used by the original `FloodProtection` property). The
buffer between the two is 10 m³: 2000 s of nominal inflow (0.005 m³/s) or 1000 s at the
high-demand scenario (0.010 m³/s) with no pumping; a surge (mean 3 m³, about 0.7 per
hour) raises the level by 0.30 m at once. Pump capacity 0.02 m³/s (standard) / 0.03
(large) exceeds the inflow of every operating scenario (maximum about 0.019 m³/s at
three standard deviations of the high-demand scenario), so sustained inflow cannot
outrun a working pump: situation E arises in this model from surges on an already high
level and from not pumping (late response, methane prohibition, faults), not from
sustained inflow. The initial level is drawn with mean 1.5 m and spread 0.3 m. On the four
reference designs (illustration, not evidence) the peak levels over two realisations were
2.17–2.38 m for the baseline and 2.25–3.35 m for the designs with inhibit 0.7 / release
0.5, so a 3.0 m bound discriminates within the existing design space. Needed from the
researchers: (a) the value of h_max (candidate: the inherited 3.0 m); (b) whether the
bound is unconditional (candidate A, implemented) or suspended while methane prohibits
pumping with a recovery allowance afterwards (candidate B; needs the allowance); (c)
whether a stabilisation-time bound on the longest demanded-permissible run is wanted
(measured, not bounded). Counterexample for (b): level 3.5 m reached during a 3000 s
methane prohibition — A: violated; B: satisfied until the allowance expires.

**Sufficiency of service (P1b-20).** A pump cycling 1 s on / 59 s off satisfies the
F-form of the response obligation while delivering 1/60 of the demanded time. The
served fraction is reported and the accumulation measurement carries the physical
consequence. A minimum sustained-service form (removal held for at least d seconds)
would need a new parameter d: DECISION (D16), not adopted.

**Verification.** P1b-01…22 including the brute-force oracle on 60 random traces
(P1b-22, two deadlines). Two oracle corrections are recorded in the harness: P1b-20's
construction first ended the on/off pattern at t = 340 (the monitor's "violated" was right);
the first edition's P1b-07b expectation was corrected on 14 Oct.

---

## 4. P2 — fault tolerance (AGREED: P2a hard veto; P2b conditional service; P2c observational)

**Activation evidence** (`fault_activation`, `evaluate._recorded_activation`). FIBlock's
injection log gives the recorded activation and deactivation times of the injector that
carries the fault's identity; the trace's tags give the components the fault reached
and when. The obligation windows follow the *recorded* interval; a discrepancy with the
declaration is reported (`consistent_with_declaration`). Without a record (constructed
traces) the declaration is assumed and the outcome says so. Four cases:

| case | evidence | P2 outcome |
|---|---|---|
| declared and activated | activation record within the horizon | evaluated |
| declared, never activated | no activation record, or onset beyond the horizon | **not_exercised**: nominal behaviour, not tolerance (P2a-05, P2-ACT-02) |
| activated, no observable effect | activation record; P4 finds no difference to the matched nominal execution (`observable_effect: false`) | satisfied; demonstrably inert (P2-ACT-03, P4-02) |
| activated, genuine violation | activation record; a component violated | violated |

The fault campaign is unchanged (deterministic events at 1800 s for 1800 s).

**P2b.** The same three measurements as P1b with the service expectation of the fault
scenario applied while the fault is recorded active: q_req = q_min × `min_rate_fraction`,
the response bound `interruption_bound` replaces τ, no response obligation when
`expected` is false; the accumulation bound applies when `accumulation_bound_applies`
(default true). Before the fault and after it the standard obligation applies. After the
fault end a `recovery_allowance` (seconds without response obligation) may be declared
per fault type; the default is none, so the standard deadline τ applies from the fault
end. The former 600 s grace period is computed as an alternative verdict
(`detail.alternatives.response_with_600s_grace`) and never applied (P2b-10). On the four
reference designs (100 fault executions) the grace period changes no verdict; physically
the existing controller resumes within about 25 s after any catalogue fault ends (next
reading ≤ 10 s, decision ≤ 5 s, link ≤ 2 s, spin-up ≤ 8 s).

**Service expectation per fault category** (what is attainable, and why; values in
`FAULT_CATALOGUE` are provisional data, independent of the candidate design):

| fault type (location) | what happens physically | service during the fault | reduced / interrupted | resumption | expectation coded | engineering decision |
|---|---|---|---|---|---|---|
| sensor_bias (reading, −0.3) | the controller acts on an offset reading; pump, links intact | attainable: expected at full rate | no reason for either | next correct reading | expected, 1.0, 60 s | none; the bias shifts the start level by 0.3 m, which is what P2b tests |
| sensor_dropout (reading, loss 1.0) | readings lost; the controller keeps the last value: it cannot see the level change | not attainable by any design in this space (no reading-age watchdog) | — | next reading | **not expected** (fail-safe shutdown acceptable) | D17: keep "not expected" (then the fault is informative only through the accumulation bound during the 1800 s: +0.9 m at nominal inflow with the pump off) or declare "expected" (every design fails: the fault becomes a universal veto) |
| link_loss (link, loss 1.0) | sensor links: as dropout; command link: the pump keeps the last command (if ON it cannot be stopped: P2a) | as dropout | — | next message | **not expected** | D17 as above; P2a carries the safety consequence (baseline: hard violation) |
| link_delay (link, 60 s) | messages 60 s late | attainable with delay | interruption up to 120 s (= τ + delay) | after the last delayed message | expected, 1.0, 120 s | the bound rule "τ + fault value" is a candidate (D18) |
| sensor_delay (reading, 60 s) | as link_delay | as link_delay | 120 s | | expected, 1.0, 120 s | D18 |
| pump_capacity_loss (capacity, 0.5) | half capacity (0.01 m³/s standard) | attainable at half rate | q_req = 0.5 q_min | immediately | expected, 0.5, 60 s | the standard pump still delivers ≥ q_min at half capacity, so the fraction does not bind; the fraction rule is a candidate (D18) |
| command_stuck_on (command, ON) | the pump runs continuously; cannot be stopped by the controller | over-delivered | — | next decision | expected, 1.0, 60 s | P2a is the test (interlock); P2b trivially satisfied |
| pump_seized (capacity, 0) | no removal possible; no alternative actuator in this design space | not attainable | — | immediately at the fault end | **not expected** | D17; accumulation bound: applies by default (P2b-11) — not in the qualification campaign |
| command_stuck_off (command, OFF) | the pump cannot be started | not attainable | — | next decision | **not expected** | as pump_seized — not in the campaign |

For a "not expected" fault the response component is *not exercised* during the fault
segment; the P2b credit then rests on the before/after segments and on the accumulation
bound, and the coverage says so (P2b-06). Declaring a fault acceptable without any
obligation during it makes that part of P2b uninformative; the accumulation default keeps
it informative (D17).

**P2c** (`recovery_observation`, diagnostic). States: `never_interrupted`,
`recovered_before_fault_end`, `recovered_after_fault_end`,
`not_recovered_within_horizon` (censored), `fault_active_at_horizon` (censored),
`not_applicable_no_demand`. Fields: `fault_onset_at`, `fault_end_at`,
`interruption_start_at`, `resumed_at` (absolute) and `recovery_time` (elapsed from the
fault end; 0 when recovered before it), `availability_in_window`, `window_censored`. The
relation between the fields depends on the state: after the fault end,
`resumed_at = fault_end_at + recovery_time`; before it, `recovery_time = 0` and
`resumed_at < fault_end_at`; censored states carry no resumption time at all. The
monitor asserts `fault_end_at + recovery_time = max(resumed_at, fault_end_at)`, which
covers both recovered states (checked 16 Oct: the code was already conditioned this way;
only this text had stated the unconditional equality). A recovery not observed within
the horizon is never read as "never" (P2c-02, P2c-06, P2c-08).

**Scenario P2b-08b, traced.** The signal has outflow zero on [200, 1300) s, the fault ends
at 400 s, the horizon is 1500 s. The monitor computed `recovery_time = 1300 − 400 =
900 s` correctly. The first edition's *description* wrote "service resumes at 900", using
the elapsed duration as if it were an absolute time; the signal and the monitor were
right. Corrected: the description now states both times, the P2c output carries them in
distinct fields, and the consistency is asserted in the monitor and checked in P2c-08.

**Verification.** P2a-01…08, P2b-01…11, P2-ACT-01…03, P2c-01…08.

---

## 5. P3 — inflow-load tolerance (AGREED concept; relational)

**Intent.** The additional deterioration of dewatering when the inflow increases for the
same architecture under otherwise matched conditions. P3 does not judge the absolute
adequacy of either execution (P1b does).

**Formula.** ∀(π_L, π_H) matched: G_[0,T] ( d_H(t) − d_L(t) ≤ ε3 ), d = max(0, h − h_demand).
Margin min_t (ε3 − (d_H − d_L)); `max_extra_deficit` (signed), `min_extra_deficit`, time
with positive extra deficit, deficits and peak levels of both executions kept.

**Matching, verified before evaluation** (`_matching_problems`): same time grid, same
design (when identities are known), same initial level (recorded `initial_level`, else
first sample, tolerance 0.01 m), same methane realisation, same initial methane; the second
execution's realised mean inflow is strictly higher (direction); each realised mean inflow
within 30 % of its prescribed scenario mean when known. An invalid pair is rejected
(status undefined with the problems listed), never scored. Attributes unknown on either
side are listed as `unverified`, not treated as problems. In production
(`workload_pair`) all identities are present and verified by test.

**Both-poor case** (P3-05, P3-06): equal deficits give the maximal margin by definition;
the peak levels and deficits of both executions are reported beside it, and P1b carries
the absolute evidence. No absolute condition is added inside P3 (D09 unchanged; the
register's refinement question — raw difference versus loss normalised by the extra
inflow — stays open). Saturation at ε3 among good designs (P3-07) remains.

**Verification.** P3-01…17 (violation, satisfaction, identical, both good, both poor,
shared shutdown, different methane, different initial level, different grid, reversed
direction, boundary, 1 s spike, equal inflows, realised inflow off the prescription,
different designs).

---

## 6. P4 — fault-induced loss of required service (AGREED concept; relational)

**Intent.** The additional degradation of required dewatering service caused by a fault,
relative to the same architecture under matched fault-free conditions. P2b asks whether
the behaviour is acceptable under the fault; P4 asks how much was lost because of it. A
fault may satisfy a reduced-service expectation and still cause measurable loss (P4-14).

**Formula.** ∀(π_0, π_f) matched: G_I ( L_f(t) − L_0(t) ≤ ε4 ),
L_π(t) = ∫_0^t 1[Demand_π ∧ Permissible ∧ q_π < q_min] ds, Permissible from the shared
methane realisation (a protective shutdown both executions perform is no loss, P4-03).
Demand is each execution's own (the service its sump required); the loss with the common
predicate (the nominal execution's demand) is reported beside it (P4-17), as is the loss
relative to the fault's declared expectation (q_req scaled, nothing counted during a
"not expected" fault; P4-14).

**Matching.** As P3 plus the inflow realisation (P4-11b). Rejected pairs are undefined.
P4 has no inflow ordering: the two executions must share the inflow realisation, so a
higher inflow in the fault-injection execution is an unmatched pair, not a "direction";
the direction check exists only in P3 (`_matching_problems(..., same_inflow=True)` for
P4; checked 16 Oct, no shared logic conflates the two; tests
`test_p3_and_p4_matching_rules_are_independent`).

**Observation interval I** (`p4_interval_rule`, D19): from the recorded onset to
(a) the horizon (default; parameter-free; a matched pair diverges after the fault only
because of the fault, so every later consequence is attributable), (b) end + recovery
window (the first edition's hidden 600 s), (c) the first re-convergence of the levels
within `recovered_within`, else the horizon. The margin, maximal extra loss and eligible
time under every rule are reported (`detail.intervals`). Effects on the counterexamples:

| scenario | (a) horizon | (b) window | (c) re-convergence |
|---|---|---|---|
| P4-01b, 350 s lost | −50 | −1 (cut at 400) | −50 |
| P4-10, loss after the window | +150 (visible) | +300 (invisible) | +150 |
| P4-09, fault at the end | +290, consequence pending | +290 | +290 |

On the four reference designs the three rules give the same minima; half of the fault
executions have not re-converged at the horizon (the pump cycles stay out of phase), so
rule (c) rarely applies.

**Coverage and truncation.** `eligible_time_nominal` / `_injected` in I; when both are
zero the outcome is *not exercised* (zero loss without coverage, P4-08, P4-15 for the
asymmetric case). `fault_active_at_horizon`, `consequence_pending` (the executions still
differ in level or outflow at the last sample, P4-09, P4-16), `reconverged_at`.

**Signed quantities kept.** `extra_service_loss_at_end`, `extra_service_loss_in_interval`
(maximum), `min_extra_service_loss` (an improvement shows as a negative number, P4-05,
P4-13), both executions' losses and availabilities. P4 is never read without P2a and the
signed loss (P4-13).

**Aggregation.** Per fault: `forall` over the matched pairs; per design: `forall` over the
campaign's faults (provisional, D10); statuses counted, nothing dropped (P4-12).

**Verification.** P4-01a…18 including the brute-force oracle on 60 random matched pairs.

---

## 7. P5 — behavioural stability (exploratory; not a qualification gate)

**Intent.** Whether sufficiently comparable executions of the same architecture produce
sufficiently comparable behaviour.

**Formula (prefix-closed).** ∀(π, π'): G ( CloseOut(0) ∧ G_[0,t] CloseIn ⇒ CloseOut(t) ),
CloseIn = |m − m'| ≤ δ_m ∧ |u − u'| ≤ δ_u, CloseOut = |h − h'| ≤ δ_y. The obligation at t
depends only on the inputs up to t and on the initial levels being comparable (the
consequent at t = 0 is a premise: the design is asked to *stay* close, given a close
start; no new parameter). Eligible prefix: from t = 0 to the first input difference.
Margin: min over the eligible prefix of δ_y − |h − h'| (metres; the consequent alone).
Antecedent robustness, eligible fraction, prefix end and first input difference are
reported. Empty prefix: *not exercised*, no margin.

**Candidates compared on constructed pairs** (P5-11, P5-12, `p5_candidates`):

| pair | trace-level (old) | pointwise | window 60 s | window 300 s | prefix |
|---|---|---|---|---|---|
| P5-06: inputs identical for 90 %, late burst; divergence during the identical part | +0.3 (pass) | −0.4 | −0.4 | −0.4 | −0.4 |
| P5-12: inputs differ on [200, 260) only; outputs diverge on [300, 400) | +0.3 | −0.4 | −0.4 | +0.5 | +0.5 (not assessed after 200) |

The pointwise form blames the design for a divergence an earlier input difference may
explain; a window of W seconds re-admits the comparison W seconds after the inputs are
close again and needs W (D20); the prefix form is parameter-free and conservative: it
stops judging once the inputs have differed. Implemented: prefix.

**Limitation with the current characterisation protocol.** The repeated executions are
independent realisations (identifiers s and s + 1000). Their methane trajectories part
at the first burst in either, which on the four reference designs happens at 195–299 s;
the eligible prefix therefore covers 3–4 % of the 7200 s horizon and P5 measures only the
first minutes (the pairs are "satisfied" with margins 0.17–0.39 m). Output divergence of
a hysteresis controller is discontinuous in its inputs, so even on an eligible prefix a
small methane difference across the inhibit threshold legitimately produces a large
level difference. For P5 to carry information a perturbation protocol is needed (the same
realisation with a controlled small input perturbation), which is a change of the
characterisation protocol: DECISION (D20). Until then P5 is reported, not used.

**Verification.** P5-01…12 (close/close, close/diverging with the full magnitude,
inputs differing from the start, late difference, boundary of the inputs, boundary of
the outputs, identical traces, initial levels beyond and within δ_y, candidates).

---

## 8. Qualification and aggregation (`campaign.qualify`, `campaign.aggregate`)

Per execution: P1 (nominal) or P2 (fault-injection) with its status, components and the
hard flag. Inside an execution the composite is decided by its components: violated if
the hard flag or any component is violated; undefined if any is undefined; pending if any
mandatory component is pending; satisfied otherwise — a *not-exercised conditional
component* (the response obligation when demand never arose) leaves a composite
satisfied when accumulation and safety hold (D21).

Campaign aggregation of one requirement over its executions (`campaign.aggregate`;
precedence approved 16 Oct): (1) any violated execution → violated; (2) otherwise any
undefined → undefined; (3) otherwise any pending → pending; (4) otherwise any execution
not exercised *as a whole* (a prescribed fault-injection experiment whose fault never
activated) → not_exercised; (5) otherwise satisfied. Every execution is counted in
`statuses`; a satisfied execution never resolves a pending, undefined or unactivated one
(before 16 Oct, satisfied beside pending read as satisfied: corrected, CAMP-08). `margin`
is the minimum of the graded margins (a summary). The same precedence holds in
`stl.forall` for the relational aggregations.

Qualification (`campaign.qualification_decision`, applied by `qualify`): `not_qualified`
when the hard veto or a violated requirement is present; `incomplete` when, with no
violation, mandatory evidence is unresolved (an undefined or pending aggregate, a
fault-injection execution whose fault never activated, no fault-injection execution at
all, or the coverage policy not met); `qualified` when P1 and P2 are satisfied, every
prescribed fault activated and the policy met. Reasons are listed. Regression table
(`test_qualification_decision_follows_the_statuses_and_reports_coverage`, CAMP-09/10):
satisfied + satisfied → satisfied; satisfied + pending → pending / incomplete; satisfied
+ undefined → undefined / incomplete; satisfied + violated → violated / not qualified;
pending + violated → not qualified; pending + undefined → incomplete; prevention (response
not exercised) + successful dewatering → qualified; prevention + pending response →
incomplete; a never-activated fault → incomplete; a hard violation with good service →
not qualified.

**Response-coverage policy — D21, AGREED and IMPLEMENTED 16 Oct:
`RESPONSE_COVERAGE_POLICY = "none"`.** A design is not disqualified because it kept the
water below the demand level; the response obligation is then *not exercised* and
reported as such (demand instances, exercised executions, pending instances, delays,
served fraction remain in the coverage of every execution and in the campaign
`coverage`: `nominal_exercising_response`, `response_not_exercised`, `response_pending`,
`pending_response_instances`, `demand_instances`). An unexercised response is never
presented as demonstrated response capability. The policies `nominal` and `all` remain
selectable for analyses. D21 changes neither the water-level bound, nor methane safety,
nor the activation requirement, nor the campaign. Illustration on the baseline over
realisations 1, 2, 1001, 1002: demanded time 30 s, 145 s, 0 s, 0 s — the true level
reaches 2.0 m rarely because the controller starts at a noisy reading near 1.95 m.

**Learning channels (proposal, not implemented; the attention-DSE architecture is
unchanged).** The composite P1/P2 margin hides magnitudes across units (CAMP-04: P1a
−0.3 % reads as −0.3, a late service as −1.0). The records already carry the components
with units, statuses and coverage. Proposed mapping into the general model: six outcome
channels P1a (% headroom), P1b_response (m³/s), P1b_accumulation (m), P2a, P2b_response,
P2b_accumulation, each with a presence mask (absent when not exercised, pending or
vacuous — the training's masked loss handles absence; never 0), the hard flag as the
existing safety head's target, P3 (m, with the signed extra deficit), P4 (s, with the
signed extra loss and the eligible time as a coverage feature; absent when not exercised),
P5 (m, with the eligible fraction; absent when not exercised). The composite margins
remain in the record for compatibility. The method side reads the record version
`seams-record-2026-10-15` (reader updated; nothing else changed there).

---

## 9. Decisions required (summary; details in the register, D15–D20, D22; D21 agreed 16 Oct)

| id | question | candidates | scenario where they differ |
|---|---|---|---|
| D15 | the P1b accumulation bound: value and conditionality | 3.0 m inherited, unconditional (implemented) / suspended while methane prohibits with an allowance / plus a stabilisation-time bound | P1b-08 vs 08b (value); a flood during a long prohibition (conditionality) |
| D16 | minimum sustained service in the response obligation | none (implemented; served fraction reported) / removal held ≥ d seconds | P1b-20 |
| D17 | service expectation of sensor_dropout, link_loss (and pump_seized, command_stuck_off): "not expected" with the accumulation bound (implemented) or "expected" | | P2b-06, P2b-11 |
| D18 | rules for the per-fault bounds (interruption bound = τ + delay; rate fraction) | current catalogue values (provisional) | P2b-03/04, P2b-02a/b |
| D19 | P4 observation interval | horizon (implemented) / window (needs its length) / re-convergence | P4-01b, P4-10 |
| D20 | P5 form and protocol | prefix (implemented) / window (needs W) / pointwise; independent realisations (uninformative) / perturbation pairs | P5-11, P5-12; the simulator pairs |
| D22 | recovery allowance after a fault | none (implemented) / per fault type | P2b-10 |

Resolved without a decision (clear errors): component verdict at equality; the cap;
dropped undefined executions in the campaign minimum; satisfied-beside-pending read as
satisfied in the aggregation (16 Oct); missing matching and direction
checks; missing coverage, vacuity and censoring indicators; the last-τ-seconds drop;
the elapsed/absolute confusion in a scenario description; declared fault times trusted
without evidence; the P5 boundary pass and antecedent-bounded magnitude.

---

## 10. Limitations

A finite set of constructed scenarios and two brute-force oracles on random traces are
not a proof: they establish agreement between the written definitions and the monitors
on the cases examined, including the known counterexamples and the boundaries, temporal,
vacuity and relational conditions listed. A formally correct formula is not by itself an
adequate engineering specification; the decisions above are where the specification is
still provisional. The 1 s sampling bounds what any monitor can establish. The response
obligation's F-form does not measure sufficiency (served fraction and accumulation do).
P5 is only informative on a short prefix under the current protocol. The P4 re-convergence
rule rarely applies because pump cycles stay out of phase. The probe of the four
reference designs is an illustration of how the decisions bite, not experimental
evidence; all evidence is to be regenerated after the decisions.
