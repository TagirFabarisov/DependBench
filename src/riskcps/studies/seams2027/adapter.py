"""The mine-pump case study behind a generic evaluation interface, as plain data.

A design-exploration method sees: a design space (decisions with their kinds,
options or ranges, applicability and the architectural elements they configure),
the typed dependency graph of a candidate, the evaluation contexts a protocol
prescribes (with their cost in executions), and ``run`` which executes one
context and returns evaluation records as dictionaries. Nothing about methane,
water or FIBlock crosses this boundary except as record content.

Protocols: ``qualification`` (the fixed campaign deciding P1/P2, never changed by
the method), ``characterisation`` (P3 and P5 pairs), ``exploration`` (every fault
location × fault type, from which a method may choose adaptively). Realisation
identifiers are split into search and held-out validation sets (provisional
numbers); validation realisations must not be used for training or selection.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .architecture import build_graph, export_graph, fault_locations, rank_fault_locations
from .campaign import QUALIFICATION_DURATION, QUALIFICATION_ONSET, QUALIFICATION_FAULTS, qualification_campaign
from .design import DEFAULT_SPACE, PARAMETERS, STRUCTURAL, VARIANTS, Design, parameter_ranges
from .evaluate import EvaluationRecord, evaluate, nominal_faulty_pair, stability_pair, workload_pair
from .scenarios import FAULT_CATALOGUE, OPERATING_SCENARIOS, fault_scenario, point_kind

REALISATIONS = {"search": [1, 2], "validation": [101, 102]}   # PROVISIONAL
CHARACTERISATION = {"workload": ("low_demand", "high_demand"), "stability_partner": 2}
CASE_STUDY_VERSION = "riskcps-seams-adapter-2026-10-13"


def design_space(space: str = DEFAULT_SPACE) -> Dict[str, Any]:
    """``space`` selects the versioned numerical ranges ("original" | "calibrated_v1")."""
    ranges = parameter_ranges(space)
    decisions = []
    for name, opts in VARIANTS.items():
        decisions.append({"name": name, "kind": "categorical", "structural": name in STRUCTURAL, "options": list(opts),
                          "applicable_when": None, "presence": name == "methane_interlock"})
    for name, spec in PARAMETERS.items():
        decisions.append({"name": name, "kind": "numerical", "structural": False, "range": list(ranges[name]),
                          "default": spec["default"], "unit": spec["unit"],
                          "applicable_when": {"methane_interlock": "local"} if name == "interlock_inhibit" else None})
    return {"version": CASE_STUDY_VERSION, "space": space, "decisions": decisions,
            "constraints": ["water_low < water_high", "methane_release < methane_inhibit"],
            "outcomes": ["reward", "P1", "P2", "P3", "P4", "P5"],
            "objectives": ["reward", "P3", "P4"], "qualification": ["P1", "P2"], "hard_safety": "hard_safety_violation",
            "realisations": REALISATIONS}


def make_design(decisions: Dict[str, Any]) -> Design:
    v = {k: decisions[k] for k in VARIANTS}
    p = {k: float(decisions.get(k, PARAMETERS[k]["default"])) for k in PARAMETERS}
    return Design(v, p)


def is_feasible(decisions: Dict[str, Any]) -> bool:
    try:
        make_design(decisions)
        return True
    except (ValueError, KeyError):
        return False


def graph(decisions: Dict[str, Any]) -> Dict[str, Any]:
    return export_graph(make_design(decisions))


def structural_ranking(decisions: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Injection points ordered by structural reach and shared dependency (a
    topology score for experiment selection; not a propagation claim)."""
    return rank_fault_locations(build_graph(make_design(decisions)))


def _fault_context(f, seed: int, protocol: str, scenario: str = "nominal") -> Dict[str, Any]:
    return {"kind": "fault", "protocol": protocol, "scenario": scenario, "seed": seed, "fault": f.to_dict(),
            "fault_id": f.fault_id, "outcomes": ["reward", "P2", "P4"], "cost": 2}


def contexts(decisions: Dict[str, Any], protocol: str, seeds: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    """The evaluation contexts a protocol prescribes for this design. ``cost`` is the
    number of executions a context needs when nothing is cached (a fault context
    includes its matched nominal execution)."""
    d = make_design(decisions)
    seeds = list(seeds if seeds is not None else REALISATIONS["search"])
    out: List[Dict[str, Any]] = []
    if protocol == "qualification":
        for s in seeds:
            out.append({"kind": "nominal", "protocol": protocol, "scenario": "nominal", "seed": s, "fault": None,
                        "outcomes": ["reward", "P1"], "cost": 1})
            for f in qualification_campaign(d):
                out.append(_fault_context(f, s, protocol))
    elif protocol == "characterisation":
        lo, hi = CHARACTERISATION["workload"]
        for s in seeds:
            out.append({"kind": "workload", "protocol": protocol, "scenario": f"{lo}|{hi}", "seed": s, "fault": None,
                        "outcomes": ["P3"], "cost": 2})
            out.append({"kind": "stability", "protocol": protocol, "scenario": "nominal", "seed": s, "fault": None,
                        "partner_seed": s + 1000, "outcomes": ["P5"], "cost": 2})
    elif protocol == "exploration":
        for s in seeds:
            for point in sorted(fault_locations(build_graph(d))):
                for ft, spec in FAULT_CATALOGUE.items():
                    if spec["applies_to"] == point_kind(point):
                        out.append(_fault_context(fault_scenario(point, ft, QUALIFICATION_ONSET, QUALIFICATION_DURATION), s, protocol))
    else:
        raise ValueError(f"unknown protocol {protocol!r}")
    return out


def context_key(ctx: Dict[str, Any]) -> str:
    """What makes two observations comparable: kind, scenario, fault identity, realisation."""
    return "|".join([ctx["kind"], ctx["scenario"], ctx.get("fault_id") or "-", str(ctx["seed"]), str(ctx.get("partner_seed", ""))])


class Runner:
    """Executes contexts, caching nominal executions per (design, scenario, realisation)
    so that a fault context costs one new execution when its partner exists.
    ``executions`` counts every simulation actually run."""

    def __init__(self, horizon: Optional[float] = None, profile: Optional[str] = None):
        self.horizon = horizon            # None = the scenarios' own horizon; shorter for tests
        self.profile = profile            # None = the study's legacy physics (riskcps.studies.seams2027.evaluate.STUDY_PROFILE)
        self._nominal: Dict[Tuple[str, str, int], EvaluationRecord] = {}
        self.executions = 0

    def _nominal_record(self, d: Design, scenario: str, seed: int) -> EvaluationRecord:
        key = (d.design_id, scenario, seed)
        if key not in self._nominal:
            self._nominal[key] = evaluate(d, OPERATING_SCENARIOS[scenario], None, seed, until=self.horizon, profile=self.profile)
            self.executions += 1
        return self._nominal[key]

    def run(self, decisions: Dict[str, Any], ctx: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], int]:
        """Returns the evaluation records produced (as dictionaries, in the record
        schema) and the number of executions this call needed."""
        d = make_design(decisions)
        before = self.executions
        if ctx["kind"] == "nominal":
            recs = [self._nominal_record(d, ctx["scenario"], ctx["seed"])]
        elif ctx["kind"] == "fault":
            f = fault_scenario(ctx["fault"]["injection_point"], ctx["fault"]["fault_type"], ctx["fault"]["onset"],
                               ctx["fault"]["fault_effect"]["duration"], ctx["fault"].get("fault_value"), fault_id=ctx["fault_id"],
                               recovery_window=ctx["fault"]["recovery_window"])
            nominal = self._nominal_record(d, ctx["scenario"], ctx["seed"])
            _, injected, _ = nominal_faulty_pair(d, OPERATING_SCENARIOS[ctx["scenario"]], f, ctx["seed"], nominal=nominal, profile=self.profile)
            self.executions += 1
            recs = [nominal, injected]
        elif ctx["kind"] == "workload":
            lo, hi = ctx["scenario"].split("|")
            a, b, _ = workload_pair(d, OPERATING_SCENARIOS[lo], OPERATING_SCENARIOS[hi], ctx["seed"], profile=self.profile)
            self.executions += 2
            recs = [a, b]
        elif ctx["kind"] == "stability":
            a, b, _ = stability_pair(d, OPERATING_SCENARIOS[ctx["scenario"]], ctx["seed"], ctx["partner_seed"], profile=self.profile)
            self.executions += 2
            recs = [a, b]
        else:
            raise ValueError(f"unknown context kind {ctx['kind']!r}")
        dicts = []
        for r in recs:
            rd = r.to_dict()
            rd["context"] = {k: v for k, v in ctx.items() if k != "fault"} | {"key": context_key(ctx)}
            dicts.append(rd)
        return dicts, self.executions - before
