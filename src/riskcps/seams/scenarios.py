"""Operating scenarios and fault scenarios.

An evaluation is parameterised by (design, operating scenario, fault scenario,
seed). Operating scenarios set the environment's demand (water inflow) and
methane conditions. Fault scenarios say where, what, when and how long, and are
turned into FIBlock injectors on the design's injection points. Only fault
types the simulator genuinely supports through its injection points are
offered.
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
class FaultScenario:
    fault_id: str
    point: str                    # injection point (a graph location)
    fault_type: str               # key of FAULT_CATALOGUE
    onset: float                  # s
    duration: float               # s
    severity: Optional[float] = None
    service_expected: bool = True  # continued pumping expected during the fault, or fail-safe shutdown acceptable
    recovery_window: float = 600.0  # s after the fault ends in which consequences are still attributed to it

    @property
    def end(self) -> float:
        return self.onset + self.duration

    def to_dict(self) -> Dict[str, Any]:
        return {"fault_id": self.fault_id, "point": self.point, "fault_type": self.fault_type, "onset": self.onset,
                "duration": self.duration, "severity": self.severity, "service_expected": self.service_expected,
                "recovery_window": self.recovery_window}

    def campaign(self, seed: int) -> Campaign:
        spec = FAULT_CATALOGUE[self.fault_type]
        fault = spec["make"](self.severity if self.severity is not None else spec["default_severity"])
        injector = FaultInjector(fault, Deterministic(self.onset), ConstantTime(self.duration), name=self.fault_id)
        return Campaign({self.point: injector}, seed=seed)


# What each fault type does, which kind of location it applies to, and whether
# continued service is physically expected while it is active.
FAULT_CATALOGUE: Dict[str, Dict[str, Any]] = {
    "sensor_bias":    {"applies_to": "sensor", "default_severity": -0.3, "service_expected": True,
                       "make": lambda s: Bias(s), "description": "reading offset by severity (units of the quantity)"},
    "sensor_dropout": {"applies_to": "sensor", "default_severity": 1.0, "service_expected": False,
                       "make": lambda s: PacketLoss(s), "description": "readings lost with probability severity; receiver keeps the last value"},
    "sensor_delay":   {"applies_to": "sensor", "default_severity": 60.0, "service_expected": True,
                       "make": lambda s: Delay(s, gap="hold"), "description": "readings arrive severity seconds late"},
    "link_loss":      {"applies_to": "link", "default_severity": 1.0, "service_expected": False,
                       "make": lambda s: PacketLoss(s), "description": "messages lost with probability severity"},
    "link_delay":     {"applies_to": "link", "default_severity": 60.0, "service_expected": True,
                       "make": lambda s: Delay(s, gap="missing"), "description": "messages delivered severity seconds late"},
    "pump_capacity_loss": {"applies_to": "actuator", "default_severity": 0.5, "service_expected": True,
                       "make": lambda s: Gain(1.0 - s), "description": "pump delivers (1 - severity) of its capacity"},
    "pump_seized":    {"applies_to": "actuator", "default_severity": 1.0, "service_expected": False,
                       "make": lambda s: Gain(0.0), "description": "pump delivers nothing"},
    "command_stuck_off": {"applies_to": "control", "default_severity": 0.0, "service_expected": False,
                       "make": lambda s: PacketLoss(1.0, substitute=0), "description": "command word forced to OFF"},
    "command_stuck_on": {"applies_to": "control", "default_severity": 1.0, "service_expected": True,
                       "make": lambda s: StuckAt(1), "description": "command word forced to ON (protection must come from elsewhere)"},
}

_KIND_OF_POINT = {"reading": "sensor", "link": "link", "capacity": "actuator", "command": "control"}


def point_kind(point: str) -> str:
    if point.startswith("link."):
        return "link"
    return _KIND_OF_POINT[point.rsplit(".", 1)[-1]]


def fault_scenario(point: str, fault_type: str, onset: float, duration: float, severity: Optional[float] = None,
                   fault_id: Optional[str] = None, **kw) -> FaultScenario:
    spec = FAULT_CATALOGUE[fault_type]
    if spec["applies_to"] != point_kind(point):
        raise ValueError(f"{fault_type} does not apply to {point}")
    fid = fault_id or f"{fault_type}@{point}@{onset:g}+{duration:g}"
    return FaultScenario(fid, point, fault_type, float(onset), float(duration), severity,
                         kw.pop("service_expected", spec["service_expected"]), **kw)
