"""DependBench: a configurable, executable mine-pump cyber-physical system with native FIBlock-Python fault injection.

    import dependbench as dbench
    result = dbench.simulate(seed=1)                       # default architecture, nominal conditions
    result.metrics["water_removed_m3"]

A water sump, a methane-bearing ventilated atmosphere, sensors, communication links, a supervisory
controller, an optional independent methane interlock, a pump with distinct electrical and hydraulic
behaviour, and a ventilation component, on one deterministic clock, with fault injection through
FIBlock-Python at typed injection points.

DependBench runs the system and reports what happened: signals, events, fault evidence, physical metrics and
provenance. It prescribes no requirement, no objective and no verdict; those belong to whoever uses the
results. It provides finite simulation evidence and does not establish certification, regulatory
compliance, or universal dependability guarantees. All physical parameters are illustrative.

Layout: ``components`` (the plant and the cyber side), ``architecture`` / ``conditions`` / ``profiles`` (what
is built and under which conditions), ``build`` and ``api`` (execution), ``faults`` (the connection to
FIBlock), ``recording`` and ``result`` (signals, events, metrics, results), ``adapters`` (optional, generic:
plain-data and Gymnasium front ends; never imported by the rest).
"""
from .version import __version__
from .errors import (CampaignReuseError, IncompatibleResultSchema, InvalidArchitecture, InvalidConditions,
                     InvalidControllerLogic, InvalidFaultConfiguration, MissingOptionalDependency, DependBenchError, SignalNotRecorded, SimulationError,
                     UnavailableInjectionPoint, UnknownInjectionPoint, UnknownSignal, UnsupportedFaultAtPoint)
from .profiles import DEFAULT_PROFILE, PROFILES, SCENARIOS, ModelProfile, get_profile, parameter_table
from .architecture import Architecture, design_space, random_architecture
from .conditions import Conditions, Exogenous, ReleaseEvent, generate_exogenous
from .faults import FaultActivation, FaultResults, PointInfo
from .recording import SignalInfo
from .result import Event, Result
from .names import COMPONENT_NODES, node_of
from .control import ControllerContext, ControllerLogic, ControllerObservation
from .api import Experiment, graph, injection_points, signal_registry, simulate, simulate_many, simulate_pair
from .export import (aligned, align_signal, events_table, fault_table, metrics_table, step_grid, to_frame, to_networkx,
                     write_csv)
from .compare import Comparison, SignalDifference, compare
from .sweep import Case, Sweep, architecture_grid, run_sweep

__all__ = [
    "__version__",
    "simulate", "simulate_pair", "simulate_many", "Experiment",
    "Architecture", "Conditions", "design_space", "random_architecture", "injection_points", "signal_registry", "graph",
    "Result", "Event", "FaultResults", "FaultActivation", "PointInfo", "SignalInfo", "ReleaseEvent", "Exogenous",
    "generate_exogenous", "ModelProfile", "PROFILES", "SCENARIOS", "DEFAULT_PROFILE", "get_profile", "parameter_table",
    "DependBenchError", "InvalidArchitecture", "InvalidConditions", "InvalidFaultConfiguration", "UnknownSignal",
    "SignalNotRecorded", "UnknownInjectionPoint", "UnavailableInjectionPoint", "UnsupportedFaultAtPoint",
    "IncompatibleResultSchema", "CampaignReuseError", "MissingOptionalDependency", "SimulationError", "InvalidControllerLogic",
    "COMPONENT_NODES", "node_of", "ControllerLogic", "ControllerObservation", "ControllerContext",
    "aligned", "align_signal", "step_grid", "metrics_table", "fault_table", "events_table", "write_csv", "to_frame", "to_networkx",
    "compare", "Comparison", "SignalDifference", "run_sweep", "architecture_grid", "Sweep", "Case",
]
