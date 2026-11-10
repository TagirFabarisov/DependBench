"""Compatibility with the pre-consolidation interfaces.

:func:`legacy_trace` presents a :class:`riskcps.Result` (recorded with ``record="all"``) as the
record-list :class:`~riskcps.core.Trace` that the original monitors and the viewers read, with the
component and variable names they know. It is a *view* of a result: there is no second simulator.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np

from .core import Trace, TraceRecord
from .errors import SignalNotRecorded

LEGACY_LINK_NAMES = {"water_link": "link.water_sensor->controller", "methane_link": "link.methane_sensor->controller",
                     "sensor_link": "link.sensors->controller", "command_link": "link.controller->pump"}
# canonical injection point <- name before the consolidation
LEGACY_POINT_NAMES = {"water_sensor.reading": "water_sensor.reading_m", "methane_sensor.reading": "methane_sensor.reading_pct",
                      "interlock_sensor.reading": "interlock_sensor.reading_pct", "controller.command": "controller.command",
                      "pump.capacity": "pump.capacity_m3_s", "link.water_sensor->controller": "water_link.message",
                      "link.methane_sensor->controller": "methane_link.message", "link.sensors->controller": "sensor_link.message",
                      "link.controller->pump": "command_link.message"}
_SENSORS = ("water_sensor", "methane_sensor", "interlock_sensor")


def legacy_component(name: str) -> str:
    """Component name as it appeared in traces and fault evidence before the consolidation."""
    return LEGACY_LINK_NAMES.get(name, {"methane_zone": "methane"}.get(name, name))


def canonical_point(name: str) -> str:
    return LEGACY_POINT_NAMES.get(name, name)


def legacy_trace(result) -> Trace:
    """The execution as a record-list trace with the earlier names (``sump/level``, ``pump/energized``,
    ``controller/state``, ``link.controller->pump/delivered`` ...), fault tags included."""
    if result.provenance.get("record") != "all":
        raise SignalNotRecorded("legacy_trace needs an execution recorded with record='all'")
    rows: List[Tuple[float, int, int, TraceRecord]] = []
    seq = 0

    def add(t, phase, component, domain, variable, value, tags=frozenset()):
        nonlocal seq
        rows.append((t, phase, seq, TraceRecord(float(t), component, domain, variable, value, frozenset(tags))))
        seq += 1

    add(0.0, -2, "sump", "physical", "initial_level", result.details["initial"]["water_level_m"])
    add(0.0, -2, "methane", "physical", "initial_concentration", result.details["initial"]["methane_pct"])
    for e in result.events():
        c, k, tags = e.component, e.kind, e.caused_by
        if c in _SENSORS and k == "reading":
            add(e.time_s, 0, c, "sensing", "reading", e.after, tags)
        elif c in _SENSORS and k == "reading_absent":
            add(e.time_s, 0, c, "sensing", "reading", None, tags)
        elif c in LEGACY_LINK_NAMES and k in ("sent", "delivered"):
            add(e.time_s, 0, LEGACY_LINK_NAMES[c], "communication", k, e.after, tags)
        elif c in LEGACY_LINK_NAMES and k == "dropped":
            add(e.time_s, 0, LEGACY_LINK_NAMES[c], "communication", k, e.before, tags)
        elif c == "controller" and k.startswith("received_"):
            add(e.time_s, 0, c, "control", k, e.after, tags)
        elif c == "controller" and k == "decision":
            add(e.time_s, 0, c, "control", "state", e.after, tags)
        elif c == "controller" and k == "stuck":
            add(e.time_s, 0, c, "control", "stuck", e.after, tags)
        elif c == "controller" and k in ("command", "command_not_sent"):
            add(e.time_s, 0, c, "control", "command", int(bool(e.after)), tags)
        elif c == "pump" and k == "command_received":
            add(e.time_s, 0, c, "actuation", "on", e.after, tags)
        elif c == "interlock" and k == "reading_evaluated":
            add(e.time_s, 0, c, "control", "inhibit", e.after, tags)
        elif c == "water_environment" and k == "surge":
            add(e.time_s, 0, "sump", "physical", "surge", e.after)
        elif c == "methane_source" and k == "burst":
            add(e.time_s, 0, "methane", "physical", "burst", e.after)
        elif c == "methane_source" and k == "release_start":
            add(e.time_s, 0, "methane", "physical", "release_m3", e.after["total_volume_m3"])
    t = result.signal("sump.level_m")[0]
    get = lambda name: result.signal(name)[1].tolist()
    level, bg, conc = get("sump.level_m"), get("sump.inflow_background_m3_s"), get("methane.concentration_pct")
    energized, active, discharge, air = get("pump.energized"), get("pump.hydraulic_active"), get("pump.discharge_m3_s"), get("ventilation.actual_m3_s")
    tags = result._step_tags
    empty = [frozenset()] * len(t)
    t_m, t_p, t_s = tags.get("methane", empty), tags.get("pump", empty), tags.get("sump", empty)
    phase = 1 if result.times["timing"] == "legacy_one_step_lag" else -1     # a step's end state precedes the events of its instant
    for k, tk in enumerate(t.tolist()):
        add(tk, phase, "ventilation", "physical", "actual_flow", air[k], t_m[k])
        add(tk, phase, "methane", "physical", "concentration", conc[k], t_m[k])
        add(tk, phase, "pump", "actuation", "energized", energized[k], t_p[k])
        add(tk, phase, "pump", "actuation", "operating", active[k], t_p[k])
        add(tk, phase, "pump", "actuation", "outflow", discharge[k], t_p[k])
        add(tk, phase, "sump", "physical", "inflow", bg[k])
        add(tk, phase, "sump", "physical", "outflow", discharge[k], t_s[k])
        add(tk, phase, "sump", "physical", "level", level[k], t_s[k])
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    trace = Trace()
    trace.records = [r[3] for r in rows]
    return trace
