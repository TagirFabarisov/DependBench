# 10 — Complete implementation plan, task sequencing and audit crosswalk

## 10.1 Rules

The implementer may commit and self-test **bounded engineering milestones**. A scientifically unapproved parameter choice is a blocker for *that specific physical change*, not permission to guess it. Do not request approval for routine naming, refactoring, helper functions, internal state representation or straightforward test additions. Proceed autonomously with unblocked work, record blockers clearly in compliance report. Preserve historic branch and user data.

## 10.2 Milestones with concrete acceptance

### M0 — Safeguard code and establish installable baseline

1. Record `git status`, current SHA for RiskCPS and FIBlock; secure all four unpublished `SEAMS2027` commits locally using a backup branch/tag and optional `git bundle` (do **not** force-push/merge/delete branches).
2. Make read-only copies of both audit files inside `docs/audits/` if owner has supplied them; retain source references. Create `docs/spec/` containing all approved spec files, decision version, README linking them.
3. Execute and log 89 RiskCPS / 57 FIBlock original tests; establish frozen archive baseline fixture from `09` (immutable old profile).
4. Fix install/package metadata only as permitted; handle FIBlock dependency version clearly, never hack `sys.path` for release.
5. Acceptance: clean package imports and test baseline; preservation of old SHA and historical fixtures proven.

### M1 — Core correctness and deterministic timing

Correct audit D1 (monitors/viewers true motor state), D3 (total water inflow includes surges), D4 (visible hysteresis), D5 (explicit scheduler priority), D6 (remove pump dependency on controller constant). Fix FIBlock L3 campaign validation/reset, L6 onset t=0, L7 random stream name collision where not yet dependent on physical sampling choice. Add independent unit/regression tests for each. Maintain compatibility or document approved timing differences. Acceptance: PHY-01, PHY-12, FI-02, FI-06, SCI-01 provisional coverage; historical fixture diff explained.

### M2 — FIBlock point layer and complete fault visibility

Move injection point declaration into actual connection wiring; implement typed point registry, public `injection_points`, campaign binding/validation, payload-safe link injection, fault flags/intervals and provenance; keep FIBlock actual fault classes and trigger behavior. Coordinate any upstream generic log helper without blocking RiskCPS core unnecessarily. Apply fixed-grid advancement only after `S08` approved. Acceptance: FI-01..FI-06 with cases from `05`.

### M3 — Unified core API, architecture and result

Create one architecture/conditions validation layer and one system build; `simulate`, pair and batch with immutable Result; column/sparse event record formats; deterministic serialization and version metadata; graph export and registry; keep old import paths as deprecated wrappers. Move optional requirements/studies out of the core, without changing monitor mathematics. Acceptance: API-01..API-05; SCI-01..SCI-02; reference fixture equivalence for unchanged physical profile; `examples/01,02,04,08` work.

### M4 — Scientific physical-model changes (only after owner sign-off)

Implement approved `03` gas/ventilation model and `04` pump, interlock, controller stale-data semantics with explicit physical profile and parameter provenance. Prevent source event rescheduling on overlaps, preserve matched exogenous inputs, use physically time-consistent inflow/randomness. Introduce ventilation injectable signal, alternative policy types, and revised pump dynamics. Migrate old model as named legacy profile where technically feasible; do not pretend old and new execution outputs should match. Acceptance: PHY-02..PHY-11; verified benchmark physical profile and documented limitations; new fixtures generated with new model version.

### M5 — Optional monitor and study separation

Retain requirements as explicitly optional, with typed per-obligation outcomes and fixed/verifiable pair protocols; move study rewards, fixed campaigns, qualification, search interface under optional study/compatibility module. No QDE, RL learner or hard-coded global/local search in core. Acceptance: SCI-01..SCI-02, ADP-01; all constructed-trace verification passes.

### M6 — Plain-data and Gymnasium design-selection adapters

Create thin generic DSE adapter and Gym `DesignEnv` using only public simulation/result API. Include optional dependencies and Gym environment checker. **Do not** implement runtime-control `ControlEnv` without separate signed decision on controller authority/observations; it is a nonblocking deferred feature. Acceptance: ADP-01..ADP-02 and examples 05,06; no adapter dependency from core.

### M7 — Documentation, regression, release readiness

Make eight runnable examples and API/physical model docs; remove or explicitly archive broken `seams_milestone.py` and stale calibration scripts; package test on install; publish-ready dependency/license checks, CI and benchmark script. Acceptance: all IDs `09`; full independent reproduction, performance comparisons and comprehensive `IMPLEMENTATION_COMPLIANCE_REPORT.md`. **Do not push/publish without permission.**

## 10.3 Defect and limitation crosswalk — audit → specification → tests

| Audit item | Required correction/document | Tests |
|---|---|---|
| D1 old methane monitors and viewers use command | `04` true electrical state, `07` optional monitors | PHY-11, SCI-01 |
| D2 per-step inflow persistence | `03` physical-time correlation | PHY-06 |
| D3 surges excluded from inflow series | `03`, `04`, `06` total inflow and balance | PHY-01 |
| D4 interlock hysteresis hidden | `01:S07`, `04` explicit config | PHY-11, API-01 |
| D5 event ordering by construction | `02` deterministic priority, sample timing | PHY-12 |
| D6 pump imports controller constant | `02`, `04` independent actuator input | API-01 |
| M1 indefinite stale readings/command | `01:S06`, `04` policies and timestamps | PHY-10 |
| M2 ideal interlock | `01:S07`, `04`, `05` faultable gate | PHY-11, FI-01 |
| M3 simplified hydraulics | `04` clearly scoped single-pump curve | PHY-08, PHY-09 |
| M4 constant untouchable ventilation | `03` observable/injectable ventilation | PHY-07 |
| M5 no redundant variants | `01:S10` explicit v1 exclusion, future path | DOC-01 |
| M6 constant scenario within run | `03` optional scheduled source/ventilation input | PHY-04 |
| M7 inert online/stuck flags | `04` remove or explicit status; no hidden safety logic | PHY-10 |
| M8 only one fault in SEAMS wrapper | `05`, `07` arbitrary FIBlock campaigns | FI-06 |
| L1 FIBlock packaging/version mismatch | `09` clean installation | PKG-01 |
| L2 numerical value fault on Message crashes | `05` payload-level typing | FI-02 |
| L3 unknown point and stale Campaign state | `05` typed validation/reset/clone | FI-02, FI-06 |
| L4 no fault interval helper | `05` log-to-intervals | FI-03, FI-04 |
| L5 failure probability host event dependent | `01:S08`, `05` fixed fault clock | FI-05 |
| L6 t=0 fault only later active | `05` initial advance | FI-05 |
| L7 RNG namespace collision | `05`, `06` disjoint streams | FI-06, API-04 |
| L8 FIBlock idle polling overhead | `09` measure; optimize only with proof | PERF-REPORT |
| L9 few injection points | `02`, `05` typed connection registry | FI-01 |
| V1 unvalidated full-flow coast-down | `01:S05`, `04` physical model/profile | PHY-08..09 |
| V2 arbitrary unbounded methane bursts | `01:S03`, `03` finite volume/seeded episodes | PHY-04..05 |
| V3 harsh environment | `03` profile exposure reporting; no tune to pass | DOC-01 |
| V4 illustrative physical parameters | `01:S02`, `03`, `04` parameter source table | DOC-01 |
| V5 regulatory reference unverified | `01:S12`, `07` qualified language | DOC-01 |
| V6 sensor white noise/response | `02`,`04` assumptions, separate sensors | PHY-11 |
| V7 1s electrical-state grid | `02` time semantics and `09` sensitivity | PHY-12 |

## 10.4 Dependencies and release gate

- M0->M1; M1->M2; M2->M3; M3->M4 and M5; M5->M6; M4+M5+M6->M7. Engineering work can continue in parallel where interfaces are frozen; avoid splitting into divergent simulation backends.
- **Do not** begin new-physics M4 until user approval of S02, S03, S04 details, S05, S06, S07, S08 and license before actual distribution. Other stages do not need paper-method approval.
- At each milestone record SHA, tests, measured behavior changes, remaining blockers; keep commit boundaries small enough to revert; no “all green” based on running only a subset.
- The final compliance report must include a **row for every test ID and audit finding**, even those explicitly scoped out, explaining status and evidence.
