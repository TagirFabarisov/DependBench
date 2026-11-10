"""Client-side reward: the value the mine-pump system delivers to its owner,
separately from the requirements P1–P5.

    R(x) = V_dewatering − C_operation − C_architecture

- V_dewatering = v_q ∫ q_useful(t) dt: water actually removed from the sump while
  methane conditions permit pumping (removal at or above the critical
  concentration earns nothing). The sump's outflow is the actual removal, bounded
  by the water present, so pumping a dry sump is not rewarded either.
- C_operation = c_kWh · energy: the pump's measured energy consumption (power
  rating × energized time, from the simulator).
- C_architecture = Σ_v c_v + Σ_e c_e over the design's dependency graph: a cost
  per component node (by variant) and per communication link (by link model).
  Normalised units, not procurement prices.

No property penalty enters the reward; qualification is a separate output.
All coefficients and costs are PROVISIONAL and configurable.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict

import numpy as np

from .architecture import build_graph
from .design import Design
from ...requirements.seams_p1_p5 import REQUIREMENTS, RequirementParameters, Signals


@dataclass(frozen=True)
class RewardParameters:
    version: str = "seams-reward-2026-10-13"
    value_per_m3: float = 1.0          # v_q, reward units per m^3 of useful water removed (PROVISIONAL)
    cost_per_kwh: float = 0.1          # reward units per kWh (PROVISIONAL)
    component_costs: Dict[str, Dict[str, float]] = field(default_factory=lambda: {
        # node kind -> variant -> cost (PROVISIONAL normalised units)
        "sensor": {"basic": 0.5, "precise": 1.5},
        "actuator": {"standard": 2.0, "large": 3.5},
        "control": {"controller": 0.0, "interlock": 1.5},
    })
    link_costs: Dict[str, float] = field(default_factory=lambda: {"slow": 0.5, "fast": 1.0})   # per link (PROVISIONAL)
    provisional: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


REWARD = RewardParameters()


def useful_removal(s: Signals, req: RequirementParameters = REQUIREMENTS) -> np.ndarray:
    """q_useful(t): actual water removal while methane is below the critical concentration."""
    return np.where(s.methane < req.methane_critical, s.outflow, 0.0)


def service_value(s: Signals, rp: RewardParameters = REWARD, req: RequirementParameters = REQUIREMENTS) -> float:
    return float(rp.value_per_m3 * np.sum(useful_removal(s, req)) * s.dt)


def operation_cost(energy_kwh: float, rp: RewardParameters = REWARD) -> float:
    return float(rp.cost_per_kwh * energy_kwh)


def architecture_cost(design: Design, rp: RewardParameters = REWARD) -> Dict[str, Any]:
    """Σ_v c_v + Σ_e c_e from the design's typed dependency graph; itemised."""
    g = build_graph(design)
    items: Dict[str, float] = {}
    for n, d in g.nodes(data=True):
        kind = d["kind"]
        if kind == "link":
            items[n] = rp.link_costs[d["variant"]]
        elif kind in ("sensor", "actuator"):
            items[n] = rp.component_costs[kind][d["variant"]]
        elif kind == "control":
            items[n] = rp.component_costs["control"][n]
    return {"total": float(sum(items.values())), "items": items,
            "components": float(sum(v for n, v in items.items() if g.nodes[n]["kind"] != "link")),
            "links": float(sum(v for n, v in items.items() if g.nodes[n]["kind"] == "link"))}


def reward(s: Signals, energy_kwh: float, design: Design, rp: RewardParameters = REWARD,
           req: RequirementParameters = REQUIREMENTS) -> Dict[str, Any]:
    """The three components and their total for one execution."""
    v, c_op, c_arch = service_value(s, rp, req), operation_cost(energy_kwh, rp), architecture_cost(design, rp)
    return {"total": float(v - c_op - c_arch["total"]), "service_value": v, "operation_cost": c_op,
            "architecture_cost": c_arch["total"], "architecture_items": c_arch["items"],
            "useful_volume_m3": float(np.sum(useful_removal(s, req)) * s.dt), "energy_kwh": float(energy_kwh),
            "horizon_s": float(s.horizon + s.dt),   # service and energy accrue over this; the architecture cost is one-time (time basis undecided)
            "parameters_version": rp.version, "provisional": rp.provisional}
