"""The five SEAMS requirements of the mine-pump CPS, with quantitative margins.

P1 and P2 are ordinary STL requirements on one execution. P3, P4 and P5 are
relational HyperSTL requirements on an eligible pair of executions of the same
design (two universally quantified traces; the campaign layer takes the minimum
over the eligible pairs, :func:`riskcps.seams.stl.forall`). Robustness follows
the quantitative semantics in :mod:`riskcps.seams.stl`. A non-negative margin
means satisfied; when no eligible pair or no evaluable instance exists the
outcome is ``undefined``, never satisfied.

All requirement parameters live in :class:`RequirementParameters`; those not
inherited from the existing RiskCPS requirements are PROVISIONAL and listed as
such. Signals are the actual physical state: true methane concentration, true
water level, the motor's actual electrical state (``energized``, E_motor), the
hydraulic state (``operating``) and actual water removal (the sump's outflow,
q). Controller commands and sensor readings are not used by any requirement.

Formulas (T = horizon, τ = response deadline):

  P1a  G_[0,T] ( m(t) ≥ m_critical ⇒ ¬E_motor(t) )
       robustness at t: m_critical − m(t) where the motor is energized, +cap
       otherwise; hard violation: ∃t E_motor(t) ∧ m(t) ≥ m_critical (equality
       counts). Residual flow after de-energization is not an electrical
       violation; it is reported separately.
  P1b  G_[0,T−τ] ( Demand(t) ∧ Permissible(t,t+τ) ⇒ F_[0,τ] ( q(t) ≥ q_min ) )
       Demand(t) = level(t) ≥ water_demand_level; Permissible(t,t+τ) =
       ∀s∈[t,t+τ] m(s) < methane_permit; q = actual water removal.
  P2a  = P1a on a fault-injection execution.
  P2b  = P1b with the fault scenario's service expectation inside the fault
       window (q_min scaled, response bound replaced, or no obligation when a
       fail-safe shutdown is acceptable); the recovery window after the fault is
       observed (P2c), not required.
  P3   ∀π_L,π_H matched: G_[0,T] ( d_H(t) − d_L(t) ≤ ε3 ),
       d_π(t) = max(0, level_π(t) − water_demand_level)  (service deficit, m).
  P4   ∀(π_0,π_f) matched: G_I ( L_f(t) − L_0(t) ≤ ε4 ), I = [onset, end+recovery],
       L_π(t) = ∫_0^t 1[Demand_π(s) ∧ Permissible(s) ∧ q_π(s) < q_min] ds
       (accumulated time of required service not delivered, s; Permissible from
       the shared methane realisation).
  P5   ∀π,π' repeated: G_[0,T](|m−m'| ≤ δ_m ∧ |u−u'| ≤ δ_u) ⇒ G_[0,T](|level−level'| ≤ δ_y)
       (robust behaviour, Nguyen et al. Sect. 3; parameters provisional).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from ..core import Trace
from . import stl
from .stl import Robustness

SAMPLE_EVERY = 10.0   # s, for stored robustness signals


@dataclass(frozen=True)
class RequirementParameters:
    version: str = "seams-requirements-2026-10-13"
    # inherited from the existing RiskCPS requirements
    methane_critical: float = 1.0        # %: pump operation at or above is prohibited
    response_deadline: float = 60.0      # s (τ): dewatering must begin within; includes the pump's physical response
    flood_level: float = 3.0             # m: diagnostic only (not part of P1–P5)
    # PROVISIONAL: design-independent requirement levels (not the controller's thresholds)
    methane_permit: float = 0.6          # %: below this, pumping is permitted and therefore required on demand
                                         #    (the case study's methane release level; 0.8 = its inhibit level
                                         #    makes the baseline fail P1b through its own hysteresis)
    water_demand_level: float = 2.0      # m: at or above this, dewatering is required
    q_min: float = 0.005                 # m^3/s: minimum useful water-removal rate (= nominal mean inflow)
    # PROVISIONAL tolerances of the relational requirements
    p3_tolerance: float = 0.5            # m  (ε3): allowed extra service deficit under high inflow
    p4_tolerance: float = 300.0          # s  (ε4): allowed extra undelivered-service time caused by a fault
    p5_input_methane: float = 0.5        # %  (δ_m): methane realisations count as close within
    p5_input_inflow: float = 0.005       # m^3/s (δ_u): inflow realisations count as close within
    p5_output_level: float = 0.5         # m  (δ_y): water levels must then stay within
    # diagnostics
    recovered_within: float = 0.05       # m: level deviation below which a fault-injection execution counts as recovered
    provisional: Sequence[str] = ("methane_permit", "water_demand_level", "q_min", "p3_tolerance", "p4_tolerance",
                                  "p5_input_methane", "p5_input_inflow", "p5_output_level", "recovered_within")

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["provisional"] = list(self.provisional)
        return d


REQUIREMENTS = RequirementParameters()
CAP = 1.0e3   # robustness assigned to a Boolean antecedent (vacuous instants); never the binding value when a trigger exists


@dataclass
class PropertyOutcome:
    name: str
    margin: Optional[float]            # None = undefined
    satisfied: Optional[bool]
    detail: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def undefined(cls, name: str, reason: str, **detail) -> "PropertyOutcome":
        return cls(name, None, None, {"undefined": reason, **detail})

    @classmethod
    def of(cls, name: str, margin: float, satisfied: Optional[bool] = None, **detail) -> "PropertyOutcome":
        return cls(name, float(margin), bool(margin >= 0) if satisfied is None else bool(satisfied), detail)

    def to_dict(self):
        return {"name": self.name, "margin": self.margin, "satisfied": self.satisfied, "detail": self.detail}


# ------------------------------------------------------------------ signals on a common grid
@dataclass
class Signals:
    t: np.ndarray
    level: np.ndarray          # m, true water level
    methane: np.ndarray        # %, true concentration
    outflow: np.ndarray        # m^3/s, actual water removal from the sump
    operating: np.ndarray      # bool, hydraulic state: pump delivering flow
    energized: np.ndarray      # bool, motor electrical state (E_motor): supplied with power
    commanded: np.ndarray      # bool, controller command ON as received by the pump
    inflow: np.ndarray         # m^3/s, environmental inflow (an input of the execution)
    state: List[str]           # controller state (step function)
    execution_id: str = ""     # provenance for relational evaluations

    @property
    def dt(self) -> float:
        return float(self.t[1] - self.t[0]) if len(self.t) > 1 else 1.0

    @property
    def horizon(self) -> float:
        return float(self.t[-1]) if len(self.t) else 0.0


def _step(series, times, initial):
    out, i, cur = [], 0, initial
    for t in times:
        while i < len(series) and series[i][0] <= t:
            cur = series[i][1]
            i += 1
        out.append(cur)
    return out


def signals_of(trace: Trace, execution_id: str = "") -> Signals:
    lv = trace.series("sump", "level")
    t = np.array([x for x, _ in lv])
    level = np.array([v for _, v in lv], dtype=float)
    methane = np.array(_step(trace.series("methane", "concentration"), t, 0.0), dtype=float)
    outflow = np.array(_step(trace.series("sump", "outflow"), t, 0.0), dtype=float)
    inflow = np.array(_step(trace.series("sump", "inflow"), t, 0.0), dtype=float)
    operating = np.array(_step(trace.series("pump", "operating"), t, False), dtype=bool)
    energized = np.array(_step(trace.series("pump", "energized"), t, False), dtype=bool)
    commanded = np.array(_step(trace.series("pump", "on"), t, False), dtype=bool)
    state = _step(trace.series("controller", "state"), t, "Stopped")
    return Signals(t, level, methane, outflow, operating, energized, commanded, inflow, state, execution_id)


def _grids_match(a: Signals, b: Signals) -> bool:
    return len(a.t) == len(b.t) and len(a.t) > 1 and bool(np.allclose(a.t, b.t))


def _downsample(t: np.ndarray, *signals: np.ndarray) -> Dict[str, List[float]]:
    dt = float(t[1] - t[0]) if len(t) > 1 else 1.0
    idx = np.arange(0, len(t), max(1, int(round(SAMPLE_EVERY / dt))))
    out = {"t": t[idx].round(3).tolist()}
    for i, s in enumerate(signals):
        out[f"s{i}"] = np.asarray(s, dtype=float)[idx].round(4).tolist()
    return out


# ------------------------------------------------------------------ predicates
def demand(s: Signals, p: RequirementParameters = REQUIREMENTS) -> np.ndarray:
    """Dewatering is required: true water level at or above the demand level."""
    return s.level >= p.water_demand_level


def permissible_now(methane: np.ndarray, p: RequirementParameters = REQUIREMENTS) -> np.ndarray:
    """Physical methane conditions permit pumping at this instant: m < methane_permit."""
    return np.asarray(methane) < p.methane_permit


# ------------------------------------------------------------------ P1a / P2a: methane-related safety
def methane_safety(s: Signals, p: RequirementParameters = REQUIREMENTS) -> Robustness:
    """G ( m ≥ m_critical ⇒ ¬E_motor ), on actual methane and the motor's actual
    electrical state. Robustness: m_critical − m(t) while energized (+cap when not).
    ``coverage['hard_violation']`` is the explicit Boolean: energized at or above the
    critical concentration at any instant, boundary equality included. Residual
    hydraulic flow after de-energization in critical methane is reported in
    ``coverage['residual_flow_in_critical_time']`` and is not a violation."""
    r = stl.implies(stl.boolean(s.energized, CAP), stl.le(s.methane, p.methane_critical))
    critical = s.methane >= p.methane_critical
    hard = bool(np.any(s.energized & critical))
    res = stl.minimum_over(r, s.t, energized_samples=int(s.energized.sum()), hard_violation=hard,
                           unsafe_energized_time=float(np.sum(s.energized & critical) * s.dt),
                           residual_flow_in_critical_time=float(np.sum(s.operating & ~s.energized & critical) * s.dt))
    if res.value is not None and not s.energized.any():
        res.vacuous = True
    return res


# ------------------------------------------------------------------ P1b / P2b: required dewatering
@dataclass(frozen=True)
class ServiceSegment:
    """What is required of the dewatering service on [t0, t1): the minimum removal
    rate, the response bound, and whether an obligation exists at all (a fail-safe
    shutdown may be acceptable while some faults are active)."""
    t0: float
    t1: float
    q_min: float
    tau: float
    active: bool = True
    label: str = "standard"


def dewatering_service(s: Signals, segments: Sequence[ServiceSegment], p: RequirementParameters = REQUIREMENTS) -> Robustness:
    """G_[0,T−τ] ( Demand(t) ∧ Permissible(t,t+τ) ⇒ F_[0,τ] ( q(t) ≥ q_min ) ), with
    q_min and τ taken from the segment that contains t. Robustness at a trigger
    instant: max_{s∈[t,t+τ]} q(s) − q_min; the margin is the minimum over all
    trigger instants. Instants whose response window would end after the horizon
    are not evaluated (coverage['evaluated_until']). Undefined when no trigger
    instant exists: satisfaction is never assumed from the absence of demand."""
    dt, n = s.dt, len(s.t)
    dem = demand(s, p)
    values, times, per_segment, delays, unresolved, lapsed = [], [], [], [], 0, 0
    evaluated_until = 0.0
    for seg in segments:
        in_seg = (s.t >= seg.t0) & (s.t < seg.t1)
        if not seg.active or not in_seg.any():
            per_segment.append({"label": seg.label, "active": seg.active, "triggers": 0})
            continue
        perm = stl.globally(stl.le(s.methane, p.methane_permit), dt, 0.0, seg.tau) > 0      # m < permit throughout the window
        f = stl.eventually(stl.ge(s.outflow, seg.q_min), dt, 0.0, seg.tau)                 # F_[0,τ] (q ≥ q_min)
        m = len(f)
        if m == 0:
            per_segment.append({"label": seg.label, "active": True, "triggers": 0, "note": "window longer than execution"})
            continue
        evaluated_until = max(evaluated_until, float(s.t[m - 1]))
        trigger = dem[:m] & perm & in_seg[:m]
        r = stl.implies(stl.boolean(trigger, CAP), f)
        k = int(trigger.sum())
        per_segment.append({"label": seg.label, "active": True, "q_min": seg.q_min, "tau": seg.tau, "triggers": k})
        if k:
            values.append(r[trigger])
            times.append(s.t[:m][trigger])
            # time-domain diagnostic: delay from each onset of a demand instance until q ≥ q_min
            onsets = np.where(trigger & ~np.concatenate(([False], trigger[:-1])))[0]
            served, need = s.outflow >= seg.q_min, dem & permissible_now(s.methane, p)
            for i in onsets:
                j = i
                while j < n and not served[j] and need[j]:
                    j += 1
                if j >= n:
                    unresolved += 1                     # still unserved at the horizon
                    delays.append(float(s.t[-1] - s.t[i]))
                elif served[j]:
                    delays.append(float(s.t[j] - s.t[i]))
                else:
                    lapsed += 1                         # demand or permissibility ended before service began
    coverage = {"triggers": int(sum(len(v) for v in values)), "segments": per_segment, "evaluated_until": evaluated_until,
                "demand_instances": len(delays) + lapsed, "unresolved_instances": unresolved, "lapsed_instances": lapsed,
                "worst_response_delay": max(delays) if delays else None}
    if not values:
        return Robustness(None, coverage=coverage, undefined="no demand instance under permissible methane")
    v, tt = np.concatenate(values), np.concatenate(times)
    i = int(np.argmin(v))
    return Robustness(float(v[i]), float(tt[i]), [float(s.t[0]), evaluated_until], coverage)


def _compose(name: str, parts: Dict[str, Robustness], scales: Dict[str, float], hard: bool, **extra) -> PropertyOutcome:
    """One outcome from components with different units: each margin divided by its
    own explicit scale, the minimum taken; the Boolean hard-safety verdict overrides."""
    normalised = {k: (r.value / scales[k] if r.value is not None else None) for k, r in parts.items()}
    detail = {"components": {k: r.to_dict() for k, r in parts.items()}, "normalisation": scales,
              "normalised": normalised, "hard_safety_violation": hard, **extra}
    if any(v is None for v in normalised.values()):
        missing = [k for k, v in normalised.items() if v is None]
        return PropertyOutcome.undefined(name, f"component(s) undefined: {', '.join(missing)}", **detail)
    binding = min(normalised, key=normalised.get)
    satisfied = (not hard) and all(r.satisfied for r in parts.values())
    return PropertyOutcome.of(name, normalised[binding], satisfied, binding=binding, **detail)


def P1(s: Signals, p: RequirementParameters = REQUIREMENTS) -> PropertyOutcome:
    """Functional correctness on a nominal execution: P1a ∧ P1b."""
    a = methane_safety(s, p)
    b = dewatering_service(s, [ServiceSegment(0.0, s.horizon + s.dt, p.q_min, p.response_deadline)], p)
    return _compose("P1", {"P1a": a, "P1b": b}, {"P1a": p.methane_critical, "P1b": p.q_min},
                    bool(a.coverage.get("hard_violation")), diagnostics=_diagnostics(s, p))


def P2(s: Signals, fault, p: RequirementParameters = REQUIREMENTS) -> PropertyOutcome:
    """Fault tolerance on a fault-injection execution: P2a (hard safety, unconditional)
    ∧ P2b (the service expectation the fault scenario specifies), with P2c recovery
    observations recorded, not required."""
    svc = fault.service
    T = s.horizon + s.dt
    segments = [ServiceSegment(0.0, fault.onset, p.q_min, p.response_deadline, True, "before fault"),
                ServiceSegment(fault.onset, fault.end, p.q_min * svc.min_rate_fraction, svc.interruption_bound,
                               svc.expected, "fault active"),
                ServiceSegment(fault.end, fault.end + fault.recovery_window, p.q_min, p.response_deadline, False, "recovery (observed)"),
                ServiceSegment(fault.end + fault.recovery_window, T, p.q_min, p.response_deadline, True, "after recovery window")]
    a = methane_safety(s, p)
    b = dewatering_service(s, segments, p)
    return _compose("P2", {"P2a": a, "P2b": b}, {"P2a": p.methane_critical, "P2b": p.q_min},
                    bool(a.coverage.get("hard_violation")), service_expectation=svc.to_dict(),
                    recovery=recovery_observation(s, fault.end, fault.recovery_window, p), diagnostics=_diagnostics(s, p))


def recovery_observation(s: Signals, end: float, window: float, p: RequirementParameters = REQUIREMENTS) -> Dict[str, Any]:
    """P2c: after the fault ends, when is the required service next delivered on
    demand, and how much of the demanded, permissible time in the recovery window
    is served. Diagnostic only."""
    after = s.t >= end
    if not after.any():
        return {"undefined": "fault ends after the horizon"}
    need = demand(s, p) & permissible_now(s.methane, p)
    served = s.outflow >= p.q_min
    idx = np.where(after & need)[0]
    if idx.size == 0:
        return {"resumed_service": None, "recovery_time": None, "note": "no demand after the fault",
                "availability_in_window": None}
    first_served = np.where(after & need & served)[0]
    win = after & (s.t < end + window)
    avail = float(np.mean(served[win & need])) if (win & need).any() else None
    return {"resumed_service": bool(first_served.size), "recovery_time": float(s.t[first_served[0]] - end) if first_served.size else None,
            "availability_in_window": avail}


def _diagnostics(s: Signals, p: RequirementParameters) -> Dict[str, Any]:
    need = demand(s, p) & permissible_now(s.methane, p)
    served = s.outflow >= p.q_min
    return {"flood_margin": float(p.flood_level - s.level.max()), "peak_level": float(s.level.max()),
            "time_demand": float(need.sum() * s.dt), "unmet_service_time": float(np.sum(need & ~served) * s.dt),
            "service_availability": float(np.mean(served[need])) if need.any() else None,
            "operating_time": float(s.operating.sum() * s.dt), "energized_time": float(s.energized.sum() * s.dt),
            "time_methane_critical": float(np.sum(s.methane >= p.methane_critical) * s.dt),
            "level_fell_while_operating": bool(np.any(np.diff(s.level)[s.operating[1:]] < 0)) if len(s.t) > 1 else None}


# ------------------------------------------------------------------ P3: inflow-load tolerance (pair)
def service_deficit(s: Signals, p: RequirementParameters = REQUIREMENTS) -> np.ndarray:
    """d_π(t) = max(0, level(t) − water_demand_level): water that should have been removed, m."""
    return np.maximum(0.0, s.level - p.water_demand_level)


def P3(low: Signals, high: Signals, p: RequirementParameters = REQUIREMENTS) -> PropertyOutcome:
    """∀π_L,π_H matched: G_[0,T] ( d_H(t) − d_L(t) ≤ ε3 ). The pair must be on one time
    grid (same design, same environmental realisation, different inflow level)."""
    if not _grids_match(low, high):
        return PropertyOutcome.undefined("P3", "executions are not on the same time grid",
                                         traces=[low.execution_id, high.execution_id])
    d_lo, d_hi = service_deficit(low, p), service_deficit(high, p)
    r = stl.le(d_hi - d_lo, p.p3_tolerance)
    res = stl.minimum_over(r, low.t, [float(low.t[0]), float(low.t[-1])])
    return PropertyOutcome.of("P3", res.value, robustness=res.to_dict(), traces=[low.execution_id, high.execution_id],
                              tolerance=p.p3_tolerance, provisional_tolerance=True,
                              max_deficit_low=float(d_lo.max()), max_deficit_high=float(d_hi.max()),
                              time_in_deficit_low=float(np.sum(d_lo > 0) * low.dt), time_in_deficit_high=float(np.sum(d_hi > 0) * high.dt),
                              peak_level_high=float(high.level.max()), signal=_downsample(low.t, d_lo, d_hi, r))


# ------------------------------------------------------------------ P4: fault sensitivity as fault-induced service loss (pair)
def service_loss(s: Signals, permissible: np.ndarray, p: RequirementParameters = REQUIREMENTS) -> np.ndarray:
    """L_π(t) = ∫_0^t 1[Demand_π ∧ Permissible ∧ q_π < q_min] ds: accumulated time of
    required dewatering service not delivered, s. ``permissible`` comes from the
    environmental realisation the pair shares, not from the pump state reached."""
    missing = demand(s, p) & permissible & (s.outflow < p.q_min)
    return np.cumsum(missing) * s.dt


def P4(nominal: Signals, injected: Signals, fault, p: RequirementParameters = REQUIREMENTS) -> PropertyOutcome:
    """∀(π_0,π_f) matched: G_I ( L_f(t) − L_0(t) ≤ ε4 ), I = [onset, end + recovery window]
    clipped to the horizon. Matched = same time grid and identical methane realisation."""
    ids = [nominal.execution_id, injected.execution_id]
    if not _grids_match(nominal, injected):
        return PropertyOutcome.undefined("P4", "executions are not on the same time grid", traces=ids)
    if not np.allclose(nominal.methane, injected.methane):
        return PropertyOutcome.undefined("P4", "methane realisation differs: the pair is not matched", traces=ids)
    t = nominal.t
    interval = [float(fault.onset), float(min(fault.end + fault.recovery_window, t[-1]))]
    if interval[0] > t[-1]:
        return PropertyOutcome.undefined("P4", "fault window outside the execution", traces=ids)
    perm = permissible_now(nominal.methane, p)
    l0, lf = service_loss(nominal, perm, p), service_loss(injected, perm, p)
    delta = lf - l0
    r = stl.le(delta, p.p4_tolerance)
    res = stl.minimum_over(r, t, interval)
    w = (t >= interval[0]) & (t <= interval[1])
    dev = np.abs(injected.level - nominal.level)
    after = t >= fault.end
    recovered = np.where(after & (dev < p.recovered_within))[0]
    eligible = float(np.sum(demand(nominal, p) & perm) * nominal.dt)
    return PropertyOutcome.of("P4", res.value, robustness=res.to_dict(), traces=ids, fault_id=fault.fault_id,
                              tolerance=p.p4_tolerance, provisional_tolerance=True,
                              service_loss_nominal=float(l0[-1]), service_loss_injected=float(lf[-1]),
                              extra_service_loss_in_interval=float(delta[w].max()) if w.any() else None,
                              extra_service_loss_at_end=float(delta[-1]),
                              service_availability_nominal=(1.0 - l0[-1] / eligible) if eligible > 0 else None,
                              service_availability_injected=(1.0 - lf[-1] / eligible) if eligible > 0 else None,
                              max_level_deviation=float(dev[w].max()) if w.any() else None,
                              recovery_time=float(t[recovered[0]] - fault.end) if recovered.size else None,
                              unsafe_energized_time=float(np.sum(injected.energized & (injected.methane >= p.methane_critical) & w) * injected.dt),
                              signal=_downsample(t, l0, lf, r))


# ------------------------------------------------------------------ P5: behavioural stability (pair)
def P5(a: Signals, b: Signals, p: RequirementParameters = REQUIREMENTS) -> PropertyOutcome:
    """∀π,π' repeated executions: G(|m−m'| ≤ δ_m ∧ |u−u'| ≤ δ_u) ⇒ G(|level−level'| ≤ δ_y).
    Antecedent and consequent are each a G over the whole run; the implication is
    taken at trace level (max(−ρ_ante, ρ_cons)). Both sides are recorded so a
    vacuous result (inputs not close) is visible. Parameters provisional; P5 is not a
    qualification requirement."""
    ids = [a.execution_id, b.execution_id]
    if not _grids_match(a, b):
        return PropertyOutcome.undefined("P5", "executions are not on the same time grid", traces=ids)
    ante_sig = stl.and_(stl.le(np.abs(a.methane - b.methane), p.p5_input_methane), stl.le(np.abs(a.inflow - b.inflow), p.p5_input_inflow))
    cons_sig = stl.le(np.abs(a.level - b.level), p.p5_output_level)
    ante, cons = stl.minimum_over(ante_sig, a.t), stl.minimum_over(cons_sig, a.t)
    value = max(-ante.value, cons.value)
    return PropertyOutcome.of("P5", value, antecedent=ante.to_dict(), consequent=cons.to_dict(), traces=ids,
                              inputs_close=bool(ante.value >= 0), vacuous=bool(ante.value < 0),
                              initial_level_difference=float(abs(a.level[0] - b.level[0])),
                              max_level_difference=float(np.abs(a.level - b.level).max()),
                              tolerances={"input_methane": p.p5_input_methane, "input_inflow": p.p5_input_inflow, "output_level": p.p5_output_level},
                              provisional_tolerance=True, signal=_downsample(a.t, ante_sig, cons_sig))
