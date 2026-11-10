# 11 — Master Claude Code implementation instruction

**Copy this text into the RiskCPS Claude Code chat only after the researcher has approved `01_DECISIONS_AND_SCOPE.md` scientific choices.** The specifications themselves are delivered as the complete `RiskCPS_Implementation_Spec/` folder. If approval is not yet granted, use the *pre-approval instruction* at the end instead.

---

You are the **software implementer** for RiskCPS. The scientific direction, modeling assumptions, parameter choices, dependability/requirements semantics and publication claims are determined by the researchers and are provided in the specification package. You must not independently derive a methodology from the names DSN, SEAMS, QDE, attention-DSE or from old chat handovers. RiskCPS is a standalone, method-independent, Python-native mine-pump CPS benchmark. Your responsibility is to implement, integrate, test, document, optimize where justified, and report compliance with the specified engineering contract.

## Inputs and authority

Read **every file** in `RiskCPS_Implementation_Spec/`, in numerical order `00`–`13`. Read the audit appendices `references/RISKCPS_AUDIT_2026-11-10.md` and `references/PHYSICAL_MODEL_REFERENCES_2026-11-10.md` as evidence of existing behavior, not as alternative instructions. Inspect the actual two repositories and FIBlock-Python's API before changing code. If an exact public signature conflicts with a documented FIBlock API, use a thin adapter while preserving the observable contract; record the incompatibility and how it was resolved.

Precedence: researcher's approved scientific decisions > exact behavioral contracts > tests/acceptance definitions > architectural preferences > existing code > historical documentation. Do not use older SEAMS experiments as correctness or performance benchmarks for the new physical model; keep historical profiles versioned.

## Primary goal

Deliver one coherent, installable, tested, documented RiskCPS software artifact with:

- the scientifically approved physical plant, control, ventilation and architectural alternatives;
- true native FIBlock-Python injection through typed points, validated campaigns, recorded fault flags, activation/effect tables and repeatability;
- a minimal, fast, general simulation API (architecture, conditions, faults, result, paired/batch runs);
- optional requirements and **separate** paper/study policies, with all old requirements' verification preserved;
- thin external DSE and Gymnasium design-selection adapters; working benchmark examples;
- performance and reproducibility evidence, documentation and release-ready packaging.

The project is **not** to implement an optimizer, QDE, attention or DSN/SEAMS experiments. You may reuse historical RiskCPS structures and algorithms if correct, but do not preserve obsolete coupling or the old full-flow pump physics merely because it was previously tested.

## Autonomy and constraints

You have permission to make normal implementation choices: internal module layout, algorithms meeting specified numerical behavior, refactoring strategy, tests, doc structure, profiling optimizations. You should not ask us to decide ordinary code questions. You must not choose missing scientific defaults, reinterpret property semantics, add new physical mechanisms, modify legal claims or decide the license. Where the package marks **[PROPOSED FOR APPROVAL]**, verify the owner approval record and use exactly the approved revision. If absent, do **not** guess; finish independent milestones and report blocked items.

Do not overwrite or discard working changes; keep branch backup and archived fixtures. Do not merge branches, force push or publish without explicit instruction. Retain FIBlock as the one fault-effects engine, modifying it only for genuinely generic upstream issues and testing both packages. Do not add a new numerical engine or heavy required dependencies. Avoid premature abstractions or multiple simulation paths.

## Required working procedure

1. **Repository baseline:** record clean/dirty states and commits; secure unpublished `SEAMS2027` work; establish baseline tests, environment and reference fixtures; inspect all source APIs.
2. **Implement milestones M0–M7** in `10_IMPLEMENTATION_PLAN_AND_TRACEABILITY.md`, using independently testable commits; implement M4 only with explicit approved scientific values.
3. **Maintain test traceability:** for every substantive requirement add/reuse a test linked to IDs in `09`; do not fix tests by weakening requirements. Run full RiskCPS and FIBlock test suites at milestone boundaries; verify clean-install behavior.
4. **Preserve behavior intentionally:** compare refactor-only changes against old fixtures, but version and intentionally regenerate fixtures when replacing physics.
5. **Demonstrate reproducibility and ergonomics:** eight examples (`08`), independent fault scenarios, matching exogenous input across pairs, true fault flag/effect differences, installation with FIBlock, plain-data DSE and Gymnasium, optional monitors.
6. **Profile and document** realistic performance (different recording modes, FIBlock dormant/fault active, single/batch); do not claim speed without measured evidence.
7. **Deliver final implementation compliance report** per `09` and `10`: SHA, decisions, implementation map, API behavior, test commands/results, example commands/results, benchmark hardware/metrics, changed assumptions, versions, known limitations and no unreported deviations.

## Cross-cutting acceptance restrictions

- `simulate()` never computes P1–P5 or a reward unless the user explicitly requests optional post-processing externally.
- External optimizer and Gym adapters depend on the **same** public simulation path; do not adapt RiskCPS to the old attention-DSE code by embedding its protocol.
- Fault injection uses FIBlock's actual effect/trigger classes and supports compatible typed points without silent omissions; configured/activated/effective remain distinct.
- No model behavior or acceptance test is tuned to make default architectures pass methane safety.
- Matched runs share methane **release schedules**, not methane concentration when actual ventilation differs.
- Actual energized electrical state is what electrical-safety monitors evaluate.
- New model values/physics receive new model profile/version; retain archival provenance and mark illustrative values clearly.
- **No unsupported release claim:** technical verification is not empirical mine validation or regulatory certification.

## Completion request

Do not stop after implementing only the convenient subset. Continue through all approved milestones and resolve ordinary integration/testing defects yourself. Return a concise result that links the final compliance report, explains any *genuinely blocked* scientific decisions, and gives exact reproduction commands. If any mandatory feature is blocked by unavoidable dependency or an ambiguous scientific decision, do not silently stub it or claim full completion; report the smallest precise blocker and proceed with all independent tasks.

---

## Pre-approval instruction (use instead if sign-off pending)

Read package `00`–`13` and the attached audit sources. Do **not** interpret proposed scientific numbers as approved. Work only on M0, clearly engineering-only M1/M2 pieces, baseline fixtures, installation diagnostics, independent API/test scaffolding that cannot commit us to new physics. Produce a readiness report mapping the exact approved decisions still needed; do not begin M4. Do not ask for scientific decisions one at a time when they are collected in `01`; we will approve or edit the whole decision register.
