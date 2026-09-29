"""The propagation inspector: where did one fault's error go, and where did it stop?

Two sources of evidence are combined. The fault tags in the trace say which
components received or computed something from erroneous data. The run of
the same seed without any fault (the nominal run, when given) says whether
that component then behaved differently; a component that carried the tag
but recorded exactly the same values as in the nominal run tolerated the
error.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..core import Trace
from .labels import STATUS_LABELS, component_label, target_component

ROLE = {
    "sensing": "erroneous reading produced",
    "communication": "carried over the link",
    "control": "received by the controller",
    "actuation": "received by the pump",
    "physical": "reached the physical state",
}

# the order the chain is expected to follow in the single station
CHAIN_ORDER = ["water_sensor", "methane_sensor", "link.water_sensor->controller", "link.methane_sensor->controller",
               "controller", "link.controller->pump", "pump", "sump"]

PHYSICAL = ["sump", "methane"]


def _behaviour(trace: Trace, component: str):
    """What the component did: its recorded values without tags, and without what it merely received."""
    return [(r.t, r.variable, r.value) for r in trace.records
            if r.component == component and not r.variable.startswith("received_")]


def behaviour_changed(trace: Trace, reference: Trace, component: str) -> bool:
    """Did ``component`` behave differently from the reference run (the same seed without this fault)?"""
    return _behaviour(trace, component) != _behaviour(reference, component)


def _point_of(fault_name: str, campaign) -> Optional[str]:
    """The injection point of ``fault_name``, from the fault log or, failing that, the campaign specification."""
    if campaign is None:
        return None
    acts = campaign.log.filter(injector=fault_name)
    if acts:
        return acts[0].point
    spec = campaign.spec()
    for point, injs in spec.get("points", {}).items():
        if any(i.get("name") == fault_name for i in injs):
            return point
    return None


def propagation_chain(trace: Trace, fault_name: str, campaign=None, nominal: Optional[Trace] = None) -> Dict[str, Any]:
    """Ordered first-reach records of ``fault_name``, a status per component and an explicit stop reason.

    Statuses (see ``labels.STATUS_LABELS``): ``origin`` (the component whose
    injection point carries the fault), ``affected`` (received or computed
    from erroneous data and, when a nominal run is given, behaved
    differently), ``tolerated`` (carried the erroneous data but recorded the
    same values as the nominal run), ``consequence`` (a physical component
    whose state changed) and ``not_reached``.
    """
    first = trace.first_tagged(fault_name)
    steps: List[Dict[str, Any]] = []
    for comp, r in first.items():
        steps.append({"t": r.t, "component": comp, "label": component_label(comp), "domain": r.domain,
                      "role": ROLE.get(r.domain, r.domain), "record": r.variable, "value": r.value})
    reached = [s["component"] for s in steps]
    activation = None
    if campaign is not None:
        acts = campaign.log.filter(kind="activation", injector=fault_name)
        activation = acts[0].time if acts else None
    point = _point_of(fault_name, campaign)
    origin = target_component(point) if point else None

    status: Dict[str, str] = {c: "not_reached" for c in CHAIN_ORDER}
    for s in steps:
        comp = s["component"]
        if s["domain"] == "communication":
            status[comp] = "affected"          # a link only carries; it cannot tolerate what it delivers
        elif nominal is not None and not behaviour_changed(trace, nominal, comp):
            status[comp] = "tolerated"
        elif comp in PHYSICAL:
            status[comp] = "consequence"
        else:
            status[comp] = "affected"
        s["status"] = status[comp]
    if origin is not None:
        status[origin] = "origin"
        for s in steps:
            if s["component"] == origin:
                s["status"] = "origin"
    changed_physical = [c for c in PHYSICAL if status.get(c) == "consequence"]

    stop: Optional[str] = None
    if activation is None and campaign is not None:
        stop = "the fault never activated in this run"
    elif not steps:
        stop = "the fault was active but changed no value (no data error): it stayed dormant"
    elif not changed_physical:
        last = steps[-1]
        last_label = last["label"]
        if last["domain"] == "communication" and last["record"] == "dropped":
            stop = (f"stopped at the {last_label.lower()}: messages were dropped and nothing downstream carried the "
                    f"fault; the receiver kept its previous state (tolerated)")
        elif "sump" in reached and status.get("sump") == "tolerated":
            stop = ("the erroneous data was carried all the way to the pump and the sump, but every decision came out "
                    "as in the fault-free run: the fault was tolerated")
        elif last["domain"] == "control":
            stop = f"stopped at the {last_label.lower()}: the erroneous reading did not change the decision (tolerated)"
        else:
            stop = f"stopped at the {last_label.lower()}: no downstream record carries the fault"
    return {"fault": fault_name, "point": point, "origin": origin, "activation_time": activation, "steps": steps,
            "reached": reached, "status": status, "reached_physical_state": bool(changed_physical),
            "compared_with_nominal": nominal is not None, "stop": stop}


def format_chain(chain: Dict[str, Any]) -> str:
    head = f"Fault {chain['fault']}"
    if chain["activation_time"] is not None:
        head += f", activated at t = {chain['activation_time']:g} s"
    lines = [head]
    for s in chain["steps"]:
        v = s["value"] if not isinstance(s["value"], float) else round(s["value"], 3)
        st = STATUS_LABELS.get(s.get("status", ""), "")
        lines.append(f"  {s['t']:7.1f} s  {s['label']}: {s['role']} ({s['record']} = {v}) [{st}]")
    if chain["stop"]:
        lines.append(f"  STOP: {chain['stop']}")
    else:
        lines.append("  Reached the physical state: the water level followed a different course than in the fault-free run."
                     if chain["compared_with_nominal"] else "  Reached the physical state.")
    return "\n".join(lines)
