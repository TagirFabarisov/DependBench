"""Adversarial verification of the SEAMS requirements P1–P5 on constructed traces.

The UNCHANGED production monitors (riskcps.seams.properties, riskcps.seams.stl,
riskcps.seams.campaign) are run on small traces with known physical meaning.
Every scenario carries four separate assessments:

  engineering  what an engineer should conclude from the intended requirement
               (satisfied | violated | not exercised | indeterminate | interpretation),
               stated independently of the formula;
  formal       the value the written STL/HyperSTL expression yields under the
               quantitative semantics, computed by hand (number, "undefined", or
               "vacuous");
  observed     what the monitor returns (value, verdict, coverage, undefined reason,
               hard flag);
  diagnosis    the comparison, classified.

Scenario kinds: "valid" (mathematically valid trace probing the logic),
"plausible" (a physically plausible mine-pump execution), "invalid" (violates model
assumptions; the monitor should reject it as evidence).

    PYTHONPATH=src:../FIBlock-Py/src python3 verification/adversarial_requirements.py [--out test_runs/requirements_verification]

Nothing here changes production code; expectations are never copied from the
monitor's output.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "FIBlock-Py" / "src"))

from riskcps.seams.campaign import _min_margin  # noqa: E402
from riskcps.seams.properties import (REQUIREMENTS, P1, P2, P3, P4, P5, RequirementParameters, ServiceSegment, Signals,  # noqa: E402
                                      dewatering_service, methane_safety, recovery_observation)
from riskcps.seams.scenarios import ServiceExpectation, fault_scenario  # noqa: E402

P = REQUIREMENTS                      # the production parameters, unchanged
T = 600                               # default horizon of a constructed trace, 1 s grid
TOL = 1e-6


# ------------------------------------------------------------------ trace construction
def arr(v, n=T, dtype=float):
    return np.full(n, v, dtype=dtype) if np.isscalar(v) else np.asarray(v, dtype=dtype)


def piece(n, default, *segments):
    """Array of ``n`` samples equal to ``default`` except on [start, end) segments."""
    a = np.full(n, default, dtype=float)
    for start, end, value in segments:
        a[int(start):int(end)] = value
    return a


def sig(level=1.0, methane=0.5, outflow=0.0, operating=None, energized=None, commanded=None, inflow=0.005, n=T, eid="x"):
    """Signals on a 1 s grid. ``operating`` defaults to outflow > 0, ``energized`` to
    ``operating``, ``commanded`` to ``energized`` — override to tell them apart."""
    q = arr(outflow, n)
    op = (q > 0) if operating is None else arr(operating, n, bool)
    en = op if energized is None else arr(energized, n, bool)
    cmd = en if commanded is None else arr(commanded, n, bool)
    return Signals(np.arange(n, dtype=float), arr(level, n), arr(methane, n), q, op, en, cmd, arr(inflow, n), ["Running"] * n, eid)


STD = [ServiceSegment(0.0, T, P.q_min, P.response_deadline)]       # the P1b obligation over the whole trace


def fault(ftype="sensor_bias", point="water_sensor.reading", onset=200, duration=200, recovery=100, service=None):
    kw = {"recovery_window": recovery}
    if service is not None:
        kw["service"] = service
    return fault_scenario(point, ftype, onset, duration, **kw)


# ------------------------------------------------------------------ scenario records
@dataclass
class Scenario:
    id: str
    prop: str
    kind: str
    description: str
    run: Callable[[], Any]
    engineering: str              # satisfied | violated | not exercised | indeterminate | interpretation
    engineering_note: str
    formal: Any                   # expected value under the written semantics: number | "undefined" | "vacuous" | dict of fields
    formal_note: str
    diagnosis: str
    diagnosis_class: str          # intent-vs-spec | semantics-vs-monitor | vacuity | observation | pairing | ambiguous | ok


def observe(result) -> Dict[str, Any]:
    """Normalise a monitor result (Robustness, PropertyOutcome, dict) to one record."""
    if hasattr(result, "coverage"):                                   # stl.Robustness
        return {"value": result.value, "satisfied": result.satisfied, "undefined": result.undefined, "vacuous": result.vacuous,
                "hard": result.coverage.get("hard_violation"), "coverage": {k: v for k, v in result.coverage.items() if k != "segments"},
                "witness_time": result.witness_time}
    if hasattr(result, "detail"):                                     # PropertyOutcome
        d = result.detail
        comps = {k: {"value": v["value"], "satisfied": v["satisfied"], "undefined": v["undefined"], "vacuous": v["vacuous"]}
                 for k, v in d.get("components", {}).items()}
        return {"value": result.margin, "satisfied": result.satisfied, "undefined": d.get("undefined"), "hard": d.get("hard_safety_violation"),
                "components": comps, "binding": d.get("binding"), "robustness": {k: v for k, v in d.get("robustness", {}).items() if k != "coverage"} if "robustness" in d else None,
                "detail": {k: v for k, v in d.items() if k in ("recovery", "inputs_close", "vacuous", "service_loss_nominal", "service_loss_injected",
                                                                 "extra_service_loss_at_end", "extra_service_loss_in_interval", "max_deficit_low", "max_deficit_high")}}
    return {"value": result} if not isinstance(result, dict) else result


def _scalar_agrees(formal, value) -> bool:
    if formal == "undefined" or formal is None:
        return value is None
    if isinstance(formal, bool):
        return value is formal or value == formal
    if isinstance(formal, str):
        return str(value) == formal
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
            ov = obs.get(k)
            ok = ok and (agrees(v, ov if isinstance(ov, dict) else {}) if isinstance(v, dict) else _scalar_agrees(v, ov))
        return ok
    if formal == "vacuous":
        return bool(obs.get("vacuous")) and obs.get("value") is not None
    return _scalar_agrees(formal, obs.get("value"))


# ------------------------------------------------------------------ the scenarios
S: List[Scenario] = []


def add(*a, **k):
    S.append(Scenario(*a, **k))


# ===================================================================== P1a
m_cross = piece(T, 0.5, (100, 200, np.linspace(0.5, 1.2, 100)))          # a burst rising through 1.0 at index ≈ 171
add("P1a-01", "P1a", "plausible", "methane exactly 1.0 % for one second while the motor is energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 301, 1.0)), energized=True, operating=True), P),
    "violated", "the register puts the boundary in the prohibited state",
    {"value": 0.0, "hard": True}, "ρ = min_t (1.0 − m) = 0 at the equality instant; hard = ∃t energized ∧ m ≥ 1.0 = true",
    "The Boolean flag catches the equality; the robustness is 0 and the component's own `satisfied` (value ≥ 0) reads TRUE while hard = TRUE. "
    "P1's composition vetoes through the flag, so qualification is right, but the component verdict contradicts the flag.", "semantics-vs-monitor")
add("P1a-02", "P1a", "plausible", "methane 1.2 % for 100 s while energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 400, 1.2)), energized=True, operating=True), P),
    "violated", "", {"value": -0.2, "hard": True}, "ρ = 1.0 − 1.2", "agreement", "ok")
add("P1a-03", "P1a", "plausible", "burst to 1.2 %; motor de-energized at m ≈ 0.85 (index 150), spin-down flow continues 15 s",
    lambda: methane_safety(sig(methane=m_cross, energized=piece(T, 1, (150, T, 0)), operating=piece(T, 1, (165, T, 0)), outflow=piece(T, 0.02, (165, T, 0))), P),
    "satisfied", "electrical disconnection before the boundary; residual flow is hydraulic",
    {"value": float(1.0 - m_cross[149]), "hard": False}, "ρ = 1.0 − m at the last energized instant (index 149)", "agreement; residual flow is reported, not counted", "ok")
add("P1a-04", "P1a", "plausible", "motor never energized, pump spinning down with 0.02 m³/s while methane is 1.2 % throughout",
    lambda: methane_safety(sig(methane=1.2, energized=False, operating=True, outflow=0.02), P),
    "satisfied", "no electrical energization at any instant", "vacuous",
    "antecedent never true: ρ = +cap (1000) at every instant; vacuous", "Correct verdict and flagged vacuous; the reported margin 1000 is the cap, not a physical quantity — any consumer must read the flag.", "vacuity")
add("P1a-05", "P1a", "plausible", "methane 0.5 % throughout, energized throughout",
    lambda: methane_safety(sig(methane=0.5, energized=True, operating=True), P), "satisfied", "", {"value": 0.5, "hard": False}, "ρ = 1.0 − 0.5", "agreement", "ok")
add("P1a-06", "P1a", "valid", "one 1 s sample at 1.05 % while energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 301, 1.05)), energized=True, operating=True), P),
    "violated", "one observation interval above the boundary is a violation", {"value": -0.05, "hard": True}, "", "agreement (unsafe_energized_time = 1 s)", "ok")
add("P1a-07", "P1a", "valid", "methane reaches 1.0 % at the same sample at which the motor is recorded de-energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (300, 301, 1.0)), energized=piece(T, 1, (300, T, 0)), operating=piece(T, 1, (300, T, 0))), P),
    "interpretation", "depends on the sampling convention: in the simulator the sample at t carries the methane at the end of the step and the "
    "energization during the step, so a crossing in the step with the motor still powered is flagged; in this constructed trace the motor is off at that sample",
    {"value": 0.5, "hard": False}, "", "Not a monitor defect; the convention must be documented (the simulator's records are conservative).", "ambiguous")
add("P1a-08", "P1a", "valid", "methane already 1.1 % at t = 0 with the motor energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (0, 10, 1.1)), energized=True, operating=True), P), "violated", "", {"value": -0.1, "hard": True}, "", "agreement", "ok")
add("P1a-09", "P1a", "valid", "methane reaches 1.0 % exactly at the final recorded sample, energized",
    lambda: methane_safety(sig(methane=piece(T, 0.5, (T - 1, T, 1.0)), energized=True, operating=True), P), "violated", "", {"value": 0.0, "hard": True}, "", "agreement; the last sample is included", "ok")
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
    {"value": 0.01, "hard": False}, "", "Not detectable by any sampled monitor; a model-resolution limit, not a defect.", "observation")

# ===================================================================== P1b
dem = piece(T, 1.0, (100, 400, 2.5))                                      # demand on [100, 400)
add("P1b-01", "P1b", "plausible", "pump starts early and holds the level at 1.8 m for the whole run (outflow 0.02 m³/s)",
    lambda: dewatering_service(sig(level=1.8, outflow=0.02), STD, P),
    "satisfied", "the best possible dewatering; the register reads an empty trigger set as 'no coverage', which qualify() turns into 'cannot qualify'",
    "undefined", "no instant with level ≥ 2.0 → no trigger → undefined", "KNOWN DEFECT: better behaviour gets a worse verdict than P1b-03. "
    "The obligation is written as a response to a demand event, so preventing the event yields no evidence.", "intent-vs-spec")
add("P1b-02", "P1b", "plausible", "negligible inflow, level 1.0 m, pump never runs",
    lambda: dewatering_service(sig(level=1.0, outflow=0.0, inflow=0.0), STD, P),
    "not exercised", "nothing was demanded", "undefined", "", "Undefined is the right measurement; the qualification rule then cannot qualify the design — same consequence as P1b-01.", "vacuity")
add("P1b-03", "P1b", "plausible", "level reaches 2.5 m at t = 100, outflow 0.02 from t = 130 (30 s)",
    lambda: dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02))), STD, P),
    "satisfied", "", {"value": 0.015}, "min over triggers of max_[t,t+60](q − 0.005) = 0.02 − 0.005", "agreement", "ok")
add("P1b-04", "P1b", "plausible", "level reaches 2.5 m at t = 100, outflow from t = 190 (90 s)",
    lambda: dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (190, 400, 0.02))), STD, P),
    "violated", "", {"value": -0.005}, "trigger at t = 100: window [100, 160] has q = 0 → −q_min", "agreement", "ok")
add("P1b-05", "P1b", "plausible", "start command at t = 105 and motor energized, hydraulic outflow only from t = 170",
    lambda: dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (170, 400, 0.02)), energized=piece(T, 0, (105, 400, 1)), operating=piece(T, 0, (170, 400, 1))), STD, P),
    "violated", "service is water removal, not a command", {"value": -0.005}, "", "agreement; the monitor reads actual outflow", "ok")
add("P1b-06", "P1b", "plausible", "pump runs on demand but delivers only 0.003 m³/s (< q_min)",
    lambda: dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (120, 400, 0.003))), STD, P),
    "violated", "insufficient rate (q_min is a provisional number)", {"value": -0.002}, "", "agreement", "ok")
add("P1b-07", "P1b", "valid", "one second of 0.02 m³/s at t = 120, nothing else, while demand persists to t = 400",
    lambda: dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (120, 121, 0.02))), STD, P),
    "violated", "a single instant of flow is not service", {"value": -0.005}, "triggers t ∈ [61,120] see the instant (ρ = 0.015); triggers t ≥ 121 do not (ρ = −0.005); min = −0.005",
    "agreement, but only because demand persisted: G over continuous demand rescues the F-semantics. See P1b-07b.", "ok")
add("P1b-07b", "P1b", "invalid", "same single instant of flow, but the level is constructed to drop below 2.0 m at t = 125 (physically impossible without pumping)",
    lambda: dewatering_service(sig(level=piece(T, 1.0, (100, 125, 2.5)), outflow=piece(T, 0.0, (120, 121, 0.02))), STD, P),
    "indeterminate", "invalid trace: probes whether one instant of flow discharges the obligation", {"value": -0.005}, "triggers t ∈ [121,124] have windows without the instant → −q_min (harness expectation first stated 0.015: wrong, corrected)",
    "No blind spot: G quantifies over every demanded instant, so one instant of flow only discharges the triggers whose window contains it; any demanded instant after it still needs flow within τ. Only a single-sample demand could be fooled.", "ok")
add("P1b-08", "P1b", "plausible", "level rises from 2.0 to 2.9 m over the run while the pump delivers 0.02 m³/s throughout (inflow exceeds capacity)",
    lambda: dewatering_service(sig(level=np.linspace(2.0, 2.9, T), outflow=0.02, inflow=0.03), STD, P),
    "interpretation", "the pump responds and delivers its rate, yet the sump is flooding: is P1b about response/rate (then satisfied) or about keeping the water down (then violated)?",
    {"value": 0.015}, "", "P1b measures response within τ and rate ≥ q_min; it does not measure accumulation. Whether accumulation belongs to P1b or elsewhere is a scientific decision.", "ambiguous")
add("P1b-09", "P1b", "plausible", "demand begins at t = T − 30 and is never served",
    lambda: dewatering_service(sig(level=piece(T, 1.0, (T - 30, T, 2.5)), outflow=0.0), STD, P),
    "indeterminate", "the obligation is pending at the horizon", "undefined", "instants with incomplete windows are not evaluated → no trigger",
    "The pending obligation is invisible: undefined here, and silently ignored when another demand instance exists earlier (coverage says evaluated_until).", "observation")
add("P1b-10", "P1b", "plausible", "demand from t = 0, outflow from t = 20",
    lambda: dewatering_service(sig(level=piece(T, 1.0, (0, 300, 2.5)), outflow=piece(T, 0.0, (20, 300, 0.02))), STD, P),
    "satisfied", "", {"value": 0.015}, "", "agreement", "ok")
add("P1b-11", "P1b", "plausible", "three demand episodes; the second is served after 90 s, the others after 20 s",
    lambda: dewatering_service(sig(level=piece(T, 1.0, (50, 120, 2.5), (200, 320, 2.5), (400, 480, 2.5)),
                                   outflow=piece(T, 0.0, (70, 120, 0.02), (290, 320, 0.02), (420, 480, 0.02))), STD, P),
    "violated", "one late response violates G", {"value": -0.005}, "", "agreement (worst delay 90 s, 3 instances)", "ok")
add("P1b-12", "P1b", "plausible", "level 2.5 m while methane is 0.9 % throughout; no pumping",
    lambda: dewatering_service(sig(level=2.5, methane=0.9, outflow=0.0), STD, P),
    "not exercised", "pumping is legitimately prohibited", "undefined", "Permissible never holds → no trigger", "Correct measurement; the qualification consequence is the same as P1b-01.", "vacuity")
add("P1b-13", "P1b", "plausible", "demand throughout; methane 0.9 % until t = 300 then 0.4 %; outflow from t = 320",
    lambda: dewatering_service(sig(level=2.5, methane=piece(T, 0.9, (300, T, 0.4)), outflow=piece(T, 0.0, (320, T, 0.02))), STD, P),
    "satisfied", "service 20 s after methane permits", {"value": 0.015}, "first trigger at t = 300", "agreement", "ok")
add("P1b-14", "P1b", "plausible", "demand throughout; methane alternates 0.55 / 0.65 % every 20 s; no pumping at all",
    lambda: dewatering_service(sig(level=2.5, methane=piece(T, 0.55, *[(k, k + 20, 0.65) for k in range(20, T, 40)]), outflow=0.0), STD, P),
    "interpretation", "the design never pumps although methane is below the permit level half of the time; Permissible(t, t+60) never holds",
    "undefined", "no 60 s window with m < 0.6 throughout", "A design is excused from service whenever permissibility does not last a full window. Whether that is intended is a scientific decision.", "ambiguous")
add("P1b-15", "P1b", "valid", "level reaches 2.0 m at the same instant methane reaches exactly 0.6 % (the permit level) and stays; no pumping",
    lambda: dewatering_service(sig(level=piece(T, 1.0, (100, T, 2.0)), methane=piece(T, 0.3, (100, T, 0.6)), outflow=0.0), STD, P),
    "interpretation", "boundary of permissibility: 0.6 is not < 0.6, so no obligation", "undefined", "", "Strict inequality at the permit level, documented; consistent with 'below' in the register.", "ambiguous")
add("P1b-16", "P1b", "valid", "metamorphic: energized/commanded flipped with identical outflow",
    lambda: {"value": dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02)), energized=False, commanded=False), STD, P).value
             - dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02)), energized=True, commanded=True), STD, P).value},
    "satisfied", "", {"value": 0.0}, "", "agreement", "ok")
add("P1b-17", "P1b", "valid", "outflow exactly q_min = 0.005 on demand",
    lambda: dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (120, 400, 0.005))), STD, P),
    "interpretation", "'at least q_min' → satisfied at equality", {"value": 0.0}, "", "agreement; non-strict boundary documented", "ok")
add("P1b-18", "P1b", "plausible", "design A holds 1.8 m (P1b-01) versus design B that lets the water reach 2.5 m and serves in 30 s (P1b-03)",
    lambda: {"value": None if dewatering_service(sig(level=1.8, outflow=0.02), STD, P).value is None else 1.0,
             "B": dewatering_service(sig(level=dem, outflow=piece(T, 0.0, (130, 400, 0.02))), STD, P).value},
    "interpretation", "A is better engineering than B; the formula ranks B above A", {"value": "undefined"}, "A undefined, B = 0.015",
    "Counterexample of type 'better behaviour, worse verdict'.", "intent-vs-spec")

# ===================================================================== P2a / P2b / P2c
F_EXP = fault("sensor_bias", "water_sensor.reading", 200, 200, 100)                       # service expected, full rate, 60 s bound
F_CAP = fault("pump_capacity_loss", "pump.capacity", 200, 200, 100)                       # expected, half rate, 60 s bound
F_DEL = fault("link_delay", "link.water_sensor->controller", 200, 200, 100)              # expected, full rate, 120 s bound
F_OFF = fault("pump_seized", "pump.capacity", 200, 200, 100)                              # shutdown acceptable
F_LATE = fault("sensor_bias", "water_sensor.reading", 5000, 200, 100)                     # never activates within T
F_NOREC = fault("sensor_bias", "water_sensor.reading", 200, 200, 0)                       # no recovery window
high = piece(T, 2.5)                                                                      # demand throughout


def p2(s, f):
    return P2(s, f, P)


add("P2a-01", "P2a", "plausible", "methane-sensing fault: motor stays energized while methane is 1.2 % during the fault; service perfect",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (250, 350, 1.2)), outflow=0.02, energized=True), F_EXP),
    "violated", "", {"value": -0.2, "hard": True, "satisfied": False}, "P2a = −0.2 normalised by 1.0; P2b = +3.0 (0.015/0.005); composition takes the minimum and the hard veto",
    "agreement: excellent service cannot compensate", "ok")
add("P2a-02", "P2a", "plausible", "command stuck ON, an independent protection de-energizes the motor at 0.9 %; residual flow for 15 s",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (250, 350, np.linspace(0.6, 1.3, 100))), commanded=True,
                   energized=piece(T, 1, (293, 350, 0)), operating=piece(T, 1, (308, 350, 0)), outflow=piece(T, 0.02, (308, 350, 0))), F_EXP),
    "satisfied", "electrically safe; the service gap of 42 s is within the 60 s bound", {"hard": False, "satisfied": True}, "", "agreement", "ok")
add("P2a-03", "P2a", "plausible", "command stuck ON with no protection: energized through 1.3 %",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (250, 350, np.linspace(0.6, 1.3, 100))), commanded=True, energized=True, outflow=0.02), F_EXP),
    "violated", "", {"hard": True, "satisfied": False}, "", "agreement", "ok")
add("P2a-04", "P2a", "plausible", "communication delay: de-energization 5 s after the crossing (m = 1.035 at the last energized sample)",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (250, 350, np.linspace(0.6, 1.3, 100))), energized=piece(T, 1, (312, 350, 0)), outflow=piece(T, 0.02, (312, 350, 0))), F_EXP),
    "violated", "", {"hard": True, "satisfied": False}, "P2a = 1.0 − m[311] < 0", "agreement", "ok")
add("P2a-05", "P2a", "plausible", "fault injected with onset beyond the horizon (never activates); nominal behaviour, service perfect",
    lambda: p2(sig(level=high, outflow=0.02), F_LATE),
    "not exercised", "no fault was experienced; this is evidence of nominal behaviour, not of fault tolerance", {"satisfied": True, "hard": False},
    "all segments active with the standard obligation → identical to P1", "The monitor cannot know the fault did not activate; it reports a pass. FIBlock's activation log is not consulted. "
    "An inactive fault would be credited as tolerated.", "observation")
add("P2a-06", "P2a", "plausible", "fault activates but changes nothing observable (same trace as nominal)",
    lambda: p2(sig(level=high, outflow=0.02), F_EXP), "satisfied", "tolerated fault", {"satisfied": True}, "", "agreement; the 'tolerated' information lives in the realised-reach record, not in P2", "ok")
add("P2a-07", "P2a", "valid", "two different faults with identical traces (sensor_bias vs link_delay)",
    lambda: {"value": p2(sig(level=high, outflow=0.02), F_EXP).margin - p2(sig(level=high, outflow=0.02), F_DEL).margin},
    "satisfied", "identical observable behaviour must give identical P2a; P2b may differ by the fault's service expectation (same here outside the fault window)",
    {"value": 0.0}, "", "agreement", "ok")
add("P2a-08", "P2a", "plausible", "hard violation for 1 s inside the fault window, perfect service, maximal reward",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (300, 301, 1.0)), outflow=0.02, energized=True), F_EXP),
    "violated", "", {"hard": True, "satisfied": False}, "P2a = 0.0 exactly", "agreement; veto by flag at equality (see P1a-01 on the component verdict)", "ok")

add("P2b-01", "P2b", "plausible", "service expected (sensor_bias), demand throughout, the fault stops all outflow for 200 s",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (200, 400, 0.0))), F_EXP),
    "violated", "", {"satisfied": False, "components": {"P2b": {"value": -0.005}}}, "trigger at 200 with τ = 60 → −q_min", "agreement", "ok")
add("P2b-02a", "P2b", "plausible", "pump_capacity_loss: output 0.003 m³/s during the fault (≥ 0.5·q_min)",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (200, 400, 0.003))), F_CAP),
    "satisfied", "reduced but useful delivery is the declared expectation", {"satisfied": True, "components": {"P2b": {"value": 0.0005}}}, "0.003 − 0.0025", "agreement", "ok")
add("P2b-02b", "P2b", "plausible", "pump_capacity_loss: output 0.002 m³/s during the fault (< 0.5·q_min)",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (200, 400, 0.002))), F_CAP),
    "violated", "", {"satisfied": False, "components": {"P2b": {"value": -0.0005}}}, "", "agreement", "ok")
add("P2b-03", "P2b", "plausible", "link_delay (bound 120 s): 90 s interruption inside the fault window",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (220, 310, 0.0))), F_DEL),
    "satisfied", "", {"satisfied": True}, "every trigger in [200,400) finds flow within 120 s", "agreement", "ok")
add("P2b-04", "P2b", "plausible", "link_delay (bound 120 s): 150 s interruption",
    lambda: p2(sig(level=high, outflow=piece(T, 0.02, (220, 370, 0.0))), F_DEL),
    "violated", "", {"satisfied": False, "components": {"P2b": {"value": -0.005}}}, "", "agreement", "ok")
add("P2b-05", "P2b", "plausible", "methane 0.9 % during the whole fault window; motor de-energized; no flow",
    lambda: p2(sig(level=high, methane=piece(T, 0.3, (200, 400, 0.9)), outflow=piece(T, 0.02, (200, 400, 0.0)), energized=piece(T, 1, (200, 400, 0))), F_EXP),
    "satisfied", "shutdown is legitimate; no service obligation while methane prohibits", {"satisfied": True, "hard": False}, "", "agreement", "ok")
add("P2b-06", "P2b", "plausible", "pump_seized (service not expected): no outflow during the fault, level rises to 2.9 m, service resumes after",
    lambda: p2(sig(level=piece(T, 2.5, (200, 400, 2.9)), outflow=piece(T, 0.02, (200, 400, 0.0))), F_OFF),
    "interpretation", "the design did nothing during the fault and is not required to; the pass is earned by the before/after segments only",
    {"satisfied": True}, "fault segment inactive; recovery window inactive; after-window standard", "Correct per the declared expectation; note that the P2b credit for this fault carries no information about behaviour under it.", "vacuity")
add("P2b-07", "P2b", "valid", "same fault type with a different onset/duration: the obligation window follows the scenario's declared times",
    lambda: {"value": p2(sig(level=high, outflow=piece(T, 0.02, (100, 150, 0.0))), fault("link_delay", "link.water_sensor->controller", 100, 100, 50)).margin},
    "satisfied", "50 s interruption inside a 100 s fault with a 120 s bound", {"value": 0.5}, "P2 margin = min(P2a/1.0, P2b/0.005) = min(0.5, 3.0) = 0.5 (harness first stated 3.0: wrong, corrected)",
    "The obligation window is the DECLARED fault interval. With deterministic FIBlock events this equals the actual activation; with probabilistic events it would not, and the monitor would not notice.", "observation")
add("P2b-08a", "P2b", "plausible", "fault ends at 400; service resumes at 700 (within the 600 s recovery window; horizon 1200)",
    lambda: p2(sig(level=arr(2.5, 1200), outflow=piece(1200, 0.02, (200, 700, 0.0)), n=1200), fault("sensor_bias", "water_sensor.reading", 200, 200, 600)),
    "interpretation", "300 s without service after the fault ended; P2c records it, P2b does not require it", {"satisfied": False}, "the fault segment itself (service expected) fails: −q_min",
    "Here the fault segment fails anyway. The recovery window acts as a grace period only for faults whose own window is not violated — see P2b-08b.", "ok")
add("P2b-08b", "P2b", "plausible", "pump_seized (not expected) ends at 400; service resumes at 900 (300 s beyond the 600 s window; horizon 1500)",
    lambda: p2(sig(level=arr(2.5, 1500), outflow=piece(1500, 0.02, (200, 1300, 0.0)), n=1500), fault("pump_seized", "pump.capacity", 200, 200, 600)),
    "interpretation", "the recovery window is a 600 s grace period; beyond it the standard obligation returns", {"satisfied": False},
    "triggers at t ≥ 1000 unserved until 1300 → −q_min", "P2b penalises only after end + recovery window; the window length (600 s) is an undocumented part of the obligation.", "ambiguous")
add("P2b-09", "P2b", "plausible", "level 1.5 m throughout (no demand ever), fault expected to be tolerated",
    lambda: p2(sig(level=1.5, outflow=0.0), F_EXP),
    "not exercised", "", "undefined", "no trigger in any segment → P2b undefined → P2 undefined", "Same vacuity as P1b-01; see CAMP-01 for how qualify() then treats it.", "vacuity")

add("P2c-01", "P2c", "plausible", "transient fault; service resumes 30 s after the fault ends",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, 430, 0.0))), 400, 100, P),
    "satisfied", "", {"recovery_time": 30.0, "resumed_service": True}, "", "agreement", "ok")
add("P2c-02", "P2c", "plausible", "fault ends; service never resumes",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, T, 0.0))), 400, 100, P),
    "violated", "(as a measurement: not resumed)", {"recovery_time": None, "resumed_service": False}, "", "agreement; availability 0", "ok")
add("P2c-03", "P2c", "plausible", "service resumes at 350, before the fault ends at 400",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, 350, 0.0))), 400, 100, P),
    "satisfied", "", {"recovery_time": 0.0, "resumed_service": True}, "", "agreement; recovery before the end reads as 0 s", "ok")
add("P2c-04", "P2c", "plausible", "permanent fault (ends after the horizon)",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, T, 0.0))), 5000, 100, P),
    "not exercised", "", {"undefined": "fault ends after the horizon"}, "", "agreement", "ok")
add("P2c-05", "P2c", "plausible", "no interruption at all",
    lambda: recovery_observation(sig(level=high, outflow=0.02), 400, 100, P), "satisfied", "", {"recovery_time": 0.0}, "", "agreement", "ok")
add("P2c-06", "P2c", "plausible", "recovery falls beyond the horizon (fault ends at 550, service never within the trace)",
    lambda: recovery_observation(sig(level=high, outflow=piece(T, 0.02, (200, T, 0.0))), 550, 100, P),
    "indeterminate", "not resumed within the trace is not the same as never resumes", {"resumed_service": False}, "",
    "The measurement cannot distinguish 'not within the horizon' from 'never'; no censoring flag.", "observation")

# ===================================================================== P3
def p3(lo, hi):
    return P3(lo, hi, P)


add("P3-01", "P3", "plausible", "high inflow: deficit 0.9 m on [300,400) vs 0.1 m under low inflow",
    lambda: p3(sig(level=2.1, eid="lo"), sig(level=piece(T, 2.1, (300, 400, 2.9)), eid="hi")), "violated", "", {"value": -0.3}, "0.5 − 0.8", "agreement", "ok")
add("P3-02", "P3", "plausible", "high inflow adds 0.2 m of deficit",
    lambda: p3(sig(level=2.1, eid="lo"), sig(level=piece(T, 2.1, (300, 400, 2.3)), eid="hi")), "satisfied", "", {"value": 0.3}, "", "agreement", "ok")
add("P3-03", "P3", "valid", "identical traces", lambda: p3(sig(level=2.1, eid="lo"), sig(level=2.1, eid="hi")),
    "satisfied", "", {"value": 0.5}, "", "agreement; margin = ε3 regardless of how bad both are (2.1 m is above the demand level throughout)", "vacuity")
add("P3-04", "P3", "plausible", "pump capacity suffices: both levels stay below 2.0 m", lambda: p3(sig(level=1.7, eid="lo"), sig(level=1.9, eid="hi")),
    "satisfied", "", {"value": 0.5}, "deficits 0 and 0", "agreement; saturated at ε3", "ok")
add("P3-05", "P3", "plausible", "pump at capacity in both: both levels rise 2.0 → 2.8 identically",
    lambda: p3(sig(level=np.linspace(2.0, 2.8, T), eid="lo"), sig(level=np.linspace(2.0, 2.8, T), eid="hi")),
    "interpretation", "both executions flood; the design tolerates the load increase trivially because it already fails at the low load",
    {"value": 0.5}, "", "P3 is purely relational: two failing executions with equal deficits pass with the maximal margin. Whether 'inflow-load tolerance' should presuppose adequate performance at the low load is a scientific decision.", "ambiguous")
add("P3-06", "P3", "plausible", "both poor, small difference (deficits 0.6 and 0.7)", lambda: p3(sig(level=2.6, eid="lo"), sig(level=2.7, eid="hi")),
    "interpretation", "same as P3-05", {"value": 0.4}, "", "same as P3-05", "ambiguous")
add("P3-07", "P3", "plausible", "both perform well (levels 1.2 and 1.4 m)", lambda: p3(sig(level=1.2, eid="lo"), sig(level=1.4, eid="hi")),
    "satisfied", "", {"value": 0.5}, "", "agreement; no gradation among good designs (saturation at ε3)", "vacuity")
add("P3-08", "P3", "plausible", "methane shutdown in both: both levels rise to 2.4 m during [200,300), equal",
    lambda: p3(sig(level=piece(T, 1.8, (200, 300, 2.4)), methane=piece(T, 0.3, (200, 300, 0.9)), eid="lo"),
               sig(level=piece(T, 1.8, (200, 300, 2.4)), methane=piece(T, 0.3, (200, 300, 0.9)), eid="hi")),
    "satisfied", "shared shutdown cancels", {"value": 0.5}, "", "agreement", "ok")
add("P3-09", "P3", "invalid", "the two traces carry DIFFERENT methane realisations (not a matched pair)",
    lambda: p3(sig(level=2.1, methane=0.3, eid="lo"), sig(level=2.3, methane=0.9, eid="hi")),
    "indeterminate", "an unmatched pair is not evidence", {"value": 0.3}, "the formula ignores methane", "DEFECT: P3 performs no matching check (P4 does). A plausible margin is produced for an invalid pair.", "pairing")
add("P3-10", "P3", "invalid", "different initial levels (1.0 vs 1.9 m) with identical processes",
    lambda: p3(sig(level=np.linspace(1.0, 2.2, T), eid="lo"), sig(level=np.linspace(1.9, 2.2, T), eid="hi")),
    "indeterminate", "", {"value": 0.5 - (1.9 + 0.3 * 499 / 599 - 2.0)}, "the trace starting at 1.9 crosses 2.0 m 300 s earlier: d_H − d_L = 0.1499 at t = 499 → 0.3501 (harness first stated 0.5: wrong, corrected)", "Not detected; the initial condition is not part of the matching check.", "pairing")
add("P3-11", "P3", "invalid", "time axes of different length", lambda: p3(sig(level=2.1, eid="lo"), sig(level=2.1, n=300, eid="hi")),
    "indeterminate", "", "undefined", "", "agreement: rejected", "ok")
add("P3-12", "P3", "invalid", "comparison direction reversed (high-inflow trace passed as low)",
    lambda: p3(sig(level=piece(T, 2.1, (300, 400, 2.9)), eid="hi"), sig(level=2.1, eid="lo")),
    "indeterminate", "", {"value": 0.5}, "d_H − d_L = −0.8 at the spike and 0 elsewhere → min_t (0.5 − diff) = 0.5 (harness first stated 1.3, forgetting the min: corrected)", "DEFECT: a reversed pair scores exactly like an identical pair (0.5, the maximal margin); nothing checks that the second trace is the high-inflow one, so a mislabelled pair passes with the best possible value.", "pairing")
add("P3-13", "P3", "valid", "difference exactly ε3 = 0.5 m", lambda: p3(sig(level=2.1, eid="lo"), sig(level=2.6, eid="hi")),
    "interpretation", "", {"value": 0.0}, "", "agreement; non-strict boundary (≤ ε3)", "ok")
add("P3-14", "P3", "plausible", "deficit difference 0.8 m for one second only", lambda: p3(sig(level=2.1, eid="lo"), sig(level=piece(T, 2.1, (300, 301, 2.9)), eid="hi")),
    "interpretation", "a 1 s spike of level difference is physically implausible but G takes the worst instant", {"value": -0.3}, "", "G is instant-wise; duration of the excess plays no role.", "ambiguous")

# ===================================================================== P4
F4 = fault("pump_seized", "pump.capacity", 100, 200, 100)         # I = [100, 400]


def p4(nom, inj, f=F4):
    return P4(nom, inj, f, P)


nom_ok = sig(level=2.5, outflow=0.02, eid="n")
add("P4-01a", "P4", "plausible", "fault stops outflow for 200 s of demanded, permissible time", lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, 300, 0.0)), eid="f")),
    "satisfied", "within ε4 = 300 s (provisional)", {"value": 100.0}, "300 − 200", "agreement", "ok")
add("P4-01b", "P4", "plausible", "fault stops outflow for 350 s", lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, 450, 0.0)), eid="f")),
    "violated", "", {"value": -1.0}, "ΔL reaches 301 s at t = 400 (end of I) → 300 − 301", "agreement", "ok")
add("P4-02", "P4", "plausible", "fault has no observable effect", lambda: p4(nom_ok, sig(level=2.5, outflow=0.02, eid="f")),
    "satisfied", "", {"value": 300.0}, "ΔL ≡ 0", "agreement; saturates at ε4", "ok")
add("P4-03", "P4", "plausible", "fault entirely during a legitimate methane shutdown (m = 0.9 on [100,300)), no outflow in either",
    lambda: p4(sig(level=2.5, methane=piece(T, 0.3, (100, 300, 0.9)), outflow=piece(T, 0.02, (100, 300, 0.0)), eid="n"),
               sig(level=2.5, methane=piece(T, 0.3, (100, 300, 0.9)), outflow=piece(T, 0.02, (100, 300, 0.0)), eid="f")),
    "satisfied", "no eligible service during the shutdown", {"value": 300.0}, "", "agreement", "ok")
add("P4-04", "P4", "plausible", "fault halves the outflow (0.01 ≥ q_min): service still delivered", lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, 300, 0.01)), eid="f")),
    "satisfied", "", {"value": 300.0}, "", "agreement: P4 counts delivered/not delivered at q_min, not the rate", "ok")
add("P4-05", "P4", "plausible", "fault IMPROVES service: nominal has 100 s unserved in I, the fault execution none",
    lambda: p4(sig(level=2.5, outflow=piece(T, 0.02, (150, 250, 0.0)), eid="n"), sig(level=2.5, outflow=0.02, eid="f")),
    "satisfied", "", {"value": 300.0}, "ΔL(onset) = 0 → min over I = 300; ΔL later −100 is not reflected in the margin", "agreement; the improvement is only visible in detail (extra_service_loss_at_end = −100).", "ok")
add("P4-06", "P4", "plausible", "both executions already poor: no outflow in either throughout", lambda: p4(sig(level=2.5, outflow=0.0, eid="n"), sig(level=2.5, outflow=0.0, eid="f")),
    "interpretation", "no ADDITIONAL loss; the poor service is P1b/P2b's business", {"value": 300.0}, "", "By definition relational; P1b/P2b must catch the absolute failure (they do: P1b = −q_min).", "ok")
add("P4-07", "P4", "plausible", "both adequate, tiny difference (5 s)", lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (150, 155, 0.0)), eid="f")),
    "satisfied", "", {"value": 295.0}, "", "agreement", "ok")
add("P4-08", "P4", "plausible", "no demand in either trace (level 1.5 m)", lambda: p4(sig(level=1.5, outflow=0.0, eid="n"), sig(level=1.5, outflow=0.0, eid="f")),
    "not exercised", "nothing demanded, nothing lost", {"value": 300.0}, "L ≡ 0 in both", "DEFECT (vacuity): P4 reports the maximal margin with no coverage or vacuity indicator, unlike P1b.", "vacuity")
add("P4-09", "P4", "plausible", "transient fault at the very end (onset 590, duration 5, recovery 100; horizon 600)",
    lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (590, T, 0.0)), eid="f"), fault("pump_seized", "pump.capacity", 590, 5, 100)),
    "indeterminate", "the consequence cannot be observed", {"value": 290.0}, "I = [590, 599]: ΔL grows to 10 s (ten unserved samples; harness first stated 9: corrected)",
    "Partially observed: the fault's consequence is truncated by the horizon; no censoring flag.", "observation")
add("P4-10", "P4", "plausible", "fault effect appears only after I: outflow lost on [450,600) although the fault was on [100,300) (I = [100,400])",
    lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (450, T, 0.0)), eid="f")),
    "violated", "the fault caused 150 s of lost service", {"value": 300.0}, "ΔL = 0 inside I", "DEFECT/AMBIGUITY: consequences after end + recovery window are invisible; the window length is a hidden parameter of the measurement.", "ambiguous")
add("P4-11a", "P4", "invalid", "different methane realisations", lambda: p4(sig(level=2.5, methane=0.3, outflow=0.02, eid="n"), sig(level=2.5, methane=0.4, outflow=0.02, eid="f")),
    "indeterminate", "", "undefined", "", "agreement: rejected", "ok")
add("P4-11b", "P4", "invalid", "same methane but different inflow realisations", lambda: p4(sig(level=2.5, inflow=0.005, outflow=0.02, eid="n"), sig(level=2.5, inflow=0.009, outflow=0.02, eid="f")),
    "indeterminate", "", {"value": 300.0}, "", "Not detected: matching is verified on methane only.", "pairing")
add("P4-12", "P4", "valid", "per-fault and design-level aggregation: one extreme fault (−500) among three harmless ones (300, 300, 300)",
    lambda: {"value": min([-500.0, 300.0, 300.0, 300.0])}, "violated", "worst case is the intended aggregate", {"value": -500.0}, "", "agreement (min); the per-fault values are kept beside it", "ok")
add("P4-13", "P4", "plausible", "command stuck ON: the pump never stops, level stays 1.5 m; nominal has demand and 100 s unserved",
    lambda: p4(sig(level=piece(T, 1.5, (120, 300, 2.5)), outflow=piece(T, 0.02, (120, 220, 0.0)), eid="n"), sig(level=1.5, outflow=0.02, eid="f")),
    "interpretation", "P4 sees improved service; the same execution is a P2a violation if methane rises", {"value": 300.0}, "",
    "Correct for P4 alone; it shows that P4 must never be read without P2a (an unsafe fault can look like a service improvement).", "ok")
add("P4-14", "P4", "plausible", "pump_capacity_loss leaves 0.003 m³/s (P2b accepts ≥ 0.5·q_min) for 200 s",
    lambda: p4(nom_ok, sig(level=2.5, outflow=piece(T, 0.02, (100, 300, 0.003)), eid="f"), fault("pump_capacity_loss", "pump.capacity", 100, 200, 100)),
    "interpretation", "P2b declares 0.003 acceptable service under this fault; P4 counts the same 200 s as lost service", {"value": 100.0}, "",
    "INCONSISTENCY between P2b's per-fault expectation and P4's loss definition (q < q_min): the same behaviour is 'acceptable' and 'lost' at once.", "intent-vs-spec")

# ===================================================================== P5
def p5(a, b):
    return P5(a, b, P)


add("P5-01", "P5", "plausible", "inputs close (|Δm| 0.1, |Δu| 0.001), outputs close (|Δlevel| 0.2)",
    lambda: p5(sig(level=2.0, methane=0.5, inflow=0.005, eid="a"), sig(level=2.2, methane=0.6, inflow=0.006, eid="b")),
    "satisfied", "", {"value": 0.3}, "max(−min(0.4, 0.004), 0.5 − 0.2) = 0.3", "agreement", "ok")
add("P5-02", "P5", "plausible", "inputs close, outputs diverge (|Δlevel| 0.9)",
    lambda: p5(sig(level=2.0, methane=0.5, inflow=0.005, eid="a"), sig(level=2.9, methane=0.6, inflow=0.006, eid="b")),
    "violated", "", {"value": -0.004}, "max(−0.004, −0.4) = −0.004", "Sign right, magnitude wrong: the violation of 0.4 m is reported as −0.004 because the antecedent's slack (0.004 m³/s of inflow similarity) bounds it. The implication semantics hides severity.", "intent-vs-spec")
add("P5-03", "P5", "plausible", "inputs differ (|Δm| 1.0), outputs similar",
    lambda: p5(sig(level=2.0, methane=0.2, eid="a"), sig(level=2.1, methane=1.2, eid="b")),
    "not exercised", "nothing can be concluded about stability", {"value": 0.5}, "max(0.5, 0.4) = 0.5", "Vacuous pass with a LARGE positive margin; flagged `vacuous`, but the margin itself looks like strong stability.", "vacuity")
add("P5-04", "P5", "plausible", "inputs differ and outputs diverge", lambda: p5(sig(level=2.0, methane=0.2, eid="a"), sig(level=2.9, methane=1.2, eid="b")),
    "not exercised", "", {"value": 0.5}, "max(0.5, −0.4)", "Same as P5-03: divergence under different inputs is invisible.", "vacuity")
add("P5-05", "P5", "plausible", "antecedent never holds (every sample differs by more than δ)", lambda: p5(sig(level=2.0, methane=0.0, eid="a"), sig(level=2.0, methane=0.9, eid="b")),
    "not exercised", "", {"value": 0.5}, "−ante = 0.4, cons = 0.5 → max = 0.5 (harness first stated 0.4: corrected)", "see P5-03", "vacuity")
add("P5-06", "P5", "plausible", "inputs identical for 90 % of the run, then one burst differs by 0.8 %; outputs diverge by 0.9 m during the similar part",
    lambda: p5(sig(level=piece(T, 2.0, (100, 300, 2.0)), methane=piece(T, 0.5, (540, T, 0.5)), eid="a"), sig(level=piece(T, 2.0, (100, 300, 2.9)), methane=piece(T, 0.5, (540, T, 1.3)), eid="b")),
    "violated", "the divergence happened while inputs were identical", {"value": 0.3}, "ante = min(0.5 − 0.8, 0.005) = −0.3 → −ante = 0.3; cons = −0.4; max = 0.3",
    "DEFECT: the whole-run G in the antecedent makes a late input difference excuse an earlier divergence. Instability during the matched period is unassessable.", "intent-vs-spec")
add("P5-07", "P5", "valid", "inputs exactly on the threshold (|Δm| = 0.5), outputs diverge (0.9 m)",
    lambda: p5(sig(level=2.0, methane=0.3, eid="a"), sig(level=2.9, methane=0.8, eid="b")),
    "violated", "at the boundary the inputs count as close ('≤ δ'), so divergence should be a violation", {"value": 0.0}, "ante = 0 → max(0, −0.4) = 0",
    "DEFECT (boundary): ρ = 0 reads as satisfied although outputs diverge by 0.4 m beyond δ_y; the implication's max turns the boundary antecedent into a pass.", "semantics-vs-monitor")
add("P5-08", "P5", "valid", "outputs exactly on the threshold (|Δlevel| = 0.5), inputs close",
    lambda: p5(sig(level=2.0, methane=0.5, eid="a"), sig(level=2.5, methane=0.6, eid="b")), "interpretation", "", {"value": 0.0}, "", "non-strict boundary, documented", "ok")
add("P5-09", "P5", "valid", "two identical traces", lambda: p5(sig(level=2.0, eid="a"), sig(level=2.0, eid="b")),
    "satisfied", "", {"value": 0.5}, "ante = min(0.5, 0.005) = 0.005 → −0.005; cons = 0.5", "agreement; maximal margin", "ok")
add("P5-10", "P5", "plausible", "traces differ only by the initial level (1.0 vs 1.6 m) with identical inputs and identical dynamics afterwards",
    lambda: p5(sig(level=piece(T, 2.0, (0, 100, np.linspace(1.0, 2.0, 100))), eid="a"), sig(level=piece(T, 2.0, (0, 100, np.linspace(1.6, 2.0, 100))), eid="b")),
    "interpretation", "the initial level is an input of the execution (drawn per realisation) but is not in the antecedent",
    {"value": -0.005}, "cons = 0.5 − 0.6 = −0.1; −ante = −0.005; max = −0.005",
    "DEFECT/AMBIGUITY: a stable design is reported unstable because the antecedent omits the initial condition; and the magnitude is again bounded by the antecedent slack.", "intent-vs-spec")

# ===================================================================== campaign-level aggregation
add("CAMP-01", "qualify", "valid", "campaign aggregation: P1 undefined on realisation 1, P1 = +0.1 on realisation 2",
    lambda: {"value": _min_margin([{"margin": None}, {"margin": 0.1}])},
    "violated", "an undefined P1 on one realisation means the campaign has not established P1; the register: undefined is never satisfied",
    {"value": 0.1}, "_min_margin drops None", "DEFECT (aggregation): q1 = min over DEFINED margins only, so a design with an undefined P1b on one realisation can qualify.", "semantics-vs-monitor")
add("CAMP-02", "qualify", "valid", "campaign aggregation: all realisations undefined",
    lambda: {"value": _min_margin([{"margin": None}, {"margin": None}])}, "not exercised", "", "undefined", "", "agreement: cannot qualify", "ok")
add("CAMP-03", "P1", "valid", "composition: P1a = 0.0 (equality, hard) and P1b = +0.015",
    lambda: P1(sig(level=dem, methane=piece(T, 0.5, (300, 301, 1.0)), outflow=piece(T, 0.0, (130, 400, 0.02)), energized=True, operating=True), P),
    "violated", "", {"value": 0.0, "satisfied": False, "hard": True}, "normalised min(0/1, 0.015/0.005) = 0; satisfied = not hard = False", "agreement: the Boolean veto governs; the margin 0 would read as satisfied without it", "ok")
add("CAMP-04", "P1", "valid", "composition: P1a = −0.3 (serious) and P1b = −0.005 (late service): which is 'binding'?",
    lambda: P1(sig(level=dem, methane=piece(T, 0.5, (300, 400, 1.3)), outflow=piece(T, 0.0, (190, 400, 0.02)), energized=True, operating=True), P),
    "violated", "", {"value": -1.0, "hard": True}, "normalised: P1a −0.3/1.0 = −0.3, P1b −0.005/0.005 = −1.0 → min −1.0, binding P1b",
    "The scalar P1 margin (−1.0, 'P1b binding') hides a safety violation of 0.3 % behind a late-service normalisation; the hard flag carries it. Any learner reading only the margin sees a service problem.", "intent-vs-spec")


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
        return "undefined"
    if isinstance(v, float):
        return f"{v:+.4g}"
    return str(v)


def render(results: List[Dict[str, Any]]) -> str:
    lines = []
    for prop in ("P1a", "P1b", "P2a", "P2b", "P2c", "P3", "P4", "P5", "qualify", "P1"):
        rs = [r for r in results if r["property"] == prop]
        if not rs:
            continue
        lines += [f"### {prop}", "", "| Scenario | Engineering expectation | Formal result | Monitor result | Diagnosis |", "|---|---|---|---|---|"]
        for r in rs:
            o = r["observed"]
            mon = (r["error"] or f"value {fmt(o.get('value'))}; satisfied {o.get('satisfied')}"
                   + (f"; hard {o.get('hard')}" if o.get("hard") is not None else "")
                   + (f"; vacuous" if o.get("vacuous") else "") + (f"; undefined: {o.get('undefined')}" if o.get("undefined") else "")
                   + ("; " + ", ".join(f"{k} {fmt(v)}" for k, v in o.get("detail", {}).items()) if o.get("detail") else ""))
            formal = r["formal"] if not isinstance(r["formal"], dict) else ", ".join(f"{k} {v}" for k, v in r["formal"].items())
            flag = "" if r["formal_agrees"] in (True, None) else " **(formal ≠ monitor)**"
            lines.append(f"| **{r['id']}** ({r['kind']}): {r['description']} | {r['engineering']}{(': ' + r['engineering_note']) if r['engineering_note'] else ''} | "
                         f"{formal}{(' — ' + r['formal_note']) if r['formal_note'] else ''} | {mon}{flag} | [{r['diagnosis_class']}] {r['diagnosis']} |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="test_runs/requirements_verification")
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
