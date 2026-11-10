"""Operating scenarios and fault scenarios.

An evaluation is parameterised by (design, operating scenario, fault scenario,
environmental realisation). Operating scenarios set the environment's demand
(water inflow) and methane conditions. Fault scenarios say where, what, when
and how long, in FIBlock's terms: an *injection point*, a *fault type* with its
*fault value*, a *fault event* (when it activates: here deterministic, at the
onset) and a *fault effect* (how long it lasts: here a constant time). Only
fault types the simulator genuinely supports through its injection points are
offered.

Each fault scenario still carries a *service expectation* record from the first
edition of the requirements. Since 16 October 2026 (D17/D18) it is historical
metadata only: P2b holds every fault-injection execution to exactly the P1b
obligations, whatever the fault type.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from fiblock import Bias, Campaign, ConstantTime, Delay, Deterministic, FaultInjector, Gain, PacketLoss, StuckAt

from ...compat import canonical_point
from ...conditions import Conditions
from ...profiles import LEGACY_PROFILE, SCENARIOS


@dataclass(frozen=True)
class OperatingScenario:
    name: str
    inflow_mean: float            # m^3/s
    inflow_std: float             # m^3/s
    methane_burst_rate: float     # bursts per second
    horizon: float                # s
    description: str = ""

    def to_conditions(self, profile: str = LEGACY_PROFILE, horizon: Optional[float] = None) -> Conditions:
        known = SCENARIOS.get(self.name)
        same = known is not None and (known["inflow_mean_m3_s"], known["inflow_std_m3_s"], known["methane_release_rate_per_s"]) == (
            self.inflow_mean, self.inflow_std, self.methane_burst_rate)
        return Conditions(profile=profile, scenario=self.name if same else "nominal",
                          horizon_s=self.horizon if horizon is None else horizon,
                          inflow_mean_m3_s=None if same else self.inflow_mean, inflow_std_m3_s=None if same else self.inflow_std,
                          methane_release_rate_per_s=None if same else self.methane_burst_rate)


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
    """HISTORICAL METADATA, NOT EFFECTIVE (D17/D18, 16 Oct 2026). Until 15 October
    these fields relaxed P2b per fault type (service not expected, reduced rate,
    longer interruption bound, recovery allowance, suspended accumulation bound).
    Fault identity no longer changes the mandatory service obligations: P2b
    evaluates exactly P1b. The fields are kept so that earlier records and the
    catalogue remain readable; no monitor reads them."""
    expected: bool
    min_rate_fraction: float = 1.0
    interruption_bound: float = 60.0
    recovery_allowance: Optional[float] = None
    accumulation_bound_applies: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {"expected": self.expected, "min_rate_fraction": self.min_rate_fraction,
                "interruption_bound": self.interruption_bound, "recovery_allowance": self.recovery_allowance,
                "accumulation_bound_applies": self.accumulation_bound_applies, "provisional": True,
                "effective_in_qualification": False}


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

    def injector(self) -> FaultInjector:
        fault = FAULT_CATALOGUE[self.fault_type]["make"](self.effective_value)
        return FaultInjector(fault, Deterministic(self.onset), ConstantTime(self.duration), name=self.fault_id)

    def faults(self) -> Dict[str, FaultInjector]:
        """The fault configuration for :func:`riskcps.simulate`: the injector at the point's current name."""
        return {canonical_point(self.point): self.injector()}

    def campaign(self, seed: int) -> Campaign:
        return Campaign({self.point: self.injector()}, seed=seed)


# What each fault type does and which kind of location it applies to. The `service`
# entries are the first edition's expectations, kept as inert metadata (not read by any monitor).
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
