"""Operating scenarios and fault scenarios.

An evaluation is parameterised by (design, operating scenario, fault scenario,
environmental realisation). Operating scenarios set the environment's demand
(water inflow) and methane conditions. Fault scenarios say where, what, when
and how long, in FIBlock's terms: an *injection point*, a *fault type* with its
*fault value*, a *fault event* (when it activates: here deterministic, at the
onset) and a *fault effect* (how long it lasts: here a constant time). Only
fault types the simulator genuinely supports through its injection points are
offered.

Each fault scenario also carries the *service expectation* P2b holds the design
to while the fault is active. It is fixed here, by the fault type, independent
of the candidate design: whether continued dewatering is expected at all, what
fraction of the minimum removal rate is still required, and how long a service
interruption may last. The values are PROVISIONAL.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from fiblock import Bias, Campaign, ConstantTime, Delay, Deterministic, FaultInjector, Gain, PacketLoss, StuckAt


@dataclass(frozen=True)
class OperatingScenario:
    name: str
    inflow_mean: float            # m^3/s
    inflow_std: float             # m^3/s
    methane_burst_rate: float     # bursts per second
    horizon: float                # s
    description: str = ""


# Demand levels around the existing RiskCPS value (0.005 m^3/s); the standard pump
# moves 0.02 m^3/s, so "high" is still within the admissible envelope.
OPERATING_SCENARIOS: Dict[str, OperatingScenario] = {
    "nominal": OperatingScenario("nominal", 0.005, 0.002, 1.0 / 2400.0, 7200.0, "existing RiskCPS parameters"),
    "low_demand": OperatingScenario("low_demand", 0.003, 0.0015, 1.0 / 2400.0, 7200.0, "lower water inflow"),
    "high_demand": OperatingScenario("high_demand", 0.010, 0.003, 1.0 / 2400.0, 7200.0, "double water inflow"),
    "high_methane": OperatingScenario("high_methane", 0.005, 0.002, 1.0 / 900.0, 7200.0, "frequent methane bursts"),
}


@dataclass(frozen=True)
class ServiceExpectation:
    """P2b's obligation while a fault is active (PROVISIONAL values, set per fault type).

    ``recovery_allowance``: seconds after the fault ends during which no response
    obligation applies (the standard obligation, with its own deadline τ, resumes
    afterwards). ``None`` = no allowance beyond τ. The former implicit 600 s grace
    period was never approved; it is reported as an alternative verdict, not
    applied (DECISION NEEDED). ``accumulation_bound_applies``: whether the water
    accumulation bound holds while the fault is active (DECISION NEEDED per fault
    category; default: it does, flooding is physical harm whatever its cause)."""
    expected: bool                   # continued dewatering expected; False = a fail-safe shutdown is acceptable
    min_rate_fraction: float = 1.0   # fraction of the requirement's q_min still required
    interruption_bound: float = 60.0  # s: response bound replacing τ while the fault is active
    recovery_allowance: Optional[float] = None   # s after the fault end without response obligation (None = none)
    accumulation_bound_applies: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {"expected": self.expected, "min_rate_fraction": self.min_rate_fraction,
                "interruption_bound": self.interruption_bound, "recovery_allowance": self.recovery_allowance,
                "accumulation_bound_applies": self.accumulation_bound_applies, "provisional": True}


@dataclass(frozen=True)
class FaultScenario:
    fault_id: str
    point: str                    # injection point (a graph location)
    fault_type: str               # key of FAULT_CATALOGUE
    onset: float                  # s: the fault event (Deterministic)
    duration: float               # s: the fault effect (ConstantTime)
    fault_value: Optional[float] = None   # the fault type's value; None = the catalogue default
    service: ServiceExpectation = ServiceExpectation(True)
    recovery_window: float = 600.0  # s after the fault ends: the P2c observation window and P4's "window" interval rule
                                    # (not a P2b grace period; see ServiceExpectation.recovery_allowance)

    @property
    def end(self) -> float:
        return self.onset + self.duration

    @property
    def effective_value(self) -> float:
        return self.fault_value if self.fault_value is not None else FAULT_CATALOGUE[self.fault_type]["default_value"]

    def to_dict(self) -> Dict[str, Any]:
        return {"fault_id": self.fault_id, "injection_point": self.point, "fault_type": self.fault_type,
                "fault_value": self.effective_value,
                "fault_event": {"kind": "Deterministic", "time": self.onset},
                "fault_effect": {"kind": "ConstantTime", "duration": self.duration},
                "onset": self.onset, "end": self.end, "service": self.service.to_dict(),
                "recovery_window": self.recovery_window}

    def campaign(self, seed: int) -> Campaign:
        spec = FAULT_CATALOGUE[self.fault_type]
        fault = spec["make"](self.effective_value)
        injector = FaultInjector(fault, Deterministic(self.onset), ConstantTime(self.duration), name=self.fault_id)
        return Campaign({self.point: injector}, seed=seed)


# What each fault type does, which kind of location it applies to, and what service
# is expected of the design while it is active (PROVISIONAL expectations).
FAULT_CATALOGUE: Dict[str, Dict[str, Any]] = {
    "sensor_bias":    {"applies_to": "sensor", "default_value": -0.3, "service": ServiceExpectation(True, 1.0, 60.0),
                       "make": lambda v: Bias(v), "description": "reading offset by the fault value (units of the quantity)"},
    "sensor_dropout": {"applies_to": "sensor", "default_value": 1.0, "service": ServiceExpectation(False),
                       "make": lambda v: PacketLoss(v), "description": "readings lost with probability = fault value; receiver keeps the last value"},
    "sensor_delay":   {"applies_to": "sensor", "default_value": 60.0, "service": ServiceExpectation(True, 1.0, 120.0),
                       "make": lambda v: Delay(v, gap="hold"), "description": "readings arrive fault-value seconds late"},
    "link_loss":      {"applies_to": "link", "default_value": 1.0, "service": ServiceExpectation(False),
                       "make": lambda v: PacketLoss(v), "description": "messages lost with probability = fault value"},
    "link_delay":     {"applies_to": "link", "default_value": 60.0, "service": ServiceExpectation(True, 1.0, 120.0),
                       "make": lambda v: Delay(v, gap="missing"), "description": "messages delivered fault-value seconds late"},
    "pump_capacity_loss": {"applies_to": "actuator", "default_value": 0.5, "service": ServiceExpectation(True, 0.5, 60.0),
                       "make": lambda v: Gain(1.0 - v), "description": "pump delivers (1 − fault value) of its capacity"},
    "pump_seized":    {"applies_to": "actuator", "default_value": 1.0, "service": ServiceExpectation(False),
                       "make": lambda v: Gain(0.0), "description": "pump delivers nothing"},
    "command_stuck_off": {"applies_to": "control", "default_value": 0.0, "service": ServiceExpectation(False),
                       "make": lambda v: PacketLoss(1.0, substitute=0), "description": "command word forced to OFF"},
    "command_stuck_on": {"applies_to": "control", "default_value": 1.0, "service": ServiceExpectation(True, 1.0, 60.0),
                       "make": lambda v: StuckAt(1), "description": "command word forced to ON (protection must come from elsewhere)"},
}

_KIND_OF_POINT = {"reading": "sensor", "link": "link", "capacity": "actuator", "command": "control"}


def point_kind(point: str) -> str:
    if point.startswith("link."):
        return "link"
    return _KIND_OF_POINT[point.rsplit(".", 1)[-1]]


def fault_scenario(point: str, fault_type: str, onset: float, duration: float, fault_value: Optional[float] = None,
                   fault_id: Optional[str] = None, service: Optional[ServiceExpectation] = None,
                   recovery_window: float = 600.0) -> FaultScenario:
    spec = FAULT_CATALOGUE[fault_type]
    if spec["applies_to"] != point_kind(point):
        raise ValueError(f"{fault_type} does not apply to {point}")
    fid = fault_id or f"{fault_type}@{point}@{onset:g}+{duration:g}"
    return FaultScenario(fid, point, fault_type, float(onset), float(duration), fault_value,
                         service if service is not None else spec["service"], recovery_window)
