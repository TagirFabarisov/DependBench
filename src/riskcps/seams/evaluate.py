"""One evaluation = (design, operating scenario, fault scenario, environmental
realisation) → record.

The record holds what a later online model needs: the design and its graph
identities, the scenario and the realisation identifier, the fault in FIBlock
terms, down-sampled true and observed signals, controller and actuation states,
communication counts, metrics, the requirement outcomes with margins and
provenance, the hard methane-safety verdict, the reward with its three
components, and the identifiers that relate executions of the same design and
realisation (matched pairs).

The realisation identifier (``seed``) is only how the simulator is told "same
environmental realisation"; it is kept so that a pair can be verified as matched.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from ..core import Trace
from .architecture import build_graph, export_graph
from .build import build_system
from .design import Design
from .properties import (REQUIREMENTS, P1, P2, P3, P4, P5, PropertyOutcome, RequirementParameters, Signals, demand,
                         fault_activation, permissible_now, signals_of)
from .reward import REWARD, RewardParameters, reward as reward_of
from .scenarios import OPERATING_SCENARIOS, FaultScenario, OperatingScenario

SAMPLE_EVERY = 10.0   # s, for the stored signals
RECORD_VERSION = "seams-record-2026-10-15"


def execution_id(design: Design, scenario: OperatingScenario, fault: Optional[FaultScenario], seed: int) -> str:
    key = json.dumps([design.design_id, scenario.name, fault.fault_id if fault else None, int(seed)])
    return "e_" + hashlib.sha256(key.encode()).hexdigest()[:12]


@dataclass
class EvaluationRecord:
    record_version: str
    execution_id: str
    design_id: str
    subspace_id: str
    design: Dict[str, Any]
    graph_nodes: List[str]
    graph: Dict[str, Any]              # typed dependency graph export (nodes, edges, decision elements)
    scenario: str
    seed: int                          # environmental realisation identifier
    fault: Optional[Dict[str, Any]]    # FIBlock terms: injection point, fault type, fault value, event, effect
    pair_key: str                      # same design, scenario and realisation -> eligible for matching
    paired_with: List[str]             # execution ids this one was related to by P3/P4/P5
    horizon: float
    signals: Dict[str, List[Any]]
    metrics: Dict[str, Any]
    communication: Dict[str, int]
    fault_evidence: Dict[str, Any]
    properties: Dict[str, Dict[str, Any]]
    hard_safety_violation: bool
    reward: float
    reward_components: Dict[str, Any]
    requirements: Dict[str, Any]       # requirement parameter version and values used

    def to_dict(self):
        return asdict(self)

    def save(self, path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), default=_json_default))

    def relate(self, name: str, outcome: PropertyOutcome, other: "EvaluationRecord") -> None:
        """Attach a relational outcome and record the partner execution."""
        self.properties[name] = outcome.to_dict()
        if other.execution_id not in self.paired_with:
            self.paired_with.append(other.execution_id)
        if self.execution_id not in other.paired_with:
            other.paired_with.append(self.execution_id)


def _json_default(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def _downsample(s: Signals, trace: Trace):
    idx = np.arange(0, len(s.t), max(1, int(round(SAMPLE_EVERY / s.dt))))
    return {"t": s.t[idx].tolist(), "level": s.level[idx].round(4).tolist(), "methane": s.methane[idx].round(4).tolist(),
            "outflow": s.outflow[idx].round(5).tolist(), "inflow": s.inflow[idx].round(5).tolist(),
            "operating": s.operating[idx].astype(int).tolist(), "energized": s.energized[idx].astype(int).tolist(),
            "commanded": s.commanded[idx].astype(int).tolist(), "controller_state": [s.state[i] for i in idx],
            "water_reading": [v for _, v in trace.series("water_sensor", "reading")][::2],
            "methane_reading": [v for _, v in trace.series("methane_sensor", "reading")][::2]}


def _metrics(s: Signals, req: RequirementParameters) -> Dict[str, Any]:
    need = demand(s, req) & permissible_now(s.methane, req)
    served = s.outflow >= req.q_min
    return {"service_availability": float(np.mean(served[need])) if need.any() else None,
            "unmet_service_time": float(np.sum(need & ~served) * s.dt), "time_demand": float(need.sum() * s.dt),
            "peak_level": float(s.level.max()), "mean_level": float(s.level.mean()), "peak_methane": float(s.methane.max()),
            "operating_time": float(s.operating.sum() * s.dt), "energized_time": float(s.energized.sum() * s.dt),
            "time_above_demand_level": float(np.sum(s.level >= req.water_demand_level) * s.dt),
            "time_methane_critical": float(np.sum(s.methane >= req.methane_critical) * s.dt),
            "unsafe_energized_time": float(np.sum(s.energized & (s.methane >= req.methane_critical)) * s.dt),
            "residual_flow_in_critical_time": float(np.sum(s.operating & ~s.energized & (s.methane >= req.methane_critical)) * s.dt),
            "time_above_max_level": float(np.sum(s.level > req.water_max_level) * s.dt),
            "removed_volume_m3": float(np.sum(s.outflow) * s.dt)}


def _communication(trace: Trace) -> Dict[str, int]:
    out = {}
    for c in trace.components():
        if c.startswith("link."):
            out[c] = {"sent": len(trace.select(c, "sent")), "delivered": len(trace.select(c, "delivered")),
                      "dropped": len(trace.select(c, "dropped"))}
    return out


def _recorded_activation(campaign, fault: FaultScenario) -> Optional[Dict[str, Any]]:
    """FIBlock's own record of when the fault became active and when its effect
    ended (the injection log), for the injector carrying the fault's identity."""
    if campaign is None:
        return None
    recs = [r for r in campaign.log.faults() if r.injector == fault.fault_id]
    on = [r.time for r in recs if r.kind == "activation"]
    off = [r.time for r in recs if r.kind == "deactivation"]
    return {"onset": float(on[0]) if on else None, "end": float(off[0]) if off else None,
            "activations": len(on), "deactivations": len(off)}


def _fault_evidence(trace: Trace, fault: Optional[FaultScenario], activation: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Which components the fault's tag reached, and when (the realised reach),
    together with the recorded activation."""
    if fault is None:
        return {}
    first = trace.first_tagged(fault.fault_id)
    return {"tag": fault.fault_id, "reached": {c: r.t for c, r in first.items()},
            "realised_reach": sorted(first.keys()), "activation": activation}


def evaluate(design: Design, scenario: OperatingScenario, fault: Optional[FaultScenario], seed: int,
             until: Optional[float] = None, req: RequirementParameters = REQUIREMENTS,
             rp: RewardParameters = REWARD) -> EvaluationRecord:
    sim = build_system(design, scenario, seed)
    campaign = None
    if fault is not None:
        campaign = fault.campaign(seed)
        sim.attach_injector(campaign)
    horizon = until if until is not None else scenario.horizon
    trace = sim.run(horizon)
    eid = execution_id(design, scenario, fault, seed)
    s = signals_of(trace, eid, design_id=design.design_id, scenario=scenario.name, realisation=int(seed),
                   inflow_mean_prescribed=scenario.inflow_mean)
    props: Dict[str, PropertyOutcome] = {}
    activation = None
    if fault is None:
        props["P1"] = P1(s, req)
    else:
        first = trace.first_tagged(fault.fault_id)
        activation = fault_activation(fault, s, _recorded_activation(campaign, fault), {c: r.t for c, r in first.items()})
        props["P2"] = P2(s, fault, req, activation=activation)
    pump = sim.components["pump"]
    rw = reward_of(s, pump.energy, design, rp, req)
    hard = bool(next(iter(props.values())).detail.get("hard_safety_violation", False))
    rec = EvaluationRecord(
        record_version=RECORD_VERSION, execution_id=eid,
        design_id=design.design_id, subspace_id=design.subspace_id, design=design.to_dict(),
        graph_nodes=list(build_graph(design).nodes), graph=export_graph(design), scenario=scenario.name, seed=int(seed),
        fault=fault.to_dict() if fault else None, pair_key=f"{design.design_id}|{scenario.name}|{seed}", paired_with=[],
        horizon=float(horizon), signals=_downsample(s, trace),
        metrics={**_metrics(s, req), "energy_kwh": float(pump.energy)},
        communication=_communication(trace), fault_evidence=_fault_evidence(trace, fault, activation),
        properties={k: v.to_dict() for k, v in props.items()}, hard_safety_violation=hard,
        reward=rw["total"], reward_components=rw, requirements=req.to_dict())
    rec._signals = s          # kept in memory for matching; not serialised
    rec._activation = activation
    return rec


# ------------------------------------------------------------------ matched and repeated executions
def nominal_faulty_pair(design: Design, scenario: OperatingScenario, fault: FaultScenario, seed: int,
                        nominal: Optional[EvaluationRecord] = None, req: RequirementParameters = REQUIREMENTS):
    """Matched pair for P4: same design, scenario and environmental realisation; the
    injected fault is the only difference. A nominal record already evaluated for
    this realisation may be passed in."""
    if nominal is None:
        nominal = evaluate(design, scenario, None, seed, req=req)
    injected = evaluate(design, scenario, fault, seed, req=req)
    outcome = P4(nominal._signals, injected._signals, fault, req, activation=injected._activation)
    injected.relate("P4", outcome, nominal)
    if injected._activation is not None:        # P4 establishes whether the fault had an observable effect
        injected.fault_evidence["activation"] = injected._activation
        injected.properties["P2"]["detail"]["activation"] = injected._activation
    return nominal, injected, outcome


def workload_pair(design: Design, low: OperatingScenario, high: OperatingScenario, seed: int,
                  req: RequirementParameters = REQUIREMENTS):
    """Matched pair for P3: same design and environmental realisation, different inflow level."""
    lo = evaluate(design, low, None, seed, req=req)
    hi = evaluate(design, high, None, seed, req=req)
    outcome = P3(lo._signals, hi._signals, req)
    hi.relate("P3", outcome, lo)
    return lo, hi, outcome


def stability_pair(design: Design, scenario: OperatingScenario, seed_a: int, seed_b: int,
                   req: RequirementParameters = REQUIREMENTS):
    """Pair of repeated executions for P5: same design and scenario, different realisations."""
    a = evaluate(design, scenario, None, seed_a, req=req)
    b = evaluate(design, scenario, None, seed_b, req=req)
    outcome = P5(a._signals, b._signals, req)
    b.relate("P5", outcome, a)
    return a, b, outcome
