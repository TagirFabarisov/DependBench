"""RiskCPS: a risk-aware cyber-physical system model, first slice.

A single methane-sensitive pump station with four domains (physical, sensing,
control, actuation) joined by communication links, on one discrete-event
clock, with generic injection hooks for a fault injector and a runtime trace
that carries fault tags along the propagation chain.
"""
__version__ = "0.1.0"

from .core import MISSING, Component, ComponentType, Message, Simulation, Trace, TraceRecord
from .physics import MethaneZone, MethaneZoneType, Sump, SumpType
from .sensing import Sensor, SensorType
from .communication import DirectLink, DirectLinkType, Link
from .control import (METHANE_HIGH_STOPPED, OFF, ON, READY, RUNNING, STOPPED, WATER_LOW_STOPPED, PumpController,
                      PumpControllerType)
from .actuation import Pump, PumpType
from .properties import (FailSafeShutdown, FloodProtection, MethaneSafety, NonStuck, Property, PumpReactivity, Verdict,
                         evaluate)
from .station import StationConfig, build_station, run_station

__all__ = ["__version__", "MISSING", "Component", "ComponentType", "Message", "Simulation", "Trace", "TraceRecord",
           "MethaneZone", "MethaneZoneType", "Sump", "SumpType", "Sensor", "SensorType", "DirectLink", "DirectLinkType",
           "Link", "PumpController", "PumpControllerType", "Pump", "PumpType", "FloodProtection", "MethaneSafety",
           "FailSafeShutdown", "NonStuck", "Property", "PumpReactivity", "Verdict", "evaluate", "StationConfig",
           "build_station", "run_station", "ON", "OFF", "STOPPED", "READY", "RUNNING", "WATER_LOW_STOPPED",
           "METHANE_HIGH_STOPPED"]
