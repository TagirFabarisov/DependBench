"""RiskCPS: a configurable, executable mine-pump cyber-physical system for dependability research.

    import riskcps as rc
    result = rc.simulate(seed=1)                       # default architecture, nominal conditions
    result.metrics["water_removed_m3"]

A water sump, a methane-bearing ventilated atmosphere, sensors, communication links, a supervisory
controller, an optional independent methane interlock, a pump with distinct electrical and hydraulic
behaviour, and a ventilation component, on one deterministic clock, with fault injection through
FIBlock-Python at typed injection points.

RiskCPS provides a configurable executable benchmark and finite simulation evidence. It does not
establish certification, regulatory compliance, or universal dependability guarantees. All physical
parameters are illustrative.

Optional parts, never imported by the core: ``riskcps.requirements`` (property monitors),
``riskcps.studies`` (study-specific campaigns and rewards), ``riskcps.adapters`` (plain-data and
Gymnasium front ends), ``riskcps.viewer`` / ``riskcps.viewer_app``.
"""
from .version import __version__
from .errors import (CampaignReuseError, IncompatibleResultSchema, InvalidArchitecture, InvalidConditions,
                     InvalidFaultConfiguration, MissingOptionalDependency, RiskCPSError, SignalNotRecorded, SimulationError,
                     UnavailableInjectionPoint, UnknownInjectionPoint, UnknownSignal, UnsupportedFaultAtPoint)
from .profiles import DEFAULT_PROFILE, LEGACY_PROFILE, PROFILES, SCENARIOS, ModelProfile, get_profile, parameter_table
from .architecture import Architecture, design_space, random_architecture
from .conditions import Conditions, Exogenous, ReleaseEvent, generate_exogenous
from .faults import FaultActivation, FaultResults, PointInfo
from .recording import SignalInfo
from .result import Event, Result
from .api import Experiment, graph, injection_points, signal_registry, simulate, simulate_many, simulate_pair

__all__ = [
    "__version__",
    "simulate", "simulate_pair", "simulate_many", "Experiment",
    "Architecture", "Conditions", "design_space", "random_architecture", "injection_points", "signal_registry", "graph",
    "Result", "Event", "FaultResults", "FaultActivation", "PointInfo", "SignalInfo", "ReleaseEvent", "Exogenous",
    "generate_exogenous", "ModelProfile", "PROFILES", "SCENARIOS", "DEFAULT_PROFILE", "LEGACY_PROFILE", "get_profile",
    "parameter_table",
    "RiskCPSError", "InvalidArchitecture", "InvalidConditions", "InvalidFaultConfiguration", "UnknownSignal",
    "SignalNotRecorded", "UnknownInjectionPoint", "UnavailableInjectionPoint", "UnsupportedFaultAtPoint",
    "IncompatibleResultSchema", "CampaignReuseError", "MissingOptionalDependency", "SimulationError",
]


def __getattr__(name):          # the pre-consolidation entry points, loaded only when asked for
    if name in ("StationConfig", "run_station", "build_station"):
        from . import station
        return getattr(station, name)
    raise AttributeError(f"module 'riskcps' has no attribute {name!r}")
