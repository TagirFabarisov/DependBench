"""One evaluation = (design, operating scenario, fault scenario, seed) → record.

The record holds what a later online model needs: the design and its graph
identities, the scenario and seed, the fault, down-sampled true and observed
signals, controller and actuation states, communication counts, performance
and recovery metrics, the property outcomes with margins, the provisional
reward and the design cost, and the pairing key that relates executions of
the same design, scenario and seed.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from ..core import Trace
from .architecture import build_graph
from .build import build_system
from .design import Design, design_cost
from .properties import (FLOOD_LEVEL, METHANE_CRITICAL, P1, P2, P3, P4, P5, PropertyOutcome, Signals, availability,
                         backlog, signals_of)
from .scenarios import OPERATING_SCENARIOS, FaultScenario, OperatingScenario

SAMPLE_EVERY = 10.0   # s, for the stored signals


@dataclass
class EvaluationRecord:
    design_id: str
    subspace_id: str
    design: Dict[str, Any]
    graph_nodes: List[str]
    scenario: str
    seed: int
    env_seed: int
    fault: Optional[Dict[str, Any]]
    pair_key: str                      # same design, scenario and seed -> eligible for P4 pairing
    horizon: float
    signals: Dict[str, List[Any]]
    metrics: Dict[str, Any]
    communication: Dict[str, int]
    fault_evidence: Dict[str, Any]
    properties: Dict[str, Dict[str, Any]]
    reward: float
    design_cost: float

    def to_dict(self):
        return asdict(self)

    def save(self, path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), default=_json_default))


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
            "energized": s.energized[idx].astype(int).tolist(), "commanded": s.commanded[idx].astype(int).tolist(),
            "controller_state": [s.state[i] for i in idx],
            "water_reading": [v for _, v in trace.series("water_sensor", "reading")][::2],
            "methane_reading": [v for _, v in trace.series("methane_sensor", "reading")][::2]}


def _metrics(s: Signals, trace: Trace) -> Dict[str, Any]:
    return {"availability": availability(s), "backlog": backlog(s), "peak_level": float(s.level.max()), "mean_level": float(s.level.mean()),
            "peak_methane": float(s.methane.max()), "energized_time": float(s.energized.sum() * s.dt),
            "time_above_water_high": float(np.sum(s.level >= s.water_high) * s.dt),
            "time_methane_critical": float(np.sum(s.methane > METHANE_CRITICAL) * s.dt),
            "unsafe_energized_time": float(np.sum(s.energized & (s.methane > METHANE_CRITICAL)) * s.dt),
            "flooded_time": float(np.sum(s.level > FLOOD_LEVEL) * s.dt)}


def _communication(trace: Trace) -> Dict[str, int]:
    out = {}
    for c in trace.components():
        if c.startswith("link."):
            out[c] = {"sent": len(trace.select(c, "sent")), "delivered": len(trace.select(c, "delivered")),
                      "dropped": len(trace.select(c, "dropped"))}
    return out


def _fault_evidence(trace: Trace, fault: Optional[FaultScenario]) -> Dict[str, Any]:
    """Which components the fault's tag reached, and when: the realised reach."""
    if fault is None:
        return {}
    first = trace.first_tagged(fault.fault_id)
    return {"tag": fault.fault_id, "reached": {c: r.t for c, r in first.items()},
            "realised_reach": sorted(first.keys())}


def _reward(s: Signals, energy_kwh: float, cost: float) -> float:
    """Provisional scalar: availability minus energy, flooding, unsafe operation and design cost penalties."""
    av = availability(s)
    return float((av if av is not None else 1.0) - 0.01 * energy_kwh - 1.0 * np.sum(s.level > FLOOD_LEVEL) * s.dt / 3600.0
                 - 5.0 * np.sum(s.energized & (s.methane > METHANE_CRITICAL)) * s.dt / 3600.0 - 0.02 * cost)


def evaluate(design: Design, scenario: OperatingScenario, fault: Optional[FaultScenario], seed: int,
             until: Optional[float] = None) -> EvaluationRecord:
    sim = build_system(design, scenario, seed)
    if fault is not None:
        sim.attach_injector(fault.campaign(seed))
    horizon = until if until is not None else scenario.horizon
    trace = sim.run(horizon)
    s = signals_of(trace, design.parameters["water_high"], design.parameters["methane_release"])
    props: Dict[str, PropertyOutcome] = {}
    if fault is None:
        props["P1"] = P1(s)
    else:
        props["P2"] = P2(s, fault.onset, fault.end, fault.service_expected, fault.recovery_window)
    pump = sim.components["pump"]
    cost = design_cost(design)
    rec = EvaluationRecord(
        design_id=design.design_id, subspace_id=design.subspace_id, design=design.to_dict(),
        graph_nodes=list(build_graph(design).nodes), scenario=scenario.name, seed=int(seed), env_seed=int(seed),
        fault=fault.to_dict() if fault else None, pair_key=f"{design.design_id}|{scenario.name}|{seed}",
        horizon=float(horizon), signals=_downsample(s, trace),
        metrics={**_metrics(s, trace), "energy_kwh": float(pump.energy), "running_time": float(pump.running_time)},
        communication=_communication(trace), fault_evidence=_fault_evidence(trace, fault),
        properties={k: v.to_dict() for k, v in props.items()},
        reward=_reward(s, pump.energy, cost), design_cost=cost)
    rec._signals = s          # kept in memory for pairing; not serialised
    return rec


# ------------------------------------------------------------------ paired executions
def nominal_faulty_pair(design: Design, scenario: OperatingScenario, fault: FaultScenario, seed: int):
    """Matched pair for P4: same design, scenario and seed; the fault is the only difference."""
    nominal = evaluate(design, scenario, None, seed)
    faulty = evaluate(design, scenario, fault, seed)
    outcome = P4(nominal._signals, faulty._signals, fault.onset, fault.end, fault.recovery_window)
    faulty.properties["P4"] = outcome.to_dict()
    return nominal, faulty, outcome


def workload_pair(design: Design, low: OperatingScenario, high: OperatingScenario, seed: int):
    """Matched pair for P3: same design and seed (same random innovations), different demand."""
    lo = evaluate(design, low, None, seed)
    hi = evaluate(design, high, None, seed)
    outcome = P3(lo._signals, hi._signals)
    hi.properties["P3"] = outcome.to_dict()
    return lo, hi, outcome


def stability_pair(design: Design, scenario: OperatingScenario, seed_a: int, seed_b: int):
    """Pair for P5: same design and scenario, different stochastic draws."""
    a = evaluate(design, scenario, None, seed_a)
    b = evaluate(design, scenario, None, seed_b)
    outcome = P5(a._signals, b._signals)
    b.properties["P5"] = outcome.to_dict()
    return a, b, outcome
