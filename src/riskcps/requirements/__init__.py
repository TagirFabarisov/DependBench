"""Optional requirement monitors. Nothing here is used by :func:`riskcps.simulate`.

Two example sets are provided, each with a version:

``seams_p1_p5``   the five requirements of the SEAMS 2027 case study (P1, P2 qualification obligations; P3, P4
                  relational characterisations; P5 exploratory), with quantitative margins and explicit
                  statuses ``satisfied`` / ``violated`` / ``not_exercised`` / ``pending`` / ``undefined``.
                  Their definitions and mathematics are those verified in October 2026 (134 constructed
                  scenarios); only where the signals come from has changed.
``original``      the five monitors of the first runnable slice.

A monitor reads a finished execution. It never reruns or changes a simulation, and an outcome on one
execution says nothing about any other execution.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from . import stl
from .original import (ORIGINAL_VERSION, FailSafeShutdown, FloodProtection, MethaneSafety, NonStuck, Property, PumpReactivity,
                       Verdict)
from .original import evaluate as evaluate_original
from .seams_p1_p5 import (P1, P2, P3, P4, P5, REQUIRED_SIGNALS, REQUIREMENTS, PropertyOutcome, RequirementParameters,
                          ServiceSegment, Signals, accumulation_bound, dewatering_service, fault_activation,
                          methane_safety, recovery_observation, response_obligation, signals_from_result, signals_of)

EVALUATION_VERSION = "riskcps-requirements-1"
STATUSES = ("satisfied", "violated", "not_exercised", "pending", "undefined")
ROLES = {"P1": "qualification_obligation", "P2": "qualification_obligation", "P3": "relational_characterisation",
         "P4": "relational_characterisation", "P5": "exploratory"}
REQUIREMENT_SETS = ("seams_p1_p5",)

__all__ = ["evaluate", "FaultWindow", "REQUIRED_SIGNALS", "REQUIREMENTS", "RequirementParameters", "PropertyOutcome", "Signals",
           "signals_from_result", "signals_of", "P1", "P2", "P3", "P4", "P5", "stl", "STATUSES", "ROLES", "REQUIREMENT_SETS",
           "EVALUATION_VERSION", "MethaneSafety", "FloodProtection", "PumpReactivity", "FailSafeShutdown", "NonStuck", "Property",
           "Verdict", "evaluate_original", "ORIGINAL_VERSION", "ServiceSegment", "methane_safety", "dewatering_service",
           "response_obligation", "accumulation_bound", "fault_activation", "recovery_observation"]


class FaultWindow:
    """What P2 and P4 need to know about a fault: its identity, declared onset and end, and the observation window
    after it. Built from the fault evidence of a result."""

    def __init__(self, fault_id: str, onset: float, end: float, recovery_window: float = 600.0):
        self.fault_id, self.onset, self.end, self.recovery_window = fault_id, float(onset), float(end), float(recovery_window)

    @classmethod
    def from_result(cls, result, name: Optional[str] = None, recovery_window: float = 600.0) -> Tuple["FaultWindow", Dict[str, Any]]:
        """The window of one injector of ``result`` (the only one, or the named one) and its recorded activation."""
        names = result.faults.names()
        if not names:
            raise ValueError("this execution has no configured fault")
        if name is None:
            if len(names) > 1:
                raise ValueError(f"several faults configured ({names}); name the one the requirement refers to")
            name = names[0]
        a = result.faults.activation(name)
        horizon = float(result.times["horizon_s"])
        onset = a.scheduled_s if a.scheduled_s is not None else (a.activated_s if a.activated_s is not None else float("inf"))
        duration = a.configured_effect.get("value") if isinstance(a.configured_effect, dict) else None
        if isinstance(duration, (int, float)) and a.scheduled_s is not None:
            end = onset + float(duration)
        elif a.deactivated_s is not None:
            end = a.deactivated_s
        else:
            end = float("inf") if a.activated else onset
        recorded = {"onset": a.activated_s, "end": a.deactivated_s, "activations": len(a.intervals),
                    "deactivations": sum(1 for _, e in a.intervals if e is not None)}
        return cls(name, onset, min(end, 1e18), recovery_window), recorded


def _record(outcome: PropertyOutcome, p: RequirementParameters, runs, context: Dict[str, Any], matched: Optional[bool]) -> Dict[str, Any]:
    detail = outcome.detail
    return {"property_id": outcome.name, "requirement_set": "seams_p1_p5", "requirement_version": p.version,
            "role": ROLES[outcome.name], "context": context, "input_run_ids": [r.run_id for r in runs],
            "matched_pair_verified": matched, "robustness_or_measure": outcome.margin, "status": outcome.status,
            "reason": detail.get("undefined"), "coverage": detail.get("coverage"), "evaluation_version": EVALUATION_VERSION,
            "model_profile": runs[0].provenance["model_profile"], "outcome": outcome.to_dict()}


def _context(result) -> Dict[str, Any]:
    return {"scenario": result.conditions["settings"]["scenario"], "seed": result.provenance["seed"],
            "architecture_id": result.architecture["architecture_id"], "faults": result.faults.names()}


def evaluate(results, requirement_set: str = "seams_p1_p5", relation: Optional[str] = None,
             parameters: RequirementParameters = REQUIREMENTS, fault: Optional[str] = None,
             recovery_window_s: float = 600.0) -> List[Dict[str, Any]]:
    """Evaluate an example requirement set on finished executions; returns one record per property.

    ``results`` is one :class:`riskcps.Result` or a pair of them:

    - one result without faults: P1; one result with a fault: P2 (``fault`` names the injector if there are several);
    - a pair with ``relation="nominal_faulty"`` (as returned by :func:`riskcps.simulate_pair`): P1 on the first,
      P2 on the second, P4 on the pair;
    - a pair with ``relation="workload"`` (same architecture and seed, lower then higher inflow): P3;
    - a pair with ``relation="stability"`` (same architecture and conditions, two seeds): P5.

    Each record has ``property_id, requirement_version, role, context, input_run_ids, matched_pair_verified,
    robustness_or_measure`` (``None`` when there is no graded margin), ``status`` (one of
    ``satisfied, violated, not_exercised, pending, undefined``), ``reason, coverage`` and the full ``outcome``.
    The results must have been recorded with ``record="all"`` or at least ``requirements.REQUIRED_SIGNALS``.
    Nothing is simulated here, and no verdict about a design is formed."""
    if requirement_set not in REQUIREMENT_SETS:
        raise ValueError(f"unknown requirement set {requirement_set!r}; available: {list(REQUIREMENT_SETS)}")
    pair = isinstance(results, (tuple, list))
    if not pair:
        if relation is not None:
            raise ValueError(f"relation={relation!r} needs a pair of results")
        r = results
        s = signals_from_result(r)
        if not r.faults.names():
            return [_record(P1(s, parameters), parameters, [r], _context(r), None)]
        window, recorded = FaultWindow.from_result(r, fault, recovery_window_s)
        act = fault_activation(window, s, recorded, r.faults.affected(window.fault_id))
        return [_record(P2(s, window, parameters, activation=act), parameters, [r], _context(r), None)]
    if len(results) != 2:
        raise ValueError("a pair of results is expected")
    a, b = results
    sa, sb = signals_from_result(a), signals_from_result(b)
    same_arch = a.architecture["architecture_id"] == b.architecture["architecture_id"]
    same_exo = a.provenance["exogenous_scenario_id"] == b.provenance["exogenous_scenario_id"]
    if relation == "nominal_faulty":
        window, recorded = FaultWindow.from_result(b, fault, recovery_window_s)
        act = fault_activation(window, sb, recorded, b.faults.affected(window.fault_id))
        out = [_record(P1(sa, parameters), parameters, [a], _context(a), None),
               _record(P2(sb, window, parameters, activation=act), parameters, [b], _context(b), None)]
        p4 = P4(sa, sb, window, parameters, activation=act)
        out.append(_record(p4, parameters, [a, b], dict(_context(b), relation=relation), bool(same_arch and same_exo and not a.faults.names())))
        return out
    if relation == "workload":
        same_seed = a.provenance["seed"] == b.provenance["seed"]
        return [_record(P3(sa, sb, parameters), parameters, [a, b], dict(_context(b), relation=relation, low=_context(a)["scenario"]),
                        bool(same_arch and same_seed))]
    if relation == "stability":
        return [_record(P5(sa, sb, parameters), parameters, [a, b], dict(_context(b), relation=relation, partner_seed=a.provenance["seed"]),
                        bool(same_arch))]
    raise ValueError("for a pair of results give relation='nominal_faulty', 'workload' or 'stability'")
