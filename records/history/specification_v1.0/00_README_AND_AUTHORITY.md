# RiskCPS 2026 — Complete implementation specification package

**Draft v1.0 — 10 November 2026**  
**Purpose:** build a dependable-CPS research exemplar that is valuable independently of any optimization or publication method.  
**Source baseline:** `RiskCPS` branch `SEAMS2027`, commit `3089a32`; FIBlock-Python commit `7a32825`. This package is based on the 10 November repository audit (`report.md`) and physical-model investigation (`PHYSICAL_MODEL_REFERENCES.md`). They are *evidence of the starting state*, not executable instructions.  
**Status:** complete **implementation-design draft**, with explicit scientific approval gates in `01_DECISIONS_AND_SCOPE.md`. It is **not an authorization to invent missing scientific parameters or implement unapproved physical behavior**.

## What this project is

RiskCPS is a Python-native, independently installable, fast, configurable and reproducible **mine-pump CPS benchmark**. Its value is the interaction of an executable physical plant, sensors, communications, supervisory control, actuators, safety interlocks, a ventilation component, fault injection, and externally selectable architectures. Researchers should be able to construct the system, inject FIBlock-Python faults, run nominal and faulty experiments, inspect signals and fault flags, and connect external testing, verification, DSE or RL methods **without changing core source**.

**Not** an attention-DSE, QDE, DSN, SEAMS or RL implementation. Never import a research optimizer from the core. Do not force the use of any P1–P5 monitor, scalar reward or qualification verdict to run a simulation. A paper-specific study can consume the core results as an optional external client.

## Documents and reading order

| File | Binding topic |
|---|---|
| `00_README_AND_AUTHORITY.md` | mission, governance, requirements hierarchy |
| `01_DECISIONS_AND_SCOPE.md` | scientific decisions, proposed parameters, approval gates, explicit exclusions |
| `02_SYSTEM_AND_ARCHITECTURE.md` | component graph, variants, state ownership, execution timing |
| `03_METHANE_AND_VENTILATION.md` | gas mass balance, gas release, ventilation faults, numerical rules |
| `04_WATER_PUMP_CONTROL_AND_INTERLOCK.md` | hydraulic, electrical, control, communication-loss behavior |
| `05_FIBLOCK_NATIVE_INTEGRATION.md` | actual FIBlock boundary, typed fault points, lifecycle, flags, event log |
| `06_PUBLIC_API_AND_DATA_CONTRACTS.md` | exact proposed user API, validation, result schema, persistence, seeds |
| `07_PROPERTIES_AND_EVIDENCE_BOUNDARY.md` | physical measurement versus optional monitors, study wrappers and provenance |
| `08_ADAPTERS_EXAMPLES_AND_USABILITY.md` | thin DSE / Gymnasium adapters, mandatory executable examples |
| `09_VERIFICATION_PERFORMANCE_AND_RELEASE.md` | exact acceptance tests, reproducibility, timing, package/release gates |
| `10_IMPLEMENTATION_PLAN_AND_TRACEABILITY.md` | implementation order, defect crosswalk, test traceability, handoff report |
| `11_CLAUDE_MASTER_INSTRUCTION.md` | single copy/paste execution instruction, with science gates |
| `12_GLOSSARY_AND_SCHEMAS.md` | names, units, status semantics, schema/version rules |
| `13_CONSOLIDATED_APPROVAL_SHEET.md` | one-page approval of proposed scientific choices |

## Precedence and change control

1. **User-approved scientific decisions in `01` take precedence.** If unapproved or contradictory, stop *that affected scientific implementation* and record the conflict; continue independent engineering milestones.
2. Exact functional contracts in files `02`–`09` take precedence over illustrative pseudocode and examples.
3. Existing `SEAMS2027` source code is authoritative only as a description of pre-refactor behavior. Reuse correct mechanisms; do not preserve defects or unsupported assumptions just because tests currently pass.
4. Original audit and physical-reference report describe evidence and suggested architecture. Their **recommendations** do not override this package.
5. Historical manuscripts, old chat handovers, code comments and prior results never authorize new scientific choices.
6. The implementer may choose internal naming, organization, algorithms that preserve specified semantics, and tests, provided public contracts, scientific behavior and accepted performance are satisfied. Record deviations before implementing if they alter observable behavior.

**No hidden defaults.** Every quantity affecting dynamics, fault semantics, thresholds or stochastic distributions has a documented name, unit, source/status, allowed range, default, and serialization field. New defaults cannot be selected solely to obtain favorable benchmark pass rates.

## Nonnegotiable invariants

- Simulation and fault-injection are **independent of paper methodology**.
- One public `simulate(...)` path drives all front ends; no separate physics path for viewers, adapters or paper-specific evaluation.
- FIBlock-Python is the *only implementation of fault events/effects*. RiskCPS owns wiring, legal target typing, signal propagation, recordings and experiment orchestration.
- No silent fault omissions, clipping, type coercion or missing-signal replacement.
- A configured fault, an activated fault, and a fault that actually changed a value are three distinct observations.
- Exogenous randomness is shared across matched runs; **endogenous** quantities may differ between architectures (in particular, methane concentration may differ when ventilation differs).
- No bare scalar score constitutes safety or qualification.
- Versioned metadata identify physics profile, experiment protocol, requirement version, code commit and FIBlock version.
- Test and documentation claims must reflect executed verification, not plans.

## Acceptance definition

The release is complete only after the acceptance matrix in `09`, the demonstration programs in `08`, clean-environment installation and all applicable old/new tests pass, and the implementer provides evidence in `IMPLEMENTATION_COMPLIANCE_REPORT.md`. The implementer is *not* permitted to declare science validated because tests are green, or the paper's DSN results valid because an adapter runs.

## Versioning principle

Establish two independent identifiers: (1) **software package version** (SemVer), and (2) **physical model version** (explicit monotonic profile identifier). Physics or stochastic-law changes require a new physical-model version and regeneration of reference executions. A compatible API refactor with unchanged physics may retain the physical-model version. Earlier experiment results are archival and must not be silently relabeled.
