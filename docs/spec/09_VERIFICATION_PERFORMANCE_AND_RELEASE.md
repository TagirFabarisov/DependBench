# 09 — Test plan, physics verification, performance and release gates

## 9.1 Fundamental definition of done

Passing tests is **necessary, not sufficient**. A release must meet physical/model invariants, reproducibility, typed fault semantics, API and adapter contracts, clean installation, documentation provenance and manual review of all scientifically sensitive assumptions. Do not report the model as empirically validated because it agrees with an established mass-balance equation.

Starting audit state: 89 RiskCPS tests + 57 FIBlock-Python tests passed on an Apple M4 in November 2026. On a nominal 7200 s horizon: ~0.140 s raw, ~0.237 s evaluated; 31.7 evaluations/s with 10 workers; full trace ~64,794 Python records; no observed memory growth. These are **reference measurements**, not mandatory platform-independent hard timing limits.

## 9.2 Test matrix by category

| ID | Test / observable acceptance |
|---|---|
| PHY-01 | Water conservation over long runs including surges, pumping, empty sump; residual scale-aware |
| PHY-02 | Methane closed-form constant Q,q solution, equilibrium, concentration bounded; unit conversion % ↔ fraction |
| PHY-03 | Methane released−exhausted−content change balance for nominal and failed ventilation |
| PHY-04 | Overlapping burst superposition: prior event end unchanged by later event; event volumes add exactly |
| PHY-05 | Identical deterministic source event schedule under dt/2, dt, 2dt; trajectory agreement with exact substeps |
| PHY-06 | Inflow physical-time correlation/surge-rate consistency across dt; documented sampling error envelopes |
| PHY-07 | Ventilation Q fault changes endogenous methane but not exogenous release schedule; no negative physical airflow |
| PHY-08 | Pump energized≠commanded≠discharging; electrical energy from energized power only; coast-down declining, non-negative flow |
| PHY-09 | Pump cutoff speed and nominal duty flow follow specified illustrative curve; full-flow plateau absent in new model |
| PHY-10 | Loss-of-signal policies (hold_last vs fail_safe) and exact timeout boundary; missing/zero/delayed distinct |
| PHY-11 | Interlock independent sensor/gate, own faults; true motor state used by methane electrical safety property |
| PHY-12 | Simultaneous-event ordering and sample-age behavior explicit independent of construction order |
| FI-01 | Every listed point accepts supported FIBlock fault families or rejects unsupported ones upfront |
| FI-02 | Unknown/inactive point error; value Bias on payload works; numeric Bias on message envelope rejected |
| FI-03 | Scheduled, activated, deactivated, first modified distinct; zero-effect bias activated but ineffective |
| FI-04 | Fault flag time series and causal tags agree with FIBlock log for deterministic and stochastic faults |
| FI-05 | t=0/off-grid onset semantics; `FailureProbability` regular polling, `FailureRate` physical-time event law |
| FI-06 | Campaign reuse/reset, multiple faults, chaining and repair; no RNG stream collision |
| API-01 | `simulate`, pair and many canonical public calls execute without paper-specific requirements |
| API-02 | `record` selections affect only recording overhead; same state, metrics and fault digests |
| API-03 | Result units, schema, signal registry, typed errors, save/load round-trip without pickle |
| API-04 | Same run in separate processes and parallel workers yields same semantic output; result order preserved |
| API-05 | Legacy public routes either preserve their documented semantics/profile or loudly reject incompatible use |
| SCI-01 | Existing P1–P5 constructed-trace verification (134 scenarios) still passes, with signal D1 corrected |
| SCI-02 | No implicit reward/qualification/attention/QDE in core; requirements optional, missing statuses preserved |
| ADP-01 | DSE adapter works via public API and exposes graph/metrics/provenance without hard-coded policy |
| ADP-02 | Gym DesignEnv passes official environment checker; deterministic reset/actions; optional install |
| DOC-01 | All 8 examples run, README setup works from clean environment, source parameters explicitly illustrative |
| PKG-01 | CI runs tests from installed wheels/sdists without sibling import paths; core import optional deps absent |
| REL-01 | `IMPLEMENTATION_COMPLIANCE_REPORT.md` maps every ID to file/function/test/log and deviations |

## 9.3 Tolerances and numerical test rules

Choose **scale-aware tolerances based on the numerical scheme and measured reference** and document them before writing assertion tests. Proposed starting contract for deterministic exact-update gas/water mass balances: `abs(residual_m3) <= 1e-9 * max(1, total_m3_processed)` for a 7200 s double-precision simulation (can be tightened if observed); exact same-seed/same-runtime traces expected bit-for-bit where ordering is deterministic. `dt/2` comparisons only require close agreement if event schedules, sampling protocols and physical time align; do **not** require identical sensor noise draws at different grids without a consistent continuous-time noise model. Fail tests for non-finite states, untraceable negative flow, inconsistent units, and accidental status substitution.

Construct independent reference computations for constant-flow methane decay, volume balance and pump-curve duty point; do not test the implementation solely by calling the same production helper and comparing it to itself.

## 9.4 Historical reference executions and versioned regeneration

Before refactor create a frozen baseline from audited `SEAMS2027` commit (`3089a32`) with at least `3 seeds × 4 architectures × (nominal + 4 fault campaigns)`; record software/model/fault/conditions/protocol versions, each run's final water level, methane peak, energized time, removed volume, activation digest and signal digest. Use this to prove **engineering-only** refactoring has not accidentally changed physics. When physical changes are approved, regenerate under a **different model profile and fixture name**; do not overwrite historical fixtures or claim continued numerical equality to old physics.

All old experimental results under the old physics are **archived**, not evidence of new-model scientific results. Do not reuse historical DSN/SEAMS “qualified” labels without rerunning with the new profile and defined campaign.

## 9.5 Performance gates

Add `scripts/benchmark.py` with warm-ups, >=10 repeated serial runs, medians/IQR, hardware/runtime/dependency versions, run conditions, record modes and FIBlock scenarios. Report at least nominal full trace, nominal minimal trace, one FIBlock fault, four dormant faults, save/load, and 1/4/10 worker throughput where hardware permits. Compare with the audit baseline on the **same machine** if available. No solver rewrite warranted from audit.

For v1, no unexplained >3× regression in the comparable full-trace 7200 s run on the audited environment; if baseline differs due to new physics/ventilation, isolate recording vs physics vs FIBlock overhead rather than hiding slowdown behind different workloads. A best-effort target is full-run throughput near original magnitude and a demonstrable performance benefit from column recording. The acceptance report must show real numbers, not an invented promised speedup. Memory must remain bounded over >=100 representative sequential runs. Parallel speedups are measured, not guaranteed.

## 9.6 Package, license and distribution

- Fix FIBlock package version mismatch (`pyproject` 0.1.0 vs module 0.2.0) **with correct upstream version policy and explicit permission**, use installable version/tag or documented direct package dependency. FIBlock must not be duplicated or vendored silently.
- RiskCPS installable from clean virtual environment with declared dependency. CI tests installed package, not `PYTHONPATH=../FIBlock-Py/src`.
- `pip install riskcps[gym]` works if optional Gym adapter provided; `import riskcps` does not import Gym, Qt, PyTorch or a DSE project.
- License choice (proposed Apache-2.0) belongs to owner. No license text is added or repository made public/pushed without sign-off.
- Ship README, API guide, physical-equation and parameter table, FIBlock quick-start, documented scenario/fault sample catalogue, changelog with physics-version bump, `CITATION.cff`/citation guidance, model limitations, tests and contribution instructions.
- Python version support must be **tested**; audit covered Python 3.9.6. Do not claim 3.10–3.13 support without CI evidence; avoid adding syntax unavailable to explicitly supported minimum.

## 9.7 Required final report format

`IMPLEMENTATION_COMPLIANCE_REPORT.md` must include: starting and ending SHA/branch and dirty state, source version; owner-approved decision version; each test ID with test name and result; list of modified files and API changes; source/profile parameter table with illustrative/validated label; measured performance; installation proof; all examples execution proof; FIBlock upstream changes; compatibility/migration notes; limitations and deviations; any blocked scientific decision. Every line item must be verifiable. Do not call incomplete code 'done'.
