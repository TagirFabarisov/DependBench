# 07 — Property monitors, evaluation evidence, study independence

## 7.1 Principle

**A simulator is not a qualification authority.** `simulate` returns behavior and raw physical metrics; independent optional analysis evaluates behavior against user-supplied or example requirements. There must be no mandatory reward, P1–P5 head, qualification status, QDE object, DSN/SEAMS assumption, or attention model inside the core. Benchmark users may implement alternative temporal logic, FMEA, statistical testing, reachability, assurance or DSE without a fixed property vocabulary.

## 7.2 Separate three result levels

1. **Physical execution:** model profile, architecture, conditions, fault campaign, seed, time-stamped signals, events, fault activation/impact and deterministic physical metrics. Core output.
2. **Optional requirement analysis:** an explicitly selected and versioned monitor set consumes one run or a matched collection, producing individual property outcomes and supporting evidence/coverage. `requirements.evaluate(results, requirement_set=...)` is a recommended convenience; it should not rerun or mutate simulation.
3. **Study policy:** experimental protocol, prescribed operating/fault domain, number of realizations, qualification verdict, objective/reward, aggregate search selection. This belongs under `studies/` or a separate external client; not enforced by RiskCPS's runtime.

## 7.3 Preserve existing monitors without retroactive semantic changes

The repository contains original five monitors and newer P1–P5, where P1/P2 are qualification obligations and P3/P4 relational characterizations; P5 is exploratory in the prior case study. There is also existing hard-safety, matching and evidence-status machinery, validated against 134 constructed scenarios and two brute-force evaluators per audit.

- Preserve the *intent and definitions* of current requirements as **versioned optional examples**; do not silently rewrite P1–P5 when implementing new physical dynamics.
- Correct factual signal mismatch D1: methane electrical safety must observe actual `pump.energized` plus true environmental methane, not `pump.command` or hydraulic flow. Existing old monitors and viewers must be brought into alignment or prominently marked as legacy.
- If revised physics changes traces and outcomes, report this as a new **model profile**, not a new requirement definition unless a new specification explicitly changes that monitor.
- Keep quantitative STL margins and relational HyperSTL evaluations as optional evaluators; matched-pair checks remain explicit, not assumed from equal seed alone.
- No code in core should interpret one positive margin as proof of safety across untested conditions.

## 7.4 Outcomes, status and provenance

For optional monitor evaluation, use per-property records with:

```
property_id, requirement_version, role, operating/fault context,
input_run_ids, matched_pair_verified, robustness_or_measure (nullable),
status, reason (nullable), sample_count/coverage,
evaluation_timestamp_or_version
```

Allowed statuses must preserve existing distinctions: `satisfied`, `violated`, `not_exercised`, `pending`, `undefined`. Do not use a dummy numerical margin for not-exercised/undefined. `undefined` indicates cannot compute for supplied evidence; `pending` indicates not yet resolved under the evaluation protocol; `not_exercised` is coverage information. A violation under one sampled execution cannot be relabeled merely because another passes.

`qualified` can be computed by **an externally supplied study campaign** from explicit mandatory-property statuses and coverage rules, but it must be labeled `qualified_on_specified_evaluated_evidence`, not universal, statistical or regulatory certification. Never reconstruct qualification solely by signs of composite margins. RiskCPS must not force a campaign of 1, 2 or N realizations or an arbitrary fault catalogue.

## 7.5 Data contracts for external scientific methods

A generic evaluator can request:

- architecture choices and typed dependency graph;
- summary metrics with units, selected signals, fault activation/reach metadata;
- optional requirement results evaluated *after* simulation;
- full execution/requirement provenance.

The receiving optimizer decides its utility, constraints, preferences and candidate selection. Neither core nor adapter must compute a universal reward or Pareto frontier. The existing IECON reward is a **study-defined** objective, not a core RiskCPS fact. DSN QDE theory must not leak into the runtime library.

## 7.6 Regression and responsibility boundaries

The set of 134 constructed-trace verification tests must remain passing after moving optional monitors. Old study record layouts should have a documented migration or archived compatibility reader. Test monitor values on synthetic traces independent of simulator physics; test physical wiring separately; test study decisions on controlled evidence records separately. This makes regressions attributable rather than hiding them in one end-to-end reward number.

Explicit docs sentence: "RiskCPS provides a configurable executable benchmark and finite simulation evidence. It does not establish certification, regulatory compliance, or universal dependability guarantees."
