"""Instantiate a candidate design in the simulator under an operating scenario.

This extends :func:`riskcps.station.build_station`: the same components,
wired according to the design's structural choices, with component variants
and numerical parameters applied. Physical processes keep their names across
designs so that the same seed gives the same environmental realisation for
every design and every fault scenario (every stochastic process draws from its
own named stream).
"""
from __future__ import annotations

from dataclasses import replace

from ..actuation import Pump, PumpType
from ..communication import DirectLink, DirectLinkType
from ..control import PumpController, PumpControllerType
from ..control.interlock import MethaneInterlock, MethaneInterlockType
from ..core import Simulation
from ..physics import MethaneZone, MethaneZoneType, Sump, SumpType
from ..sensing import Sensor, SensorType
from .design import VARIANTS, Design
from .scenarios import OperatingScenario

DT = 1.0   # physics step, s (the existing RiskCPS value)


def component_types(design: Design, scenario: OperatingScenario) -> dict:
    v, p = design.variants, design.parameters
    ws, ms = VARIANTS["water_sensor_model"][v["water_sensor_model"]], VARIANTS["methane_sensor_model"][v["methane_sensor_model"]]
    lk, pm = VARIANTS["link_model"][v["link_model"]], VARIANTS["pump_model"][v["pump_model"]]
    return {
        "sump": replace(SumpType(), inflow_mean=scenario.inflow_mean, inflow_std=scenario.inflow_std),
        "methane": replace(MethaneZoneType(), burst_rate=scenario.methane_burst_rate),
        "water_sensor": SensorType(period=ws["period"], noise_std=ws["noise_std"]),
        "methane_sensor": SensorType(period=ms["period"], noise_std=ms["noise_std"]),
        "link": DirectLinkType(latency=lk["latency"]),
        "controller": PumpControllerType(water_high=p["water_high"], water_low=p["water_low"],
                                         methane_inhibit=p["methane_inhibit"], methane_release=p["methane_release"]),
        "pump": PumpType(capacity=pm["capacity"], power=pm["power"],
                         spin_up_time=pm["spin_up_time"], spin_down_time=pm["spin_down_time"]),
        "interlock": MethaneInterlockType(inhibit=p["interlock_inhibit"],
                                          release=max(0.0, p["interlock_inhibit"] - 0.2)),
    }


def build_system(design: Design, scenario: OperatingScenario, seed: int) -> Simulation:
    types = component_types(design, scenario)
    sim = Simulation(seed)
    sump = Sump(sim, "sump", types["sump"], DT)
    methane = MethaneZone(sim, "methane", types["methane"], DT)
    controller = PumpController(sim, "controller", types["controller"])
    pump = Pump(sim, "pump", types["pump"])
    if design.variants["comm_topology"] == "shared":
        shared = DirectLink(sim, "link.sensors->controller", types["link"], controller)
        water_link = methane_link = shared
    else:
        water_link = DirectLink(sim, "link.water_sensor->controller", types["link"], controller)
        methane_link = DirectLink(sim, "link.methane_sensor->controller", types["link"], controller)
    controller.link = DirectLink(sim, "link.controller->pump", types["link"], pump)
    Sensor(sim, "water_sensor", types["water_sensor"], "water_level", lambda: sump.level, water_link)
    Sensor(sim, "methane_sensor", types["methane_sensor"], "methane", lambda: methane.concentration, methane_link)
    if design.variants["methane_interlock"] == "local":
        interlock = MethaneInterlock(sim, "interlock", types["interlock"], pump)
        Sensor(sim, "interlock_sensor", types["methane_sensor"], "methane", lambda: methane.concentration, interlock)
    sump.add_pump(pump)

    def physics_step():
        methane.step()
        sump.step()

    sim.scheduler.every(DT, physics_step, start=DT)
    return sim
