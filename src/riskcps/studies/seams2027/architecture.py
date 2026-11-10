"""G_x: the typed dependency graph of a candidate design, and the small
structural analysis used to choose informative fault experiments.

Nodes are the CPS elements the design instantiates (physical processes,
sensors, links, controller, interlock, pump) plus the two functions the
qualification requirements depend on. Edges are typed dependencies:
``sensing`` (physical state → sensor), ``information`` (readings → link →
controller/interlock), ``control`` (command → link → pump), ``actuation``
(pump → sump), ``function`` (what a function depends on). Injectable nodes
carry the name of their injection point.

The analysis is deliberately structural: a path says propagation is
*possible*, not that it happens; simulation decides that.
"""
from __future__ import annotations

from typing import Dict, List, Set

from ...errors import MissingOptionalDependency
from .design import Design

try:
    import networkx as nx
except ImportError:          # the study's graph analysis is optional; everything else in the study imports without it
    nx = None


def _need_networkx():
    if nx is None:
        raise MissingOptionalDependency("the SEAMS study's graph analysis needs the optional package NetworkX: pip install riskcps[study]")

CRITICAL_FUNCTIONS = ["fn:drainage", "fn:methane_protection"]


def build_graph(design: Design) -> "nx.DiGraph":
    _need_networkx()
    v = design.variants
    g = nx.DiGraph(design_id=design.design_id, subspace_id=design.subspace_id)

    def node(name, kind, **attrs):
        g.add_node(name, kind=kind, **attrs)

    node("sump", "physical")
    node("methane", "physical")
    node("water_sensor", "sensor", variant=v["water_sensor_model"], point="water_sensor.reading")
    node("methane_sensor", "sensor", variant=v["methane_sensor_model"], point="methane_sensor.reading")
    node("controller", "control", point="controller.command")
    node("pump", "actuator", variant=v["pump_model"], point="pump.capacity")
    for fn in CRITICAL_FUNCTIONS:
        node(fn, "function")

    g.add_edge("sump", "water_sensor", type="sensing")
    g.add_edge("methane", "methane_sensor", type="sensing")
    if v["comm_topology"] == "shared":
        node("link.sensors->controller", "link", variant=v["link_model"], point="link.sensors->controller")
        g.add_edge("water_sensor", "link.sensors->controller", type="information")
        g.add_edge("methane_sensor", "link.sensors->controller", type="information")
        g.add_edge("link.sensors->controller", "controller", type="information")
    else:
        node("link.water_sensor->controller", "link", variant=v["link_model"], point="link.water_sensor->controller")
        node("link.methane_sensor->controller", "link", variant=v["link_model"], point="link.methane_sensor->controller")
        g.add_edge("water_sensor", "link.water_sensor->controller", type="information")
        g.add_edge("link.water_sensor->controller", "controller", type="information")
        g.add_edge("methane_sensor", "link.methane_sensor->controller", type="information")
        g.add_edge("link.methane_sensor->controller", "controller", type="information")
    node("link.controller->pump", "link", variant=v["link_model"], point="link.controller->pump")
    g.add_edge("controller", "link.controller->pump", type="control")
    g.add_edge("link.controller->pump", "pump", type="control")
    g.add_edge("pump", "sump", type="actuation")
    # the functions: drainage needs the pump to act on the sump; methane protection
    # needs the pump to be cut on methane, through the controller and/or the interlock
    g.add_edge("pump", "fn:drainage", type="function")
    g.add_edge("controller", "fn:methane_protection", type="function")
    if v["methane_interlock"] == "local":
        node("interlock_sensor", "sensor", variant=v["methane_sensor_model"], point="interlock_sensor.reading")
        node("interlock", "control")
        g.add_edge("methane", "interlock_sensor", type="sensing")
        g.add_edge("interlock_sensor", "interlock", type="information")
        g.add_edge("interlock", "pump", type="control")
        g.add_edge("interlock", "fn:methane_protection", type="function")
    return g


# which architectural elements each design decision configures (for a method that
# relates decision tokens to graph nodes); structural choices shape the graph itself
DECISION_ELEMENTS = {
    "comm_topology": lambda g: [n for n, d in g.nodes(data=True) if d["kind"] == "link" and "sensor" in n],
    "methane_interlock": lambda g: [n for n in ("interlock", "interlock_sensor") if n in g],
    "water_sensor_model": lambda g: ["water_sensor"],
    "methane_sensor_model": lambda g: [n for n in ("methane_sensor", "interlock_sensor") if n in g],
    "link_model": lambda g: [n for n, d in g.nodes(data=True) if d["kind"] == "link"],
    "pump_model": lambda g: ["pump"],
    "water_high": lambda g: ["controller"], "water_low": lambda g: ["controller"],
    "methane_inhibit": lambda g: ["controller"], "methane_release": lambda g: ["controller"],
    "interlock_inhibit": lambda g: ["interlock"] if "interlock" in g else [],
}


def export_graph(design: Design) -> Dict[str, object]:
    """The typed dependency graph as plain data: nodes (id, kind, variant, injection
    point), typed directed edges, and the graph elements each design decision
    configures. This is what a general method consumes; it never rebuilds the graph."""
    g = build_graph(design)
    return {"nodes": [{"id": n, "kind": d["kind"], "variant": d.get("variant"), "point": d.get("point")} for n, d in g.nodes(data=True)],
            "edges": [{"source": a, "target": b, "type": d["type"]} for a, b, d in g.edges(data=True)],
            "critical_functions": list(CRITICAL_FUNCTIONS),
            "decision_elements": {k: f(g) for k, f in DECISION_ELEMENTS.items()}}


def fault_locations(graph: "nx.DiGraph") -> Dict[str, str]:
    """Injection point -> node, for every injectable node of the design."""
    return {d["point"]: n for n, d in graph.nodes(data=True) if "point" in d}


def reach(graph: "nx.DiGraph", point: str) -> Set[str]:
    """Critical functions structurally reachable from the node that offers ``point``."""
    node = fault_locations(graph)[point]
    return {fn for fn in CRITICAL_FUNCTIONS if nx.has_path(graph, node, fn)}


def shared_dependency(graph: "nx.DiGraph", node: str) -> int:
    """How many sensors' information reaches the controller or interlock through ``node``."""
    count = 0
    for s, d in graph.nodes(data=True):
        if d["kind"] != "sensor":
            continue
        for target in ("controller", "interlock"):
            if target in graph and nx.has_path(graph, s, target):
                paths = nx.all_simple_paths(graph, s, target)
                if any(node in p[1:-1] for p in paths):
                    count += 1
                    break
    return count


def rank_fault_locations(graph: "nx.DiGraph") -> List[Dict[str, object]]:
    """Injection points ordered by how informative a fault there may be: locations
    whose reach touches both critical functions first, then shared dependencies.
    A location with empty reach is still listed (last) because the graph may be
    incomplete; it is deprioritised, not declared safe."""
    rows = []
    for point, node in fault_locations(graph).items():
        r = reach(graph, point)
        rows.append({"point": point, "node": node, "reach": sorted(r),
                     "shared_dependency": shared_dependency(graph, node),
                     "score": len(r) * 10 + shared_dependency(graph, node)})
    return sorted(rows, key=lambda row: (-row["score"], row["point"]))
