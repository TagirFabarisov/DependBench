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

from ...api import simulate
from ...compat import legacy_component
from ...profiles import LEGACY_PROFILE
from ...requirements.seams_p1_p5 import (REQUIRED_SIGNALS, REQUIREMENTS, P1, P2, P3, P4, P5, PropertyOutcome, RequirementParameters,
                                         Signals, demand, fault_activation, permissible_now, signals_from_result)
from .architecture import build_graph, export_graph
from .design import Design
from .reward import REWARD, RewardParameters, reward as reward_of
from .scenarios import OPERATING_SCENARIOS, FaultScenario, OperatingScenario

STUDY_PROFILE = LEGACY_PROFILE     # the physics the study's records were produced with; pass profile=... to use another
_RECORD = list(REQUIRED_SIGNALS) + ["water_sensor.reading_m", "methane_sensor.reading_pct"]
SAMPLE_EVERY = 10.0   # s, for the stored signals
RECORD_VERSION = "seams-record-2026-11-10"   # 2026-10-15 layout plus `physics` and `run_id`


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
    physics: Dict[str, Any] = field(default_factory=dict)   # model profile the execution used
    run_id: str = ""                   # identity of the underlying riskcps execution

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


def _downsample(s: Signals, result):
    idx = np.arange(0, len(s.t), max(1, int(round(SAMPLE_EVERY / s.dt))))
    return {"t": s.t[idx].tolist(), "level": s.level[idx].round(4).tolist(), "methane": s.methane[idx].round(4).tolist(),
            "outflow": s.outflow[idx].round(5).tolist(), "inflow": s.inflow[idx].round(5).tolist(),
            "operating": s.operating[idx].astype(int).tolist(), "energized": s.energized[idx].astype(int).tolist(),
            "commanded": s.commanded[idx].astype(int).tolist(), "controller_state": [s.state[i] for i in idx],
            "water_reading": result.signal("water_sensor.reading_m")[1][::2].tolist(),
            "methane_reading": result.signal("methane_sensor.reading_pct")[1][::2].tolist()}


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


def _communication(result) -> Dict[str, Dict[str, int]]:
    return {legacy_component(name): dict(counts) for name, counts in result.details["links"].items()}


def _recorded_activation(result, fault: FaultScenario) -> Optional[Dict[str, Any]]:
    """FIBlock's own record of when the fault became active and when its effect ended, for the injector
    carrying the fault's identity."""
    a = result.faults.activation(fault.fault_id)
    return {"onset": a.activated_s, "end": a.deactivated_s, "activations": len(a.intervals),
            "deactivations": sum(1 for _, e in a.intervals if e is not None)}


def _reached(result, fault: FaultScenario) -> Dict[str, float]:
    return {legacy_component(c): t for c, t in result.faults.affected(fault.fault_id).items()}


def _fault_evidence(result, fault: Optional[FaultScenario], activation: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Which components the fault's tag reached, and when (the realised reach), together with the recorded
    activation and whether the fault actually changed a value."""
    if fault is None:
        return {}
    reached = _reached(result, fault)
    a = result.faults.activation(fault.fault_id)
    return {"tag": fault.fault_id, "reached": reached, "realised_reach": sorted(reached), "activation": activation,
            "effective": a.observed_effect, "modified_count": a.modified_count}


def evaluate(design: Design, scenario: OperatingScenario, fault: Optional[FaultScenario], seed: int,
             until: Optional[float] = None, req: RequirementParameters = REQUIREMENTS,
             rp: RewardParameters = REWARD, profile: Optional[str] = None) -> EvaluationRecord:
    """One execution through :func:`riskcps.simulate`, then the study's own post-processing (requirement
    outcomes, reward, record). ``profile`` selects the physics; the default is the study's legacy profile."""
    profile = profile or STUDY_PROFILE
    result = simulate(design.to_architecture(profile), scenario.to_conditions(profile, until),
                      fault.faults() if fault is not None else None, seed=seed, record=_RECORD)
    horizon = result.times["horizon_s"]
    eid = execution_id(design, scenario, fault, seed)
    s = signals_from_result(result, eid, design_id=design.design_id, scenario=scenario.name, realisation=int(seed),
                            inflow_mean_prescribed=scenario.inflow_mean)
    props: Dict[str, PropertyOutcome] = {}
    activation = None
    if fault is None:
        props["P1"] = P1(s, req)
    else:
        activation = fault_activation(fault, s, _recorded_activation(result, fault), _reached(result, fault))
        props["P2"] = P2(s, fault, req, activation=activation)
    energy = result.metrics["pump_electrical_energy_kwh"]
    rw = reward_of(s, energy, design, rp, req)
    hard = bool(next(iter(props.values())).detail.get("hard_safety_violation", False))
    rec = EvaluationRecord(
        record_version=RECORD_VERSION, execution_id=eid,
        design_id=design.design_id, subspace_id=design.subspace_id, design=design.to_dict(),
        graph_nodes=list(build_graph(design).nodes), graph=export_graph(design), scenario=scenario.name, seed=int(seed),
        fault=fault.to_dict() if fault else None, pair_key=f"{design.design_id}|{scenario.name}|{seed}", paired_with=[],
        horizon=float(horizon), signals=_downsample(s, result),
        metrics={**_metrics(s, req), "energy_kwh": float(energy)},
        communication=_communication(result), fault_evidence=_fault_evidence(result, fault, activation),
        properties={k: v.to_dict() for k, v in props.items()}, hard_safety_violation=hard,
        reward=rw["total"], reward_components=rw, requirements=req.to_dict(),
        physics=dict(result.provenance["model_profile"]), run_id=result.run_id)
    rec._signals = s          # kept in memory for matching; not serialised
    rec._activation = activation
    rec._result = result
    return rec


# ------------------------------------------------------------------ matched and repeated executions
def nominal_faulty_pair(design: Design, scenario: OperatingScenario, fault: FaultScenario, seed: int,
                        nominal: Optional[EvaluationRecord] = None, req: RequirementParameters = REQUIREMENTS,
                        profile: Optional[str] = None):
    """Matched pair for P4: same design, scenario and environmental realisation; the
    injected fault is the only difference. A nominal record already evaluated for
    this realisation may be passed in."""
    if nominal is None:
        nominal = evaluate(design, scenario, None, seed, req=req, profile=profile)
    injected = evaluate(design, scenario, fault, seed, req=req, profile=profile)
    outcome = P4(nominal._signals, injected._signals, fault, req, activation=injected._activation)
    injected.relate("P4", outcome, nominal)
    if injected._activation is not None:        # P4 establishes whether the fault had an observable effect
        injected.fault_evidence["activation"] = injected._activation
        injected.properties["P2"]["detail"]["activation"] = injected._activation
    return nominal, injected, outcome


def workload_pair(design: Design, low: OperatingScenario, high: OperatingScenario, seed: int,
                  req: RequirementParameters = REQUIREMENTS, profile: Optional[str] = None):
    """Matched pair for P3: same design and environmental realisation, different inflow level."""
    lo = evaluate(design, low, None, seed, req=req, profile=profile)
    hi = evaluate(design, high, None, seed, req=req, profile=profile)
    outcome = P3(lo._signals, hi._signals, req)
    hi.relate("P3", outcome, lo)
    return lo, hi, outcome


def stability_pair(design: Design, scenario: OperatingScenario, seed_a: int, seed_b: int,
                   req: RequirementParameters = REQUIREMENTS, profile: Optional[str] = None):
    """Pair of repeated executions for P5: same design and scenario, different realisations."""
    a = evaluate(design, scenario, None, seed_a, req=req, profile=profile)
    b = evaluate(design, scenario, None, seed_b, req=req, profile=profile)
    outcome = P5(a._signals, b._signals, req)
    b.relate("P5", outcome, a)
    return a, b, outcome
