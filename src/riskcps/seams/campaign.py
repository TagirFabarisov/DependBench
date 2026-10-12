"""Campaigns: the fixed qualification campaign and the architecture-informed
exploration plan.

Qualification (P1, P2) uses a campaign specified independently of any
exploration-time choice: fixed operating scenario, fixed seeds, fixed fault
scenarios on every injection point the design offers. Exploration may instead
inject where the design's dependency graph says a fault can reach a critical
function, ranked by reach and shared dependency; that plan never decides
qualification.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from .architecture import build_graph, fault_locations, rank_fault_locations
from .design import Design
from .evaluate import EvaluationRecord, evaluate, nominal_faulty_pair
from .properties import PropertyOutcome
from .scenarios import FAULT_CATALOGUE, OPERATING_SCENARIOS, FaultScenario, fault_scenario, point_kind

# one representative fault type per location kind, injected after the system has settled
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


def qualify(design: Design, seeds: List[int], scenario_name: str = "nominal") -> Dict[str, object]:
    """q1 = min P1 margin over the nominal campaign; q2 = min P2 margin over the fault
    campaign; qualified iff both are non-negative. Returns margins and all records."""
    scenario = OPERATING_SCENARIOS[scenario_name]
    faults = qualification_campaign(design)
    records: List[EvaluationRecord] = []
    p1, p2, p4 = [], [], {}
    for seed in seeds:
        nominal = evaluate(design, scenario, None, seed)
        records.append(nominal)
        p1.append(nominal.properties["P1"]["margin"])
        for f in faults:
            _, faulty, outcome = nominal_faulty_pair(design, scenario, f, seed)
            records.append(faulty)
            p2.append(faulty.properties["P2"]["margin"])
            if outcome.margin is not None:
                p4.setdefault(f.fault_id, []).append(outcome.margin)
    q1, q2 = min(p1), min(p2)
    per_fault_p4 = {k: min(v) for k, v in p4.items()}
    return {"design_id": design.design_id, "subspace_id": design.subspace_id, "q1": q1, "q2": q2,
            "qualified": q1 >= 0 and q2 >= 0, "p4_per_fault": per_fault_p4,
            "p4_design": min(per_fault_p4.values()) if per_fault_p4 else None,
            "campaign": {"scenario": scenario_name, "seeds": list(seeds), "faults": [f.fault_id for f in faults]},
            "records": records}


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
