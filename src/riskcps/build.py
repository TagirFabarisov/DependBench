"""Assembling one mine-pump CPS from an architecture and conditions: the only place where
components are created and connected. Every front end (``simulate``, the adapters, the
compatibility wrappers, the viewers) goes through :func:`build_system`.

The wiring made here is also the source of the two public descriptions of an architecture:
the injection-point catalogue and the dependency graph. Both are read off a system that
was actually built, so neither can name a connection that does not exist.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import replace
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from .architecture import Architecture
from .components import Controller, Interlock, Link, MethaneZone, Pump, Sensor, Sump, Ventilation
from .conditions import Conditions, Exogenous, generate_exogenous
from .core import FAULT_CLOCK, NO_TAGS, PHYSICS, Simulation
from .errors import InvalidConditions
from .faults import FaultBinding, PointInfo
from .profiles import ModelProfile, get_profile
from .recording import Recorder

_INTERLOCK_NODES = ("methane_interlock_sensor", "methane_interlock_gate")


def _presence(*nodes: str) -> Optional[Dict[str, str]]:
    if any(n in _INTERLOCK_NODES for n in nodes):
        return {"methane_interlock": "local"}
    if any(n in ("water_link", "methane_link") for n in nodes):
        return {"comm_topology": "independent"}
    if "sensor_link" in nodes:
        return {"comm_topology": "shared"}
    return None


class System:
    """One built mine-pump CPS, ready to run once."""

    def __init__(self, architecture: Architecture, conditions: Conditions, exo: Exogenous, recorder: Recorder,
                 binding: FaultBinding):
        self.architecture, self.conditions, self.exo = architecture, conditions, exo
        self.profile: ModelProfile = conditions.model_profile
        self.values = architecture.component_values(self.profile)
        self.env = conditions.environment_values()
        self.dt = conditions.physics_dt_s
        self.n_steps = conditions.n_steps
        if self.dt > self.values["controller.period_s"]:
            raise InvalidConditions(f"physics_dt_s ({self.dt:g} s) must not exceed the controller period "
                                    f"({self.values['controller.period_s']:g} s)")
        self.inflow = exo.inflow_m3_s.tolist()
        self.surge = exo.surge_m3.tolist()
        self.sim = Simulation(exo.seed, self.profile.rng_schema)
        self.rec, self.fb = recorder, binding
        self.shared = architecture.comm_topology == "shared"
        self.points: Dict[str, PointInfo] = {}
        self.edges: List[Dict[str, Any]] = []
        self.nodes: List[Dict[str, Any]] = []
        self.unsafe_energized = [0.0] * len(conditions.methane_thresholds_pct)
        self._wire()

    # ------------------------------------------------------------------ declarations
    def point(self, info: PointInfo):
        if info.id in self.points:
            raise RuntimeError(f"injection point {info.id!r} declared twice")
        self.points[info.id] = info
        return self.fb.port(info.id)

    def connect(self, source: str, target: str, signal: str, units, data_type: str, latency: str, points: Tuple[str, ...] = ()) -> None:
        self.edges.append({"source_id": source, "target_id": target, "signal": signal, "units": units, "data_type": data_type,
                           "latency_semantics": latency, "fault_point_id": points[0] if points else None,
                           "fault_point_ids": list(points), "architecture_presence_condition": _presence(source, target)})

    def _node(self, id: str, kind: str, variant: Optional[str] = None) -> None:
        self.nodes.append({"id": id, "kind": kind, "variant": variant, "architecture_presence_condition": _presence(id)})

    # ------------------------------------------------------------------------ wiring
    def _wire(self) -> None:
        a, v = self.architecture, self.values
        latency = v["link.latency_s"]
        self.sump = sump = Sump(self)
        self.ventilation = vent = Ventilation(self)
        self.methane = meth = MethaneZone(self)
        self.pump = pump = Pump(self)
        self.controller = ctrl = Controller(self)
        self.command_link = Link(self, "command_link", pump, "pump_motor", latency, {"command": ("command_link.payload", "boolean", None)},
                                 "link.controller->pump", ("pump.command_received",))
        ctrl.link = self.command_link
        if self.shared:
            link = Link(self, "sensor_link", ctrl, ctrl.node, latency,
                        {"water_level": ("sensor_link.water_payload_m", "float", "m"), "methane": ("sensor_link.methane_payload_pct", "float", "%")},
                        "link.sensors->controller", ("controller.water_input_m", "controller.methane_input_pct"))
            water_link = methane_link = link
            self.links = [link, self.command_link]
        else:
            water_link = Link(self, "water_link", ctrl, ctrl.node, latency, {"water_level": ("water_link.payload_m", "float", "m")},
                              "link.water_sensor->controller", ("controller.water_input_m",))
            methane_link = Link(self, "methane_link", ctrl, ctrl.node, latency, {"methane": ("methane_link.payload_pct", "float", "%")},
                                "link.methane_sensor->controller", ("controller.methane_input_pct",))
            self.links = [water_link, methane_link, self.command_link]
        self.sensors = [
            Sensor(self, "water_sensor", "water_sensor", "water_level", "m", "m", lambda: (sump.level, NO_TAGS), "sump",
                   water_link, water_link.name, v["water_sensor.period_s"], v["water_sensor.noise_std_m"]),
            Sensor(self, "methane_sensor", "methane_sensor", "methane", "%", "pct", lambda: (meth.pct, meth.tags), "methane_zone",
                   methane_link, methane_link.name, v["methane_sensor.period_s"], v["methane_sensor.noise_std_pct"])]
        self.interlock = None
        if a.methane_interlock == "local":
            self.interlock = il = Interlock(self)
            pump.interlock = il
            self.sensors.append(Sensor(self, "interlock_sensor", "methane_interlock_sensor", "methane", "%", "pct",
                                       lambda: (meth.pct, meth.tags), "methane_zone", il, il.node,
                                       v["interlock_sensor.period_s"], v["interlock_sensor.noise_std_pct"],
                                       ("interlock.sensor_input_pct",)))
        self._node("water_environment", "environment")
        self._node("methane_source", "environment")
        self._node("ventilation", "ventilation", a.ventilation)
        self._node("methane_zone", "physical")
        self._node("sump", "physical")
        self._node("water_sensor", "sensor", a.water_sensor)
        self._node("methane_sensor", "sensor", a.methane_sensor)
        for link in self.links:
            self._node(link.name, "link", a.link)
        self._node("supervisory_controller", "control")
        if self.interlock is not None:
            self._node("methane_interlock_sensor", "sensor", a.interlock_sensor)
            self._node("methane_interlock_gate", "protection")
        self._node("pump_motor", "actuator", a.pump)
        self._node("pump_hydraulics", "actuator", a.pump)
        known = {n["id"] for n in self.nodes}
        for e in self.edges:
            if e["source_id"] not in known or e["target_id"] not in known:
                raise RuntimeError(f"edge {e['source_id']} -> {e['target_id']} names a node that was not built")

        sched = self.sim.scheduler
        dt, n = self.dt, self.n_steps
        counter = itertools.count()
        thresholds = self.conditions.methane_thresholds_pct
        unsafe = self.unsafe_energized

        def physics():
            k = next(counter)
            clock = sched.t
            label = (k + 1) * dt
            air, vtags = vent.step(clock, k, label)
            meth.step(k, label, air, vtags)
            flow, tags = pump.step(clock, k, label)
            pump.delivered(sump.step(k, label, flow, tags))
            if pump.energized:
                pct = meth.pct
                for j, thr in enumerate(thresholds):
                    if pct >= thr:
                        unsafe[j] += dt

        # default timing: the step starting at T is computed at T from what is known at T, and its end state is
        # committed for T + dt. Legacy timing: the same computation happens one step later (at T + dt), so that
        # sensors sampling at an instant see the state of one step earlier, as in the pre-consolidation code.
        start = dt if self.profile.timing == "legacy_one_step_lag" else 0.0
        sched.every(dt, physics, start=start, priority=PHYSICS, count=n)
        if self.fb.campaign is not None:
            sched.every(dt, lambda: self.fb.advance(sched.t), start=0.0, priority=FAULT_CLOCK, count=n + 1)

    # --------------------------------------------------------------------------- run
    def run(self) -> None:
        self.rec.check_requested()
        self.sim.run(self.conditions.horizon_s)

    # ----------------------------------------------------------------------- outcome
    def metrics(self) -> Tuple[Dict[str, Any], Dict[str, str]]:
        sump, meth, pump, vent, ctrl = self.sump, self.methane, self.pump, self.ventilation, self.controller
        initial_content = meth.volume * meth.initial_pct / 100.0
        m: Dict[str, Any] = {}
        u: Dict[str, str] = {}

        def put(name, value, unit):
            m[name], u[name] = value, unit

        put("water_incoming_m3", sump.incoming_m3, "m3")
        put("water_removed_m3", sump.removed_m3, "m3")
        put("water_balance_residual_m3", sump.area * (sump.level - sump.initial_level) - (sump.incoming_m3 - sump.removed_m3), "m3")
        put("peak_water_level_m", sump.peak, "m")
        put("final_water_level_m", sump.level, "m")
        put("time_above_flood_level_s", sump.time_above_flood, "s")
        put("pump_electrical_energy_kwh", pump.energy_kwh, "kWh")
        put("motor_energized_s", pump.energized_s, "s")
        put("pump_discharging_s", pump.discharging_s, "s")
        put("motor_energization_changes", pump.energization_changes, "count")
        put("peak_methane_pct", meth.peak, "%")
        put("final_methane_pct", meth.pct, "%")
        for j, thr in enumerate(meth.thresholds):
            key = f"{thr:g}".replace(".", "p")
            put(f"methane_time_above_{key}pct_s", meth.time_above[j], "s")
            put(f"motor_energized_above_{key}pct_s", self.unsafe_energized[j], "s")
        put("methane_emitted_m3", meth.emitted_m3, "m3")
        put("methane_exhausted_m3", meth.exhausted_m3, "m3")
        put("methane_mass_balance_residual_m3", (meth.content_m3 - initial_content) - (meth.emitted_m3 - meth.exhausted_m3), "m3")
        put("ventilation_air_volume_m3", vent.air_volume_m3, "m3")
        put("controller_transitions", ctrl.transitions, "count")
        put("messages_sent", sum(l.sent for l in self.links), "count")
        put("messages_delivered", sum(l.delivered for l in self.links), "count")
        put("messages_dropped", sum(l.dropped for l in self.links), "count")
        return m, u

    def details(self) -> Dict[str, Any]:
        return {"initial": {"water_level_m": self.sump.initial_level, "methane_pct": self.methane.initial_pct},
                "links": {l.name: {"sent": l.sent, "delivered": l.delivered, "dropped": l.dropped} for l in self.links},
                "sensors": {s.name: {"samples": s.samples, "readings_absent": s.suppressed} for s in self.sensors},
                "controller": {"decisions": self.controller.decisions, "final_state": self.controller.state},
                "ventilation": {"saturated_steps": self.ventilation.saturated_steps},
                "interlock": None if self.interlock is None else {"inhibit_steps": self.interlock.inhibit_steps},
                "releases": [e.to_dict() for e in self.exo.releases], "legacy_bursts": [list(b) for b in self.exo.legacy_bursts],
                "surges": [list(s) for s in self.exo.surges]}


def build_system(architecture: Architecture, conditions: Conditions, seed: int, exo: Optional[Exogenous] = None,
                 recorder: Optional[Recorder] = None, binding: Optional[FaultBinding] = None) -> System:
    """Create and wire one system. ``exo`` (the exogenous scenario) is drawn from ``conditions`` and ``seed``
    unless given; passing the same ``exo`` to two systems is how a matched pair shares its inputs."""
    if exo is None:
        exo = generate_exogenous(conditions, seed)
    return System(architecture, conditions, exo, recorder or Recorder("minimal"), binding or FaultBinding(None))


# ------------------------------------------------------------------------ descriptions of an architecture
@lru_cache(maxsize=None)
def _dry(profile: str, topology: str, interlock: str) -> System:
    cond = Conditions(profile=profile, horizon_s=1.0, physics_dt_s=1.0, stochastic_releases=False, initial_level_m=1.0,
                      initial_methane_pct=0.0)
    make = Architecture.legacy if get_profile(profile).is_legacy else Architecture
    return build_system(make(comm_topology=topology, methane_interlock=interlock), cond, 0, recorder=Recorder("all"))


def point_catalogue(architecture: Architecture, profile: str) -> Dict[str, PointInfo]:
    """Every injection point of the model, in a stable order, each marked active or not in ``architecture``."""
    active = _dry(profile, architecture.comm_topology, architecture.methane_interlock).points
    out: Dict[str, PointInfo] = {}
    for topology in ("independent", "shared"):
        for interlock in ("local", "none"):
            for pid, info in _dry(profile, topology, interlock).points.items():
                if pid not in out:
                    out[pid] = replace(info, active_in_architecture=pid in active)
    return out


def signal_catalogue(architecture: Architecture, profile: str):
    return dict(_dry(profile, architecture.comm_topology, architecture.methane_interlock).rec.registry)


def export_graph(architecture: Architecture, profile: str) -> Dict[str, Any]:
    """Nodes and typed directed edges of the architecture as plain data, read off a built system."""
    cond = Conditions(profile=profile, horizon_s=1.0, physics_dt_s=1.0, stochastic_releases=False, initial_level_m=1.0,
                      initial_methane_pct=0.0)
    system = build_system(architecture, cond, 0)
    ids = [(e["source_id"], e["target_id"], e["signal"]) for e in system.edges]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate edge in the built system")
    return {"schema": "riskcps-graph-1", "architecture_id": architecture.architecture_id, "structure_id": architecture.structure_id,
            "nodes": [dict(n) for n in system.nodes], "edges": [dict(e) for e in system.edges],
            "injection_points": sorted(system.points)}
