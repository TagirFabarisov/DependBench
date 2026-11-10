"""The five SEAMS requirements of the mine-pump CPS, with quantitative margins.

Revised 15 October 2026 after the adversarial requirements verification
(docs/SEAMS_REQUIREMENTS_ADVERSARIAL_VERIFICATION.md). The engineering
interpretation, formula, parameters and verification evidence of every
requirement are kept in docs/SEAMS_REQUIREMENTS_SPECIFICATION.md; this module
implements them. Scientific choices that are still open are listed there and in
the decision register; they are implemented as explicit, labelled parameters,
never settled here.

P1 and P2 are ordinary STL requirements on one execution. P3, P4 and P5 are
relational HyperSTL requirements on an eligible pair of executions of the same
design. Robustness follows :mod:`riskcps.seams.stl`. Every outcome carries an
explicit status (satisfied | violated | not_exercised | pending | undefined); a
missing margin never stands in for a number and never reads as satisfied.

Signals are the actual physical state: true methane concentration m, true
water level h, actual water removal q (the sump's outflow), the motor's
electrical state E (``energized``) and the hydraulic state (``operating``).
Controller commands and sensor readings are not used by any requirement.

Sampling convention (1 s physics step): the sample at time t carries the
methane concentration at the END of the step (t−1, t], the motor's electrical
state DURING that step and the level at its end. A crossing of the critical
concentration inside a step in which the motor was still powered is therefore
flagged (conservative). Events shorter than one step cannot be established.

Formulas (T = horizon, τ = response deadline):

  P1a  G_[0,T] ( m(t) ≥ m_critical ⇒ ¬E(t) )
       Boolean authority: hard = ∃t E(t) ∧ m(t) ≥ m_critical (equality counts).
       Graded margin: min over energized instants of m_critical − m(t); no
       graded margin when the motor is never energized (vacuously satisfied,
       flagged; no placeholder number is reported).
  P1b  three separate measurements of adequate dewatering:
       (i)   accumulation  G_[0,T] ( h(t) ≤ h_max ), margin min(h_max − h); unconditional
             (D15: holds during methane prohibition and activated faults alike);
       (ii)  response      for every instant t with Demand(t) ∧ Permissible(t):
             F over the following τ seconds of permissible time (the deadline
             clock pauses while methane prohibits pumping; it is suspended, not
             cancelled) of q(s) ≥ q_min; margin min over triggers of max_window q − q_min;
       (iii) coverage      whether (ii) was exercised, how often, pending
             instances at the horizon (censored), delays.
       Demand(t) = h(t) ≥ water_demand_level; Permissible(t) = m(t) < methane_permit
       (strict); served = q ≥ q_req (non-strict).
  P2a  = P1a on a fault-injection execution, over the whole execution.
  P2b  = P1b on a fault-injection execution: the same predicates, thresholds,
       deadline clock, accumulation bound and coverage semantics, evaluated by
       the same function (D17/D18, 16 Oct 2026). The recorded fault activation
       decides whether the experiment happened and splits the coverage report,
       never what passes. No fault-specific relaxation, no recovery allowance.
  P2c  recovery observation with explicit states; diagnostic only.
  P3   ∀(π_L, π_H) matched: G_[0,T] ( d_H(t) − d_L(t) ≤ ε3 ), d = max(0, h − h_demand).
       Matched: same design, initial level, methane realisation, time grid; the
       second execution carries the higher inflow. Unmatched pairs are rejected.
  P4   ∀(π_0, π_f) matched: G_I ( L_f(t) − L_0(t) ≤ ε4 ),
       L_π(t) = ∫_0^t 1[Demand_π ∧ Permissible ∧ q_π < q_min] ds (Permissible from
       the shared methane realisation). I by the interval rule (default: from the
       recorded onset to the horizon; alternatives reported). Not exercised when
       no required service was eligible in I.
  P5   ∀(π, π') repeated: G ( CloseOut(0) ∧ G_[0,t] CloseIn ⇒ CloseOut(t) ), the
       antecedent prefix-closed: an input difference at s excuses nothing before
       s. CloseIn = |m−m'| ≤ δ_m ∧ |u−u'| ≤ δ_u, CloseOut = |h−h'| ≤ δ_y. Margin =
       min over the eligible prefix of δ_y − |h−h'| (consequent only, metres);
       not exercised when the prefix is empty. Not a qualification requirement.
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
    version: str = "seams-requirements-2026-10-16"
    # inherited from the existing RiskCPS requirements
    methane_critical: float = 1.0        # %: energization at or above is prohibited (P1a/P2a)
    response_deadline: float = 60.0      # s (τ): dewatering must begin within; includes the pump's physical response
    water_max_level: float = 3.0         # m (h_max): the flood-protection level inherited from StationConfig;
                                         #    P1b/P2b accumulation bound, unconditional (D15 AGREED 16 Oct 2026)
    # PROVISIONAL: design-independent requirement levels (not the controller's thresholds)
    methane_permit: float = 0.6          # %: below this, pumping is permitted and therefore required on demand
    water_demand_level: float = 2.0      # m: at or above this, dewatering is required
    q_min: float = 0.005                 # m^3/s: minimum useful water-removal rate (= nominal mean inflow)
    # PROVISIONAL tolerances of the relational requirements
    p3_tolerance: float = 0.5            # m  (ε3): allowed extra service deficit under high inflow
    p3_inflow_tolerance: float = 0.3     # relative: realised mean inflow may deviate this much from the prescribed one
    p4_tolerance: float = 300.0          # s  (ε4): allowed extra undelivered-service time caused by a fault
    p4_interval_rule: str = "horizon"    # "horizon" | "window" | "reconvergence": observation interval of P4 (DECISION NEEDED)
    p5_input_methane: float = 0.5        # %  (δ_m): methane realisations count as close within
    p5_input_inflow: float = 0.005       # m^3/s (δ_u): inflow realisations count as close within
    p5_output_level: float = 0.5         # m  (δ_y): water levels must then stay within (also the initial-level closeness)
    # diagnostics
    recovered_within: float = 0.05       # m: level deviation below which a fault-injection execution counts as re-converged
    initial_level_tolerance: float = 0.01   # m: two executions count as sharing the initial level within this
    provisional: Sequence[str] = ("methane_permit", "water_demand_level", "q_min", "p3_tolerance", "p3_inflow_tolerance",
                                  "p4_tolerance", "p4_interval_rule", "p5_input_methane", "p5_input_inflow", "p5_output_level",
                                  "recovered_within", "initial_level_tolerance")
    decision_needed: Sequence[str] = ("p4_interval_rule",)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["provisional"] = list(self.provisional)
        d["decision_needed"] = list(self.decision_needed)
        return d


REQUIREMENTS = RequirementParameters()


@dataclass
class PropertyOutcome:
    name: str
    margin: Optional[float]            # None = no graded margin (see status / detail['undefined'])
    satisfied: Optional[bool]          # None = nothing established
    detail: Dict[str, Any] = field(default_factory=dict)
    status: str = "undefined"

    @classmethod
    def undefined(cls, name: str, reason: str, status: str = "undefined", **detail) -> "PropertyOutcome":
        return cls(name, None, None, {"undefined": reason, **detail}, status)

    @classmethod
    def of(cls, name: str, margin: float, satisfied: Optional[bool] = None, **detail) -> "PropertyOutcome":
        sat = bool(margin >= 0) if satisfied is None else bool(satisfied)
        return cls(name, float(margin), sat, detail, "satisfied" if sat else "violated")

    def to_dict(self):
        return {"name": self.name, "margin": self.margin, "satisfied": self.satisfied, "status": self.status, "detail": self.detail}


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
    # identity of the execution, for verifying that a pair is matched (None = unknown, check skipped and reported)
    design_id: Optional[str] = None
    scenario: Optional[str] = None
    realisation: Optional[int] = None
    initial_level: Optional[float] = None       # m, drawn per realisation (before the first step)
    initial_methane: Optional[float] = None     # %, drawn per realisation
    inflow_mean_prescribed: Optional[float] = None   # m^3/s, the operating scenario's mean inflow

    @property
    def dt(self) -> float:
        return float(self.t[1] - self.t[0]) if len(self.t) > 1 else 1.0

    @property
    def horizon(self) -> float:
        return float(self.t[-1]) if len(self.t) else 0.0

    @property
    def h0(self) -> float:
        """The initial level used for matching: the recorded one, else the first sample."""
        return float(self.initial_level) if self.initial_level is not None else float(self.level[0])


def _step(series, times, initial):
    out, i, cur = [], 0, initial
    for t in times:
        while i < len(series) and series[i][0] <= t:
            cur = series[i][1]
            i += 1
        out.append(cur)
    return out


def signals_of(trace: Trace, execution_id: str = "", **identity) -> Signals:
    """Signals from a record-list trace (the pre-consolidation form; see :func:`riskcps.compat.legacy_trace`)."""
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
    h0 = trace.series("sump", "initial_level")
    m0 = trace.series("methane", "initial_concentration")
    return Signals(t, level, methane, outflow, operating, energized, commanded, inflow, state, execution_id,
                   initial_level=float(h0[0][1]) if h0 else None, initial_methane=float(m0[0][1]) if m0 else None, **identity)


# the signals of a riskcps.Result that these monitors read
REQUIRED_SIGNALS = ("sump.level_m", "methane.concentration_pct", "pump.discharge_m3_s", "sump.inflow_background_m3_s",
                    "pump.energized", "pump.hydraulic_active", "pump.command", "controller.state")


def signals_from_result(result, execution_id: Optional[str] = None, **identity) -> Signals:
    """Signals from a :class:`riskcps.Result` recorded with at least :data:`REQUIRED_SIGNALS`.

    ``energized`` is the motor's actual electrical state (``pump.energized``), ``methane`` the true concentration,
    ``outflow`` the water actually removed, ``operating`` the hydraulic state (``pump.hydraulic_active``),
    ``commanded`` the command last delivered to the pump, ``inflow`` the background inflow (as before; surges
    are a separate signal). The monitors' mathematics is unchanged."""
    t, level = result.signal("sump.level_m")
    ts, sv = result.signal("controller.state")
    idx = np.searchsorted(ts, t, side="right") - 1
    state = [str(sv[i]) if i >= 0 else "Stopped" for i in idx]
    ident = {"design_id": result.architecture["architecture_id"], "scenario": result.conditions["settings"]["scenario"],
             "realisation": int(result.provenance["seed"]), "inflow_mean_prescribed": result.conditions["parameters"]["inflow_mean_m3_s"]}
    ident.update(identity)
    return Signals(np.array(t, dtype=float), np.array(level, dtype=float), np.array(result.signal("methane.concentration_pct")[1], dtype=float),
                   np.array(result.signal("pump.discharge_m3_s")[1], dtype=float), np.array(result.signal("pump.hydraulic_active")[1], dtype=bool),
                   np.array(result.signal("pump.energized")[1], dtype=bool), np.array(result.signal("pump.command")[1], dtype=bool),
                   np.array(result.signal("sump.inflow_background_m3_s")[1], dtype=float), state,
                   execution_id if execution_id is not None else result.run_id,
                   initial_level=float(result.details["initial"]["water_level_m"]),
                   initial_methane=float(result.details["initial"]["methane_pct"]), **ident)


def _grids_match(a: Signals, b: Signals) -> bool:
    return len(a.t) == len(b.t) and len(a.t) > 1 and bool(np.allclose(a.t, b.t))


def _matching_problems(a: Signals, b: Signals, p: RequirementParameters, same_inflow: bool) -> List[str]:
    """Why a pair is not matched (empty = matched on every verifiable attribute).
    Attributes unknown on either side are reported as unverified, not as problems."""
    problems = []
    if not _grids_match(a, b):
        return ["executions are not on the same time grid"]
    if a.design_id is not None and b.design_id is not None and a.design_id != b.design_id:
        problems.append("the executions are of different designs")
    if not np.allclose(a.methane, b.methane):
        problems.append("methane realisation differs")
    if same_inflow and not np.allclose(a.inflow, b.inflow):
        problems.append("inflow realisation differs")
    if abs(a.h0 - b.h0) > p.initial_level_tolerance:
        problems.append(f"initial level differs ({a.h0:.3f} vs {b.h0:.3f} m)")
    if a.initial_methane is not None and b.initial_methane is not None and abs(a.initial_methane - b.initial_methane) > 1e-9:
        problems.append("initial methane concentration differs")
    return problems


def _unverified(a: Signals, b: Signals) -> List[str]:
    out = []
    if a.design_id is None or b.design_id is None:
        out.append("design identity")
    if a.initial_level is None or b.initial_level is None:
        out.append("recorded initial level (first sample used)")
    if a.realisation is None or b.realisation is None:
        out.append("realisation identifier")
    return out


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
    """Physical methane conditions permit pumping at this instant: m < methane_permit (strict)."""
    return np.asarray(methane) < p.methane_permit


# ------------------------------------------------------------------ P1a / P2a: methane-related safety
def methane_safety(s: Signals, p: RequirementParameters = REQUIREMENTS) -> Robustness:
    """G ( m ≥ m_critical ⇒ ¬E_motor ), on actual methane and the motor's actual
    electrical state. Boolean authority ``coverage['hard_violation']``: energized
    at or above the critical concentration at any instant, boundary equality
    included; it decides the verdict. Graded margin: m_critical − m(t) minimised
    over the energized instants (zero at equality, with the verdict False). When
    the motor is never energized the obligation holds vacuously: satisfied,
    flagged ``vacuous``, and NO graded margin is reported (no placeholder).
    Residual hydraulic flow after de-energization in critical methane is reported
    in ``coverage['residual_flow_in_critical_time']`` and is not a violation."""
    critical = s.methane >= p.methane_critical
    hard = bool(np.any(s.energized & critical))
    cov = {"hard_violation": hard, "energized_time": float(s.energized.sum() * s.dt),
           "unsafe_energized_time": float(np.sum(s.energized & critical) * s.dt),
           "time_methane_critical": float(critical.sum() * s.dt),
           "residual_flow_in_critical_time": float(np.sum(s.operating & ~s.energized & critical) * s.dt),
           "first_unsafe_time": float(s.t[np.argmax(s.energized & critical)]) if hard else None,
           "sampling": "sample t: methane at the end of step (t-1,t], energization during the step"}
    if not s.energized.any():
        cov["note"] = "motor never energized: the prohibited condition cannot occur; no graded margin"
        return Robustness(None, coverage=cov, vacuous=True, verdict=True, status="satisfied")
    r = np.where(s.energized, p.methane_critical - s.methane, np.inf)
    i = int(np.argmin(r))
    return Robustness(float(r[i]), float(s.t[i]), [float(s.t[0]), float(s.t[-1])], cov, verdict=not hard)


# ------------------------------------------------------------------ P1b / P2b: adequate dewatering
@dataclass(frozen=True)
class ServiceSegment:
    """What is required of the dewatering service on [t0, t1): the required removal
    rate, the response bound, whether a response obligation exists at all (a
    fail-safe shutdown may be declared acceptable while some faults are active)
    and whether the accumulation bound applies."""
    t0: float
    t1: float
    q_min: float
    tau: float
    active: bool = True
    label: str = "standard"
    accumulation: bool = True


def _profile(s: Signals, segments: Sequence[ServiceSegment], p: RequirementParameters):
    """Per-instant obligation profile: expected(t), q_req(t), tau(t), accumulation(t), covered(t)."""
    n = len(s.t)
    expected, covered, acc = np.zeros(n, bool), np.zeros(n, bool), np.zeros(n, bool)
    q_req, tau = np.full(n, p.q_min), np.full(n, p.response_deadline)
    for seg in segments:
        m = (s.t >= seg.t0) & (s.t < seg.t1)
        covered |= m
        expected[m] = seg.active
        acc[m] = seg.accumulation
        q_req[m] = seg.q_min
        tau[m] = seg.tau
    return expected, q_req, tau, acc, covered


def response_obligation(s: Signals, segments: Sequence[ServiceSegment], p: RequirementParameters = REQUIREMENTS) -> Robustness:
    """P1b(ii): for every instant t with Demand ∧ Permissible ∧ Expected, actual
    removal q ≥ q_req must occur within τ seconds of permissible, expected time
    after t (the deadline clock pauses while methane prohibits pumping or no
    service is expected). Margin at a trigger: max over its window of q − q_req;
    overall: the minimum over the evaluable triggers. A trigger whose window is cut
    by the horizon counts as satisfied if removal occurred before the horizon and
    as PENDING (censored) otherwise. No trigger at all: NOT EXERCISED."""
    dt, n = s.dt, len(s.t)
    expected, q_req, tau, _, covered = _profile(s, segments, p)
    dem, perm = demand(s, p), permissible_now(s.methane, p)
    clock = perm & expected                       # instants that count against the deadline
    served = s.outflow >= q_req
    trigger = dem & clock & covered
    ctime = np.concatenate(([0.0], np.cumsum(clock) * dt))    # clock time elapsed before index i (over [0, i))
    values, times, pending_idx = [], [], []
    for i in np.where(trigger)[0]:
        # F_[0,τ] on the clock-time axis: the window holds every s ≥ i with ctime[s] − ctime[i] ≤ τ
        # (inclusive, as F_[0,τ] over [t, t+τ] on the plain axis); it is complete when the clock
        # time elapsed by the last sample reaches τ, otherwise the horizon cuts it.
        need = ctime[i] + tau[i]
        j = int(np.searchsorted(ctime[:n], need, side="right")) - 1
        complete = ctime[n - 1] - ctime[i] >= tau[i] - 1e-9
        best = float(np.max(s.outflow[i:j + 1] - q_req[i:j + 1]))
        if complete or best >= 0:
            values.append(best); times.append(s.t[i])
        else:                                      # window cut by the horizon and no removal yet: censored
            pending_idx.append(i)
    # time-domain diagnostics per demand instance (onsets of maximal trigger runs)
    onsets = np.where(trigger & ~np.concatenate(([False], trigger[:-1])))[0]
    delays, clock_delays, lapsed = [], [], 0
    for i in onsets:
        j = i
        while j < n and not served[j] and dem[j]:
            j += 1
        if j < n and served[j]:
            delays.append(float(s.t[j] - s.t[i])); clock_delays.append(float(ctime[j] - ctime[i]))
        elif j < n:
            lapsed += 1                             # demand ended before service began
    k = int(trigger.sum())
    pending_set = set(pending_idx)
    pending_instances = int(sum(1 for i in onsets if int(i) in pending_set))   # instances whose first trigger is censored
    coverage = {"triggers": k, "demand_instances": int(len(onsets)), "pending_instances": pending_instances,
                "pending_triggers": int(len(pending_idx)),
                "lapsed_instances": lapsed, "demanded_permissible_time": float(np.sum(dem & perm) * dt),
                "demanded_time": float(dem.sum() * dt), "served_fraction": float(np.mean(served[dem & clock])) if (dem & clock).any() else None,
                "worst_response_delay": max(delays) if delays else None,
                "worst_response_delay_clock": max(clock_delays) if clock_delays else None,
                "censored_from": float(s.t[pending_idx[0]]) if pending_idx else None,
                "segments": [{"label": g.label, "active": g.active, "q_min": g.q_min, "tau": g.tau,
                              "triggers": int(np.sum(trigger & (s.t >= g.t0) & (s.t < g.t1)))} for g in segments],
                "conventions": "Permissible: m < permit (strict); served: q >= q_req (non-strict); clock pauses while not permissible or not expected"}
    if k == 0:
        return Robustness(None, coverage=coverage, status="not_exercised",
                          undefined="response obligation not exercised: no demanded instant under permissible methane with service expected")
    if not values:
        return Robustness(None, coverage=coverage, status="pending",
                          undefined="response pending at the horizon: the deadline of every triggered instant lies beyond the observation")
    v, tt = np.asarray(values), np.asarray(times)
    i = int(np.argmin(v))
    return Robustness(float(v[i]), float(tt[i]), [float(s.t[0]), float(s.t[-1])], coverage)


def accumulation_bound(s: Signals, segments: Sequence[ServiceSegment], p: RequirementParameters = REQUIREMENTS) -> Robustness:
    """P1b(i): G ( h(t) ≤ h_max ) over the instants where the bound applies.
    Margin: min(h_max − h). Coverage separates the time above the bound into
    permissible and prohibited methane conditions (the design could, or could
    not, have pumped), and measures the longest continuous time above the demand
    level (the quantity a stabilisation-time bound would need)."""
    _, _, _, acc, covered = _profile(s, segments, p)
    where = acc & covered
    dem, perm = demand(s, p), permissible_now(s.methane, p)
    above = s.level > p.water_max_level
    runs = np.diff(np.concatenate(([0], (dem & perm).astype(int), [0])))
    starts, ends = np.where(runs == 1)[0], np.where(runs == -1)[0]
    longest_demand = float(max((e - b for b, e in zip(starts, ends)), default=0) * s.dt)
    cov = {"bound": p.water_max_level, "peak_level": float(s.level.max()), "peak_time": float(s.t[int(np.argmax(s.level))]),
           "time_above_bound": float(np.sum(above & where) * s.dt),
           "time_above_bound_permissible": float(np.sum(above & where & perm) * s.dt),
           "time_above_bound_prohibited": float(np.sum(above & where & ~perm) * s.dt),
           "time_above_demand_level": float(dem.sum() * s.dt),
           "longest_demanded_permissible_run": longest_demand,
           "applies_time": float(where.sum() * s.dt), "decision_needed": "water_max_level as the P1b accumulation bound"}
    if not where.any():
        return Robustness(None, coverage=cov, status="not_exercised", undefined="accumulation bound applies to no instant")
    r = np.where(where, p.water_max_level - s.level, np.inf)
    i = int(np.argmin(r))
    return Robustness(float(r[i]), float(s.t[i]), [float(s.t[0]), float(s.t[-1])], cov)


def dewatering_service(s: Signals, segments: Sequence[ServiceSegment], p: RequirementParameters = REQUIREMENTS) -> Dict[str, Robustness]:
    """The P1b measurements, kept separate: ``response`` and ``accumulation``."""
    return {"response": response_obligation(s, segments, p), "accumulation": accumulation_bound(s, segments, p)}


def _compose(name: str, parts: Dict[str, Robustness], scales: Dict[str, float], hard: bool, **extra) -> PropertyOutcome:
    """One outcome from components with different units. The components are the
    measurement; the composite ``margin`` is only a summary (each graded margin
    divided by its explicit scale, minimum taken). The verdict is decided by the
    statuses: violated if the hard Boolean or any component is violated,
    undefined if any component is undefined, satisfied otherwise. A component
    that is not exercised or pending establishes nothing and is reported in
    ``coverage``; it neither passes nor fails the composite."""
    normalised = {k: (r.value / scales[k] if r.value is not None else None) for k, r in parts.items()}
    statuses = {k: r.status for k, r in parts.items()}
    detail = {"components": {k: r.to_dict() for k, r in parts.items()}, "normalisation": scales,
              "normalised": normalised, "statuses": statuses, "hard_safety_violation": hard,
              "coverage": {"not_exercised": [k for k, v in statuses.items() if v == "not_exercised"],
                           "pending": [k for k, v in statuses.items() if v == "pending"]}, **extra}
    graded = {k: v for k, v in normalised.items() if v is not None}
    binding = min(graded, key=graded.get) if graded else None
    margin = graded[binding] if binding else None
    if hard or any(v == "violated" for v in statuses.values()):
        status = "violated"
    elif any(v == "undefined" for v in statuses.values()):
        status = "undefined"
    elif any(v == "pending" for v in statuses.values()):
        status = "pending"            # a mandatory obligation was triggered but cannot be observed yet: undecided
    else:
        status = "satisfied"
    if status == "undefined":
        missing = [k for k, v in statuses.items() if v == "undefined"]
        return PropertyOutcome.undefined(name, f"component(s) undefined: {', '.join(missing)}", binding=binding, **detail)
    if margin is None:
        detail["undefined"] = "no graded component margin (see statuses)"
    satisfied = {"satisfied": True, "violated": False}.get(status)
    return PropertyOutcome(name, margin, satisfied, {"binding": binding, **detail}, status)


def standard_segments(s: Signals, p: RequirementParameters = REQUIREMENTS) -> List[ServiceSegment]:
    return [ServiceSegment(0.0, s.horizon + s.dt, p.q_min, p.response_deadline)]


def P1(s: Signals, p: RequirementParameters = REQUIREMENTS) -> PropertyOutcome:
    """Functional correctness on a nominal execution: P1a ∧ P1b (accumulation,
    response; coverage reported)."""
    a = methane_safety(s, p)
    b = dewatering_service(s, standard_segments(s, p), p)
    return _compose("P1", {"P1a": a, "P1b_response": b["response"], "P1b_accumulation": b["accumulation"]},
                    {"P1a": p.methane_critical, "P1b_response": p.q_min, "P1b_accumulation": p.water_max_level - p.water_demand_level},
                    bool(a.coverage.get("hard_violation")), diagnostics=_diagnostics(s, p))


def fault_activation(fault, s: Signals, recorded: Optional[Dict[str, Any]] = None, reached: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """What is known about the fault's activation: declared times, recorded
    activation/deactivation (FIBlock's log) when available, the components its
    tag reached, and whether it activated within the observation."""
    T = s.horizon
    declared = {"onset": float(fault.onset), "end": float(fault.end)}
    rec = dict(recorded) if recorded else None
    if rec is not None:
        onset, end = rec.get("onset"), rec.get("end")
        activated = onset is not None and onset <= T
        consistent = (onset is None or abs(onset - fault.onset) < 1e-9) and (end is None or abs(end - fault.end) < 1e-9)
    else:
        onset, end = fault.onset, fault.end
        activated = fault.onset <= T
        consistent = None
    return {"declared": declared, "recorded": rec, "assumed_from_declaration": rec is None,
            "onset": float(onset) if onset is not None else None, "end": float(end) if end is not None else None,
            "activated": bool(activated), "consistent_with_declaration": consistent,
            "active_at_horizon": bool(activated and (end is None or end > T)),
            "reached": dict(reached) if reached else None,
            "observable_effect": None}   # filled by P4 (needs the matched nominal execution)


def service_segments(s: Signals, p: RequirementParameters = REQUIREMENTS, activation: Optional[Dict[str, Any]] = None) -> List[ServiceSegment]:
    """The obligation profile of an execution: the standard dewatering obligation
    (q_min, τ, response and accumulation) over the whole observation. With an
    activated fault the profile is split at the recorded onset and end so that
    coverage can be reported per segment; the obligation itself is identical in
    every segment (D17/D18, 16 Oct 2026: fault identity never changes what passes)."""
    T = s.horizon + s.dt
    if activation is None or not activation["activated"]:
        return standard_segments(s, p)
    onset = activation["onset"]
    end = activation["end"] if activation["end"] is not None else T
    return [ServiceSegment(0.0, onset, p.q_min, p.response_deadline, True, "before fault"),
            ServiceSegment(onset, end, p.q_min, p.response_deadline, True, "fault active"),
            ServiceSegment(end, T, p.q_min, p.response_deadline, True, "after fault")]


def P2(s: Signals, fault, p: RequirementParameters = REQUIREMENTS, activation: Optional[Dict[str, Any]] = None) -> PropertyOutcome:
    """Fault tolerance on a fault-injection execution: P2a (the P1a electrical-safety
    obligation, unconditional) ∧ P2b (the P1b dewatering obligations, identical
    predicates, thresholds, deadline clock, accumulation bound and coverage
    semantics; evaluated by the same :func:`dewatering_service`), with P2c recovery
    observations recorded, not required. ``activation`` is :func:`fault_activation`;
    it decides whether the experiment happened (a fault that never activated yields
    NOT EXERCISED: nominal behaviour, not fault-tolerance evidence) and where the
    coverage is split, never what passes. The fault's catalogue metadata (the former
    service expectation) has no effect on acceptance; it travels in the record's
    fault block for traceability only."""
    act = activation if activation is not None else fault_activation(fault, s)
    a = methane_safety(s, p)
    b = dewatering_service(s, service_segments(s, p, act), p)
    scales = {"P2a": p.methane_critical, "P2b_response": p.q_min, "P2b_accumulation": p.water_max_level - p.water_demand_level}
    parts = {"P2a": a, "P2b_response": b["response"], "P2b_accumulation": b["accumulation"]}
    if not act["activated"]:
        out = _compose("P2", parts, scales, bool(a.coverage.get("hard_violation")), activation=act,
                       recovery={"state": "fault_not_activated"}, diagnostics=_diagnostics(s, p))
        out.status, out.satisfied, out.margin = "not_exercised", None, None
        out.detail["undefined"] = "fault not activated within the observation: nominal behaviour, not fault-tolerance evidence"
        return out
    onset = act["onset"]
    return _compose("P2", parts, scales, bool(a.coverage.get("hard_violation")), activation=act,
                    recovery=recovery_observation(s, onset, act["end"], fault.recovery_window, p),
                    diagnostics=_diagnostics(s, p))


def recovery_observation(s: Signals, onset: float, end: Optional[float], window: float, p: RequirementParameters = REQUIREMENTS) -> Dict[str, Any]:
    """P2c: explicit observation states after a fault. Absolute times carry the
    suffix ``_at``; elapsed durations carry ``_time``. Diagnostic only."""
    need = demand(s, p) & permissible_now(s.methane, p)
    served = s.outflow >= p.q_min
    T = s.horizon
    out: Dict[str, Any] = {"fault_onset_at": float(onset), "fault_end_at": float(end) if end is not None else None,
                           "observation_window": float(window), "horizon_at": float(T)}
    since_onset = s.t >= onset
    if not (since_onset & need).any():
        return {**out, "state": "not_applicable_no_demand", "censored": False}
    interrupted = since_onset & need & ~served
    if not interrupted.any():
        return {**out, "state": "never_interrupted", "resumed_at": None, "recovery_time": None, "availability_in_window": None, "censored": False}
    first_gap = float(s.t[int(np.argmax(interrupted))])
    out["interruption_start_at"] = first_gap
    if end is None or end > T:
        return {**out, "state": "fault_active_at_horizon", "resumed_at": None, "recovery_time": None, "censored": True}
    resumed = np.where((s.t >= first_gap) & need & served)[0]
    after = s.t >= end
    win = after & (s.t < end + window)
    avail = float(np.mean(served[win & need])) if (win & need).any() else None
    out["availability_in_window"] = avail
    out["window_censored"] = bool(end + window > T + s.dt)
    if resumed.size == 0:
        return {**out, "state": "not_recovered_within_horizon", "resumed_at": None, "recovery_time": None, "censored": True}
    resumed_at = float(s.t[resumed[0]])
    recovery_time = max(0.0, resumed_at - end)
    assert abs((end + recovery_time) - max(resumed_at, end)) < 1e-9, "elapsed recovery time must equal resumed_at − fault end"
    state = "recovered_before_fault_end" if resumed_at < end else "recovered_after_fault_end"
    return {**out, "state": state, "resumed_at": resumed_at, "recovery_time": recovery_time, "censored": False}


def _diagnostics(s: Signals, p: RequirementParameters) -> Dict[str, Any]:
    need = demand(s, p) & permissible_now(s.methane, p)
    served = s.outflow >= p.q_min
    return {"flood_margin": float(p.water_max_level - s.level.max()), "peak_level": float(s.level.max()),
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
    """∀(π_L, π_H) matched: G_[0,T] ( d_H(t) − d_L(t) ≤ ε3 ). Before the relation is
    evaluated the pair is verified: same grid, design, initial level and methane
    realisation; the second execution carries the higher inflow (realised mean),
    and each realised mean inflow agrees with its prescribed scenario value when
    that is known. An invalid pair is rejected (undefined), never scored. The
    signed extra deficit is kept beside the margin; P3 says nothing about the
    absolute adequacy of either execution (P1b does)."""
    ids = [low.execution_id, high.execution_id]
    problems = _matching_problems(low, high, p, same_inflow=False)
    mean_lo, mean_hi = float(low.inflow.mean()), float(high.inflow.mean())
    if not problems:
        if not mean_hi > mean_lo:
            problems.append(f"direction: the second execution does not carry the higher inflow (means {mean_lo:.4f} vs {mean_hi:.4f} m^3/s)")
        for s_, mean in ((low, mean_lo), (high, mean_hi)):
            if s_.inflow_mean_prescribed and abs(mean / s_.inflow_mean_prescribed - 1.0) > p.p3_inflow_tolerance:
                problems.append(f"realised mean inflow {mean:.4f} deviates from the prescribed {s_.inflow_mean_prescribed:.4f} m^3/s")
    if problems:
        return PropertyOutcome.undefined("P3", "pair not matched: " + "; ".join(problems), traces=ids, matching_problems=problems,
                                         unverified=_unverified(low, high))
    d_lo, d_hi = service_deficit(low, p), service_deficit(high, p)
    diff = d_hi - d_lo
    r = stl.le(diff, p.p3_tolerance)
    res = stl.minimum_over(r, low.t, [float(low.t[0]), float(low.t[-1])])
    return PropertyOutcome.of("P3", res.value, robustness=res.to_dict(), traces=ids,
                              tolerance=p.p3_tolerance, provisional_tolerance=True,
                              matching={"verified": True, "unverified": _unverified(low, high),
                                        "inflow_mean_low": mean_lo, "inflow_mean_high": mean_hi, "inflow_increase_realised": mean_hi / mean_lo if mean_lo > 0 else None,
                                        "inflow_mean_prescribed": [low.inflow_mean_prescribed, high.inflow_mean_prescribed]},
                              max_extra_deficit=float(diff.max()), min_extra_deficit=float(diff.min()),
                              time_extra_deficit_positive=float(np.sum(diff > 0) * low.dt),
                              max_deficit_low=float(d_lo.max()), max_deficit_high=float(d_hi.max()),
                              time_in_deficit_low=float(np.sum(d_lo > 0) * low.dt), time_in_deficit_high=float(np.sum(d_hi > 0) * high.dt),
                              peak_level_low=float(low.level.max()), peak_level_high=float(high.level.max()),
                              absolute_note="relational only: equal deficits give the maximal margin whatever their size; see peak levels and P1b",
                              signal=_downsample(low.t, d_lo, d_hi, r))


# ------------------------------------------------------------------ P4: fault sensitivity as fault-induced service loss (pair)
def service_loss(s: Signals, permissible: np.ndarray, p: RequirementParameters = REQUIREMENTS,
                 q_req: Optional[np.ndarray] = None, dem: Optional[np.ndarray] = None) -> np.ndarray:
    """L_π(t) = ∫_0^t 1[Demand ∧ Permissible ∧ q_π < q_req] ds: accumulated time of
    required dewatering service not delivered, s. ``permissible`` comes from the
    environmental realisation the pair shares. ``dem`` defaults to the execution's
    own demand; ``q_req`` to q_min."""
    d = demand(s, p) if dem is None else dem
    q = np.full(len(s.t), p.q_min) if q_req is None else q_req
    missing = d & permissible & (s.outflow < q)
    return np.cumsum(missing) * s.dt


def P4(nominal: Signals, injected: Signals, fault, p: RequirementParameters = REQUIREMENTS,
       activation: Optional[Dict[str, Any]] = None) -> PropertyOutcome:
    """∀(π_0, π_f) matched: G_I ( L_f(t) − L_0(t) ≤ ε4 ). Matched = same grid, design,
    initial level, methane AND inflow realisation (verified; unmatched pairs are
    rejected). I follows ``p4_interval_rule`` from the recorded onset: ``horizon``
    (to the end of the observation), ``window`` (to end + recovery window) or
    ``reconvergence`` (until the levels re-converge, else the horizon); the margin
    under every rule is reported. NOT EXERCISED when no required service was
    eligible in I in either execution (zero loss without coverage is not a
    result). Signed raw differences are kept beside the margin."""
    ids = [nominal.execution_id, injected.execution_id]
    problems = _matching_problems(nominal, injected, p, same_inflow=True)
    if problems:
        return PropertyOutcome.undefined("P4", "pair not matched: " + "; ".join(problems), traces=ids, matching_problems=problems,
                                         unverified=_unverified(nominal, injected), fault_id=fault.fault_id)
    act = activation if activation is not None else fault_activation(fault, injected)
    t, T = nominal.t, nominal.horizon
    if not act["activated"]:
        return PropertyOutcome.undefined("P4", "fault not activated within the observation", status="not_exercised",
                                         traces=ids, fault_id=fault.fault_id, activation=act)
    onset = act["onset"]
    end = act["end"] if act["end"] is not None else T
    perm = permissible_now(nominal.methane, p)
    l0, lf = service_loss(nominal, perm, p), service_loss(injected, perm, p)
    delta = lf - l0
    dev = np.abs(injected.level - nominal.level)
    after_end = t >= end
    reconv = np.where(after_end & (dev < p.recovered_within))[0]
    reconverged_at = float(t[reconv[0]]) if reconv.size else None
    intervals = {"horizon": [float(onset), float(T)],
                 "window": [float(onset), float(min(end + fault.recovery_window, T))],
                 "reconvergence": [float(onset), float(reconverged_at if reconverged_at is not None else T)]}
    r = stl.le(delta, p.p4_tolerance)
    per_rule = {}
    for rule, iv in intervals.items():
        w = (t >= iv[0]) & (t <= iv[1])
        res = stl.minimum_over(r, t, iv)
        per_rule[rule] = {"interval": iv, "value": res.value, "witness_time": res.witness_time,
                          "max_extra_loss": float(delta[w].max()) if w.any() else None,
                          "extra_loss_at_interval_end": float(delta[w][-1]) if w.any() else None,
                          "eligible_time_nominal": float(np.sum(demand(nominal, p) & perm & w) * nominal.dt),
                          "eligible_time_injected": float(np.sum(demand(injected, p) & perm & w) * nominal.dt)}
    rule = p.p4_interval_rule
    chosen = per_rule[rule]
    interval = chosen["interval"]
    w = (t >= interval[0]) & (t <= interval[1])
    # alternative: loss with a common demand predicate (the nominal execution's)
    common = service_loss(injected, perm, p, dem=demand(nominal, p)) - l0
    detail = dict(robustness=stl.minimum_over(r, t, interval).to_dict(), traces=ids, fault_id=fault.fault_id,
                  tolerance=p.p4_tolerance, provisional_tolerance=True, interval_rule=rule, interval=interval,
                  intervals=per_rule, activation=act,
                  matching={"verified": True, "unverified": _unverified(nominal, injected)},
                  coverage={"eligible_time_nominal": chosen["eligible_time_nominal"], "eligible_time_injected": chosen["eligible_time_injected"],
                            "fault_active_at_horizon": bool(act["active_at_horizon"]),
                            "consequence_pending": bool(dev[-1] >= p.recovered_within or injected.outflow[-1] != nominal.outflow[-1]),
                            "reconverged_at": reconverged_at,
                            "interval_truncated_by_horizon": bool(interval[1] >= T and (rule != "horizon") and reconverged_at is None)},
                  service_loss_nominal=float(l0[-1]), service_loss_injected=float(lf[-1]),
                  extra_service_loss_in_interval=chosen["max_extra_loss"], extra_service_loss_at_end=float(delta[-1]),
                  min_extra_service_loss=float(delta[w].min()) if w.any() else None,
                  extra_loss_common_demand_at_end=float(common[-1]),
                  service_availability_nominal=None, service_availability_injected=None,
                  max_level_deviation=float(dev[w].max()) if w.any() else None,
                  unsafe_energized_time=float(np.sum(injected.energized & (injected.methane >= p.methane_critical) & w) * injected.dt),
                  signal=_downsample(t, l0, lf, r))
    elig_n = float(np.sum(demand(nominal, p) & perm) * nominal.dt)
    if elig_n > 0:
        detail["service_availability_nominal"] = 1.0 - l0[-1] / elig_n
        detail["service_availability_injected"] = 1.0 - lf[-1] / elig_n
    act["observable_effect"] = bool(np.any(dev > 1e-9) or np.any(injected.outflow != nominal.outflow) or np.any(injected.energized != nominal.energized))
    if chosen["eligible_time_nominal"] == 0 and chosen["eligible_time_injected"] == 0:
        return PropertyOutcome.undefined("P4", "no required service eligible in the interval: zero loss without coverage",
                                         status="not_exercised", **detail)
    return PropertyOutcome.of("P4", chosen["value"], **detail)


# ------------------------------------------------------------------ P5: behavioural stability (pair)
def P5(a: Signals, b: Signals, p: RequirementParameters = REQUIREMENTS) -> PropertyOutcome:
    """∀(π, π') repeated: G ( CloseOut(0) ∧ G_[0,t] CloseIn ⇒ CloseOut(t) ). The
    antecedent is prefix-closed: an obligation at t depends only on the inputs up
    to t and on the initial levels being comparable, so a later input difference
    excuses nothing earlier. Inputs count as close at exact equality with δ
    (non-strict). The margin is the consequent's robustness alone, δ_y − |h − h'|,
    minimised over the eligible prefix (metres); the antecedent's own robustness is
    reported separately. Empty eligible prefix (inputs differ from the start, or
    the initial levels are not comparable): NOT EXERCISED, no margin. Not a
    qualification requirement; parameters provisional."""
    ids = [a.execution_id, b.execution_id]
    if not _grids_match(a, b):
        return PropertyOutcome.undefined("P5", "executions are not on the same time grid", traces=ids)
    if a.design_id is not None and b.design_id is not None and a.design_id != b.design_id:
        return PropertyOutcome.undefined("P5", "the executions are of different designs", traces=ids)
    dm, du, dh = np.abs(a.methane - b.methane), np.abs(a.inflow - b.inflow), np.abs(a.level - b.level)
    ante_sig = stl.and_(stl.le(dm, p.p5_input_methane), stl.le(du, p.p5_input_inflow))
    cons_sig = stl.le(dh, p.p5_output_level)
    init_close = abs(a.h0 - b.h0) <= p.p5_output_level
    close_in = ante_sig >= -1e-9                 # non-strict: exact equality with δ counts as close
    broken = np.where(~close_in)[0]
    prefix_end = int(broken[0]) if broken.size else len(a.t)        # eligible indices: [0, prefix_end)
    eligible = np.zeros(len(a.t), bool)
    if init_close:
        eligible[:prefix_end] = True
    cov = {"initial_levels_close": bool(init_close), "initial_level_difference": float(abs(a.h0 - b.h0)),
           "eligible_prefix_end": float(a.t[prefix_end - 1]) if (init_close and prefix_end > 0) else None,
           "eligible_fraction": float(eligible.mean()), "first_input_difference_at": float(a.t[broken[0]]) if broken.size else None,
           "antecedent_min_over_run": float(ante_sig.min()), "antecedent_min_over_prefix": float(ante_sig[:prefix_end].min()) if prefix_end else None,
           "max_level_difference": float(dh.max()), "max_level_difference_in_prefix": float(dh[:prefix_end].max()) if prefix_end else None,
           "tolerances": {"input_methane": p.p5_input_methane, "input_inflow": p.p5_input_inflow, "output_level": p.p5_output_level}}
    common = dict(traces=ids, coverage=cov, provisional_tolerance=True, formulation="prefix-closed antecedent, consequent-only margin",
                  signal=_downsample(a.t, ante_sig, cons_sig))
    if not eligible.any():
        reason = "initial levels not comparable" if not init_close else "inputs differ from the first sample"
        return PropertyOutcome.undefined("P5", f"not exercised: {reason}", status="not_exercised", **common)
    res = stl.minimum_over(np.where(eligible, cons_sig, np.inf), a.t)
    return PropertyOutcome.of("P5", res.value, robustness=res.to_dict(), **common)
