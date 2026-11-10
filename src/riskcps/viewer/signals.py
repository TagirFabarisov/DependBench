"""Synchronised signals of one run, read from the trace."""
from __future__ import annotations

from typing import Any, Dict, List, Tuple

from ..core import Trace

SIGNALS = [
    # (label, component, variable, kind)
    ("water level, true [m]", "sump", "level", "continuous"),
    ("water level, sensed [m]", "water_sensor", "reading", "samples"),
    ("methane, true [%]", "methane", "concentration", "continuous"),
    ("methane, sensed [%]", "methane_sensor", "reading", "samples"),
    ("controller state", "controller", "state", "categorical"),
    ("controller command", "controller", "command", "step"),
    ("pump on", "pump", "energized", "step"),          # the motor's actual electrical state, not the received command
    ("stuck flag", "controller", "stuck", "step"),
]


def station_signals(trace: Trace) -> Dict[str, Dict[str, Any]]:
    """Each signal as {'t': [...], 'y': [...], 'tags': [...], 'kind': ...}."""
    out = {}
    for label, comp, var, kind in SIGNALS:
        recs = trace.select(comp, var)
        out[label] = {"t": [r.t for r in recs], "y": [r.value for r in recs], "tags": [r.tags for r in recs],
                      "kind": kind, "component": comp, "variable": var}
    return out


def signal_table(trace: Trace, component: str = None, variable: str = None, tagged: str = None,
                 t_from: float = None, t_to: float = None, limit: int = 500) -> List[Dict[str, Any]]:
    """Filtered trace records as plain dicts, for a table."""
    rows = []
    for r in trace.select(component=component, variable=variable, tagged=tagged):
        if t_from is not None and r.t < t_from:
            continue
        if t_to is not None and r.t > t_to:
            continue
        rows.append({"t": r.t, "component": r.component, "domain": r.domain, "variable": r.variable,
                     "value": r.value, "tags": ", ".join(sorted(r.tags))})
        if len(rows) >= limit:
            break
    return rows
