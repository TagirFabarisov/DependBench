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
from .properties import REQUIREMENTS, RequirementParameters
from .reward import REWARD, RewardParameters
from .scenarios import FAULT_CATALOGUE, OPERATING_SCENARIOS, FaultScenario, fault_scenario, point_kind
from .stl import Robustness, forall

CAMPAIGN_VERSION = "seams-qualification-2026-10-13"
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


def _min_margin(outcomes: List[Dict[str, Any]]) -> Optional[float]:
    vals = [o["margin"] for o in outcomes if o["margin"] is not None]
    return min(vals) if vals else None


def qualify(design: Design, seeds: List[int], scenario_name: str = "nominal",
            req: RequirementParameters = REQUIREMENTS, rp: RewardParameters = REWARD) -> Dict[str, object]:
    """q1 = min P1 margin over the repeated nominal executions; q2 = min P2 margin over
    the fault campaign; qualified iff both are non-negative and no execution shows a
    hard methane-safety violation. P4 per fault = min over its matched pairs, P4 for
    the design = min over the campaign's faults (provisional aggregation). The
    design reward is the mean over the nominal executions, per component."""
    scenario = OPERATING_SCENARIOS[scenario_name]
    faults = qualification_campaign(design)
    records: List[EvaluationRecord] = []
    p1, p2, p4 = [], [], {}
    p1_parts, p2_parts = {"P1a": [], "P1b": []}, {"P2a": [], "P2b": []}
    hard = []
    rewards = []
    for seed in seeds:
        nominal = evaluate(design, scenario, None, seed, req=req, rp=rp)
        records.append(nominal)
        p1.append(nominal.properties["P1"])
        for k in p1_parts:
            p1_parts[k].append(nominal.properties["P1"]["detail"]["components"][k]["value"])
        hard.append(nominal.hard_safety_violation)
        rewards.append(nominal.reward_components)
        for f in faults:
            _, injected, outcome = nominal_faulty_pair(design, scenario, f, seed, nominal=nominal, req=req)
            records.append(injected)
            p2.append(injected.properties["P2"])
            for k in p2_parts:
                p2_parts[k].append(injected.properties["P2"]["detail"]["components"][k]["value"])
            hard.append(injected.hard_safety_violation)
            p4.setdefault(f.fault_id, []).append(Robustness(outcome.margin, outcome.detail.get("robustness", {}).get("witness_time"),
                                                            coverage={"pair": outcome.detail.get("traces")},
                                                            undefined=outcome.detail.get("undefined")))
    q1, q2 = _min_margin(p1), _min_margin(p2)
    any_hard = any(hard)
    p4_per_fault = {k: forall(v) for k, v in p4.items()}
    p4_design = forall(list(p4_per_fault.values()))
    components = ("service_value", "operation_cost", "architecture_cost", "total")
    return {"campaign_version": CAMPAIGN_VERSION, "design_id": design.design_id, "subspace_id": design.subspace_id,
            "q1": q1, "q2": q2, "hard_safety_violation": any_hard,
            "qualified": (q1 is not None and q2 is not None and q1 >= 0 and q2 >= 0 and not any_hard),
            "p1_components": {k: (min(v) if all(x is not None for x in v) else None) for k, v in p1_parts.items()},
            "p2_components": {k: (min(x for x in v if x is not None) if any(x is not None for x in v) else None) for k, v in p2_parts.items()},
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
