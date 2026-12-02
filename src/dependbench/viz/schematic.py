"""Layer 2: the schematic of the architecture as it was built.

    from dependbench.viz import schematic

    fig = schematic.draw_schematic(architecture)                              # the instantiated architecture
    fig = schematic.draw_schematic(result=result, time_s=2600.0)              # with the values of one execution at a time
    c = dbench.compare(nominal, faulty)
    fig = schematic.draw_schematic(comparison=c, fault="loss", time_s=2600.0, result=faulty)
    status = schematic.status_at(c, "loss", 2600.0)                           # the same information as plain data

The picture is drawn from ``dbench.graph(architecture)``: the components shown, the optional interlock, the shared or
independent sensor links and the variants are those of the architecture actually built, and every injection point
is marked on the connection it lies on. Components are placed in fixed columns: environment, physical process,
sensors, network, control, network, actuators. Solid lines carry physical quantities (water, air, methane, the
motor's supply, the rotor), dashed lines carry information (readings, messages, commands).

With a comparison of two executions the components are marked by their status at a chosen time. The wording is
deliberate and is the same in the legend and in :func:`status_at`:

* the fault is *placed* at an injection point, and is or is not *active* at this time;
* a value was *directly modified* at that injection point by this time;
* the recorded *behaviour* of a component *differs* from the fault-free execution by this time (an observation);
* a component is *reachable* by the structure from the injection point and shows no difference so far, or is *not
  reachable* (a property of the connections, saying nothing about what happened).

The picture does not say that a difference at a component was produced by the fault, nor along which connections;
it presents no verdict and no measure of dependability.
"""
from __future__ import annotations

import math
import textwrap
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np

from ..api import graph as _graph
from ..architecture import Architecture
from ..compare import Comparison
from ..export import align_signal
from ..result import Result
from . import _style as S
from ._style import node_label, seconds, styled

# what the legend says, by status; also returned by status_at
STATUS_LABELS: Dict[str, str] = {
    "placed": S.WORDS["injected"],
    "active": S.WORDS["active_now"],
    "modified": S.WORDS["modified_now"],
    "differs": S.WORDS["differs_now"],
    "reachable": S.WORDS["reachable"],
    "not_reachable": S.WORDS["not_reachable"],
    "point": S.WORDS["point"],
}

# ------------------------------------------------------------------------------------------- the layout
_DX = 2.7                                                  # distance between the columns
_COLUMNS = [(0 * _DX, "environment"), (1 * _DX, "physical process"), (2 * _DX, "sensors"), (3 * _DX, "network"), (4 * _DX, "control"),
            (5 * _DX, "network"), (6 * _DX, "actuators")]
_ROW_WATER, _ROW_METHANE, _ROW_LOW = 4.7, 2.5, 0.3
_MIDDLE = 0.5 * (_ROW_WATER + _ROW_METHANE)
# node -> (x, y, symbol); symbols: box, tank, air, fan, instrument, link, controller, gate, motor, pump
_PLACES: Dict[str, Tuple[float, float, str]] = {
    "water_environment": (0 * _DX, _ROW_WATER, "box"),
    "methane_source": (0 * _DX, _ROW_METHANE, "box"),
    "sump": (1 * _DX, _ROW_WATER, "tank"),
    "methane_zone": (1 * _DX, _ROW_METHANE, "air"),
    "ventilation": (1 * _DX, _ROW_LOW, "fan"),
    "water_sensor": (2 * _DX, _ROW_WATER, "instrument"),
    "methane_sensor": (2 * _DX, _ROW_METHANE, "instrument"),
    "methane_interlock_sensor": (2 * _DX, _ROW_LOW, "instrument"),
    "water_link": (3 * _DX, _ROW_WATER, "link"),
    "methane_link": (3 * _DX, _ROW_METHANE, "link"),
    "sensor_link": (3 * _DX, _MIDDLE, "link"),
    "supervisory_controller": (4 * _DX, _MIDDLE, "controller"),
    "methane_interlock_gate": (4 * _DX, _ROW_LOW, "gate"),
    "command_link": (5 * _DX, _MIDDLE, "link"),
    "pump_motor": (6 * _DX, _MIDDLE, "motor"),
    "pump_hydraulics": (6 * _DX, 6.0, "pump"),
}
_KIND_COLUMN = {"environment": 0 * _DX, "physical": 1 * _DX, "ventilation": 1 * _DX, "sensor": 2 * _DX, "link": 3 * _DX, "control": 4 * _DX,
                "protection": 4 * _DX, "actuator": 6 * _DX}
_KIND_SYMBOL = {"environment": "box", "physical": "air", "ventilation": "fan", "sensor": "instrument", "link": "link", "control": "controller",
                "protection": "gate", "actuator": "motor"}
_SIZE = {"box": (1.6, 0.95), "tank": (1.5, 1.05), "air": (1.8, 1.25), "fan": (0.9, 0.9), "instrument": (0.9, 0.9), "link": (1.5, 0.62),
         "controller": (2.4, 3.4), "gate": (1.7, 0.95), "motor": (0.9, 0.9), "pump": (0.9, 0.9)}
_TAGS = {"water_sensor": "LT", "methane_sensor": "AT", "methane_interlock_sensor": "AT"}      # level transmitter, analyser transmitter
_INFORMATION = ("sensor", "link", "control")              # connections leaving these carry information: drawn dashed
_X_MIN, _X_MAX, _Y_MAX = -1.2, 6 * _DX + 2.9, 7.55


def _places(graph: Mapping[str, Any]) -> Dict[str, Tuple[float, float, str]]:
    """Where each node of the graph is drawn. A node this module does not know is placed in the column of its kind,
    below the others, so that every node of the graph appears."""
    out: Dict[str, Tuple[float, float, str]] = {}
    extra: Dict[float, int] = {}
    for n in graph["nodes"]:
        if n["id"] in _PLACES:
            out[n["id"]] = _PLACES[n["id"]]
        else:
            x = _KIND_COLUMN.get(n.get("kind"), 3 * _DX)
            extra[x] = extra.get(x, 0) + 1
            out[n["id"]] = (x, _ROW_LOW - 1.7 * extra[x], _KIND_SYMBOL.get(n.get("kind"), "box"))
    return out


# -------------------------------------------------------------------------------------- status as data
def _point_state(f: Mapping[str, Any], t: float) -> Dict[str, Any]:
    started = [a for a, _ in f["intervals"] if a <= t]
    current = next(((a, b) for a, b in f["intervals"] if a <= t and (b is None or t < b)), None)
    times = np.asarray(f["modification_times"], dtype=float)
    count = int((times <= t).sum())
    return {"id": f["point"], "fault_type": f["fault_type"], "source_node": f["source_node"], "destination_node": f["destination_node"],
            "placed": True, "active": current is not None, "active_since_s": current[0] if current else None,
            "was_active": bool(started), "last_deactivated_s": max((b for a, b in f["intervals"] if b is not None and b <= t), default=None),
            "modified": count > 0, "first_modified_s": f["first_modified_s"] if count else None, "modified_count": count}


def status_at(comparison: Comparison, fault: Optional[str] = None, time_s: Optional[float] = None) -> Dict[str, Any]:
    """The status of the injection points and of every component at a time, as plain data.

    ``comparison``  ``dbench.compare(nominal, faulty)``.
    ``fault``       the injector whose injection point reachability is counted from (default: the first one).
    ``time_s``      the time in seconds; ``None`` means the end of the execution.

    Returns ``{"fault", "time_s", "point", "faults", "nodes", "labels"}``:

    ``point``   the state of the chosen fault: ``placed``, ``active`` (with ``active_since_s``), ``modified`` (with
                ``first_modified_s`` and ``modified_count`` up to this time);
    ``faults``  the same for every injector of the execution, by name;
    ``nodes``   for every node of the structure graph: ``status`` (``"differs"``, ``"reachable"`` or
                ``"not_reachable"``), ``since_s`` (time of the first observed difference, if any by this time),
                ``differing_signals``, ``reachable``, ``connections_from_point`` and ``compared_signals`` (0 for a
                component without a recorded signal, such as a link: nothing can be observed there);
    ``labels``  the wording of each status (:data:`STATUS_LABELS`).

    A comparison without any fault (two architectures in the same environment) gives ``point = None`` and the
    statuses ``"differs"`` and ``"no_difference"``. Status is an observation and a property of the structure; it is
    not an attribution of cause."""
    t = math.inf if time_s is None else float(time_s)
    compared: Dict[str, int] = {}
    for s in comparison.signals.values():
        compared[s.node] = compared.get(s.node, 0) + 1
    by_node = comparison.by_node()

    def observed(node: str) -> Tuple[List[str], Optional[float]]:
        names = [n for n in by_node.get(node, {}).get("signals", []) if comparison.signals[n].first_time_s <= t]
        return names, (min(comparison.signals[n].first_time_s for n in names) if names else None)

    nodes: Dict[str, Dict[str, Any]] = {}
    if not comparison.faults:
        for n in comparison.graph["nodes"]:
            names, since = observed(n["id"])
            nodes[n["id"]] = {"status": "differs" if names else "no_difference", "since_s": since, "differing_signals": names,
                              "reachable": None, "connections_from_point": None, "compared_signals": compared.get(n["id"], 0)}
        return {"fault": None, "time_s": time_s, "point": None, "faults": {}, "nodes": nodes,
                "labels": {"differs": S.roles(comparison)["differs_now"], "no_difference": S.WORDS["no_difference"]}}
    structure = comparison.structure(fault)
    for row in structure["nodes"]:
        names, since = observed(row["node"])
        nodes[row["node"]] = {"status": "differs" if names else ("reachable" if row["reachable"] else "not_reachable"), "since_s": since,
                              "differing_signals": names, "reachable": row["reachable"], "connections_from_point": row["connections_from_point"],
                              "compared_signals": compared.get(row["node"], 0)}
    faults = {name: _point_state(f, t) for name, f in comparison.faults.items()}
    return {"fault": structure["fault"], "time_s": time_s, "point": dict(faults[structure["fault"]], start_node=structure["start_node"]),
            "faults": faults, "nodes": nodes, "labels": dict(STATUS_LABELS, differs=S.roles(comparison)["differs_now"])}


def _at(result: Result, name: str, t: float):
    """(value, age in seconds) of a recorded signal at time ``t``; ``None`` when it is not recorded or has no value yet."""
    if name not in result.registry or name not in result.recorded():
        return None
    a = align_signal(result, name, np.array([float(t)]), numeric=False)
    if not bool(a["has_value"][0]):
        return None
    value = a["value"][0]
    if isinstance(value, (float, np.floating)) and math.isnan(float(value)):
        return None
    return value, float(a["age_s"][0])


def values_at(result: Result, time_s: Optional[float] = None) -> Dict[str, List[str]]:
    """What one execution recorded at a time, as short lines of text per node of the structure graph: water level,
    methane concentration, air flow, the readings last sent and those held by the controller and by the interlock
    (with the time since they arrived), the state and command of the controller, the state of the motor, the
    discharge, and the number of messages lost on each link so far. ``time_s=None`` means the end of the execution."""
    t = float(result.times["horizon_s"]) if time_s is None else float(time_s)
    out: Dict[str, List[str]] = {}

    def add(node: str, text: Optional[str]) -> None:
        if text:
            out.setdefault(node, []).append(text)

    def number(name: str, pattern: str) -> Optional[str]:
        got = _at(result, name, t)
        return None if got is None else pattern.format(float(got[0]))

    def held(name: str, pattern: str) -> Optional[str]:              # a value and the time since it was sent or arrived
        got = _at(result, name, t)
        return None if got is None else pattern.format(float(got[0])) + f" ({got[1]:.0f} s ago)"

    def flag(name: str, true: str, false: str) -> Optional[str]:
        got = _at(result, name, t)
        return None if got is None else (true if bool(got[0]) else false)

    add("sump", number("sump.level_m", "level {:.2f} m"))
    add("methane_zone", number("methane.concentration_pct", "methane {:.2f} %"))
    add("ventilation", number("ventilation.actual_m3_s", "air flow {:.2f} m³/s"))
    add("water_environment", number("sump.inflow_total_m3_s", "inflow {:.4f} m³/s"))
    add("methane_source", number("methane.emission_m3_s", "emission {:.4f} m³/s"))
    add("water_sensor", held("water_sensor.reading_m", "sent {:.2f} m"))
    add("methane_sensor", held("methane_sensor.reading_pct", "sent {:.2f} %"))
    add("methane_interlock_sensor", held("interlock_sensor.reading_pct", "sent {:.2f} %"))
    state = _at(result, "controller.state", t)
    add("supervisory_controller", None if state is None else f"state {state[0]}")
    add("supervisory_controller", held("controller.water_input_m", "water held: {:.2f} m"))
    add("supervisory_controller", held("controller.methane_input_pct", "methane held: {:.2f} %"))
    add("supervisory_controller", flag("controller.command", "command ON", "command OFF"))
    add("methane_interlock_gate", flag("interlock.gate_open", "supply gate conducting", "supply gate not conducting"))
    add("methane_interlock_gate", held("interlock.sensor_reading_pct", "methane held: {:.2f} %"))
    add("pump_motor", flag("pump.energized", "energized", "not energized"))
    add("pump_motor", number("pump.speed_fraction", "speed {:.2f} of full"))
    add("pump_hydraulics", number("pump.discharge_m3_s", "discharge {:.3f} m³/s"))
    lost: Dict[str, int] = {}
    for e in result.events(kind="dropped"):
        if e.time_s <= t:
            lost[e.node] = lost.get(e.node, 0) + 1
    for node, n in lost.items():
        add(node, f"{n} message(s) lost so far")
    return out


# --------------------------------------------------------------------------------------------- drawing
def _look(status: Optional[str]) -> Dict[str, Any]:
    """Face, edge, line width, line style and text colour of a component by status. The second cue beside colour is
    the edge: heavy for "differs", plain for "reachable", dotted for "not reachable"."""
    if status == "differs":
        return {"face": S.BLUE_TINT, "edge": S.BLUE, "lw": 2.0, "ls": "-", "text": S.INK}
    if status == "reachable":
        return {"face": S.REFERENCE_TINT, "edge": S.INK2, "lw": 1.0, "ls": "-", "text": S.INK}
    if status in ("not_reachable", "no_difference"):
        return {"face": S.SURFACE, "edge": S.MUTED, "lw": 0.9, "ls": (0, (1, 2)), "text": S.INK2}
    return {"face": S.SURFACE, "edge": S.INK2, "lw": 1.0, "ls": "-", "text": S.INK}


def _symbol(ax, node: str, x: float, y: float, symbol: str, look: Dict[str, Any]):
    """Draw the symbol of a component; returns the patch that bounds it."""
    from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle
    w, h = _SIZE[symbol]
    kw = {"facecolor": look["face"], "edgecolor": look["edge"], "linewidth": look["lw"], "linestyle": look["ls"], "zorder": 3}
    if symbol in ("instrument", "motor", "pump", "fan"):
        patch = Circle((x, y), w / 2, **kw)
        ax.add_patch(patch)
        if symbol == "instrument":
            ax.text(x, y, _TAGS.get(node, "T"), ha="center", va="center", fontsize=8.5, fontweight="bold", color=look["text"], zorder=5)
        elif symbol == "motor":
            ax.text(x, y, "M", ha="center", va="center", fontsize=9.5, fontweight="bold", color=look["text"], zorder=5)
        elif symbol == "pump":
            ax.add_patch(Polygon([(x + 0.24, y - 0.2), (x + 0.24, y + 0.2), (x - 0.26, y)], closed=True, facecolor=look["edge"], edgecolor="none", zorder=4))
        else:
            for sign in (1, -1):
                ax.add_patch(Polygon([(x, y), (x + sign * 0.3, y + 0.17), (x + sign * 0.3, y - 0.17)], closed=True, facecolor=look["edge"],
                                     edgecolor="none", zorder=4))
        return patch
    if symbol == "tank":                                     # an open tank: no lid, a water surface inside
        patch = Rectangle((x - w / 2, y - h / 2), w, h, facecolor=look["face"], edgecolor="none", zorder=3)
        ax.add_patch(patch)
        ax.plot([x - w / 2, x - w / 2, x + w / 2, x + w / 2], [y + h / 2, y - h / 2, y - h / 2, y + h / 2], color=look["edge"],
                lw=look["lw"] + 0.6, ls=look["ls"], solid_capstyle="butt", zorder=4)
        xs = np.linspace(x - w / 2 + 0.06, x + w / 2 - 0.06, 40)
        ax.plot(xs, y + h / 2 - 0.2 + 0.035 * np.sin((xs - x) * 14.0), color=look["edge"], lw=0.8, zorder=4)
        return patch
    if symbol in ("link", "air", "box"):                     # rounded outlines: a link fully rounded, the others slightly
        r = {"link": h / 2, "air": 0.3, "box": 0.08}[symbol]
        patch = FancyBboxPatch((x - w / 2 + r, y - h / 2 + r), w - 2 * r, h - 2 * r, boxstyle=f"round,pad={r}", **kw)
    else:                                                    # controller, gate: a rectangle; the controller with a double border
        patch = Rectangle((x - w / 2, y - h / 2), w, h, **kw)
    ax.add_patch(patch)
    if symbol == "controller":
        ax.add_patch(Rectangle((x - w / 2 + 0.07, y - h / 2 + 0.07), w - 0.14, h - 0.14, facecolor="none", edgecolor=look["edge"], linewidth=0.7, zorder=4))
    return patch


def _side(box: Tuple[float, float, float, float], side: str, offset: float = 0.0) -> Tuple[float, float]:
    x, y, w, h = box
    return {"E": (x + w / 2, y + offset), "W": (x - w / 2, y + offset), "N": (x + offset, y + h / 2), "S": (x + offset, y - h / 2)}[side]


def _route(source: str, target: str, boxes: Dict[str, Tuple[float, float, float, float]]) -> List[Tuple[float, float]]:
    """The polyline of a connection, from the border of the source to the border of the target."""
    a, b = boxes[source], boxes[target]
    if (source, target) == ("pump_hydraulics", "sump"):
        top = max(a[1] + a[3] / 2, b[1] + b[3] / 2) + 0.6
        return [_side(a, "N"), (a[0], top), (b[0], top), _side(b, "N")]
    if (source, target) == ("methane_interlock_gate", "pump_motor"):
        return [_side(a, "E"), (b[0], a[1]), _side(b, "S")]
    if (source, target) == ("methane_zone", "methane_interlock_sensor"):
        bend = 0.5 * (a[0] + b[0])
        return [_side(a, "E", -0.28), (bend, a[1] - 0.28), (bend, b[1]), _side(b, "W")]
    if target == "sensor_link":
        return [_side(a, "E"), _side(b, "W", 0.14 if a[1] > b[1] else -0.14)]
    if abs(a[0] - b[0]) < 1e-9:                                          # one above the other
        return [_side(a, "N"), _side(b, "S")] if b[1] > a[1] else [_side(a, "S"), _side(b, "N")]
    out, into = ("E", "W") if b[0] > a[0] else ("W", "E")
    small, tall = (a, b) if a[3] <= b[3] else (b, a)
    if abs(small[1] - tall[1]) <= tall[3] / 2 - 0.1:                     # level with the smaller of the two: a horizontal line
        return [_side(a, out, small[1] - a[1]), _side(b, into, small[1] - b[1])]
    return [_side(a, out), _side(b, into)]


def _along(path: Sequence[Tuple[float, float]], n: int, spacing: float = 0.27) -> List[Tuple[float, float]]:
    """``n`` positions centred on the middle of the longest segment of a polyline."""
    lengths = [math.dist(p, q) for p, q in zip(path[:-1], path[1:])]
    i = int(np.argmax(lengths))
    (x0, y0), (x1, y1) = path[i], path[i + 1]
    length = max(lengths[i], 1e-9)
    step = min(spacing, 0.8 * length / max(n, 1))
    middle = 0.5 * length - (0.12 if i == len(path) - 2 else 0.0)        # leave room for the arrow head
    return [(x0 + (x1 - x0) * (middle + (k - (n - 1) / 2) * step) / length, y0 + (y1 - y0) * (middle + (k - (n - 1) / 2) * step) / length)
            for k in range(n)]


def _two_lines(text: str) -> str:
    """A short label broken near its middle, so that it fits the gap between two components."""
    text = text.replace("_", " ")
    if len(text) <= 9 or " " not in text:
        return text
    cuts = [i for i, ch in enumerate(text) if ch == " "]
    cut = min(cuts, key=lambda i: abs(i - len(text) / 2))
    return text[:cut] + "\n" + text[cut + 1:]


def _where(p: Mapping[str, Any]) -> str:
    a, b = p.get("source_node"), p.get("destination_node")
    if a and b and a != b:
        return f"on the connection from {node_label(a, True)} to {node_label(b, True)}"
    return f"inside {node_label(a or b, True)}" if (a or b) else ""


def _fault_sentence(name: str, p: Mapping[str, Any], timed: bool) -> str:
    where = f"fault {name} ({p['fault_type']} at {p['id']})"
    if not timed:
        parts = ["was active" if p["was_active"] else "never active",
                 f"{p['modified_count']} value(s) directly modified, first at {seconds(p['first_modified_s'])}" if p["modified"] else "no value modified"]
        return f"{where}: " + "; ".join(parts)
    if p["active"]:
        activity = f"active since {seconds(p['active_since_s'])}"
    elif p["was_active"]:
        activity = "not active at this time" + (f" (was active until {seconds(p['last_deactivated_s'])})" if p["last_deactivated_s"] is not None else "")
    else:
        activity = "not active so far"
    changed = (f"{p['modified_count']} value(s) directly modified so far, first at {seconds(p['first_modified_s'])}" if p["modified"]
               else "no value modified so far")
    return f"{where}: {activity}; {changed}"


def _write(ax, node: str, box, symbol: str, name: str, notes: List[str], look: Dict[str, Any]) -> None:
    """The name of a component and, in smaller type, what is noted about it (status, recorded values)."""
    x, y, w, h = box
    small = {"fontsize": 6.6, "color": S.INK2, "zorder": 6, "linespacing": 1.2}
    big = {"fontsize": 8, "color": look["text"], "zorder": 6, "linespacing": 1.05}
    noted = "\n".join(notes)
    if symbol == "controller":
        ax.text(x, y + h / 2 - 0.2, name, ha="center", va="top", **big)
        ax.text(x, y - 0.3, noted, ha="center", va="center", **dict(small, fontsize=6.3))
    elif symbol == "air":                                    # the notes inside, below the name: connections run underneath
        ax.text(x, y + (0.2 if notes else 0.0), name, ha="center", va="center", **big)
        ax.text(x, y - 0.22, noted, ha="center", va="top", **small)
    elif symbol in ("box", "gate", "link", "tank"):
        ax.text(x, y - (0.12 if symbol == "tank" else 0.0), name, ha="center", va="center", **big)
        ax.text(x, y - h / 2 - 0.1, noted, ha="center", va="top", **small)
    elif node in ("pump_motor", "pump_hydraulics"):           # text to the right, clear of the connections
        ax.text(x + w / 2 + 0.15, y + 0.04, name.replace("\n", " "), ha="left", va="bottom" if notes else "center", **big)
        ax.text(x + w / 2 + 0.15, y - 0.04, noted, ha="left", va="top", **small)
    else:                                                    # a round symbol: name and notes below it
        ax.text(x, y - h / 2 - 0.1, name, ha="center", va="top", **big)
        ax.text(x, y - h / 2 - 0.16 - 0.21 * (name.count("\n") + 1), noted, ha="center", va="top", **small)


@styled
def draw_schematic(architecture=None, comparison: Optional[Comparison] = None, fault: Optional[str] = None, time_s: Optional[float] = None,
                   result: Optional[Result] = None, show_points: bool = True, number_points: bool = False, connection_labels: bool = True,
                   ax=None, figsize: Optional[Tuple[float, float]] = None, title: Optional[str] = None):
    """Draw the instantiated architecture, optionally with the status of a comparison or the values of an execution.

    ``architecture``  an :class:`dependbench.Architecture` or a mapping of its choices. May be omitted when a
                      ``comparison`` or a ``result`` is given: their architecture is drawn.
    ``comparison``    ``dbench.compare(nominal, faulty)``: the components are marked by their status at ``time_s`` (see
                      :func:`status_at`), the fault's injection point by whether the fault is active and whether it
                      has directly modified a value by then.
    ``fault``         the injector reachability is counted from (default: the first one of the execution).
    ``time_s``        the time in seconds (default: the end of the execution).
    ``result``        an execution whose recorded values at ``time_s`` are written beside the components
                      (:func:`values_at`); with a comparison, normally the execution with the fault.
    ``show_points``   mark every injection point of this architecture on the connection it lies on.
    ``number_points`` number the injection points and list their identifiers beside the picture.
    ``connection_labels``  write what each connection carries.
    ``ax``, ``figsize``, ``title``  an existing axes to draw into, or the size and first title line of a new figure.

    Returns the figure. ``fig.dependbench_nodes`` lists the nodes drawn, ``fig.dependbench_points`` the injection points
    marked, ``fig.dependbench_faces`` the fill colour of each component, ``fig.dependbench_status`` the data of
    :func:`status_at` (``None`` without a comparison),
    ``fig.dependbench_legend`` the texts of the legend and ``fig.dependbench_text`` the lines written above the picture."""
    from matplotlib.colors import to_hex as matplotlib_hex
    from matplotlib.lines import Line2D
    from matplotlib.patches import FancyArrowPatch, Patch
    plt = S.pyplot()
    if comparison is not None:
        graph = comparison.graph
    elif result is not None and architecture is None:
        graph = _graph(Architecture.from_dict(dict(result.architecture["choices"])), result.provenance["model_profile"]["id"])
    else:
        graph = _graph(architecture)
    status = status_at(comparison, fault, time_s) if comparison is not None else None
    values = values_at(result, time_s) if result is not None else {}
    places = _places(graph)
    kinds = {n["id"]: n.get("kind") for n in graph["nodes"]}
    lowest = min(y for _, y, _ in places.values())
    bottom = lowest - 2.05

    # the faults of the execution and the state of their injection points at this time
    faulted: Dict[str, Tuple[str, Dict[str, Any]]] = {p["id"]: (name, p) for name, p in (status["faults"].items() if status is not None else [])}
    if result is not None and status is None:                 # one execution, no comparison: its faults are still shown where they are placed
        end = float(result.times["horizon_s"]) if time_s is None else float(time_s)
        catalogue = {pid: e for e in graph["edges"] for pid in (e.get("fault_point_ids") or [])}
        for a in result.faults.activations:
            edge = catalogue.get(a.point, {})
            f = {"point": a.point, "fault_type": a.fault_type, "source_node": edge.get("source_id"), "destination_node": edge.get("target_id"),
                 "intervals": [list(i) for i in a.intervals], "modification_times": result.faults.effect_times(a.name).tolist(),
                 "first_modified_s": a.first_modified_s}
            faulted[a.point] = (a.name, _point_state(f, end))

    # what is written above the picture
    structure = str(graph.get("structure_id", ""))
    topology = dict(item.split("=", 1) for item in structure.split("|") if "=" in item).get("comm_topology", "–")
    present = {n["id"] for n in graph["nodes"]}
    lines = [title if title is not None else (f"The mine-pump CPS as built: architecture {graph.get('architecture_id')}, sensor links {topology}, "
                                              f"methane interlock {'present' if 'methane_interlock_gate' in present else 'not present'}")]
    timed = time_s is not None
    if status is not None or result is not None:
        lines.append(f"Shown at t = {seconds(time_s)}" if timed else "Shown at the end of the execution")
    for name, p in faulted.values():
        lines.append(_fault_sentence(name, p, timed) + (f"; placed {_where(p)}" if _where(p) else ""))
    if status is not None and status["faults"]:
        lines.append(f"Reachability is counted along the connections from the injection point of fault {status['fault']}")

    # the legend
    handles: List[Any] = []
    if faulted:
        handles += [Line2D([], [], ls="none", marker="D", ms=8, mfc=S.SURFACE, mec=S.ACCENT, mew=1.6, label=STATUS_LABELS["placed"]),
                    Line2D([], [], ls="none", marker="D", ms=8, mfc=S.ACCENT, mec=S.ACCENT, mew=1.6, label=STATUS_LABELS["active"]),
                    Line2D([], [], ls="none", marker="o", ms=3.6, mfc=S.INK, mec="none", label=STATUS_LABELS["modified"] + " (dot in the marker)")]
    if status is not None:
        for key in (("differs", "reachable", "not_reachable") if status["faults"] else ("differs", "no_difference")):
            look = _look(key)
            handles.append(Patch(facecolor=look["face"], edgecolor=look["edge"], linewidth=look["lw"], linestyle=look["ls"], label=status["labels"][key]))
    if show_points:
        handles.append(Line2D([], [], ls="none", marker="D", ms=5, mfc=S.AXIS, mec=S.SURFACE, mew=0.7, label=STATUS_LABELS["point"]))
    handles += [Line2D([], [], color=S.INK2, lw=0.9, label="connection carrying a physical quantity"),
                Line2D([], [], color=S.INK2, lw=0.9, ls=(0, (4, 2.2)), label="connection carrying information (readings, messages, commands)")]

    # the figure: the lines above, the picture at a fixed scale, the legend below
    x_max = _X_MAX + (4.6 if number_points else 0.0)
    own = ax is None
    if own:
        width = figsize[0] if figsize else (13.4 if not number_points else 16.6)
        lines = [part for line in lines for part in textwrap.wrap(line, width=int(13.0 * width), subsequent_indent="      ")]
        scale = (width - 0.3) / (x_max - _X_MIN)
        above, below = 0.2 * len(lines) + 0.16, 0.215 * math.ceil(len(handles) / 2) + 0.2
        height = figsize[1] if figsize else (_Y_MAX - bottom + 0.3) * scale + above + below
        fig = plt.figure(figsize=(width, height))
        ax = fig.add_axes([0.15 / width, below / height, (width - 0.3) / width, max(height - above - below, 0.1) / height])
        fig.text(0.15 / width, 1.0 - 0.07 / height, "\n".join(lines), ha="left", va="top", fontsize=8.6, color=S.INK, linespacing=1.4)
        legend = fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.1 / width, 0.03 / height), ncols=2, fontsize=7.8, columnspacing=2.5,
                            handlelength=2.2)
    else:
        fig = ax.figure
        ax.set_title("\n".join(lines), loc="left", fontsize=8.6, color=S.INK, linespacing=1.4)
        legend = ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, -0.01), ncols=2, fontsize=7.8, columnspacing=2.5, handlelength=2.2)

    # components
    boxes: Dict[str, Tuple[float, float, float, float]] = {}
    patches: Dict[str, Any] = {}
    for n in graph["nodes"]:
        node = n["id"]
        x, y, symbol = places[node]
        boxes[node] = (x, y) + _SIZE[symbol]
        info = status["nodes"].get(node, {}) if status is not None else {}
        look = _look(info.get("status"))
        patches[node] = _symbol(ax, node, x, y, symbol, look)
        notes: List[str] = []
        if info.get("status") == "differs":
            notes.append(f"differs since {seconds(info['since_s'])}")
        elif status is not None and info.get("compared_signals") == 0:
            notes.append("no recorded signal")
        name = node_label(node)
        if n.get("variant") and symbol == "link":             # no room in the symbol: the variant goes below it
            notes.insert(0, f"variant: {n['variant']}")
        elif n.get("variant"):
            name += f" ({n['variant']})"
        _write(ax, node, boxes[node], symbol, name, notes + values.get(node, []), look)

    # connections, and the injection points on them
    positions: Dict[str, Tuple[float, float]] = {}
    rank: Dict[str, int] = {}                                 # position of a point among those of its connection
    upright: Dict[str, bool] = {}                             # whether the points of that connection lie one above the other
    for e in graph["edges"]:
        s, t = e["source_id"], e["target_id"]
        if s not in boxes or t not in boxes:
            continue
        style = (0, (4, 2.2)) if kinds.get(s) in _INFORMATION else "-"
        known = s in _PLACES and t in _PLACES
        path = _route(s, t, boxes) if known else [boxes[s][:2], boxes[t][:2]]
        if len(path) > 2:
            ax.plot([q[0] for q in path[:-1]], [q[1] for q in path[:-1]], color=S.INK2, lw=0.9, ls=style, zorder=2, solid_capstyle="butt")
        ax.add_patch(FancyArrowPatch(path[-2], path[-1], arrowstyle="-|>", mutation_scale=9, color=S.INK2, lw=0.9, linestyle=style, shrinkA=0, shrinkB=0,
                                     zorder=2, **({} if known else {"patchA": patches[s], "patchB": patches[t]})))
        ids = list(e.get("fault_point_ids") or [])
        for k, (pid, spot) in enumerate(zip(ids, _along(path, len(ids)) if ids else [])):
            if pid not in positions:
                positions[pid], rank[pid] = spot, k
                upright[pid] = abs(_along(path, 2)[0][0] - _along(path, 2)[1][0]) < 1e-6      # they lie on an upright stretch
        if connection_labels and e.get("signal") and not any(pid in faulted for pid in ids):     # a fault's name is written there instead
            lengths = [math.dist(a, b) for a, b in zip(path[:-1], path[1:])]
            i = int(np.argmax(lengths))
            (x0, y0), (x1, y1) = path[i], path[i + 1]
            small = {"fontsize": 6.3, "color": S.MUTED, "zorder": 2, "linespacing": 1.0}
            if abs(y1 - y0) < 1e-6:
                long = abs(x1 - x0) > 3.0
                ax.text(0.5 * (x0 + x1), y0 + 0.14, str(e["signal"]).replace("_", " ") if long else _two_lines(str(e["signal"])), ha="center", va="bottom", **small)
            elif abs(x1 - x0) < 1e-6:
                ax.text(x0 + 0.16, y0 + 0.74 * (y1 - y0), _two_lines(str(e["signal"])), ha="left", va="center", **small)
            else:
                ax.text(x0 + 0.3 * (x1 - x0) + 0.18, y0 + 0.3 * (y1 - y0) + (-0.22 if y1 > y0 else 0.22), _two_lines(str(e["signal"])), ha="left",
                        va="center", **small)
    marked: List[str] = []
    for number, (pid, (px, py)) in enumerate(sorted(positions.items()), 1):
        if pid in faulted:
            name, p = faulted[pid]
            ax.plot([px], [py], ls="none", marker="D", ms=10.5, mfc=S.ACCENT if p["active"] else S.SURFACE, mec=S.ACCENT, mew=1.8, zorder=8)
            if p["modified"]:
                ax.plot([px], [py], ls="none", marker="o", ms=3.6, mfc=S.INK, mec="none", zorder=9)
            ax.annotate(name, (px, py), xytext=(10, 0) if upright[pid] else (0, 9), textcoords="offset points", ha="left" if upright[pid] else "center",
                        va="center" if upright[pid] else "bottom", fontsize=7.5, fontweight="bold", color=S.INK, zorder=9,
                        bbox={"boxstyle": "round,pad=0.12", "facecolor": S.SURFACE, "edgecolor": "none", "alpha": 0.9})
        elif show_points:
            ax.plot([px], [py], ls="none", marker="D", ms=5.2, mfc=S.AXIS, mec=S.SURFACE, mew=0.7, zorder=7)
        else:
            continue
        marked.append(pid)
        if number_points:
            if upright[pid]:
                ax.annotate(str(number), (px, py), xytext=(-6, 0), textcoords="offset points", ha="right", va="center", fontsize=5.8, color=S.INK2, zorder=9)
            else:
                ax.annotate(str(number), (px, py), xytext=(0, -(5.0 + 6.5 * (rank[pid] % 2)) - (3.0 if pid in faulted else 0.0)), textcoords="offset points",
                            ha="center", va="top", fontsize=5.8, color=S.INK2, zorder=9)
    if number_points:
        key = "\n".join(f"{i:2d}  {pid}" for i, pid in enumerate(sorted(positions), 1))
        ax.text(_X_MAX + 0.2, _Y_MAX - 0.3, "Injection points\n" + key, ha="left", va="top", fontsize=6.6, color=S.INK2, linespacing=1.35, family="monospace")

    # the columns
    for x, text in _COLUMNS:
        ax.text(x, bottom, text, ha="center", va="center", fontsize=8, color=S.MUTED, fontweight="bold")
    ax.plot([_X_MIN, _X_MAX - 0.2], [bottom + 0.3, bottom + 0.3], color=S.GRID, lw=0.8, zorder=1)
    ax.set_xlim(_X_MIN, x_max)
    ax.set_ylim(bottom - 0.3, _Y_MAX)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.dependbench_nodes = list(boxes)
    fig.dependbench_faces = {node: matplotlib_hex(patch.get_facecolor()) for node, patch in patches.items()}
    fig.dependbench_points = marked
    fig.dependbench_status = status
    fig.dependbench_values = values
    fig.dependbench_legend = [t.get_text() for t in legend.get_texts()]
    fig.dependbench_text = "\n".join(lines)
    return fig
