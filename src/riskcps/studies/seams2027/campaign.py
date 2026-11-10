"""Campaigns: the fixed qualification campaign and the architecture-informed
exploration plan.

Qualification (P1, P2) uses a campaign specified independently of any
exploration-time choice: fixed operating scenario, fixed environmental
realisations, fixed fault scenarios on every injection point the design offers.
Exploration may instead inject where the design's dependency graph says a fault
can reach a critical function, ranked by reach and shared dependency; that plan
never decides qualification.

The design-level reward is taken over the same fixed nominal executions, never
over whichever exploration-time fault experiment ran last.
"""
from __future__ import annotations

from statistics import mean
from typing import Any, Dict, List, Optional

import numpy as np

from .architecture import build_graph, fault_locations, rank_fault_locations
from .design import Design
from .evaluate import EvaluationRecord, evaluate, nominal_faulty_pair
from ...requirements.seams_p1_p5 import REQUIREMENTS, RequirementParameters
from .reward import REWARD, RewardParameters
from .scenarios import FAULT_CATALOGUE, OPERATING_SCENARIOS, FaultScenario, fault_scenario, point_kind
from ...requirements.stl import Robustness, forall

CAMPAIGN_VERSION = "seams-qualification-2026-10-16"
# one representative fault type per location kind, injected after the system has settled (PROVISIONAL membership)
QUALIFICATION_FAULTS = {"sensor": ["sensor_bias", "sensor_dropout"], "link": ["link_loss", "link_delay"],
                        "actuator": ["pump_capacity_loss"], "control": ["command_stuck_on"]}
QUALIFICATION_ONSET, QUALIFICATION_DURATION = 1800.0, 1800.0


def qualification_campaign(design: Design) -> List[FaultScenario]:
    """Every injection point of the design × the representative fault types of its kind."""
    out = []
    for point in sorted(fault_locations(build_graph(design))):
        for ft in QUALIFICATION_FAULTS[point_kind(point)]:
            out.append(fault_scenario(point, ft, QUALIFICATION_ONSET, QUALIFICATION_DURATION))
    return out


# Coverage policy for the response obligation (P1b/P2b (ii)). D21, AGREED 16 Oct 2026: "none".
#   "none"     a design is not disqualified because it prevented the water from reaching the
#              demand level (the response obligation is then not exercised and reported as such);
#   "nominal"  at least one nominal execution must have exercised the response obligation;
#   "all"      every execution of the campaign must have exercised it.
RESPONSE_COVERAGE_POLICY = "none"
MANDATORY = {"P1": ("P1a", "P1b_response", "P1b_accumulation"), "P2": ("P2a", "P2b_response", "P2b_accumulation")}
STATUSES = ("satisfied", "violated", "not_exercised", "pending", "undefined")


def _status_counts(outcomes: List[Dict[str, Any]]) -> Dict[str, int]:
    return {st: sum(1 for o in outcomes if o["status"] == st) for st in STATUSES}


def aggregate(outcomes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Campaign aggregation of one requirement over its executions. Precedence:
    any violated execution → violated; otherwise any undefined → undefined;
    otherwise any pending → pending; otherwise any execution whose obligation was
    not exercised as a whole (a fault-injection execution whose fault never
    activated) → not_exercised; otherwise satisfied. Every execution is counted in
    ``statuses``; nothing is dropped because another execution satisfied the
    requirement. ``margin`` is the minimum of the graded margins (a summary, not
    the verdict). An execution whose composite is satisfied with a not-exercised
    conditional component (the response obligation when demand was prevented)
    counts as satisfied here: that distinction is made inside the execution."""
    counts = _status_counts(outcomes)
    graded = [o["margin"] for o in outcomes if o["margin"] is not None]
    if not outcomes:
        status = "undefined"
    elif counts["violated"]:
        status = "violated"
    elif counts["undefined"]:
        status = "undefined"
    elif counts["pending"]:
        status = "pending"
    elif counts["not_exercised"]:
        status = "not_exercised"
    else:
        status = "satisfied"
    return {"status": status, "margin": min(graded) if graded else None, "executions": len(outcomes), "statuses": counts}


def qualification_decision(p1: List[Dict[str, Any]], p2: List[Dict[str, Any]], hard: List[bool],
                           response_coverage: str = RESPONSE_COVERAGE_POLICY) -> Dict[str, Any]:
    """The qualification verdict from the per-execution outcomes (P1 over the nominal
    executions, P2 over the fault-injection executions, the hard-safety flags).
    ``not_qualified``: a hard violation or a violated requirement. ``incomplete``: no
    violation, but unresolved mandatory evidence (undefined or pending outcome, a
    fault-injection execution whose fault never activated, or the response-coverage
    policy not met). ``qualified``: everything satisfied, every prescribed fault
    activated, policy met. Reasons are listed; coverage of the response obligation is
    reported whatever the policy."""
    a1, a2 = aggregate(p1), aggregate(p2)
    any_hard = any(hard)

    def comp(o, k):
        return o.get("detail", {}).get("components", {}).get(k, {})

    exercised_nominal = sum(1 for o in p1 if comp(o, "P1b_response").get("status") in ("satisfied", "violated"))
    exercised_fault = sum(1 for o in p2 if comp(o, "P2b_response").get("status") in ("satisfied", "violated"))
    coverage = {"policy": response_coverage, "nominal_executions": len(p1), "nominal_exercising_response": exercised_nominal,
                "fault_executions": len(p2), "fault_exercising_response": exercised_fault,
                "response_not_exercised": sum(1 for o in p1 + p2 for k in ("P1b_response", "P2b_response") if comp(o, k).get("status") == "not_exercised"),
                "response_pending": sum(1 for o in p1 + p2 for k in ("P1b_response", "P2b_response") if comp(o, k).get("status") == "pending"),
                "pending_response_instances": sum(comp(o, k).get("coverage", {}).get("pending_instances", 0) or 0
                                                  for o in p1 + p2 for k in ("P1b_response", "P2b_response")),
                "demand_instances": sum(comp(o, k).get("coverage", {}).get("demand_instances", 0) or 0
                                        for o in p1 + p2 for k in ("P1b_response", "P2b_response")),
                "faults_not_activated": sum(1 for o in p2 if o["status"] == "not_exercised")}
    if response_coverage == "none":
        coverage_met = True
    elif response_coverage == "nominal":
        coverage_met = exercised_nominal >= 1
    elif response_coverage == "all":
        coverage_met = exercised_nominal == len(p1) and exercised_fault == len(p2)
    else:
        raise ValueError(f"unknown response-coverage policy {response_coverage!r}")
    reasons = []
    if any_hard:
        reasons.append("hard methane-safety violation on at least one execution")
    for name, agg in (("P1", a1), ("P2", a2)):
        st = agg["statuses"]
        if agg["status"] == "violated":
            reasons.append(f"{name} violated on {st['violated']} execution(s)")
        elif agg["status"] == "undefined":
            reasons.append(f"{name} undefined on {st['undefined']} execution(s): evidence missing or invalid" if agg["executions"]
                           else f"{name}: no execution")
        elif agg["status"] == "pending":
            reasons.append(f"{name} pending on {st['pending']} execution(s): a mandatory obligation cannot be observed within the horizon")
    if coverage["faults_not_activated"]:
        reasons.append(f"{coverage['faults_not_activated']} fault-injection execution(s) without an activated fault")
    if not coverage_met:
        reasons.append(f"response-coverage policy '{response_coverage}' not met")
    if any_hard or a1["status"] == "violated" or a2["status"] == "violated":
        status = "not_qualified"
    elif reasons:
        status = "incomplete"
    else:
        status = "qualified"
    return {"status": status, "qualified": status == "qualified", "reasons": reasons, "coverage": coverage, "p1": a1, "p2": a2,
            "hard_safety_violation": any_hard}


def _component_summary(outcomes: List[Dict[str, Any]], names) -> Dict[str, Any]:
    out = {}
    for k in names:
        comps = [o["detail"]["components"][k] for o in outcomes if k in o["detail"].get("components", {})]
        graded = [c["value"] for c in comps if c["value"] is not None]
        out[k] = {"min": min(graded) if graded else None, "graded": len(graded), "executions": len(comps),
                  "statuses": {st: sum(1 for c in comps if c["status"] == st) for st in ("satisfied", "violated", "not_exercised", "pending", "undefined")}}
    return out


def qualify(design: Design, seeds: List[int], scenario_name: str = "nominal",
            req: RequirementParameters = REQUIREMENTS, rp: RewardParameters = REWARD,
            response_coverage: str = RESPONSE_COVERAGE_POLICY, profile: Optional[str] = None) -> Dict[str, object]:
    """Qualification against the fixed campaign: the executions are run and the
    verdict is :func:`qualification_decision` on their outcomes (see there). q1/q2
    are the minimal graded margins, kept as summaries. P4 per fault = min over its matched pairs, P4 for the design = min
    over the campaign's faults (provisional aggregation). The design reward is the
    mean over the nominal executions, per component."""
    scenario = OPERATING_SCENARIOS[scenario_name]
    faults = qualification_campaign(design)
    records: List[EvaluationRecord] = []
    p1, p2, p4 = [], [], {}
    hard, rewards = [], []
    for seed in seeds:
        nominal = evaluate(design, scenario, None, seed, req=req, rp=rp, profile=profile)
        records.append(nominal)
        p1.append(nominal.properties["P1"])
        hard.append(nominal.hard_safety_violation)
        rewards.append(nominal.reward_components)
        for f in faults:
            _, injected, outcome = nominal_faulty_pair(design, scenario, f, seed, nominal=nominal, req=req, profile=profile)
            records.append(injected)
            p2.append(injected.properties["P2"])
            hard.append(injected.hard_safety_violation)
            p4.setdefault(f.fault_id, []).append(Robustness(outcome.margin, outcome.detail.get("robustness", {}).get("witness_time"),
                                                            coverage={"pair": outcome.detail.get("traces"), "coverage": outcome.detail.get("coverage")},
                                                            undefined=outcome.detail.get("undefined"), status=outcome.status))
    decision = qualification_decision(p1, p2, hard, response_coverage)
    a1, a2, any_hard = decision["p1"], decision["p2"], decision["hard_safety_violation"]
    comp1, comp2 = _component_summary(p1, MANDATORY["P1"]), _component_summary(p2, MANDATORY["P2"])
    p4_per_fault = {k: forall(v) for k, v in p4.items()}
    p4_design = forall(list(p4_per_fault.values()))
    components = ("service_value", "operation_cost", "architecture_cost", "total")
    return {"campaign_version": CAMPAIGN_VERSION, "physics": records[0].physics if records else None,
            "verdict_scope": "qualified_on_specified_evaluated_evidence", "design_id": design.design_id, "subspace_id": design.subspace_id,
            "q1": a1["margin"], "q2": a2["margin"], "p1": a1, "p2": a2, "hard_safety_violation": any_hard,
            "qualified": decision["qualified"], "status": decision["status"], "reasons": decision["reasons"], "coverage": decision["coverage"],
            "p1_components": comp1, "p2_components": comp2,
            "p4_per_fault": {k: v.to_dict() for k, v in p4_per_fault.items()},
            "p4_design": p4_design.to_dict(),
            "reward": {k: float(mean(r[k] for r in rewards)) for k in components},
            "campaign": {"scenario": scenario_name, "seeds": list(seeds), "faults": [f.fault_id for f in faults],
                         "onset": QUALIFICATION_ONSET, "duration": QUALIFICATION_DURATION},
            "requirements": req.to_dict(), "reward_parameters": rp.to_dict(), "records": records}


def exploration_fault_plan(design: Design, budget: int, fault_types: Optional[List[str]] = None,
                           reserve_random: int = 1, seed: int = 0) -> List[FaultScenario]:
    """Architecture-informed selection of ``budget`` fault scenarios for exploration:
    injection points ranked by structural reach and shared dependency, one
    representative fault type each, with ``reserve_random`` slots drawn uniformly
    from the remaining locations so the selection does not only confirm itself."""
    import random
    ranked = rank_fault_locations(build_graph(design))
    chosen, rest = ranked[:max(0, budget - reserve_random)], ranked[max(0, budget - reserve_random):]
    rng = random.Random(seed)
    chosen = chosen + rng.sample(rest, min(reserve_random, len(rest)))
    plan = []
    for row in chosen:
        kind = point_kind(row["point"])
        candidates = [t for t in (fault_types or []) if FAULT_CATALOGUE[t]["applies_to"] == kind]
        ft = candidates[0] if candidates else QUALIFICATION_FAULTS[kind][0]
        plan.append(fault_scenario(row["point"], ft, QUALIFICATION_ONSET, QUALIFICATION_DURATION))
    return plan
