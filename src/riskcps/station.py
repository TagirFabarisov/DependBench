"""The single pump station: the smallest system with all four domains.

    sump ─────► water sensor ──link──►╮
                                      controller ──link──► pump ──► sump
    methane ──► methane sensor ─link──►╯

Physical state (sump, methane zone) is sampled by sensors, sent over links to
the supervisory controller, whose command travels over a link to the pump,
whose outflow acts back on the sump. Every arrow is an injection point.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .actuation import Pump, PumpType
from .communication import DirectLink, DirectLinkType
from .control import PumpController, PumpControllerType
from .core import Simulation, Trace
from .physics import MethaneZone, MethaneZoneType, Sump, SumpType
from .properties import (FailSafeShutdown, FloodProtection, MethaneSafety, NonStuck, Property, PumpReactivity, Verdict,
                         evaluate)
from .sensing import Sensor, SensorType


@dataclass
class StationConfig:
    dt: float = 1.0                                   # physics step, s
    sump: SumpType = field(default_factory=SumpType)
    methane: MethaneZoneType = field(default_factory=MethaneZoneType)
    water_sensor: SensorType = field(default_factory=SensorType)
    methane_sensor: SensorType = field(default_factory=SensorType)
    controller: PumpControllerType = field(default_factory=PumpControllerType)
    pump: PumpType = field(default_factory=PumpType)
    link: DirectLinkType = field(default_factory=DirectLinkType)
    # requirements the run is judged against (properties), separate from the controller's own thresholds
    flood_level: float = 3.0            # m
    methane_critical: float = 1.0       # %
    reactivity_deadline: float = 60.0   # s, pump running after water high and methane safe
    shutdown_deadline: float = 30.0     # s, pump off after water low or methane unsafe

    def properties(self) -> List[Property]:
        c = self.controller
        return [MethaneSafety(self.methane_critical),
                FloodProtection(self.flood_level),
                PumpReactivity(c.water_high, c.methane_release, self.reactivity_deadline),
                FailSafeShutdown(c.water_low, c.methane_inhibit, self.shutdown_deadline),
                NonStuck()]


def build_station(config: StationConfig, seed: int) -> Simulation:
    """Instantiate the component types of ``config`` into one wired station."""
    sim = Simulation(seed)
    sump = Sump(sim, "sump", config.sump, config.dt)
    methane = MethaneZone(sim, "methane", config.methane, config.dt)
    controller = PumpController(sim, "controller", config.controller)
    pump = Pump(sim, "pump", config.pump)
    water_link = DirectLink(sim, "link.water_sensor->controller", config.link, controller)
    methane_link = DirectLink(sim, "link.methane_sensor->controller", config.link, controller)
    command_link = DirectLink(sim, "link.controller->pump", config.link, pump)
    controller.link = command_link
    Sensor(sim, "water_sensor", config.water_sensor, "water_level", lambda: sump.level, water_link)
    Sensor(sim, "methane_sensor", config.methane_sensor, "methane", lambda: methane.concentration, methane_link)
    sump.add_pump(pump)

    def physics_step():
        methane.step()
        sump.step()

    sim.scheduler.every(config.dt, physics_step, start=config.dt)
    return sim


def run_station(config: StationConfig, seed: int, until: float, injector=None):
    """Build, optionally attach a fault injector, run, evaluate. Returns (sim, trace, verdicts)."""
    sim = build_station(config, seed)
    if injector is not None:
        sim.attach_injector(injector)
    trace = sim.run(until)
    return sim, trace, evaluate(trace, config.properties())
