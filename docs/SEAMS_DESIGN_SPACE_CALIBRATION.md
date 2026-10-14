# Design-space calibration and property feasibility study (RiskCPS, SEAMS 2027)

**Date:** 14 October 2026. **Status:** evidence and provisional choices; the
calibrated ranges and the counting rule for undefined service obligations await
scientific approval. No search method is involved anywhere in this study.

Reproduce: `examples/design_space_calibration.py` (sampling and evaluation, resumable,
`test_runs/calibration/<space>/designs.jsonl`) and
`examples/design_space_calibration_report.py` (analysis, `test_runs/calibration/analysis/`).

## 1. Original ranges and how they interact with the requirements

Fixed requirement levels (`RequirementParameters`, design-independent): demand level
2.0 m, methane permit 0.6 %, critical 1.0 %, response deadline τ = 60 s, q_min
0.005 m³/s. Physical facts that matter (nominal scenario): inflow mean 0.005 m³/s on a
10 m² sump → the level rises 0.0005 m/s, i.e. 0.03 m per 60 s; surges of mean 3 m³
(+0.3 m) about 0.7 per hour; methane bursts of mean 0.5 % released over 120 s, i.e.
rise rates up to ≈ 0.0125 %/s, decaying with a 5.5 min time constant; sensing lag =
sensor period (10 s basic, 5 s precise) + controller period 5 s + link latency
(0.5 or 2 s); the pump delivers 5–8 s after energization (spin-up) and keeps
delivering 15–25 s after de-energization (spin-down, hydraulic only).

Controller logic (`PumpController`): starts pumping at sensed level ≥ `water_high`
with sensed methane < `methane_inhibit`; stops at sensed level ≤ `water_low` or
sensed methane ≥ `methane_inhibit`; after a methane stop it restarts only once sensed
methane ≤ `methane_release` (and then needs level ≥ `water_high` again).

| parameter | original range | interaction with the requirement | kind of incompatibility |
|---|---|---|---|
| `water_high` | 1.5–2.6 m | P1b demands service when the true level ≥ 2.0 m. With `water_high` > 2.0 the controller waits until the level reaches its own threshold: at 0.0005 m/s every 0.1 m above 2.0 costs ≈ 200 s ≫ τ. Probe: 2.05 m still passes (worst delay 43 s), 2.1 m fails (111–191 s), 2.3 m fails (431–486 s). With `water_high` < ≈ 1.95 the pump starts before 2.0 m and the level never reaches the demand level (pump 0.02 m³/s ≫ inflow): **no demand instance, P1b undefined** on most realisations (probe: 1.6, 1.8, 1.95 undefined on one or both realisations; 1.9 defined on one). | > 2.05: fails by construction (deterministic lag). < 1.95: undefined, not failed — a counting-rule question (Sect. 2). |
| `methane_release` | 0.3–0.75 % | P1b expects service whenever true methane < 0.6 % throughout the window; the controller restarts only at sensed methane ≤ `methane_release`. With `release` < 0.6 the band (release, 0.6) after each burst lasts 5.5 · ln(0.6/release) min (0.3 → 3.8 min, 0.45 → 1.6 min) during which demand is unserved. Probe: 0.3 and 0.45 fail (delays 127–3525 s), 0.55 and 0.6 pass. | likely failure, probability rising as release falls; not deterministic (needs a burst to coincide with demand). |
| `methane_inhibit` | 0.6–0.95 % | P1a: the motor must be de-energized before true methane reaches 1.0 %. Electrical disconnection follows the *sensed* crossing of `inhibit` by the sensing lag (≈ 15.5 s basic / 10.5 s precise); at the fastest observed rise 0.0125 %/s this is ≈ 0.19 % / 0.13 %. Probe (realisation 1, a fast burst): inhibit 0.85, 0.9, 0.95 → hard violation with basic sensors, 0.95 also with precise; 0.8 safe. | upper part of the range unsafe under fast bursts; a genuine design trade-off (threshold vs sensing), kept as variation. |
| `interlock_inhibit` | 0.7–0.95 % | same mechanism for the local interlock (its own sensor, no link, no controller period): lag = sensor period. 0.95 leaves ≈ 4 s at the fastest rise. | upper part useless as protection; kept partly for variation. |
| `water_low` | 0.5–1.4 m | no interaction with P1b (stop threshold); affects cycle length, energy and P3. | none. |
| `methane_release` vs `permit` | | A design more cautious than the requirement (release < permit) is penalised by P1b; one less cautious (release > permit) is not penalised by P1b and is bounded only by `inhibit` and P1a. | asymmetric by construction of a design-independent requirement. |

**Genuine inconsistency to decide, not a range issue.** P1b is undefined when no
demand instance occurs, and the decision register (§4, P1b) says an empty trigger set
is "no coverage / undefined", not a pass; `qualify()` therefore cannot qualify such a
design. But a design that keeps the water below 2.0 m at all times is the best
possible dewatering design. Under the strict reading only designs with `water_high`
in ≈ [1.95, 2.05] can ever qualify, which makes `water_high` effectively a constant.
The study reports qualification under both readings: **strict** (undefined P1b/P2b
cannot qualify) and **vacuous** (an undefined service obligation with no demand
instance counts as satisfied with coverage 0; the margin is then taken from the
defined components only; the hard-safety veto is unchanged).

## 2. Provisional calibrated ranges (`calibrated_v1`, not approved)

| parameter | original | calibrated_v1 | rationale |
|---|---|---|---|
| `water_high` | 1.5–2.6 | 1.8–2.05 | removes the deterministic P1b failures above 2.05 m; keeps the band where P1b is defined and satisfiable (1.95–2.05) and some of the band where it is undefined (1.8–1.95) so that the counting rule stays visible in the data. |
| `water_low` | 0.5–1.4 | 0.5–1.4 | unchanged. |
| `methane_inhibit` | 0.6–0.95 | 0.65–0.85 | removes the top of the range that is unsafe at any sensing lag; keeps 0.8–0.85, unsafe for basic sensors under fast bursts and safe for precise ones (a real trade-off). |
| `methane_release` | 0.3–0.75 | 0.6–0.8 | removes the band below the permit level that fails P1b by the controller's own hysteresis; keeps release < inhibit by the existing constraint. |
| `interlock_inhibit` | 0.7–0.95 | 0.7–0.85 | removes the top where the interlock cannot act before the critical boundary. |

Structural choices, component variants, requirements, fault scenarios, qualification
criteria, reward coefficients and the physical model are unchanged. Both ranges are
kept in `riskcps.seams.design.PARAMETER_RANGES` and selected by name.

## 3. Sampling methodology

Per space: 300 designs, 75 per structural subspace (independent/shared link ×
interlock none/local), categorical variants uniform, numerical parameters uniform
over the version's ranges with rejection of `water_low ≥ water_high` and
`methane_release ≥ methane_inhibit`; sampling seed 20261014; plus the four reference
designs as controls. Evaluation: the fixed qualification campaign on the search
realisations {1, 2} (every injection point × representative fault types, onset
1,800 s, duration 1,800 s; 22–30 executions per design); for designs qualified under
either rule, the characterisation protocol (P3 low/high inflow pair and P5 pair on
realisations 1 and 2) and a repeated qualification campaign on realisations {3, 4, 5};
near-boundary designs (|q| ≤ 0.25 normalised) are also repeated. Validation
realisations {101, 102} are not used.

## 4. Experiment counts and cost

Filled from the run manifests and logs (see Sect. 5/6 headers): about 15 s per
non-qualified design (28 executions at ≈ 0.4 s), about 60 s per qualified design.
