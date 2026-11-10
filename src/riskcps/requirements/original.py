"""The original five property monitors, kept as an optional, versioned example (``original-2026-09``).

They read a record-list trace (:func:`riskcps.compat.legacy_trace` produces one from a result). Since
10 November 2026 the pump's state they judge is the motor's actual electrical state (``energized``),
not the command it received: a command is not power (audit finding D1).

Property evaluation over the trace: did the system behave as required?

Properties are evaluated after the run, on the recorded true physical state
and the recorded pump state, at the resolution of the physics step. Each
verdict says whether the property held, when it was first violated, for how
long in total, and how close the system came (a margin), so that satisfied
runs are not all alike.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..core import Trace


@dataclass
class Verdict:
    property: str
    satisfied: bool
    first_violation: Optional[float] = None
    violation_duration: float = 0.0
    margin: Optional[float] = None
    detail: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self):
        return {"property": self.property, "satisfied": self.satisfied, "first_violation": self.first_violation,
                "violation_duration": self.violation_duration, "margin": self.margin, "detail": self.detail}

    def __str__(self):
        state = "satisfied" if self.satisfied else f"VIOLATED from t={self.first_violation:g} for {self.violation_duration:g} s"
        margin = "" if self.margin is None else f", margin {self.margin:+.3f}"
        return f"{self.property}: {state}{margin}"


def _step_function(series: List[Tuple[float, Any]], times: List[float], initial) -> List[Any]:
    """Value of a piecewise-constant series at each of ``times``."""
    out, i, current = [], 0, initial
    for t in times:
        while i < len(series) and series[i][0] <= t:
            current = series[i][1]
            i += 1
        out.append(current)
    return out


ORIGINAL_VERSION = "original-2026-11-10"      # 2026-09 monitors with the pump state corrected to `energized`
PUMP_STATE = "energized"                      # the trace variable read as "the pump runs": the motor's electrical state


class Property:
    name = "property"

    def evaluate(self, trace: Trace) -> Verdict:  # pragma: no cover - abstract
        raise NotImplementedError


class MethaneSafety(Property):
    """The pump must never run while the true methane concentration exceeds ``critical``."""

    def __init__(self, critical: float, pump: str = "pump", zone: str = "methane", state: str = PUMP_STATE):
        self.name = "methane_safety"
        self.critical, self.pump, self.zone, self.state = critical, pump, zone, state

    def evaluate(self, trace: Trace) -> Verdict:
        m = trace.series(self.zone, "concentration")
        if not m:
            return Verdict(self.name, True, detail={"note": "no methane samples"})
        times = [t for t, _ in m]
        on = _step_function(trace.series(self.pump, self.state), times, False)
        dt = (times[-1] - times[0]) / max(1, len(times) - 1)
        violations = [t for (t, c), o in zip(m, on) if o and c > self.critical]
        exposed = [self.critical - c for (t, c), o in zip(m, on) if o]
        margin = min(exposed) if exposed else None
        return Verdict(self.name, not violations, violations[0] if violations else None, len(violations) * dt, margin,
                       {"critical": self.critical, "pump_on_samples": len(exposed)})


class FloodProtection(Property):
    """The true water level must never exceed ``max_level``."""

    def __init__(self, max_level: float, sump: str = "sump"):
        self.name = "flood_protection"
        self.max_level, self.sump = max_level, sump

    def evaluate(self, trace: Trace) -> Verdict:
        h = trace.series(self.sump, "level")
        if not h:
            return Verdict(self.name, True, detail={"note": "no level samples"})
        times = [t for t, _ in h]
        dt = (times[-1] - times[0]) / max(1, len(times) - 1)
        violations = [t for t, v in h if v > self.max_level]
        peak = max(v for _, v in h)
        return Verdict(self.name, not violations, violations[0] if violations else None, len(violations) * dt,
                       self.max_level - peak, {"max_level": self.max_level, "peak_level": peak})


class PumpReactivity(Property):
    """When the water is high and the methane safe, the pump must be running within ``deadline`` seconds."""

    def __init__(self, water_high: float, methane_safe: float, deadline: float,
                 sump: str = "sump", zone: str = "methane", pump: str = "pump", state: str = PUMP_STATE):
        self.name = "pump_reactivity"
        self.water_high, self.methane_safe, self.deadline = water_high, methane_safe, deadline
        self.sump, self.zone, self.pump, self.state = sump, zone, pump, state

    def evaluate(self, trace: Trace) -> Verdict:
        h = trace.series(self.sump, "level")
        if not h:
            return Verdict(self.name, True, detail={"note": "no level samples"})
        times = [t for t, _ in h]
        m = _step_function(trace.series(self.zone, "concentration"), times, 0.0)
        on = _step_function(trace.series(self.pump, self.state), times, False)
        demand = [lv >= self.water_high and mv <= self.methane_safe for (_, lv), mv in zip(h, m)]
        instances, violated, unresolved, delays = 0, [], 0, []
        i = 0
        while i < len(times):
            if demand[i] and not on[i] and (i == 0 or not demand[i - 1]):
                instances += 1
                onset = times[i]
                j = i
                while j < len(times) and demand[j] and not on[j]:
                    j += 1
                if j >= len(times):
                    unresolved += 1
                elif on[j]:
                    delay = times[j] - onset
                    delays.append(delay)
                    if delay > self.deadline:
                        violated.append(onset)
                i = j + 1
            else:
                i += 1
        worst = max(delays) if delays else None
        margin = None if worst is None else self.deadline - worst
        return Verdict(self.name, not violated, violated[0] if violated else None, 0.0, margin,
                       {"deadline": self.deadline, "instances": instances, "violated": len(violated),
                        "unresolved_at_end": unresolved, "worst_delay": worst})


class FailSafeShutdown(Property):
    """Once the water is low or the methane unsafe while the pump runs, the pump must be off within ``deadline`` seconds."""

    def __init__(self, water_low: float, methane_unsafe: float, deadline: float,
                 sump: str = "sump", zone: str = "methane", pump: str = "pump", state: str = PUMP_STATE):
        self.name = "fail_safe_shutdown"
        self.water_low, self.methane_unsafe, self.deadline = water_low, methane_unsafe, deadline
        self.sump, self.zone, self.pump, self.state = sump, zone, pump, state

    def evaluate(self, trace: Trace) -> Verdict:
        h = trace.series(self.sump, "level")
        if not h:
            return Verdict(self.name, True, detail={"note": "no level samples"})
        times = [t for t, _ in h]
        m = _step_function(trace.series(self.zone, "concentration"), times, 0.0)
        on = _step_function(trace.series(self.pump, self.state), times, False)
        unsafe = [lv < self.water_low or mv > self.methane_unsafe for (_, lv), mv in zip(h, m)]
        instances, violated, unresolved, delays = 0, [], 0, []
        i = 0
        while i < len(times):
            if unsafe[i] and on[i] and (i == 0 or not (unsafe[i - 1] and on[i - 1])):
                instances += 1
                onset = times[i]
                j = i
                while j < len(times) and unsafe[j] and on[j]:
                    j += 1
                if j >= len(times):
                    unresolved += 1
                elif not on[j]:
                    delay = times[j] - onset
                    delays.append(delay)
                    if delay > self.deadline:
                        violated.append(onset)
                i = j + 1
            else:
                i += 1
        worst = max(delays) if delays else None
        margin = None if worst is None else self.deadline - worst
        return Verdict(self.name, not violated, violated[0] if violated else None, 0.0, margin,
                       {"deadline": self.deadline, "instances": instances, "violated": len(violated),
                        "unresolved_at_end": unresolved, "worst_delay": worst})


class NonStuck(Property):
    """The controller must never raise its stuck flag."""

    def __init__(self, controller: str = "controller"):
        self.name = "non_stuck"
        self.controller = controller

    def evaluate(self, trace: Trace) -> Verdict:
        flags = trace.series(self.controller, "stuck")
        if not flags:
            return Verdict(self.name, True, detail={"note": "no stuck samples"})
        raised = [t for t, v in flags if v]
        states = trace.series(self.controller, "state")
        longest, current, start = 0.0, None, None
        for t, st in states:
            if st != current:
                current, start = st, t
            longest = max(longest, t - start)
        period = (flags[-1][0] - flags[0][0]) / max(1, len(flags) - 1)
        return Verdict(self.name, not raised, raised[0] if raised else None, len(raised) * period, None,
                       {"longest_stay_in_one_state": longest})


def evaluate(trace: Trace, properties: List[Property]) -> List[Verdict]:
    return [p.evaluate(trace) for p in properties]
