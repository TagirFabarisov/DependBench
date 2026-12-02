"""One vocabulary for the parts of the system.

The identifiers of the structure graph (``dependbench.graph``) are the reference names of the components:
``supervisory_controller``, ``pump_motor``, ``pump_hydraulics``, ``methane_zone``, ``methane_interlock_gate``, ...
Signals, injection points and events were named earlier with shorter prefixes (``controller.command``,
``pump.energized``, ``methane.concentration_pct``, an event of component ``"interlock"``). Those names stay
valid; this module says which graph node each of them belongs to, so that structure, signals, events and
fault evidence can be joined without a table of one's own.

- a signal's node is ``SignalInfo.source`` (already a graph identifier);
- an injection point lies between ``PointInfo.source`` and ``PointInfo.destination`` (graph identifiers);
- an event's node is ``Event.node`` (derived from ``Event.component`` with :func:`node_of`);
- the components reached by a fault's tag are given by node in ``FaultResults.affected_nodes``.
"""
from __future__ import annotations

from typing import Dict

# short name used in events, in fault evidence and as prefix of signal / point names  ->  graph node
COMPONENT_NODES: Dict[str, str] = {
    "controller": "supervisory_controller",
    "interlock": "methane_interlock_gate",
    "interlock_sensor": "methane_interlock_sensor",
    "pump": "pump_motor",                 # events of the pump are those of its motor (command, supply, energization)
    "methane": "methane_zone",
}


def node_of(component: str) -> str:
    """The graph node a short component name refers to; a name that already is a graph identifier is returned as is."""
    return COMPONENT_NODES.get(component, component)
