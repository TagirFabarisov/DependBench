"""The five SEAMS properties with quantitative margins.

P1 and P2 are ordinary temporal requirements on one execution (STL-style
robustness: a non-negative margin means satisfied, the magnitude says by how
much). P3, P4 and P5 are relational requirements on an eligible pair of
executions of the same design (HyperSTL with two universally quantified
traces, evaluated here on one pair at a time; the campaign layer takes the
minimum over pairs). When no eligible pair or no evaluable episode exists the
outcome is ``undefined``, never ``satisfied``.

Thresholds come from the existing RiskCPS requirements (methane critical 1.0 %,
flood level 3.0 m, reactivity deadline 60 s). Margins of P1/P2 combine three
components with different units, so each component is divided by its own
threshold before taking the minimum; the raw components are kept in ``detail``.
Tolerances of the relational properties are provisional and marked as such.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from ..core import Trace

METHANE_CRITICAL = 1.0      # %
FLOOD_LEVEL = 3.0           # m
REACTIVITY_DEADLINE = 60.0  # s
# provisional tolerances of the relational properties
P3_TOLERANCE = 0.10         # allowed increase of backlog time from low to high demand (fraction of the run)
P4_TOLERANCE = 0.5          # allowed water-level deviation caused by a fault, m (half the margin between water_high and flood)
P5_TOLERANCE = 0.10         # allowed backlog-time spread between two nominal executions (fraction of the run)
P4_RECOVERED = 0.05         # m: level deviation below which the faulty execution counts as recovered


@dataclass
class PropertyOutcome:
    name: str
    margin: Optional[float]            # None = undefined
    satisfied: Optional[bool]
    detail: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def undefined(cls, name: str, reason: str) -> "PropertyOutcome":
        return cls(name, None, None, {"undefined": reason})

    @classmethod
    def of(cls, name: str, margin: float, **detail) -> "PropertyOutcome":
        return cls(name, float(margin), bool(margin >= 0), detail)

    def to_dict(self):
        return {"name": self.name, "margin": self.margin, "satisfied": self.satisfied, "detail": self.detail}


# ------------------------------------------------------------------ signals on a common grid
@dataclass
class Signals:
    t: np.ndarray
    level: np.ndarray          # m, true
    methane: np.ndarray        # %, true
    energized: np.ndarray      # bool, pump actually running
    commanded: np.ndarray      # bool, controller command ON as received by the pump
    state: List[str]           # controller state (step function)
    water_high: float
    methane_release: float

    @property
    def dt(self) -> float:
        return float(self.t[1] - self.t[0]) if len(self.t) > 1 else 1.0


def _step(series, times, initial):
    out, i, cur = [], 0, initial
    for t in times:
        while i < len(series) and series[i][0] <= t:
            cur = series[i][1]
            i += 1
        out.append(cur)
    return out


def signals_of(trace: Trace, water_high: float, methane_release: float) -> Signals:
    lv = trace.series("sump", "level")
    t = np.array([x for x, _ in lv])
    level = np.array([v for _, v in lv], dtype=float)
    methane = np.array(_step(trace.series("methane", "concentration"), t, 0.0), dtype=float)
    energized = np.array(_step(trace.series("pump", "energized"), t, False), dtype=bool)
    commanded = np.array(_step(trace.series("pump", "on"), t, False), dtype=bool)
    state = _step(trace.series("controller", "state"), t, "Stopped")
    return Signals(t, level, methane, energized, commanded, state, water_high, methane_release)


# ------------------------------------------------------------------ building blocks
def safety_margin(s: Signals, lo: int = 0, hi: Optional[int] = None) -> float:
    """G(energized -> methane <= critical): worst (critical - methane) while energized."""
    m = s.methane[lo:hi][s.energized[lo:hi]]
    return float(METHANE_CRITICAL - m.max()) if m.size else METHANE_CRITICAL


def flood_margin(s: Signals, lo: int = 0, hi: Optional[int] = None) -> float:
    return float(FLOOD_LEVEL - s.level[lo:hi].max())


def demand(s: Signals) -> np.ndarray:
    """Pumping is both needed and admissible: water at/above water_high, methane at/below release."""
    return (s.level >= s.water_high) & (s.methane <= s.methane_release)


def reactivity_margin(s: Signals, mask: Optional[np.ndarray] = None) -> Dict[str, Any]:
    """F_[0,deadline] energized after every onset of demand (within ``mask``).
    Episodes that never get served count with a delay up to the end of the run."""
    d = demand(s)
    if mask is not None:
        d = d & mask
    delays, unresolved, i, n = [], 0, 0, len(s.t)
    while i < n:
        if d[i] and not s.energized[i] and (i == 0 or not d[i - 1]):
            j = i
            while j < n and d[j] and not s.energized[j]:
                j += 1
            if j >= n:
                unresolved += 1
                delays.append(float(s.t[-1] - s.t[i]))
            else:
                delays.append(float(s.t[j] - s.t[i]))
            i = j + 1
        else:
            i += 1
    worst = max(delays) if delays else None
    margin = REACTIVITY_DEADLINE if worst is None else REACTIVITY_DEADLINE - worst
    return {"margin": float(margin), "episodes": len(delays), "unresolved": unresolved, "worst_delay": worst}


def availability(s: Signals) -> Optional[float]:
    """Fraction of demand time during which the pump actually runs; None without demand."""
    d = demand(s)
    if not d.any():
        return None
    return float(np.mean(s.energized[d]))


def backlog(s: Signals) -> float:
    """Fraction of the run during which the sump is at or above the pumping threshold:
    how much of the time the design is behind on drainage, whatever the cause
    (demand, methane inhibition, faults). Always defined."""
    return float(np.mean(s.level >= s.water_high))


def _combine(name: str, safety: float, flood: float, react: Dict[str, Any], **extra) -> PropertyOutcome:
    comps = {"safety": safety / METHANE_CRITICAL, "flood": flood / FLOOD_LEVEL, "reactivity": react["margin"] / REACTIVITY_DEADLINE}
    worst = min(comps, key=comps.get)
    return PropertyOutcome.of(name, comps[worst], binding=worst, normalised=comps, safety_margin=safety,
                              flood_margin=flood, reactivity=react, **extra)


# ------------------------------------------------------------------ P1, P2
def P1(s: Signals) -> PropertyOutcome:
    """Operational viability on a nominal execution: the pump never runs in critical
    methane, the sump never floods, and demand is served within the deadline."""
    return _combine("P1", safety_margin(s), flood_margin(s), reactivity_margin(s), availability=availability(s))


def P2(s: Signals, onset: float, end: float, service_expected: bool, recovery_window: float) -> PropertyOutcome:
    """Fault tolerance on a faulty execution: safety and flood bounds hold throughout;
    demand is served within the deadline, except during the fault when a fail-safe
    shutdown is acceptable for this fault; after the fault, service must be back."""
    mask = np.ones_like(s.t, dtype=bool)
    if not service_expected:
        mask &= ~((s.t >= onset) & (s.t < end))
    react = reactivity_margin(s, mask)
    after = (s.t >= end) & (s.t < end + recovery_window)
    return _combine("P2", safety_margin(s), flood_margin(s), react, service_expected=service_expected,
                    availability_after_fault=availability(Signals(s.t[after], s.level[after], s.methane[after],
                                                                  s.energized[after], s.commanded[after],
                                                                  [st for st, a in zip(s.state, after) if a],
                                                                  s.water_high, s.methane_release)) if after.any() else None)


# ------------------------------------------------------------------ P3, P4, P5 (pairs)
def P3(low: Signals, high: Signals, tolerance: float = P3_TOLERANCE) -> PropertyOutcome:
    """Performance scalability: the backlog time under the higher demand must not exceed
    that under the lower demand by more than ``tolerance`` (same design and seed, so
    the methane interruptions are shared). Both executions must be complete."""
    if len(low.t) < 2 or len(high.t) < 2:
        return PropertyOutcome.undefined("P3", "an execution has no samples")
    b_lo, b_hi = backlog(low), backlog(high)
    return PropertyOutcome.of("P3", tolerance - (b_hi - b_lo), backlog_low=b_lo, backlog_high=b_hi,
                              availability_low=availability(low), availability_high=availability(high),
                              flood_margin_high=flood_margin(high), tolerance=tolerance, provisional_tolerance=True)


def P4(nominal: Signals, faulty: Signals, onset: float, end: float, recovery_window: float,
       tolerance: float = P4_TOLERANCE) -> PropertyOutcome:
    """Fault sensitivity: in the fault window and its recovery window the water level of
    the faulty execution stays within ``tolerance`` of the matched nominal one (same
    design, scenario, seed). A protective shutdown that both executions perform does
    not register, because the methane realisation is shared."""
    if len(nominal.t) != len(faulty.t) or not np.allclose(nominal.t, faulty.t):
        return PropertyOutcome.undefined("P4", "executions are not on the same time grid")
    w = (nominal.t >= onset) & (nominal.t < min(end + recovery_window, nominal.t[-1] + nominal.dt))
    if not w.any():
        return PropertyOutcome.undefined("P4", "fault window outside the execution")
    dev = np.abs(faulty.level - nominal.level)
    after = nominal.t >= end
    recovered = np.where(after & (dev < P4_RECOVERED))[0]
    recovery_time = float(nominal.t[recovered[0]] - end) if recovered.size else None
    d_nom, d_f = demand(nominal) & w, demand(faulty) & w
    unserved_nom = float(np.sum(d_nom & ~nominal.energized) * nominal.dt)
    unserved_f = float(np.sum(d_f & ~faulty.energized) * faulty.dt)
    return PropertyOutcome.of("P4", tolerance - float(dev[w].max()), max_level_deviation=float(dev[w].max()),
                              recovery_time=recovery_time, extra_unserved_demand_time=unserved_f - unserved_nom,
                              unsafe_energized_samples=int(np.sum(faulty.energized[w] & (faulty.methane[w] > METHANE_CRITICAL))),
                              tolerance=tolerance, provisional_tolerance=True)


def P5(a: Signals, b: Signals, tolerance: float = P5_TOLERANCE) -> PropertyOutcome:
    """Behavioural stability: two nominal executions of the same design under the same
    scenario but different stochastic draws have backlog times within ``tolerance``.
    Interface only; its usefulness is an evaluation question."""
    if len(a.t) < 2 or len(b.t) < 2:
        return PropertyOutcome.undefined("P5", "an execution has no samples")
    b_a, b_b = backlog(a), backlog(b)
    return PropertyOutcome.of("P5", tolerance - abs(b_a - b_b), backlog_a=b_a, backlog_b=b_b,
                              peak_level_a=float(a.level.max()), peak_level_b=float(b.level.max()),
                              tolerance=tolerance, provisional_tolerance=True)
