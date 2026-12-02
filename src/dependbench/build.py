"""Assembling one mine-pump CPS from an architecture and conditions: the only place where
components are created and connected. ``simulate`` (and through it every adapter) goes
through :func:`build_system`.

The wiring made here is also the source of the two public descriptions of an architecture:
the injection-point catalogue and the dependency graph. Both are read off a system that
was actually built, so neither can name a connection that does not exist.
"""
from __future__ import annotations

import itertools
from dataclasses import replace
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from .architecture import Architecture
from .components import Controller, Interlock, Link, MethaneZone, Pump, Sensor, Sump, Ventilation
from .conditions import Conditions, Exogenous, generate_exogenous
from .control import controller_name
from .core import FAULT_CLOCK, NO_TAGS, PHYSICS, Simulation
from .errors import InvalidConditions
from .faults import FaultBinding, PointInfo
from .names import COMPONENT_NODES
from .profiles import ModelProfile
from .recording import Recorder

_INTERLOCK_NODES = ("methane_interlock_sensor", "methane_interlock_gate")

# Which parameters (component values of the architecture, environment values of the conditions) and which
# architecture decisions belong to which node of the structure graph. An entry ending in "." is a prefix.
_LINKS = ("water_link", "methane_link", "sensor_link", "command_link")
NODE_PARAMETERS: Dict[str, Tuple[str, ...]] = {
    "water_environment": ("inflow_mean_m3_s", "inflow_std_m3_s", "sump.inflow_correlation_time_s", "sump.surge_rate_per_s",
                          "sump.surge_volume_mean_m3"),
    "methane_source": ("methane.background_m3_s", "methane.release_duration_s", "methane.release_volume_cap_m3",
                       "methane.release_volume_scale_m3", "methane_release_rate_per_s"),
    "methane_zone": ("station.volume_m3", "methane.initial_mean_pct", "methane.initial_std_pct"),
    "sump": ("sump.area_m2", "sump.flood_level_m", "sump.initial_level_mean_m", "sump.initial_level_std_m"),
    "ventilation": ("ventilation.",),
    "water_sensor": ("water_sensor.",),
    "methane_sensor": ("methane_sensor.",),
    "methane_interlock_sensor": ("interlock_sensor.",),
    "supervisory_controller": ("controller.",),
    "methane_interlock_gate": ("interlock.", "architecture.interlock_release_pct"),
    "pump_motor": ("pump.rated_power_kw", "pump.tau_up_s", "pump.tau_down_s"),
    "pump_hydraulics": ("pump.rated_flow_m3_s", "pump.shutoff_head_m", "pump.static_head_m"),
    **{link: ("link.",) for link in _LINKS},
}
NODE_DECISIONS: Dict[str, Tuple[str, ...]] = {
    "ventilation": ("ventilation",),
    "water_sensor": ("water_sensor",),
    "methane_sensor": ("methane_sensor",),
    "methane_interlock_sensor": ("interlock_sensor", "methane_interlock"),
    "supervisory_controller": ("water_high_m", "water_low_m", "methane_inhibit_pct", "methane_release_pct", "methane_stale_policy",
                               "water_stale_policy", "methane_timeout_s", "water_timeout_s"),
    "methane_interlock_gate": ("methane_interlock", "interlock_inhibit_pct", "interlock_hysteresis_pct", "interlock_stale_policy",
                               "interlock_timeout_s"),
    "pump_motor": ("pump", "command_stale_policy", "command_timeout_s"),
    "pump_hydraulics": ("pump",),
    **{link: ("link", "comm_topology") for link in _LINKS},
}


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
                 binding: FaultBinding, controller=None):
        self.architecture, self.conditions, self.exo = architecture, conditions, exo
        self.controller_logic = controller            # decision logic supplied by the user, or None for the built-in one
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
        self.sim = Simulation(exo.seed)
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

    def connect(self, source: str, target: str, signal: str, units, data_type: str, latency: str, points: Tuple[str, ...] = (),
                signals: Tuple[str, ...] = ()) -> None:
        """Declare a directed connection. ``points``: the injection points lying on it; ``signals``: the names of the
        recorded signals that show what travels along it (see ``dependbench.signal_registry``)."""
        self.edges.append({"source_id": source, "target_id": target, "signal": signal, "units": units, "data_type": data_type,
                           "latency_semantics": latency, "fault_point_id": points[0] if points else None,
                           "fault_point_ids": list(points), "signals": list(signals),
                           "architecture_presence_condition": _presence(source, target)})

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
                                 ("pump.command_received",), signals=("pump.command",))
        ctrl.link = self.command_link
        if self.shared:
            link = Link(self, "sensor_link", ctrl, ctrl.node, latency,
                        {"water_level": ("sensor_link.water_payload_m", "float", "m"), "methane": ("sensor_link.methane_payload_pct", "float", "%")},
                        ("controller.water_input_m", "controller.methane_input_pct"),
                        signals=("controller.water_input_m", "controller.methane_input_pct"))
            water_link = methane_link = link
            self.links = [link, self.command_link]
        else:
            water_link = Link(self, "water_link", ctrl, ctrl.node, latency, {"water_level": ("water_link.payload_m", "float", "m")},
                              ("controller.water_input_m",), signals=("controller.water_input_m",))
            methane_link = Link(self, "methane_link", ctrl, ctrl.node, latency, {"methane": ("methane_link.payload_pct", "float", "%")},
                                ("controller.methane_input_pct",), signals=("controller.methane_input_pct",))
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
                                       ("interlock.sensor_input_pct",), ("interlock.sensor_reading_pct",)))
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

        # the step starting at T is computed at T from what is known at T; its end state is committed for T + dt
        sched.every(dt, physics, start=0.0, priority=PHYSICS, count=n)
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
                "controller": {"decisions": self.controller.decisions, "final_state": self.controller.state,
                               "logic": "built-in" if self.controller_logic is None else controller_name(self.controller_logic)},
                "ventilation": {"saturated_steps": self.ventilation.saturated_steps},
                "interlock": None if self.interlock is None else {"inhibit_steps": self.interlock.inhibit_steps},
                "releases": [e.to_dict() for e in self.exo.releases],
                "surges": [list(s) for s in self.exo.surges]}


def build_system(architecture: Architecture, conditions: Conditions, seed: int, exo: Optional[Exogenous] = None,
                 recorder: Optional[Recorder] = None, binding: Optional[FaultBinding] = None, controller=None) -> System:
    """Create and wire one system. ``exo`` (the exogenous scenario) is drawn from ``conditions`` and ``seed``
    unless given; passing the same ``exo`` to two systems is how a matched pair shares its inputs."""
    if exo is None:
        exo = generate_exogenous(conditions, seed)
    return System(architecture, conditions, exo, recorder or Recorder("minimal"), binding or FaultBinding(None), controller)


# ------------------------------------------------------------------------ descriptions of an architecture
@lru_cache(maxsize=None)
def _dry(profile: str, topology: str, interlock: str) -> System:
    cond = Conditions(profile=profile, horizon_s=1.0, physics_dt_s=1.0, stochastic_releases=False, initial_level_m=1.0,
                      initial_methane_pct=0.0)
    return build_system(Architecture(comm_topology=topology, methane_interlock=interlock), cond, 0, recorder=Recorder("all"))


def point_catalogue(architecture: Architecture, profile: str) -> Dict[str, PointInfo]:
    """Every injection point of the model, in a stable order, each marked active or not in ``architecture``."""
    active = _dry(profile, architecture.comm_topology, architecture.methane_interlock).points
    out: Dict[str, PointInfo] = {}
    for topology in ("independent", "shared"):
        for interlock in ("local", "none"):
            for pid, info in _dry(profile, topology, interlock).points.items():
                if pid not in out:
                    # a point that exists in this architecture is described as built here (its neighbours depend on the
                    # topology: a reading goes to sensor_link in the shared topology, to water_link / methane_link otherwise)
                    out[pid] = replace(active.get(pid, info), active_in_architecture=pid in active)
    return out


def signal_catalogue(architecture: Architecture, profile: str):
    return dict(_dry(profile, architecture.comm_topology, architecture.methane_interlock).rec.registry)


def _matching(names, patterns: Tuple[str, ...]) -> List[str]:
    return sorted(n for n in names if any(n == p or (p.endswith(".") and n.startswith(p)) for p in patterns))


def export_graph(architecture: Architecture, profile: str, conditions: Optional[Conditions] = None) -> Dict[str, Any]:
    """Nodes and typed directed edges of the architecture as plain data, read off a built system.

    Each node carries its kind and variant, the short ``component`` name used in events and as prefix of signal and
    point names, its ``parameters`` (with the values of this architecture and of ``conditions``, default: the nominal
    conditions of the profile), the architecture ``decisions`` that concern it, the recorded ``signals`` it owns and
    the ``injection_points`` attached to it. Each edge carries the injection points lying on it and the recorded
    ``signals`` that show what travels along it."""
    cond = (conditions or Conditions(profile=profile)).replace(horizon_s=1.0, physics_dt_s=1.0, stochastic_releases=False,
                                                              release_events=(), ventilation_schedule=(), initial_level_m=1.0,
                                                              initial_methane_pct=0.0)
    system = build_system(architecture, cond, 0, recorder=Recorder("all"))
    ids = [(e["source_id"], e["target_id"], e["signal"]) for e in system.edges]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate edge in the built system")
    registry = system.rec.registry
    values = dict(system.values)
    values.update(system.env)
    choices = architecture.choices()
    short = {node: name for name, node in COMPONENT_NODES.items()}
    nodes = []
    for n in system.nodes:
        nid = n["id"]
        node = dict(n)
        node["component"] = short.get(nid, nid)
        node["parameters"] = {k: values[k] for k in _matching(values, NODE_PARAMETERS.get(nid, ()))}
        node["decisions"] = {k: choices[k] for k in NODE_DECISIONS.get(nid, ()) if k in choices}
        node["signals"] = sorted(name for name, info in registry.items() if info.source == nid)
        node["injection_points"] = sorted(p.id for p in system.points.values() if nid in (p.source, p.destination))
        nodes.append(node)
    for e in system.edges:
        unknown = [s for s in e["signals"] if s not in registry]
        if unknown:
            raise RuntimeError(f"edge {e['source_id']} -> {e['target_id']} names signals that do not exist: {unknown}")
    return {"schema": "dependbench-graph-2", "architecture_id": architecture.architecture_id, "structure_id": architecture.structure_id,
            "nodes": nodes, "edges": [dict(e) for e in system.edges], "injection_points": sorted(system.points),
            "component_nodes": dict(COMPONENT_NODES)}
