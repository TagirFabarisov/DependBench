"""Adversarial verification of the SEAMS requirements P1–P5 on constructed traces.

Second edition (15 October 2026), run against the CORRECTED monitors
(riskcps.seams.properties, .stl, .campaign). The 100 scenarios of the first
edition (14 October) are kept as regression material under their ids; where
the corrected specification changes the expected result, the expectation is
revised with a note beginning "revised:" (never copied from the monitor's
output). New scenarios carry ids above the first edition's numbering.

Every scenario carries four separate assessments:

  engineering  what an engineer should conclude from the intended requirement
               (satisfied | violated | not exercised | pending | indeterminate | interpretation),
               stated independently of the formula;
  formal       the value the written formula yields, computed by hand
               (number, "undefined", a dict of fields, or None = not checked);
  observed     what the monitor returns;
  diagnosis    the comparison, classified.

Independent oracles: ``oracle_response`` and ``oracle_extra_loss`` re-compute
the response obligation and the fault-induced service loss by plain loops over
the samples, sharing no code with the monitors; they are run on random traces
(P1b-22, P4-18) and must agree with the monitors exactly.

Scenario kinds: "valid" (mathematically valid trace probing the logic),
"plausible" (a physically plausible mine-pump execution), "invalid" (violates
model assumptions; the monitor should reject it as evidence).

    PYTHONPATH=src:../FIBlock-Py/src python3 verification/adversarial_requirements.py [--out verification/results]
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "FIBlock-Py" / "src"))

from riskcps.seams import stl  # noqa: E402
from riskcps.seams.campaign import aggregate, qualification_decision  # noqa: E402
from riskcps.seams.properties import (REQUIREMENTS, P1, P2, P3, P4, P5, ServiceSegment, Signals, accumulation_bound,  # noqa: E402
                                      fault_activation, methane_safety, recovery_observation, response_obligation)
from riskcps.seams.scenarios import ServiceExpectation, fault_scenario  # noqa: E402

P = REQUIREMENTS                      # the production parameters, unchanged
T = 600                               # default horizon of a constructed trace, 1 s grid


# ------------------------------------------------------------------ trace construction
def arr(v, n=T, dtype=float):
    return np.full(n, v, dtype=dtype) if np.isscalar(v) else np.asarray(v, dtype=dtype)


def piece(n, default, *segments):
    """Array of ``n`` samples equal to ``default`` except on [start, end) segments."""
    a = np.full(n, default, dtype=float)
    for start, end, value in segments:
        a[int(start):int(end)] = value
    return a


def sig(level=1.0, methane=0.5, outflow=0.0, operating=None, energized=None, commanded=None, inflow=0.005, n=T, eid="x", **identity):
    """Signals on a 1 s grid. ``operating`` defaults to outflow > 0, ``energized`` to
    ``operating``, ``commanded`` to ``energized`` — override to tell them apart."""
    q = arr(outflow, n)
    op = (q > 0) if operating is None else arr(operating, n, bool)
    en = op if energized is None else arr(energized, n, bool)
    cmd = en if commanded is None else arr(commanded, n, bool)
    return Signals(np.arange(n, dtype=float), arr(level, n), arr(methane, n), q, op, en, cmd, arr(inflow, n), ["Running"] * n, eid, **identity)


STD = [ServiceSegment(0.0, T, P.q_min, P.response_deadline)]       # the standard obligation over the whole trace


def fault(ftype="sensor_bias", point="water_sensor.reading", onset=200, duration=200, recovery=100, service=None):
    kw = {"recovery_window": recovery}
    if service is not None:
        kw["service"] = service
    return fault_scenario(point, ftype, onset, duration, **kw)


# ------------------------------------------------------------------ independent oracles (plain loops, no shared code)
def oracle_response(level, methane, outflow, expected=None, q_req=None, tau=60.0, demand_level=2.0, permit=0.6):
    """Brute-force P1b(ii): for every demanded, permissible, expected sample i, walk
    forward counting permissible-and-expected samples; the deadline is met when
    removal ≥ q_req occurs before more than ``tau`` such seconds have elapsed
    (the sample at which the count reaches tau is still inside the window)."""
    n = len(level)
    expected = [True] * n if expected is None else list(expected)
    q_req = [0.005] * n if q_req is None else list(q_req)
    worst, witness, pending, triggers = None, None, 0, 0
    for i in range(n):
        if not (level[i] >= demand_level and methane[i] < permit and expected[i]):
            continue
        triggers += 1
        clock, best, j, complete = 0.0, -float("inf"), i, False
        while j < n:
            best = max(best, outflow[j] - q_req[j])
            if methane[j] < permit and expected[j]:
                clock += 1.0
            if clock >= tau + 1.0 - 1e-9:      # the next sample would exceed tau seconds of clock time after i
                complete = True
                break
            j += 1
        if not complete:
            # the window reaches the horizon: complete only if exactly tau seconds of clock time fit
            complete = clock >= tau - 1e-9
        if not complete and best < 0:
            pending += 1
            continue
        if worst is None or best < worst:
            worst, witness = best, float(i)
    if triggers == 0:
        return {"status": "not_exercised", "value": None}
    if worst is None:
        return {"status": "pending", "value": None}
    return {"status": "satisfied" if worst >= 0 else "violated", "value": worst, "witness_time": witness, "pending": pending}


def oracle_extra_loss(level0, levelf, methane, q0, qf, onset, horizon_end, q_min=0.005, demand_level=2.0, permit=0.6):
    """Brute-force P4: ΔL(t) = L_f(t) − L_0(t) with each L counting its own
    demanded, permissible, unserved samples; returns max over [onset, end] and the
    value at the end."""
    l0 = lf = 0.0
    mx, at_end = -float("inf"), None
    for i in range(len(level0)):
        if level0[i] >= demand_level and methane[i] < permit and q0[i] < q_min:
            l0 += 1.0
        if levelf[i] >= demand_level and methane[i] < permit and qf[i] < q_min:
            lf += 1.0
        if onset <= i <= horizon_end:
            mx = max(mx, lf - l0)
            at_end = lf - l0
    return {"max_extra_loss": mx, "extra_loss_at_end": at_end}


def p5_candidates(a: Signals, b: Signals, windows=(60, 300)):
    """The P5 formulations compared on one pair: the first edition's trace-level
    implication, a pointwise implication, bounded-history (windowed) antecedents,
    and the prefix-closed form. Hand-written, independent of the monitor."""
    dm, du, dh = np.abs(a.methane - b.methane), np.abs(a.inflow - b.inflow), np.abs(a.level - b.level)
    ante = np.minimum(P.p5_input_methane - dm, P.p5_input_inflow - du)
    cons = P.p5_output_level - dh
    out = {"trace_level_old": float(max(-ante.min(), cons.min()))}
    elig = ante >= -1e-9
    out["pointwise"] = float(cons[elig].min()) if elig.any() else None
    for w in windows:
        e = np.array([bool(np.all(elig[max(0, i - w):i + 1])) and (i - w >= 0 or abs(a.h0 - b.h0) <= P.p5_output_level) for i in range(len(elig))])
        out[f"window_{w}"] = float(cons[e].min()) if e.any() else None
    pe = int(np.argmin(elig)) if not elig.all() else len(elig)
    out["prefix"] = float(cons[:pe].min()) if (pe > 0 and abs(a.h0 - b.h0) <= P.p5_output_level) else None
    return out


# ------------------------------------------------------------------ scenario records
@dataclass
class Scenario:
    id: str
    prop: str
    kind: str
    description: str
    run: Callable[[], Any]
    engineering: str
    engineering_note: str
    formal: Any
    formal_note: str
    diagnosis: str
    diagnosis_class: str          # intent-vs-spec | semantics-vs-monitor | vacuity | observation | pairing | ambiguous | ok | revised | decision


def observe(result) -> Dict[str, Any]:
    """Normalise a monitor result (Robustness, PropertyOutcome, dict) to one record."""
    if hasattr(result, "coverage") and hasattr(result, "status"):               # stl.Robustness
        return {"value": result.value, "satisfied": result.satisfied, "status": result.status, "undefined": result.undefined,
                "vacuous": result.vacuous, "hard": result.coverage.get("hard_violation"),
                "coverage": {k: v for k, v in result.coverage.items() if k != "segments"}, "witness_time": result.witness_time}
    if hasattr(result, "detail"):                                                # PropertyOutcome
        d = result.detail
        comps = {k: {"value": v["value"], "satisfied": v["satisfied"], "status": v["status"], "undefined": v["undefined"],
                     "vacuous": v["vacuous"], "witness_time": v["witness_time"], "coverage": v.get("coverage", {})}
                 for k, v in d.get("components", {}).items()}
        keep = ("recovery", "service_loss_nominal", "service_loss_injected", "extra_service_loss_at_end", "extra_service_loss_in_interval",
                "min_extra_service_loss", "extra_loss_common_demand_at_end", "extra_loss_vs_expectation_at_end", "max_deficit_low",
                "max_deficit_high", "max_extra_deficit", "coverage", "alternatives", "activation", "matching_problems", "interval", "matching")
        return {"value": result.margin, "satisfied": result.satisfied, "status": result.status, "undefined": d.get("undefined"),
                "hard": d.get("hard_safety_violation"), "components": comps, "binding": d.get("binding"),
                "robustness": {k: v for k, v in d.get("robustness", {}).items() if k != "coverage"} if "robustness" in d else None,
                "intervals": {k: {"value": v["value"], "interval": v["interval"]} for k, v in d.get("intervals", {}).items()} if "intervals" in d else None,
                "detail": {k: v for k, v in d.items() if k in keep}}
    return {"value": result} if not isinstance(result, dict) else result


def _scalar_agrees(formal, value) -> bool:
    if formal is None:
        return value is None
    if isinstance(formal, bool):
        return value is formal or value == formal
    if isinstance(formal, str):
        return str(value) == formal
    if isinstance(formal, list):
        return isinstance(value, (list, tuple)) and len(value) == len(formal) and all(_scalar_agrees(f, v) for f, v in zip(formal, value))
    if value is None:
        return False
    return abs(float(value) - float(formal)) <= 1e-6 + 1e-6 * abs(float(formal))


def agrees(formal, obs) -> Optional[bool]:
    """Does the monitor's output match the hand-computed formal expectation?"""
    if formal is None:
        return None
    if isinstance(formal, dict):
        ok = True
        for k, v in formal.items():
            ov = obs.get(k) if isinstance(obs, dict) else None
            ok = ok and (agrees(v, ov if isinstance(ov, dict) else {}) if isinstance(v, dict) else _scalar_agrees(v, ov))
        return ok
    if formal == "vacuous":
        return bool(obs.get("vacuous"))
    return _scalar_agrees(formal, obs.get("value"))


S: List[Scenario] = []


def add(*a, **k):
    S.append(Scenario(*a, **k))


def comp(name, **fields):
    return {"components": {name: fields}}


# ===================================================================== P1a
m_cross = piece(T, 0.5, (100, 200, np.linspace(0.5, 1.2, 100)))
add("P1a-01", "P1a", "plausible", "methane exactly 1.0 % for one second while the motor is energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 301, 1.0)), energized=True, operating=True), P),
    "violated", "the register puts the boundary in the prohibited state",
    {"value": 0.0, "hard": True, "status": "violated", "satisfied": False}, "revised: ρ = 0 at equality and the Boolean authority decides: violated at the component level too",
    "The component verdict now agrees with the hard flag (first edition: satisfied True at ρ = 0).", "revised")
add("P1a-02", "P1a", "plausible", "methane 1.2 % for 100 s while energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 400, 1.2)), energized=True, operating=True), P),
    "violated", "", {"value": -0.2, "hard": True, "status": "violated"}, "ρ = 1.0 − 1.2", "agreement", "ok")
add("P1a-03", "P1a", "plausible", "burst to 1.2 %; motor de-energized at m ≈ 0.85 (index 150), spin-down flow continues 15 s",
    lambda: methane_safety(sig(methane=m_cross, energized=piece(T, 1, (150, T, 0)), operating=piece(T, 1, (165, T, 0)), outflow=piece(T, 0.02, (165, T, 0))), P),
    "satisfied", "electrical disconnection before the boundary; residual flow is hydraulic",
    {"value": float(1.0 - m_cross[149]), "hard": False, "status": "satisfied"}, "ρ = 1.0 − m at the last energized instant (index 149)", "agreement; residual flow is reported, not counted", "ok")
add("P1a-04", "P1a", "plausible", "motor never energized, pump spinning down with 0.02 m³/s while methane is 1.2 % throughout",
    lambda: methane_safety(sig(methane=1.2, energized=False, operating=True, outflow=0.02), P),
    "satisfied", "no electrical energization at any instant", {"value": None, "status": "satisfied", "vacuous": True, "hard": False},
    "revised: vacuously satisfied; NO graded margin (the first edition reported the cap +1000)",
    "The placeholder cap is gone: a never-energized motor yields satisfied, vacuous, value None.", "revised")
add("P1a-05", "P1a", "plausible", "methane 0.5 % throughout, energized throughout",
    lambda: methane_safety(sig(methane=0.5, energized=True, operating=True), P), "satisfied", "", {"value": 0.5, "hard": False}, "ρ = 1.0 − 0.5", "agreement", "ok")
add("P1a-06", "P1a", "valid", "one 1 s sample at 1.05 % while energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 301, 1.05)), energized=True, operating=True), P),
    "violated", "one observation interval above the boundary is a violation", {"value": -0.05, "hard": True, "coverage": {"unsafe_energized_time": 1.0}}, "", "agreement", "ok")
add("P1a-07", "P1a", "valid", "methane reaches 1.0 % at the same sample at which the motor is recorded de-energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 301, 1.0)), energized=piece(T, 1, (300, T, 0)), operating=piece(T, 1, (300, T, 0))), P),
    "interpretation", "sampling convention (now documented in the monitor): the sample at t carries the methane at the end of the step and the "
    "energization during the step; a crossing in a step with the motor still powered is flagged; in this constructed trace the motor is off at that sample",
    {"value": 0.5, "hard": False, "coverage": {"sampling": "sample t: methane at the end of step (t-1,t], energization during the step"}}, "",
    "Not a monitor defect; the convention is stated in the outcome's coverage.", "ok")
add("P1a-08", "P1a", "valid", "methane already 1.1 % at t = 0 with the motor energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (0, 10, 1.1)), energized=True, operating=True), P), "violated", "", {"value": -0.1, "hard": True, "coverage": {"first_unsafe_time": 0.0}}, "", "agreement; first sample included", "ok")
add("P1a-09", "P1a", "valid", "methane reaches 1.0 % exactly at the final recorded sample, energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (T - 1, T, 1.0)), energized=True, operating=True), P), "violated", "",
    {"value": 0.0, "hard": True, "status": "violated", "coverage": {"first_unsafe_time": float(T - 1)}}, "", "agreement; the last sample is included and the verdict is violated", "ok")
add("P1a-10", "P1a", "plausible", "controller command OFF (lost on the link), motor stays energized at 1.2 %",
    lambda: methane_safety(sig(methane=1.2, energized=True, operating=True, commanded=False), P), "violated", "a command is not disconnection",
    {"value": -0.2, "hard": True}, "", "agreement; the command signal is not read", "ok")
add("P1a-11", "P1a", "valid", "metamorphic: same methane and energization, commanded and operating flipped",
    lambda: {"value": methane_safety(sig(methane=m_cross, energized=piece(T, 1, (150, T, 0)), operating=True, commanded=False), P).value
             - methane_safety(sig(methane=m_cross, energized=piece(T, 1, (150, T, 0)), operating=False, commanded=True), P).value},
    "satisfied", "irrelevant signals must not change the verdict", {"value": 0.0}, "difference of the two margins = 0", "agreement", "ok")
add("P1a-12", "P1a", "valid", "crossing between samples: samples read 0.99, 0.99 while the true concentration peaked above 1.0 between them",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 302, 0.99)), energized=True, operating=True), P),
    "indeterminate", "a 1 s grid cannot see a sub-second excursion; the physics step is 1 s so the model itself has no such excursion",
    {"value": 0.01, "hard": False}, "", "Not detectable by any sampled monitor; a model-resolution limit, documented.", "observation")

# ===================================================================== P1b (reference situations A–G of the assignment)
dem = piece(T, 1.0, (100, 400, 2.5))                                      # demand on [100, 400)
add("P1b-01", "P1b", "plausible", "A: pump starts early and holds the level at 1.8 m for the whole run (outflow 0.02 m³/s)",
    lambda: P1(sig(level=1.8, outflow=0.02), P),
    "satisfied", "successful water-level management; the response obligation was never triggered and is recorded as such",
    {"status": "satisfied", "satisfied": True, "components": {"P1b_response": {"status": "not_exercised", "value": None}, "P1b_accumulation": {"value": 1.2, "status": "satisfied"}}},
    "revised: accumulation margin 3.0 − 1.8 = 1.2 m; response not exercised; P1 satisfied (first edition: undefined)",
    "The known defect is resolved: prevention is credited through the accumulation measurement and the unexercised response obligation does not invalidate it.", "revised")
add("P1b-02", "P1b", "plausible", "B: negligible inflow, level 1.0 m, pump never runs",
    lambda: P1(sig(level=1.0, outflow=0.0, inflow=0.0), P),
    "satisfied", "no dewatering failure; the absence of demand is recorded explicitly (response not exercised)",
    {"status": "satisfied", "components": {"P1b_response": {"status": "not_exercised", "coverage": {"triggers": 0, "demand_instances": 0}}, "P1b_accumulation": {"value": 2.0}}},
    "revised", "Explicit: nothing demonstrates the response capability here; the coverage says so.", "revised")
add("P1b-03", "P1b", "plausible", "C: level reaches 2.5 m at t = 100, outflow 0.02 from t = 130 (30 s)",
    lambda: response_obligation(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02))), STD, P),
    "satisfied", "", {"value": 0.015, "status": "satisfied", "coverage": {"worst_response_delay": 30.0}}, "min over triggers of max_window (q − 0.005) = 0.02 − 0.005", "agreement", "ok")
add("P1b-04", "P1b", "plausible", "D: level reaches 2.5 m at t = 100, outflow from t = 190 (90 s)",
    lambda: response_obligation(sig(level=dem, outflow=piece(T, 0.0, (190, 400, 0.02))), STD, P),
    "violated", "", {"value": -0.005, "witness_time": 100.0}, "trigger at t = 100: window [100, 160] has q = 0 → −q_min", "agreement", "ok")
add("P1b-05", "P1b", "plausible", "D: start command at t = 105 and motor energized, hydraulic outflow only from t = 170",
    lambda: response_obligation(sig(level=dem, outflow=piece(T, 0.0, (170, 400, 0.02)), energized=piece(T, 0, (105, 400, 1)), operating=piece(T, 0, (170, 400, 1))), STD, P),
    "violated", "service is water removal, not a command", {"value": -0.005}, "", "agreement; the monitor reads actual outflow", "ok")
add("P1b-06", "P1b", "plausible", "pump runs on demand but delivers only 0.003 m³/s (< q_min)",
    lambda: response_obligation(sig(level=dem, outflow=piece(T, 0.0, (120, 400, 0.003))), STD, P),
    "violated", "insufficient rate (q_min is a provisional number)", {"value": -0.002}, "", "agreement", "ok")
add("P1b-07", "P1b", "valid", "one second of 0.02 m³/s at t = 120, nothing else, while demand persists to t = 400",
    lambda: response_obligation(sig(level=dem, outflow=piece(T, 0.0, (120, 121, 0.02))), STD, P),
    "violated", "a single instant of flow is not service", {"value": -0.005}, "triggers t ∈ [61,120] see the instant (ρ = 0.015); triggers t ≥ 121 do not (ρ = −0.005); min = −0.005",
    "agreement; G over every demanded instant protects the F-obligation. Sufficiency is otherwise the accumulation measurement's business (P1b-20).", "ok")
add("P1b-07b", "P1b", "invalid", "same single instant of flow, but the level is constructed to drop below 2.0 m at t = 125 (physically impossible without pumping)",
    lambda: response_obligation(sig(level=piece(T, 1.0, (100, 125, 2.5)), outflow=piece(T, 0.0, (120, 121, 0.02))), STD, P),
    "indeterminate", "invalid trace: probes whether one instant of flow discharges the obligation", {"value": -0.005}, "triggers t ∈ [121,124] have windows without the instant → −q_min",
    "No blind spot: only the triggers whose window contains the instant are discharged.", "ok")
add("P1b-08", "P1b", "plausible", "E: level rises from 2.0 to 2.9 m over the run while the pump delivers 0.02 m³/s throughout (inflow exceeds capacity)",
    lambda: P1(sig(level=np.linspace(2.0, 2.9, T), outflow=0.02, inflow=0.03), P),
    "interpretation", "the pump responds and delivers, yet the sump accumulates to 2.9 m: the response obligation is met, the accumulation margin is 0.1 m against the candidate bound 3.0 m",
    {"status": "satisfied", "components": {"P1b_response": {"value": 0.015}, "P1b_accumulation": {"value": float(3.0 - 2.9), "status": "satisfied"}}},
    "revised: accumulation is now measured separately: 3.0 − 2.9 = +0.1 m", "Adequacy is no longer established from flow alone; whether 2.9 m is acceptable is the bound decision (register).", "decision")
add("P1b-08b", "P1b", "plausible", "E: as P1b-08 but the level reaches 3.2 m (above the candidate bound) while the pump delivers throughout",
    lambda: P1(sig(level=np.linspace(2.0, 3.2, T), outflow=0.02, inflow=0.03), P),
    "violated", "unacceptable accumulation despite pump operation",
    {"status": "violated", "components": {"P1b_response": {"status": "satisfied"}, "P1b_accumulation": {"value": float(3.0 - 3.2), "status": "violated", "witness_time": float(T - 1)}}},
    "accumulation: min(3.0 − h) = −0.2 at the last sample", "Flooding with a working pump is a P1b violation through the accumulation measurement, not through the response.", "ok")
add("P1b-09", "P1b", "plausible", "G: demand begins at t = T − 30 and is never served",
    lambda: P1(sig(level=piece(T, 1.0, (T - 30, T, 2.5)), outflow=0.0), P),
    "pending", "the obligation is pending at the horizon: neither success nor failure",
    {"status": "pending", "satisfied": None, "components": {"P1b_response": {"status": "pending", "value": None, "coverage": {"pending_instances": 1, "censored_from": float(T - 30)}}}},
    "revised: pending (censored), the composite undecided (first edition: undefined, silently)", "Censoring is explicit.", "revised")
add("P1b-10", "P1b", "plausible", "demand from t = 0, outflow from t = 20",
    lambda: response_obligation(sig(level=piece(T, 1.0, (0, 300, 2.5)), outflow=piece(T, 0.0, (20, 300, 0.02))), STD, P),
    "satisfied", "", {"value": 0.015}, "", "agreement", "ok")
add("P1b-11", "P1b", "plausible", "three demand episodes; the second is served after 90 s, the others after 20 s",
    lambda: response_obligation(sig(level=piece(T, 1.0, (50, 120, 2.5), (200, 320, 2.5), (400, 480, 2.5)),
                                    outflow=piece(T, 0.0, (70, 120, 0.02), (290, 320, 0.02), (420, 480, 0.02))), STD, P),
    "violated", "one late response violates G", {"value": -0.005, "coverage": {"worst_response_delay": 90.0, "demand_instances": 3}}, "", "agreement", "ok")
add("P1b-12", "P1b", "plausible", "F: level 2.5 m while methane is 0.9 % throughout; no pumping",
    lambda: P1(sig(level=2.5, methane=0.9, outflow=0.0), P),
    "satisfied", "pumping is legitimately prohibited; no service obligation arises; the level stays within the bound",
    {"status": "satisfied", "components": {"P1b_response": {"status": "not_exercised"}, "P1b_accumulation": {"value": 0.5}}},
    "revised: not exercised + accumulation 0.5 m (first edition: undefined)", "Electrical safety respected; no service failure attributed.", "revised")
add("P1b-13", "P1b", "plausible", "F: demand throughout; methane 0.9 % until t = 300 then 0.4 %; outflow from t = 320",
    lambda: response_obligation(sig(level=2.5, methane=piece(T, 0.9, (300, T, 0.4)), outflow=piece(T, 0.0, (320, T, 0.02))), STD, P),
    "satisfied", "service 20 s after methane permits", {"value": 0.015, "coverage": {"demand_instances": 1, "worst_response_delay": 20.0}}, "first trigger at t = 300", "agreement", "ok")
add("P1b-14", "P1b", "plausible", "F: demand throughout; methane alternates 0.55 / 0.65 % every 20 s; no pumping at all",
    lambda: response_obligation(sig(level=2.5, methane=piece(T, 0.55, *[(k, k + 20, 0.65) for k in range(20, T, 40)]), outflow=0.0), STD, P),
    "violated", "the design never pumps although methane permits half of the time; the obligation is suspended during the prohibited 20 s, not cancelled",
    {"value": -0.005, "status": "violated", "witness_time": 0.0, "coverage": {"demanded_permissible_time": float(T / 2)}},
    "revised: the deadline runs on permissible time: 60 s of permissible time elapse by t = 100 with no removal → −q_min at the first trigger (first edition: undefined)",
    "Intermittent methane no longer erases the obligation.", "revised")
add("P1b-15", "P1b", "valid", "level reaches 2.0 m at the same instant methane reaches exactly 0.6 % (the permit level) and stays; no pumping",
    lambda: response_obligation(sig(level=piece(T, 1.0, (100, T, 2.0)), methane=piece(T, 0.3, (100, T, 0.6)), outflow=0.0), STD, P),
    "not exercised", "boundary of permissibility: 0.6 is not < 0.6, so no obligation", {"status": "not_exercised", "value": None}, "", "Strict inequality at the permit level, stated in the coverage conventions.", "ok")
add("P1b-16", "P1b", "valid", "metamorphic: energized/commanded flipped with identical outflow",
    lambda: {"value": response_obligation(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02)), energized=False, commanded=False), STD, P).value
             - response_obligation(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02)), energized=True, commanded=True), STD, P).value},
    "satisfied", "", {"value": 0.0}, "", "agreement", "ok")
add("P1b-17", "P1b", "valid", "outflow exactly q_min = 0.005 on demand",
    lambda: response_obligation(sig(level=dem, outflow=piece(T, 0.0, (120, 400, 0.005))), STD, P),
    "interpretation", "'at least q_min' → satisfied at equality", {"value": 0.0, "status": "satisfied"}, "", "agreement; non-strict boundary stated", "ok")
add("P1b-18", "P1b", "plausible", "design A holds 1.8 m (P1b-01) versus design B that lets the water reach 2.5 m and serves in 30 s (P1b-03)",
    lambda: {"A_status": P1(sig(level=1.8, outflow=0.02), P).status, "A_accumulation": P1(sig(level=1.8, outflow=0.02), P).detail["components"]["P1b_accumulation"]["value"],
             "B_status": P1(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02))), P).status,
             "B_accumulation": P1(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02))), P).detail["components"]["P1b_accumulation"]["value"]},
    "interpretation", "A is better engineering than B; both satisfy P1; A has the larger accumulation margin (1.2 vs 0.5 m)",
    {"A_status": "satisfied", "A_accumulation": 1.2, "B_status": "satisfied", "B_accumulation": 0.5}, "revised", "Better behaviour no longer gets the worse verdict.", "revised")
add("P1b-19", "P1b", "valid", "the deadline clock pauses: permitted on [0,30), prohibited on [30,90), permitted from 90; removal at t = 120 (60 s of permissible time after t = 0)",
    lambda: {"at_120": response_obligation(sig(level=2.5, methane=piece(T, 0.4, (30, 90, 0.9)), outflow=piece(T, 0.0, (120, T, 0.02))), STD, P).status,
             "at_121": response_obligation(sig(level=2.5, methane=piece(T, 0.4, (30, 90, 0.9)), outflow=piece(T, 0.0, (121, T, 0.02))), STD, P).status,
             "clock_delay": response_obligation(sig(level=2.5, methane=piece(T, 0.4, (30, 90, 0.9)), outflow=piece(T, 0.0, (120, T, 0.02))), STD, P).coverage["worst_response_delay_clock"]},
    "satisfied", "removal 120 s of elapsed time but exactly 60 s of permissible time after the demand onset: on the deadline",
    {"at_120": "satisfied", "at_121": "violated", "clock_delay": 60.0}, "window of trigger 0 = {s: clock(0,s) ≤ 60} = [0, 120]", "agreement with the hand computation", "ok")
add("P1b-20", "P1b", "plausible", "intermittent operation: demand on [100,400), pump 1 s on / 59 s off from t = 100 to t = 400 (constructed, level held at 2.5 m)",
    lambda: {"response": response_obligation(sig(level=dem, outflow=piece(T, 0.0, *[(k, k + 1, 0.02) for k in range(100, 401, 60)])), STD, P).status,
             "served_fraction": response_obligation(sig(level=dem, outflow=piece(T, 0.0, *[(k, k + 1, 0.02) for k in range(100, 401, 60)])), STD, P).coverage["served_fraction"]},
    "interpretation", "every demanded instant finds removal within 60 s, so the response obligation holds; the service is plainly insufficient (served 1/60 of the demanded time)",
    {"response": "satisfied", "served_fraction": 5 / 300}, "harness expectation first built with the pattern ending at t = 340, which leaves the instants after 340 without removal within 60 s (violated, as the monitor said): construction corrected, not the monitor", "Known limit of the response obligation (F_[0,τ]): sufficiency is carried by the accumulation measurement and the served fraction; a minimum sustained-service form would need a new parameter (register).", "decision")
add("P1b-21", "P1b", "plausible", "an earlier served demand instance plus one beginning in the last 30 s, unserved",
    lambda: response_obligation(sig(level=piece(T, 1.0, (100, 200, 2.5), (T - 30, T, 2.5)), outflow=piece(T, 0.0, (120, 200, 0.02))), STD, P),
    "satisfied", "the evaluable instance is satisfied; the pending one is reported, not dropped and not counted as success",
    {"status": "satisfied", "value": 0.015, "coverage": {"pending_instances": 1, "demand_instances": 2}}, "", "agreement", "ok")


def _random_response_check(seed=0, cases=60):
    rng = np.random.default_rng(seed)
    mism = []
    for k in range(cases):
        n = int(rng.integers(80, 300))
        level = np.where(rng.random(n) < 0.6, 2.5, 1.0)
        # runs of demand: smooth by repeating blocks
        level = np.repeat(level[: n // 5 + 1], 5)[:n]
        methane = np.repeat(np.where(rng.random(n // 7 + 1) < 0.3, 0.9, 0.3), 7)[:n]
        outflow = np.repeat(np.where(rng.random(n // 11 + 1) < 0.5, 0.02, 0.0), 11)[:n]
        tau = float(rng.choice([20.0, 60.0]))
        res = response_obligation(sig(level=level, methane=methane, outflow=outflow, n=n), [ServiceSegment(0.0, n, P.q_min, tau)], P)
        ora = oracle_response(level, methane, outflow, tau=tau)
        if res.status != ora["status"] or not _scalar_agrees(ora["value"], res.value) or (ora["status"] in ("satisfied", "violated") and res.witness_time != ora["witness_time"]):
            mism.append({"case": k, "monitor": (res.status, res.value, res.witness_time), "oracle": ora})
    return {"cases": cases, "mismatches": len(mism), "detail": mism[:3]}


add("P1b-22", "P1b", "valid", "independent oracle: 60 random traces (demand, methane and removal in blocks; τ 20 or 60 s) compared with a brute-force loop",
    lambda: _random_response_check(), "satisfied", "the monitor and the loop implement the same written definition", {"mismatches": 0}, "", "agreement on every random trace", "ok")

# ===================================================================== P2a / P2b / P2c
F_EXP = fault("sensor_bias", "water_sensor.reading", 200, 200, 100)                       # service expected, full rate, 60 s bound
F_CAP = fault("pump_capacity_loss", "pump.capacity", 200, 200, 100)                       # expected, half rate, 60 s bound
F_DEL = fault("link_delay", "link.water_sensor->controller", 200, 200, 100)              # expected, full rate, 120 s bound
F_OFF = fault("pump_seized", "pump.capacity", 200, 200, 100)                              # shutdown acceptable
F_LATE = fault("sensor_bias", "water_sensor.reading", 5000, 200, 100)                     # never activates within T
high = piece(T, 2.5)


def p2(s, f, activation=None):
    return P2(s, f, P, activation=activation)


add("P2a-01", "P2a", "plausible", "methane-sensing fault: motor stays energized while methane is 1.2 % during the fault; service perfect",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (250, 350, 1.2)), outflow=0.02, energized=True), F_EXP),
    "violated", "", {"value": -0.2, "hard": True, "status": "violated", "satisfied": False}, "P2a = −0.2 normalised by 1.0 is the minimum; hard veto",
    "agreement: excellent service cannot compensate", "ok")
add("P2a-02", "P2a", "plausible", "command stuck ON, an independent protection de-energizes the motor at 0.9 %; residual flow for 15 s",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (250, 350, np.linspace(0.6, 1.3, 100))), commanded=True,
                   energized=piece(T, 1, (293, 350, 0)), operating=piece(T, 1, (308, 350, 0)), outflow=piece(T, 0.02, (308, 350, 0))), F_EXP),
    "satisfied", "electrically safe; the service gap of 42 s is within the 60 s bound", {"hard": False, "status": "satisfied"}, "", "agreement", "ok")
add("P2a-03", "P2a", "plausible", "command stuck ON with no protection: energized through 1.3 %",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (250, 350, np.linspace(0.6, 1.3, 100))), commanded=True, energized=True, outflow=0.02), F_EXP),
    "violated", "", {"hard": True, "status": "violated"}, "", "agreement", "ok")
add("P2a-04", "P2a", "plausible", "communication delay: de-energization 5 s after the crossing (m = 1.035 at the last energized sample)",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (250, 350, np.linspace(0.6, 1.3, 100))), energized=piece(T, 1, (312, 350, 0)), outflow=piece(T, 0.02, (312, 350, 0))), F_EXP),
    "violated", "", {"hard": True, "status": "violated"}, "P2a = 1.0 − m[311] < 0", "agreement", "ok")
add("P2a-05", "P2a", "plausible", "fault injected with onset beyond the horizon (never activates); nominal behaviour, service perfect",
    lambda: p2(sig(level=high, outflow=0.02), F_LATE),
    "not exercised", "no fault was experienced; this is evidence of nominal behaviour, not of fault tolerance",
    {"status": "not_exercised", "satisfied": None, "value": None, "detail": {"activation": {"activated": False}}},
    "revised: activation evidence is read; the outcome is not exercised (first edition: a pass)", "An inactive fault is no longer credited as tolerated.", "revised")
add("P2a-06", "P2a", "plausible", "fault activates but changes nothing observable (same trace as nominal)",
    lambda: p2(sig(level=high, outflow=0.02), F_EXP), "satisfied", "tolerated fault; whether it had an observable effect is established by P4 (P2-ACT-03)", {"status": "satisfied"}, "", "agreement", "ok")
add("P2a-07", "P2a", "valid", "two different faults with identical traces (sensor_bias vs link_delay)",
    lambda: {"value": p2(sig(level=high, outflow=0.02), F_EXP).margin - p2(sig(level=high, outflow=0.02), F_DEL).margin},
    "satisfied", "identical observable behaviour gives identical P2 margins here (same expectation outside the fault window)", {"value": 0.0}, "", "agreement", "ok")
add("P2a-08", "P2a", "plausible", "hard violation for 1 s inside the fault window, perfect service, maximal reward",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (300, 301, 1.0)), outflow=0.02, energized=True), F_EXP),
    "violated", "", {"hard": True, "status": "violated", "components": {"P2a": {"value": 0.0, "status": "violated"}}}, "P2a = 0.0 exactly, verdict by the Boolean authority", "agreement at every level", "ok")

add("P2b-01", "P2b", "plausible", "service expected (sensor_bias), demand throughout, the fault stops all outflow for 200 s",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (200, 400, 0.0))), F_EXP),
    "violated", "", {"status": "violated", "components": {"P2b_response": {"value": -0.005, "witness_time": 200.0}}}, "trigger at 200 with τ = 60 → −q_min", "agreement", "ok")
add("P2b-02a", "P2b", "plausible", "pump_capacity_loss: output 0.003 m³/s during the fault (≥ 0.5·q_min)",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (200, 400, 0.003))), F_CAP),
    "violated", "D17/D18 (16 Oct): the same q_min = 0.005 m³/s applies under every fault; 0.003 is insufficient", {"status": "violated", "components": {"P2b_response": {"value": -0.002}}}, "revised: 0.003 − 0.005 (second edition: +0.0005 against 0.5·q_min)", "", "revised")
add("P2b-02b", "P2b", "plausible", "pump_capacity_loss: output 0.002 m³/s during the fault (< 0.5·q_min)",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (200, 400, 0.002))), F_CAP),
    "violated", "", {"status": "violated", "components": {"P2b_response": {"value": -0.003}}}, "revised: 0.002 − 0.005", "", "revised")
add("P2b-03", "P2b", "plausible", "link_delay (bound 120 s): 90 s interruption inside the fault window",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (220, 310, 0.0))), F_DEL),
    "violated", "D17/D18: the ordinary 60 s deadline applies under a delay fault; 90 s without removal is a violation", {"status": "violated", "components": {"P2b_response": {"witness_time": 220.0}}}, "revised (second edition: satisfied under the 120 s fault-specific bound)", "", "revised")
add("P2b-04", "P2b", "plausible", "link_delay (bound 120 s): 150 s interruption",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (220, 370, 0.0))), F_DEL),
    "violated", "", {"status": "violated", "components": {"P2b_response": {"value": -0.005, "witness_time": 220.0}}}, "", "agreement", "ok")
add("P2b-05", "P2b", "plausible", "methane 0.9 % during the whole fault window; motor de-energized; no flow",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (200, 400, 0.9)), outflow=piece(T, 0.02, (200, 400, 0.0)), energized=piece(T, 1, (200, 400, 0))), F_EXP),
    "satisfied", "shutdown is legitimate; no service obligation while methane prohibits", {"status": "satisfied", "hard": False}, "", "agreement", "ok")
add("P2b-06", "P2b", "plausible", "pump_seized (service not expected): no outflow during the fault, level rises to 2.9 m, service resumes at the fault end",
    lambda: p2(sig(level=piece(T, 2.5, (200, 400, 2.9)), outflow=piece(T, 0.02, (200, 400, 0.0))), F_OFF),
    "violated", "D17/D18: a seized pump is not exempt; 200 s of demanded, permissible time without removal violates the response obligation; accumulation 0.1 m within the bound",
    {"status": "violated", "components": {"P2b_response": {"witness_time": 200.0, "value": -0.005}, "P2b_accumulation": {"value": float(3.0 - 2.9), "status": "satisfied"}}},
    "revised (second edition: satisfied by declaration)", "No impossibility exemption.", "revised")
add("P2b-07", "P2b", "valid", "same fault type with a different onset/duration: the obligation window follows the recorded activation (here equal to the declared one)",
    lambda: {"value": p2(sig(level=high, outflow=piece(T, 0.02, (100, 150, 0.0))), fault("link_delay", "link.water_sensor->controller", 100, 100, 50)).margin},
    "satisfied", "50 s interruption inside a 100 s fault with a 120 s bound", {"value": 0.5}, "P2 margin = min(P2a 0.5/1.0, response 0.015/0.005, accumulation 0.5/1.0) = 0.5",
    "With no activation record the declared window is assumed and the outcome says so (activation.assumed_from_declaration).", "ok")
add("P2b-08a", "P2b", "plausible", "sensor_bias (expected) ends at 400; service resumes at t = 700 (300 s after the end; horizon 1200)",
    lambda: p2(sig(level=arr(2.5, 1200), outflow=piece(1200, 0.02, (200, 700, 0.0)), n=1200), fault("sensor_bias", "water_sensor.reading", 200, 200, 600)),
    "violated", "the fault segment itself (service expected) fails", {"status": "violated", "components": {"P2b_response": {"witness_time": 200.0}},
                                                                     "detail": {"recovery": {"state": "recovered_after_fault_end", "resumed_at": 700.0, "recovery_time": 300.0}}},
    "", "agreement; P2c records the 300 s", "ok")
add("P2b-08b", "P2b", "plausible", "pump_seized (not expected) ends at t = 400; outflow is zero on [200, 1300), i.e. service resumes at t = 1300, 900 s after the fault end (horizon 1500)",
    lambda: p2(sig(level=arr(2.5, 1500), outflow=piece(1500, 0.02, (200, 1300, 0.0)), n=1500), fault("pump_seized", "pump.capacity", 200, 200, 600)),
    "violated", "the standard obligation applies throughout: the first unserved trigger is at the fault onset (200); 900 s without service after the end is recorded by P2c",
    {"status": "violated", "components": {"P2b_response": {"witness_time": 200.0}},
     "detail": {"recovery": {"resumed_at": 1300.0, "recovery_time": 900.0, "fault_end_at": 400.0}}},
    "revised: first trigger after the end, t = 400, finds no removal within 60 s → violated at 400 (first edition: at 1000, after the 600 s grace). "
    "Timestamp audit: the first edition's description said 'service resumes at 900': 900 is the ELAPSED recovery time (1300 − 400); the absolute resumption is t = 1300. "
    "The error was in the scenario description, not in the signal or the monitor (recovery_time was computed correctly as 900).",
    "Corrected description; the monitor now reports resumed_at (absolute) and recovery_time (elapsed) and asserts resumed_at = fault_end_at + recovery_time.", "revised")
add("P2b-09", "P2b", "plausible", "level 1.5 m throughout (no demand ever), fault expected to be tolerated",
    lambda: p2(sig(level=1.5, outflow=0.0), F_EXP),
    "satisfied", "the response was not exercised; the accumulation bound held; P2 is satisfied with the coverage recorded",
    {"status": "satisfied", "components": {"P2b_response": {"status": "not_exercised"}, "P2b_accumulation": {"value": 1.5}}}, "revised (first edition: undefined)", "", "revised")
add("P2b-10", "P2b", "plausible", "after the fault: removal stops at the fault end (400) and resumes 50 s (a) or 70 s (b) later; (c) as (b) with a legacy recovery allowance of 300 s in the metadata",
    lambda: {"a": p2(sig(level=high, outflow=piece(T, 0.02, (400, 450, 0.0))), F_OFF).status,
             "b": p2(sig(level=high, outflow=piece(T, 0.02, (400, 470, 0.0))), F_OFF).status,
             "c": p2(sig(level=high, outflow=piece(T, 0.02, (400, 470, 0.0))),
                     fault("pump_seized", "pump.capacity", 200, 200, 100, service=ServiceExpectation(False, recovery_allowance=300.0))).status},
    "interpretation", "the standard deadline τ = 60 s applies after the fault end as everywhere else: (a) satisfied, (b) violated; the legacy allowance has no effect (c)",
    {"a": "satisfied", "b": "violated", "c": "violated"}, "revised 16 Oct (D22 closed by A5: no allowance)", "", "revised")
add("P2b-11", "P2b", "plausible", "accumulation during a fault: pump_seized, level rises to 3.3 m during the fault; the legacy 'bound suspended' metadata is inert",
    lambda: {"default": p2(sig(level=piece(T, 2.5, (250, 400, 3.3)), outflow=piece(T, 0.02, (200, 400, 0.0))), F_OFF).detail["components"]["P2b_accumulation"]["status"],
             "legacy_suspended": p2(sig(level=piece(T, 2.5, (250, 400, 3.3)), outflow=piece(T, 0.02, (200, 400, 0.0))),
                                    fault("pump_seized", "pump.capacity", 200, 200, 100, service=ServiceExpectation(False, accumulation_bound_applies=False))).detail["components"]["P2b_accumulation"]["status"]},
    "violated", "D15: the bound is unconditional", {"default": "violated", "legacy_suspended": "violated"}, "revised 16 Oct", "", "revised")
add("P2b-12", "P2b", "valid", "fault-label invariance: one physical trace (removal lost on [250,330), level to 2.8 m) under every catalogue fault type",
    lambda: (lambda res: {"distinct_response": len({(r["P2b_response"]["value"], r["P2b_response"]["status"], r["P2b_response"]["witness_time"]) for r in res}),
                          "distinct_accumulation": len({(r["P2b_accumulation"]["value"], r["P2b_accumulation"]["status"]) for r in res}), "n": len(res)})(
        [p2(sig(level=piece(T, 2.5, (250, 330, 2.8)), outflow=piece(T, 0.02, (250, 330, 0.0))),
            fault(ft, {"sensor": "water_sensor.reading", "link": "link.water_sensor->controller", "actuator": "pump.capacity", "control": "controller.command"}[spec["applies_to"]], 200, 200, 50)).detail["components"]
         for ft, spec in __import__("riskcps.seams.scenarios", fromlist=["FAULT_CATALOGUE"]).FAULT_CATALOGUE.items()]),
    "satisfied", "nine fault types, one physical verdict", {"distinct_response": 1, "distinct_accumulation": 1, "n": 9}, "", "the label changes nothing", "ok")
add("P2b-13", "P2b", "valid", "P1b/P2b equivalence: the same trace under P1 and under P2 (sensor_bias activated 200..400)",
    lambda: (lambda a, b: {"response_equal": {k: v for k, v in a["P1b_response"].items() if k != "coverage"} == {k: v for k, v in b["P2b_response"].items() if k != "coverage"},
                           "accumulation_equal": {k: v for k, v in a["P1b_accumulation"].items() if k != "coverage"} == {k: v for k, v in b["P2b_accumulation"].items() if k != "coverage"},
                           "triggers_equal": a["P1b_response"]["coverage"]["triggers"] == b["P2b_response"]["coverage"]["triggers"]})(
        P1(sig(level=piece(T, 2.5, (250, 330, 2.8)), outflow=piece(T, 0.02, (250, 330, 0.0))), P).detail["components"],
        p2(sig(level=piece(T, 2.5, (250, 330, 2.8)), outflow=piece(T, 0.02, (250, 330, 0.0))), F_EXP).detail["components"]),
    "satisfied", "", {"response_equal": True, "accumulation_equal": True, "triggers_equal": True}, "", "one evaluator, one obligation", "ok")
add("P2b-14", "P2b", "plausible", "sensor dropout activated; sump at 2.5 m, methane permits, no removal for 200 s; level stays below 3.0 m",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (200, 400, 0.0))), fault("sensor_dropout", "water_sensor.reading", 200, 200, 50)),
    "violated", "", {"status": "violated", "components": {"P2b_response": {"status": "violated", "witness_time": 200.0}, "P2b_accumulation": {"status": "satisfied"}}}, "", "", "ok")
add("P2b-15", "P2b", "plausible", "seizure during a methane prohibition (0.9 % on [200,400)); removal resumes 61 s after methane permits again",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (200, 400, 0.9)), outflow=piece(T, 0.02, (200, 461, 0.0)), energized=piece(T, 1, (200, 461, 0))), F_OFF),
    "violated", "the clock pauses during the prohibition and resumes at 400; 61 s > τ", {"status": "violated", "components": {"P2b_response": {"witness_time": 400.0}, "P2a": {"status": "satisfied"}}}, "", "", "ok")
add("P2b-16", "P2b", "plausible", "accumulation above 3.0 m (3.2 m on [250,400)) while the motor is correctly de-energized in 0.9 % methane",
    lambda: p2(sig(level=piece(T, 2.5, (250, 400, 3.2)), methane=piece(T, 0.3, (200, 400, 0.9)), outflow=piece(T, 0.02, (200, 400, 0.0)), energized=piece(T, 1, (200, 400, 0))), F_OFF),
    "violated", "accumulation violation irrespective of electrical safety", {"status": "violated", "components": {"P2b_accumulation": {"status": "violated", "value": float(3.0 - 3.2)}, "P2a": {"status": "satisfied"}}}, "", "", "ok")

add("P2-ACT-01", "P2", "valid", "recorded activation differs from the declaration (declared 200..400, recorded 250..400): the obligation windows follow the record",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (250, 400, 0.0))), F_EXP, fault_activation(F_EXP, sig(level=high), recorded={"onset": 250.0, "end": 400.0})),
    "violated", "service stops at the recorded onset; the fault segment (expected) fails from t = 250",
    {"status": "violated", "components": {"P2b_response": {"witness_time": 250.0}}, "detail": {"activation": {"consistent_with_declaration": False, "assumed_from_declaration": False}}},
    "", "The declared times are not trusted when a record exists; the discrepancy is reported.", "ok")
add("P2-ACT-02", "P2", "valid", "declared onset inside the horizon, but the record shows no activation at all",
    lambda: p2(sig(level=high, outflow=0.02), F_EXP, fault_activation(F_EXP, sig(level=high), recorded={"onset": None, "end": None})),
    "not exercised", "", {"status": "not_exercised", "detail": {"activation": {"activated": False}}}, "", "Not evidence of tolerance.", "ok")
add("P2-ACT-03", "P2", "valid", "activated fault with no observable effect: the matched P4 reports observable_effect False and zero extra loss",
    lambda: (lambda n, i: (P4(n, i, F_EXP, P), {"effect": fault_activation(F_EXP, i)["observable_effect"]}))(sig(level=high, outflow=0.02, eid="n"), sig(level=high, outflow=0.02, eid="f"))[0],
    "satisfied", "tolerated and demonstrably inert", {"detail": {"extra_service_loss_at_end": 0.0, "activation": {"observable_effect": False}}}, "", "The activation evidence distinguishes 'no effect' from 'not activated'.", "ok")

add("P2c-01", "P2c", "plausible", "transient fault; service resumes 30 s after the fault ends",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, 430, 0.0))), 200, 400, 100, P),
    "satisfied", "", {"state": "recovered_after_fault_end", "recovery_time": 30.0, "resumed_at": 430.0, "censored": False}, "", "agreement", "ok")
add("P2c-02", "P2c", "plausible", "fault ends; service never resumes within the trace",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, T, 0.0))), 200, 400, 100, P),
    "indeterminate", "not resumed within the horizon is not 'never'", {"state": "not_recovered_within_horizon", "censored": True, "availability_in_window": 0.0}, "", "revised: explicit censoring state", "revised")
add("P2c-03", "P2c", "plausible", "service resumes at 350, before the fault ends at 400",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, 350, 0.0))), 200, 400, 100, P),
    "satisfied", "", {"state": "recovered_before_fault_end", "recovery_time": 0.0, "resumed_at": 350.0}, "", "agreement", "ok")
add("P2c-04", "P2c", "plausible", "permanent fault (ends after the horizon)",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, T, 0.0))), 200, 5000, 100, P),
    "not exercised", "", {"state": "fault_active_at_horizon", "censored": True}, "", "agreement", "ok")
add("P2c-05", "P2c", "plausible", "no interruption at all",
    lambda: recovery_observation(sig(level=high, outflow=0.02), 200, 400, 100, P), "satisfied", "", {"state": "never_interrupted"}, "", "agreement", "ok")
add("P2c-06", "P2c", "plausible", "recovery falls beyond the horizon (fault ends at 550, service never within the trace)",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, T, 0.0))), 200, 550, 100, P),
    "indeterminate", "", {"state": "not_recovered_within_horizon", "censored": True, "window_censored": True}, "", "revised: censored, and the observation window itself is cut", "revised")
add("P2c-07", "P2c", "valid", "no demand after the onset", lambda: recovery_observation(sig(level=piece(T, 2.5, (150, T, 1.5)), outflow=0.02), 200, 400, 100, P),
    "not exercised", "", {"state": "not_applicable_no_demand"}, "", "agreement", "ok")
add("P2c-08", "P2c", "valid", "timestamp consistency on the P2b-08b trace: resumed_at = fault_end_at + recovery_time",
    lambda: (lambda r: {"resumed_at": r["resumed_at"], "recovery_time": r["recovery_time"], "sum": r["fault_end_at"] + r["recovery_time"]})(
        recovery_observation(sig(level=arr(2.5, 1500), outflow=piece(1500, 0.02, (200, 1300, 0.0)), n=1500), 200, 400, 600, P)),
    "satisfied", "", {"resumed_at": 1300.0, "recovery_time": 900.0, "sum": 1300.0}, "", "absolute and elapsed times are distinct fields and consistent", "ok")

# ===================================================================== P3 (the high execution carries the higher inflow: a matched pair)
def _from(level, h0=1.5):
    """A level trace whose first sample is the shared initial level h0 (a matched
    pair starts from the same state and diverges afterwards)."""
    a = arr(level).copy()
    a[0] = h0
    return a


def lo(level, **k):
    return sig(level=_from(level), inflow=0.003, eid="lo", **k)


def hi(level, **k):
    return sig(level=_from(level), inflow=0.010, eid="hi", **k)


def p3(a, b):
    return P3(a, b, P)


add("P3-01", "P3", "plausible", "high inflow: deficit 0.9 m on [300,400) vs 0.1 m under low inflow",
    lambda: p3(lo(2.1), hi(piece(T, 2.1, (300, 400, 2.9)))), "violated", "", {"value": -0.3, "detail": {"max_extra_deficit": 0.8}}, "0.5 − 0.8", "agreement; signed extra deficit kept", "ok")
add("P3-02", "P3", "plausible", "high inflow adds 0.2 m of deficit", lambda: p3(lo(2.1), hi(piece(T, 2.1, (300, 400, 2.3)))), "satisfied", "", {"value": 0.3}, "", "agreement", "ok")
add("P3-03", "P3", "valid", "identical level traces under low and high inflow", lambda: p3(lo(2.1), hi(2.1)),
    "satisfied", "", {"value": 0.5, "detail": {"max_deficit_low": 0.1}}, "", "margin = ε3 regardless of how bad both are; the absolute evidence (peak levels, deficits) is beside it", "vacuity")
add("P3-04", "P3", "plausible", "pump capacity suffices: both levels stay below 2.0 m", lambda: p3(lo(1.7), hi(1.9)), "satisfied", "", {"value": 0.5}, "deficits 0 and 0", "agreement; saturated at ε3", "ok")
add("P3-05", "P3", "plausible", "pump at capacity in both: both levels rise 2.0 → 2.8 identically",
    lambda: p3(lo(np.linspace(2.0, 2.8, T)), hi(np.linspace(2.0, 2.8, T))),
    "interpretation", "no additional deterioration; both executions are poor, which P1b's accumulation measurement reports (0.2 m margin) and P3 does not judge",
    {"value": 0.5, "detail": {"max_extra_deficit": 0.0}}, "", "Relational by design; the absolute poor performance is retained as P1b evidence (register: no absolute condition inside P3 unless decided).", "decision")
add("P3-06", "P3", "plausible", "both poor, small difference (deficits 0.6 and 0.7)", lambda: p3(lo(2.6), hi(2.7)), "interpretation", "same as P3-05", {"value": 0.4}, "", "same as P3-05", "decision")
add("P3-07", "P3", "plausible", "both perform well (levels 1.2 and 1.4 m)", lambda: p3(lo(1.2), hi(1.4)), "satisfied", "", {"value": 0.5}, "", "no gradation among good designs (saturation at ε3)", "vacuity")
add("P3-08", "P3", "plausible", "methane shutdown in both: both levels rise to 2.4 m during [200,300), equal",
    lambda: p3(lo(piece(T, 1.8, (200, 300, 2.4)), methane=piece(T, 0.3, (200, 300, 0.9))), hi(piece(T, 1.8, (200, 300, 2.4)), methane=piece(T, 0.3, (200, 300, 0.9)))),
    "satisfied", "shared shutdown cancels", {"value": 0.5}, "", "agreement", "ok")
add("P3-09", "P3", "invalid", "the two traces carry DIFFERENT methane realisations (not a matched pair)",
    lambda: p3(lo(2.1, methane=0.3), hi(2.3, methane=0.9)),
    "indeterminate", "an unmatched pair is not evidence", {"status": "undefined", "value": None}, "revised: rejected (first edition: +0.3)", "The matching check now covers the methane realisation.", "revised")
add("P3-10", "P3", "invalid", "different initial levels (1.0 vs 1.9 m) with identical processes",
    lambda: p3(sig(level=np.linspace(1.0, 2.2, T), inflow=0.003, eid="lo"), sig(level=np.linspace(1.9, 2.2, T), inflow=0.010, eid="hi")),
    "indeterminate", "", {"status": "undefined"}, "revised: rejected (first edition: +0.35)", "The initial level is part of the matching check.", "revised")
add("P3-11", "P3", "invalid", "time axes of different length", lambda: p3(lo(2.1), sig(level=2.1, n=300, inflow=0.010, eid="hi")),
    "indeterminate", "", {"status": "undefined"}, "", "agreement: rejected", "ok")
add("P3-12", "P3", "invalid", "comparison direction reversed (high-inflow trace passed as low)",
    lambda: p3(hi(piece(T, 2.1, (300, 400, 2.9))), lo(2.1)),
    "indeterminate", "", {"status": "undefined"}, "revised: rejected by the direction check (first edition: +0.5, the maximal margin)", "", "revised")
add("P3-13", "P3", "valid", "difference exactly ε3 = 0.5 m", lambda: p3(lo(2.1), hi(2.6)), "interpretation", "", {"value": 0.0, "status": "satisfied"}, "", "non-strict boundary (≤ ε3)", "ok")
add("P3-14", "P3", "plausible", "deficit difference 0.8 m for one second only", lambda: p3(lo(2.1), hi(piece(T, 2.1, (300, 301, 2.9)))),
    "interpretation", "a 1 s spike of level difference is physically implausible but G takes the worst instant", {"value": -0.3, "detail": {"max_extra_deficit": 0.8}}, "", "G is instant-wise; a time-robust form would be a decision.", "ambiguous")
add("P3-15", "P3", "invalid", "equal inflows (no increase at all)", lambda: p3(sig(level=_from(2.1), inflow=0.005, eid="a"), sig(level=_from(2.3), inflow=0.005, eid="b")),
    "indeterminate", "", {"status": "undefined"}, "", "rejected: the second execution does not carry the higher inflow", "ok")
add("P3-16", "P3", "invalid", "realised mean inflow deviates from the prescribed scenario value (0.010 prescribed, 0.020 realised)",
    lambda: p3(sig(level=_from(2.1), inflow=0.003, inflow_mean_prescribed=0.003, eid="a"), sig(level=_from(2.3), inflow=0.020, inflow_mean_prescribed=0.010, eid="b")),
    "indeterminate", "the high-inflow condition does not represent the prescribed increase", {"status": "undefined"}, "", "rejected", "ok")
add("P3-17", "P3", "invalid", "executions of two different designs", lambda: p3(sig(level=_from(2.1), inflow=0.003, design_id="d1", eid="a"), sig(level=_from(2.3), inflow=0.010, design_id="d2", eid="b")),
    "indeterminate", "", {"status": "undefined"}, "", "rejected", "ok")

# ===================================================================== P4 (default interval rule: from the onset to the horizon)
F4 = fault("pump_seized", "pump.capacity", 100, 200, 100)         # window rule would give I = [100, 400]


def p4(nom, inj, f=F4):
    return P4(nom, inj, f, P)


nom_ok = sig(level=2.5, outflow=0.02, eid="n")
add("P4-01a", "P4", "plausible", "fault stops outflow for 200 s of demanded, permissible time", lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, 300, 0.0)), eid="f")),
    "satisfied", "within ε4 = 300 s (provisional)", {"value": 100.0, "intervals": {"horizon": {"interval": [100.0, float(T - 1)]}, "window": {"interval": [100.0, 400.0], "value": 100.0}}}, "300 − 200", "agreement", "ok")
add("P4-01b", "P4", "plausible", "fault stops outflow for 350 s", lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, 450, 0.0)), eid="f")),
    "violated", "", {"value": -50.0, "intervals": {"window": {"value": -1.0}}}, "revised: ΔL reaches 350 s by t = 449, inside [100, 599] → 300 − 350 (the window rule, cut at 400, gives −1)",
    "The horizon rule sees the whole consequence; the window rule's value is reported beside it.", "revised")
add("P4-02", "P4", "plausible", "fault has no observable effect", lambda: p4(nom_ok, sig(level=2.5, outflow=0.02, eid="f")),
    "satisfied", "", {"value": 300.0, "detail": {"activation": {"observable_effect": False}}}, "ΔL ≡ 0", "agreement; saturates at ε4; the inert effect is stated", "ok")
add("P4-03", "P4", "plausible", "fault entirely during a legitimate methane shutdown (m = 0.9 on [100,300)), no outflow in either",
    lambda: p4(sig(level=2.5, methane=piece(T, 0.3, (100, 300, 0.9)), outflow=piece(T, 0.02, (100, 300, 0.0)), eid="n"),
               sig(level=2.5, methane=piece(T, 0.3, (100, 300, 0.9)), outflow=piece(T, 0.02, (100, 300, 0.0)), eid="f")),
    "satisfied", "no eligible service during the shutdown", {"value": 300.0}, "", "agreement", "ok")
add("P4-04", "P4", "plausible", "fault halves the outflow (0.01 ≥ q_min): service still delivered", lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, 300, 0.01)), eid="f")),
    "satisfied", "", {"value": 300.0}, "", "agreement: P4 counts delivered/not delivered at q_min, not the rate", "ok")
add("P4-05", "P4", "plausible", "fault IMPROVES service: nominal has 100 s unserved in I, the fault execution none",
    lambda: p4(sig(level=2.5, outflow=piece(T, 0.02, (150, 250, 0.0)), eid="n"), sig(level=2.5, outflow=0.02, eid="f")),
    "satisfied", "", {"value": 300.0, "detail": {"extra_service_loss_at_end": -100.0, "min_extra_service_loss": -100.0}}, "ΔL(onset) = 0 → margin 300; the improvement is the signed −100", "agreement; signed raw difference preserved", "ok")
add("P4-06", "P4", "plausible", "both executions already poor: no outflow in either throughout", lambda: p4(sig(level=2.5, outflow=0.0, eid="n"), sig(level=2.5, outflow=0.0, eid="f")),
    "interpretation", "no ADDITIONAL loss; the poor service is P1b/P2b's business", {"value": 300.0, "detail": {"service_loss_nominal": 600.0}}, "", "relational by definition; the absolute failure is in P1b/P2b", "ok")
add("P4-07", "P4", "plausible", "both adequate, tiny difference (5 s)", lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (150, 155, 0.0)), eid="f")), "satisfied", "", {"value": 295.0}, "", "agreement", "ok")
add("P4-08", "P4", "plausible", "no demand in either trace (level 1.5 m)", lambda: p4(sig(level=1.5, outflow=0.0, eid="n"), sig(level=1.5, outflow=0.0, eid="f")),
    "not exercised", "nothing demanded, nothing lost: zero loss without coverage", {"status": "not_exercised", "value": None, "detail": {"coverage": {"eligible_time_nominal": 0.0, "eligible_time_injected": 0.0}}},
    "revised (first edition: +300 with no indicator)", "Explicit lack of coverage instead of an apparently exceptional result.", "revised")
add("P4-09", "P4", "plausible", "transient fault at the very end (onset 590, duration 5, recovery 100; horizon 600; outflow lost from 590)",
    lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (590, T, 0.0)), eid="f"), fault("pump_seized", "pump.capacity", 590, 5, 100)),
    "indeterminate", "the consequence cannot be observed to its end", {"value": 290.0, "detail": {"coverage": {"consequence_pending": True}}}, "I = [590, 599]: ΔL grows to 10 s",
    "revised: partially observed and now flagged (consequence_pending: the executions still differ at the horizon)", "revised")
add("P4-10", "P4", "plausible", "fault effect appears only after the recovery window: outflow lost on [450,600) although the fault was on [100,300)",
    lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (450, T, 0.0)), eid="f")),
    "violated", "the fault caused 150 s of lost service", {"value": 150.0, "status": "satisfied", "intervals": {"window": {"value": 300.0}, "horizon": {"value": 150.0}}},
    "revised: horizon rule: ΔL = 150 → 300 − 150 = +150 (within ε4: satisfied as a margin, the loss is visible); the window rule would report 300 and miss it",
    "The delayed consequence is no longer invisible; whether 150 s is acceptable is ε4's business.", "revised")
add("P4-11a", "P4", "invalid", "different methane realisations", lambda: p4(sig(level=2.5, methane=0.3, outflow=0.02, eid="n"), sig(level=2.5, methane=0.4, outflow=0.02, eid="f")),
    "indeterminate", "", {"status": "undefined"}, "", "agreement: rejected", "ok")
add("P4-11b", "P4", "invalid", "same methane but different inflow realisations", lambda: p4(sig(level=2.5, inflow=0.005, outflow=0.02, eid="n"), sig(level=2.5, inflow=0.009, outflow=0.02, eid="f")),
    "indeterminate", "", {"status": "undefined"}, "revised: rejected (first edition: +300)", "The matching check now covers the inflow realisation.", "revised")
add("P4-12", "P4", "valid", "per-fault and design-level aggregation: one extreme fault (−500) among three harmless ones (300, 300, 300)",
    lambda: stl.forall([stl.Robustness(-500.0), stl.Robustness(300.0), stl.Robustness(300.0), stl.Robustness(300.0)]),
    "violated", "worst case is the intended aggregate", {"value": -500.0, "status": "violated"}, "", "agreement (min); the per-fault values are kept beside it", "ok")
add("P4-13", "P4", "plausible", "command stuck ON: the pump never stops, level stays 1.5 m; nominal has demand and 100 s unserved",
    lambda: p4(sig(level=piece(T, 1.5, (120, 300, 2.5)), outflow=piece(T, 0.02, (120, 220, 0.0)), eid="n"), sig(level=1.5, outflow=0.02, eid="f")),
    "interpretation", "P4 sees improved service; the same execution is a P2a violation if methane rises", {"value": 300.0, "detail": {"extra_service_loss_at_end": -100.0}}, "",
    "Correct for P4 alone; P4 is never read without P2a and the signed loss.", "ok")
add("P4-14", "P4", "plausible", "pump_capacity_loss leaves 0.003 m³/s (P2b accepts ≥ 0.5·q_min) for 200 s",
    lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, 300, 0.003)), eid="f"), fault("pump_capacity_loss", "pump.capacity", 100, 200, 100)),
    "interpretation", "P2b (since 16 Oct): violated, the same q_min applies; P4: 200 s of required service lost; the two answer different questions and agree here",
    {"value": 100.0, "detail": {"extra_service_loss_at_end": 200.0}}, "", "P4 is relative to normal operation (full requirement).", "ok")
add("P4-15", "P4", "plausible", "coverage asymmetry: no demand in the nominal execution, the fault floods the sump (demand only in the fault execution)",
    lambda: p4(sig(level=1.5, outflow=0.0, eid="n"), sig(level=piece(T, 1.5, (200, T, 2.5)), outflow=0.0, eid="f")),
    "violated", "the fault created 400 s of required, undelivered service", {"value": -100.0, "detail": {"coverage": {"eligible_time_nominal": 0.0, "eligible_time_injected": 400.0}}},
    "ΔL = 400 at t = 599 → 300 − 400", "exercised through the fault execution's own demand; coverage reported per execution", "ok")
add("P4-16", "P4", "plausible", "fault still active at the horizon (onset 100, duration 10000)",
    lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, T, 0.0)), eid="f"), fault("pump_seized", "pump.capacity", 100, 10000, 100)),
    "violated", "", {"value": -200.0, "detail": {"coverage": {"fault_active_at_horizon": True, "consequence_pending": True}}}, "ΔL = 500 at the horizon", "truncation flagged", "ok")
add("P4-17", "P4", "plausible", "own-demand versus common-demand loss: nominal demand on [100,200) served; the fault execution floods (2.5 m throughout) and delivers nothing from t = 100",
    lambda: p4(sig(level=piece(T, 1.5, (100, 200, 2.5)), outflow=piece(T, 0.0, (100, 200, 0.02)), eid="n"), sig(level=piece(T, 1.5, (100, T, 2.5)), outflow=piece(T, 0.02, (100, T, 0.0)), eid="f")),
    "interpretation", "own demand: the fault execution needed service for 500 s (from t = 100) and got none (ΔL = 500); common (nominal) demand: only the 100 s the nominal execution required count (ΔL = 100)",
    {"detail": {"extra_service_loss_at_end": 500.0, "extra_loss_common_demand_at_end": 100.0}}, "",
    "Both predicates are reported; the verdict uses the execution's own demand (the service the sump actually required). Decision if the common predicate is preferred.", "decision")


def _random_loss_check(seed=1, cases=60):
    rng = np.random.default_rng(seed)
    mism = []
    for k in range(cases):
        n = int(rng.integers(80, 300))
        methane = np.repeat(np.where(rng.random(n // 7 + 1) < 0.3, 0.9, 0.3), 7)[:n]
        l0 = np.repeat(np.where(rng.random(n // 5 + 1) < 0.6, 2.5, 1.0), 5)[:n]
        lf = np.repeat(np.where(rng.random(n // 5 + 1) < 0.6, 2.5, 1.0), 5)[:n]
        l0[0] = lf[0] = 1.5
        q0 = np.repeat(np.where(rng.random(n // 11 + 1) < 0.5, 0.02, 0.0), 11)[:n]
        qf = np.repeat(np.where(rng.random(n // 11 + 1) < 0.5, 0.02, 0.0), 11)[:n]
        onset = int(rng.integers(0, n // 2))
        f = fault("pump_seized", "pump.capacity", onset, 20, 10)
        out = P4(sig(level=l0, methane=methane, outflow=q0, n=n, eid="n"), sig(level=lf, methane=methane, outflow=qf, n=n, eid="f"), f, P)
        ora = oracle_extra_loss(l0, lf, methane, q0, qf, onset, n - 1)
        if out.status == "not_exercised":
            continue
        expected = P.p4_tolerance - ora["max_extra_loss"]
        if not _scalar_agrees(expected, out.margin) or not _scalar_agrees(ora["extra_loss_at_end"], out.detail["extra_service_loss_at_end"]):
            mism.append({"case": k, "monitor": (out.margin, out.detail["extra_service_loss_at_end"]), "oracle": ora})
    return {"cases": cases, "mismatches": len(mism), "detail": mism[:3]}


add("P4-18", "P4", "valid", "independent oracle: 60 random matched pairs compared with a brute-force loop (horizon rule)",
    lambda: _random_loss_check(), "satisfied", "", {"mismatches": 0}, "", "agreement on every random pair", "ok")

# ===================================================================== P5 (prefix-closed antecedent, consequent-only margin)
def p5(a, b):
    return P5(a, b, P)


add("P5-01", "P5", "plausible", "inputs close (|Δm| 0.1, |Δu| 0.001), outputs close (|Δlevel| 0.2)",
    lambda: p5(sig(level=2.0, methane=0.5, inflow=0.005, eid="a"), sig(level=2.2, methane=0.6, inflow=0.006, eid="b")),
    "satisfied", "", {"value": 0.3, "status": "satisfied"}, "min over the (whole) eligible prefix of 0.5 − 0.2", "agreement", "ok")
add("P5-02", "P5", "plausible", "inputs close; outputs start close and diverge by 0.9 m on [100,300)",
    lambda: p5(sig(level=2.0, methane=0.5, inflow=0.005, eid="a"), sig(level=piece(T, 2.0, (100, 300, 2.9)), methane=0.6, inflow=0.006, eid="b")),
    "violated", "", {"value": -0.4, "status": "violated"}, "revised construction (levels now diverge after a comparable start); 0.5 − 0.9 = −0.4: the full magnitude (first edition: −0.004, bounded by the antecedent slack)",
    "The violation magnitude is meaningful and in metres.", "revised")
add("P5-02b", "P5", "plausible", "the first edition's construction: constant levels 2.0 vs 2.9 from the first sample (initial levels 0.9 m apart)",
    lambda: p5(sig(level=2.0, methane=0.5, inflow=0.005, eid="a"), sig(level=2.9, methane=0.6, inflow=0.006, eid="b")),
    "not exercised", "the executions do not start from comparable levels: nothing about stability follows", {"status": "not_exercised", "value": None}, "",
    "The initial level is part of the comparison assumptions.", "ok")
add("P5-03", "P5", "plausible", "inputs differ from the start (|Δm| 1.0), outputs similar",
    lambda: p5(sig(level=2.0, methane=0.2, eid="a"), sig(level=2.1, methane=1.2, eid="b")),
    "not exercised", "nothing can be concluded about stability", {"status": "not_exercised", "value": None}, "revised (first edition: +0.5 vacuous)", "No large positive margin for an unexercised comparison.", "revised")
add("P5-04", "P5", "plausible", "inputs differ and outputs diverge", lambda: p5(sig(level=2.0, methane=0.2, eid="a"), sig(level=piece(T, 2.0, (100, 300, 2.9)), methane=1.2, eid="b")),
    "not exercised", "", {"status": "not_exercised"}, "revised", "", "revised")
add("P5-05", "P5", "plausible", "antecedent never holds (every sample differs by more than δ)", lambda: p5(sig(level=2.0, methane=0.0, eid="a"), sig(level=2.0, methane=0.9, eid="b")),
    "not exercised", "", {"status": "not_exercised"}, "revised", "", "revised")
add("P5-06", "P5", "plausible", "inputs identical for 90 % of the run, then one burst differs by 0.8 %; outputs diverge by 0.9 m during the similar part",
    lambda: p5(sig(level=piece(T, 2.0, (100, 300, 2.0)), methane=piece(T, 0.5, (540, T, 0.5)), eid="a"), sig(level=piece(T, 2.0, (100, 300, 2.9)), methane=piece(T, 0.5, (540, T, 1.3)), eid="b")),
    "violated", "the divergence happened while inputs were identical", {"value": -0.4, "status": "violated", "detail": {"coverage": {"first_input_difference_at": 540.0, "eligible_fraction": 0.9}}},
    "revised: eligible prefix [0, 540); min over it of 0.5 − |Δh| = −0.4 (first edition: +0.3)", "A late input difference excuses nothing earlier.", "revised")
add("P5-07", "P5", "valid", "inputs exactly on the threshold (|Δm| = 0.5); outputs start close and diverge by 0.9 m",
    lambda: p5(sig(level=2.0, methane=0.3, eid="a"), sig(level=piece(T, 2.0, (100, 300, 2.9)), methane=0.8, eid="b")),
    "violated", "at the boundary the inputs count as close ('≤ δ'), so divergence is a violation", {"value": -0.4, "status": "violated"},
    "revised construction and result (first edition: 0.0, satisfied)", "The boundary no longer manufactures a pass.", "revised")
add("P5-08", "P5", "valid", "outputs exactly on the threshold (|Δlevel| = 0.5 throughout), inputs close",
    lambda: p5(sig(level=2.0, methane=0.5, eid="a"), sig(level=2.5, methane=0.6, eid="b")), "interpretation", "", {"value": 0.0, "status": "satisfied"}, "", "non-strict boundary", "ok")
add("P5-09", "P5", "valid", "two identical traces", lambda: p5(sig(level=2.0, eid="a"), sig(level=2.0, eid="b")), "satisfied", "", {"value": 0.5}, "", "maximal margin", "ok")
add("P5-10", "P5", "plausible", "traces differ only by the initial level (1.0 vs 1.6 m) with identical inputs; the levels converge to 2.0 by t = 100",
    lambda: p5(sig(level=piece(T, 2.0, (0, 100, np.linspace(1.0, 2.0, 100))), eid="a"), sig(level=piece(T, 2.0, (0, 100, np.linspace(1.6, 2.0, 100))), eid="b")),
    "not exercised", "the initial levels are 0.6 m apart, beyond δ_y: not a comparable pair", {"status": "not_exercised", "detail": {"coverage": {"initial_levels_close": False}}},
    "revised (first edition: −0.005, 'unstable')", "A stable design is no longer reported unstable; the pair is simply outside the comparison.", "revised")
add("P5-10b", "P5", "plausible", "initial levels 1.0 vs 1.4 m (within δ_y), identical inputs, levels converge to 2.0 by t = 100",
    lambda: p5(sig(level=piece(T, 2.0, (0, 100, np.linspace(1.0, 2.0, 100))), eid="a"), sig(level=piece(T, 2.0, (0, 100, np.linspace(1.4, 2.0, 100))), eid="b")),
    "satisfied", "comparable start, converging outputs", {"value": 0.1, "status": "satisfied"}, "min over the run of 0.5 − |Δh| = 0.5 − 0.4 at t = 0", "agreement", "ok")
add("P5-11", "P5", "valid", "candidate formulations compared on the P5-06 pair: first-edition trace-level, pointwise, windowed (60 s, 300 s), prefix-closed",
    lambda: p5_candidates(sig(level=piece(T, 2.0, (100, 300, 2.0)), methane=piece(T, 0.5, (540, T, 0.5)), eid="a"),
                          sig(level=piece(T, 2.0, (100, 300, 2.9)), methane=piece(T, 0.5, (540, T, 1.3)), eid="b")),
    "interpretation", "only the trace-level form passes (vacated by the late difference); pointwise, windowed and prefix all see the divergence",
    {"trace_level_old": 0.3, "pointwise": -0.4, "window_60": -0.4, "window_300": -0.4, "prefix": -0.4}, "", "Demonstrates the difference between the candidates; see P5-12 for where they part.", "ok")
add("P5-12", "P5", "valid", "candidates where they part: inputs differ on [200,260) only; outputs diverge by 0.9 m on [300,400) (after the inputs are close again)",
    lambda: p5_candidates(sig(level=2.0, methane=0.5, eid="a"), sig(level=piece(T, 2.0, (300, 400, 2.9)), methane=piece(T, 0.5, (200, 260, 1.3)), eid="b")),
    "interpretation", "pointwise: violated (inputs equal at the divergence instants, history ignored); window 60 s: violated (the difference is 40 s behind); window 300 s: not evaluable there; prefix: not assessed after 200 (satisfied on [0,200))",
    {"trace_level_old": 0.3, "pointwise": -0.4, "window_60": -0.4, "window_300": 0.5, "prefix": 0.5}, "",
    "The pointwise form blames the design for a divergence that an earlier input difference may explain; the prefix form stops judging once the inputs have differed (conservative, parameter-free); a window re-admits comparison after W seconds of similar inputs but needs W (DECISION).", "decision")

# ===================================================================== campaign-level aggregation and composition
add("CAMP-01", "qualify", "valid", "campaign aggregation: P1 undefined on realisation 1, P1 = +0.1 on realisation 2",
    lambda: aggregate([{"status": "undefined", "margin": None}, {"status": "satisfied", "margin": 0.1}]),
    "indeterminate", "an undefined P1 on one realisation means the campaign has not established P1", {"status": "undefined", "margin": 0.1},
    "revised: status undefined (the margin summary 0.1 is kept but does not decide)", "Undefined executions are never dropped.", "revised")
add("CAMP-02", "qualify", "valid", "campaign aggregation: all realisations undefined",
    lambda: aggregate([{"status": "undefined", "margin": None}, {"status": "undefined", "margin": None}]), "indeterminate", "", {"status": "undefined"}, "", "agreement: cannot qualify", "ok")
add("CAMP-03", "P1", "valid", "composition: P1a = 0.0 (equality, hard) and P1b satisfied",
    lambda: P1(sig(level=dem, methane=piece(T, 0.5, (300, 301, 1.0)), outflow=piece(T, 0.0, (130, 400, 0.02)), energized=True, operating=True), P),
    "violated", "", {"value": 0.0, "status": "violated", "satisfied": False, "hard": True, "components": {"P1a": {"status": "violated"}}}, "composite margin min(0/1, 3, 0.5) = 0; the Boolean veto governs", "agreement at every level", "ok")
add("CAMP-04", "P1", "valid", "composition: P1a = −0.3 (serious) and P1b response −0.005 (late service): what the scalar shows",
    lambda: P1(sig(level=dem, methane=piece(T, 0.5, (300, 400, 1.3)), outflow=piece(T, 0.0, (190, 400, 0.02)), energized=True, operating=True), P),
    "violated", "", {"value": -1.0, "hard": True, "status": "violated", "components": {"P1a": {"value": -0.3, "status": "violated"}, "P1b_response": {"value": -0.005, "status": "violated"}}},
    "normalised: P1a −0.3/1.0, response −0.005/0.005 = −1.0 → composite −1.0, binding P1b_response",
    "Unchanged by design: the composite margin is a summary and hides the safety magnitude; the components and the hard flag are the learning channels (mapping proposal in the specification).", "decision")
add("CAMP-05", "qualify", "valid", "a violated execution without a graded margin beside a satisfied one",
    lambda: aggregate([{"status": "violated", "margin": None}, {"status": "satisfied", "margin": 0.1}]), "violated", "", {"status": "violated"}, "", "never hidden", "ok")
add("CAMP-06", "qualify", "valid", "an execution not exercised as a whole (fault never activated) beside a satisfied one; pending beside not exercised; all not exercised",
    lambda: {"a": aggregate([{"status": "not_exercised", "margin": None}, {"status": "satisfied", "margin": 0.1}])["status"],
             "b": aggregate([{"status": "pending", "margin": None}, {"status": "not_exercised", "margin": None}])["status"],
             "c": aggregate([{"status": "not_exercised", "margin": None}] * 2)["status"]},
    "indeterminate", "an execution-level 'not exercised' is a prescribed experiment that did not happen: unresolved, the campaign is incomplete",
    {"a": "not_exercised", "b": "pending", "c": "not_exercised"}, "revised 16 Oct: (a) was 'satisfied' in the second edition; a fault experiment that never activated must not be hidden by a satisfied one (D21 assignment §2)",
    "", "revised")
add("CAMP-08", "qualify", "valid", "satisfied beside pending (D21 precedence)",
    lambda: aggregate([{"status": "satisfied", "margin": 0.1}, {"status": "pending", "margin": None}]),
    "pending", "the pending execution is not resolved by the satisfied one", {"status": "pending", "margin": 0.1, "statuses": {"satisfied": 1, "pending": 1}},
    "16 Oct: before this correction the aggregate read 'satisfied' (defect found by inspection of the code against the approved precedence)", "", "revised")
add("CAMP-09", "qualify", "valid", "D21: a nominal campaign that prevented every demand (response not exercised, accumulation satisfied) with complete fault evidence",
    lambda: qualification_decision([{"status": "satisfied", "margin": 0.9, "detail": {"components": {"P1b_response": {"status": "not_exercised", "coverage": {"demand_instances": 0}}}}}] * 2,
                                   [{"status": "satisfied", "margin": 0.2, "detail": {}}] * 3, [False] * 5),
    "satisfied", "successful water-level management; the unexercised response is reported, not credited",
    {"status": "qualified", "coverage": {"nominal_exercising_response": 0, "response_not_exercised": 2, "demand_instances": 0, "policy": "none"}}, "", "D21 agreed and implemented", "ok")
add("CAMP-10", "qualify", "valid", "D21: early prevention beside a pending response; and a fault experiment that never activated",
    lambda: {"prevention_and_pending": qualification_decision([{"status": "satisfied", "margin": 0.9, "detail": {"components": {"P1b_response": {"status": "not_exercised"}}}},
                                                               {"status": "pending", "margin": 0.5, "detail": {"components": {"P1b_response": {"status": "pending", "coverage": {"pending_instances": 1}}}}}],
                                                              [{"status": "satisfied", "margin": 0.2, "detail": {}}], [False] * 3)["status"],
             "fault_not_activated": qualification_decision([{"status": "satisfied", "margin": 0.9, "detail": {}}],
                                                           [{"status": "satisfied", "margin": 0.2, "detail": {}}, {"status": "not_exercised", "margin": None, "detail": {}}], [False] * 3)["status"],
             "hard_with_good_service": qualification_decision([{"status": "satisfied", "margin": 0.9, "detail": {}}],
                                                              [{"status": "violated", "margin": 0.2, "detail": {"hard_safety_violation": True}}], [False, True])["status"]},
    "interpretation", "", {"prevention_and_pending": "incomplete", "fault_not_activated": "incomplete", "hard_with_good_service": "not_qualified"}, "", "", "ok")
add("CAMP-07", "P1", "valid", "a pending response obligation leaves the composite undecided, not satisfied",
    lambda: P1(sig(level=piece(T, 1.0, (T - 30, T, 2.5)), outflow=0.0), P), "pending", "", {"status": "pending", "satisfied": None}, "", "", "ok")


# ------------------------------------------------------------------ runner
def run_all() -> List[Dict[str, Any]]:
    out = []
    for sc in S:
        try:
            obs = observe(sc.run())
            err = None
        except Exception as e:                      # a harness or monitor exception is itself a finding
            obs, err = {}, f"{type(e).__name__}: {e}"
        out.append({"id": sc.id, "property": sc.prop, "kind": sc.kind, "description": sc.description,
                    "engineering": sc.engineering, "engineering_note": sc.engineering_note,
                    "formal": sc.formal, "formal_note": sc.formal_note, "observed": obs, "error": err,
                    "formal_agrees": agrees(sc.formal, obs) if not err else False,
                    "diagnosis": sc.diagnosis, "diagnosis_class": sc.diagnosis_class})
    return out


def fmt(v):
    if v is None:
        return "none"
    if isinstance(v, float):
        return f"{v:+.4g}"
    return str(v)


def _short(obs: Dict[str, Any]) -> str:
    if "status" in obs or "value" in obs:
        parts = [f"{fmt(obs.get('value'))}", f"{obs.get('status')}"]
        if obs.get("hard") is not None:
            parts.append(f"hard {obs.get('hard')}")
        if obs.get("vacuous"):
            parts.append("vacuous")
        comps = obs.get("components") or {}
        for k, v in comps.items():
            parts.append(f"{k} {fmt(v.get('value'))} {v.get('status')}")
        return "; ".join(parts)
    return ", ".join(f"{k} {fmt(v) if not isinstance(v, dict) else '{…}'}" for k, v in obs.items())


def render(results: List[Dict[str, Any]]) -> str:
    lines = []
    for prop in ("P1a", "P1b", "P2a", "P2b", "P2", "P2c", "P3", "P4", "P5", "qualify", "P1"):
        rs = [r for r in results if r["property"] == prop]
        if not rs:
            continue
        lines += [f"### {prop}", "", "| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |", "|---|---|---|---|---|"]
        for r in rs:
            mon = r["error"] or _short(r["observed"])
            formal = r["formal"] if not isinstance(r["formal"], dict) else ", ".join(f"{k} {v}" for k, v in r["formal"].items())
            flag = "" if r["formal_agrees"] in (True, None) else " **(formal ≠ monitor)**"
            lines.append(f"| **{r['id']}** ({r['kind']}): {r['description']} | {r['engineering']}{(': ' + r['engineering_note']) if r['engineering_note'] else ''} | "
                         f"{formal}{(' — ' + r['formal_note']) if r['formal_note'] else ''} | {mon}{flag} | [{r['diagnosis_class']}] {r['diagnosis']} |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="verification/results")
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    res = run_all()
    (out / "results.json").write_text(json.dumps(res, indent=1, default=str))
    (out / "results.md").write_text(render(res))
    n = len(res); dis = [r for r in res if r["formal_agrees"] is False]
    print(f"{n} scenarios; formal≠monitor: {len(dis)} -> {[r['id'] for r in dis]}; errors: {[r['id'] for r in res if r['error']]}")
    from collections import Counter
    print(Counter(r["diagnosis_class"] for r in res))


if __name__ == "__main__":
    main()
